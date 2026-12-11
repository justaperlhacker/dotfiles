"""Terminator plugin: animated cursor for VTE terminals.

VTE has no cursor animation API, so this plugin draws its own cursor over the
VTE widget. In ``smooth`` mode the real VTE cursor is hidden with
``override_cursor()`` and a custom cursor slides between cells (Konsole-style).
In ``trail`` mode the real cursor stays visible and fading ghosts are drawn
behind it (kitty-style).

Configure in ~/.config/terminator/config:

    [plugins]
      [[CursorMotion]]
        style = smooth    # or: trail
"""

import time
from typing import ClassVar

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gdk, GLib, Gtk, Vte  # noqa: I001

from terminatorlib import plugin
from terminatorlib.config import Config
from terminatorlib.util import dbg

AVAILABLE = ["CursorMotion"]
VERSION = "cursor-motion-11"

STYLES = ("smooth", "trail")
FRAME_MS = 15
SPRING_OMEGA = 30.0
TRAIL_SECONDS = 0.30
STREAK_SECONDS = 0.75
STREAK_MAX = 32
TRAIL_MAX = 16
WATCH_MS = 500
DEFAULT_COLOR = "#c0c0c0"


def _rgba(value, fallback=DEFAULT_COLOR):
    color = Gdk.RGBA()
    if value and color.parse(str(value)):
        return color
    color.parse(fallback)
    return color


def _origin(vte):
    """Pixel origin of the terminal's text area inside the VTE widget."""
    try:
        context = vte.get_style_context()
        flags = vte.get_state_flags()
        padding = context.get_padding(flags)
        border = context.get_border(flags)
        return padding.left + border.left, padding.top + border.top
    except Exception:  # noqa: BLE001 - style may be unavailable mid-teardown
        return 0, 0


class CursorMotion(plugin.Plugin):
    """Animate the terminal cursor with a smooth slide or a fading trail."""

    capabilities: ClassVar[list[str]] = []

    def __init__(self):
        plugin.Plugin.__init__(self)
        self.active = True
        self.states = {}
        self.frame_id = None
        self.watch_id = GLib.timeout_add(WATCH_MS, self.watch)
        config = Config().plugin_get_config(self.__class__.__name__) or {}
        self.style = str(config.get("style") or "smooth").strip().lower()
        if self.style not in STYLES:
            self.style = "smooth"
        self.streak = str(config.get("streak", "true")).strip().lower() not in (
            "0",
            "false",
            "no",
            "off",
        )
        try:
            self.slant = max(0.0, min(1.5, float(config.get("slant", "0.55"))))
        except (TypeError, ValueError):
            self.slant = 0.55
        dbg(
            f"CursorMotion {VERSION} style={self.style} "
            f"streak={self.streak} slant={self.slant}"
        )
        GLib.idle_add(self.sync_terminals)
        self.sync_terminals()

    def unload(self):
        self.active = False
        for source in (self.frame_id, self.watch_id):
            if source is not None:
                GLib.source_remove(source)
        self.frame_id = None
        self.watch_id = None
        for vte, state in list(self.states.items()):
            self.detach(vte, state)
        self.states.clear()

    def detach(self, vte, state):
        try:
            for key in ("draw_id", "size_id", "focus_in_id", "focus_out_id"):
                if state[key]:
                    vte.disconnect(state[key])
            vte.override_cursor(None, None)
            state["term"].set_cursor_color()
        except Exception as exc:  # noqa: BLE001 - teardown must not crash Terminator
            dbg(f"CursorMotion detach: {exc}")

    def sync_terminals(self):
        if not self.active:
            return False
        try:
            terminator = plugin.Terminator()
            live = {term.get_vte() for term in terminator.terminals}
            for vte, state in list(self.states.items()):
                if vte not in live:
                    self.detach(vte, state)
                    del self.states[vte]
            for term in terminator.terminals:
                vte = term.get_vte()
                if vte in self.states:
                    continue
                state = {
                    "term": term,
                    "vte": vte,
                    "draw_id": None,
                    "size_id": None,
                    "focus_in_id": None,
                    "focus_out_id": None,
                    "last": None,
                    "current": None,
                    "target": None,
                    "velocity": (0.0, 0.0),
                    "last_step": time.monotonic(),
                    "animating": False,
                    "focused": None,
                    "trail": [],
                    "override": None,
                }
                state["draw_id"] = vte.connect_after("draw", self.on_draw, term)
                state["size_id"] = vte.connect(
                    "char-size-changed", self.on_size_changed, vte
                )
                state["focus_in_id"] = vte.connect(
                    "focus-in-event", self.on_focus_change, state
                )
                state["focus_out_id"] = vte.connect(
                    "focus-out-event", self.on_focus_change, state
                )
                self.states[vte] = state
                self.reset_position(state)
                self.ensure_override(state, force=True)
        except Exception as exc:  # noqa: BLE001 - a plugin must never kill Terminator
            dbg(f"CursorMotion sync: {exc}")
        return False

    def watch(self):
        if not self.active:
            return False
        self.sync_terminals()
        for state in self.states.values():
            if self.style == "smooth":
                self.ensure_override(state, force=True)
            else:
                self.ensure_override(state, force=False)
            if state["animating"] or state["trail"]:
                self.ensure_frame_timer()
        return True

    def is_focused(self, state):
        vte = state["vte"]
        try:
            if not vte.has_focus():
                return False
            toplevel = vte.get_toplevel()
            return not isinstance(toplevel, Gtk.Window) or toplevel.is_active()
        except Exception:  # noqa: BLE001 - widget may be mid-teardown
            return False

    def ensure_override(self, state, force=False):
        vte = state["vte"]
        if self.style != "smooth":
            if state["override"] is not None:
                vte.override_cursor(None, None)
                state["override"] = None
            return
        term = state["term"]
        background = term.config["background_color"]
        foreground = term.config["foreground_color"]
        key = (background, foreground)
        if force or state["override"] != key:
            try:
                bg = _rgba(background, "#000000")
                fg = _rgba(foreground)
                vte.override_cursor(bg, fg)
                # override_cursor is not enough for block cursors after a
                # Terminator reconfigure; also make the native cursor match
                # the background so it is truly invisible.
                vte.set_color_cursor(bg)
                vte.set_color_cursor_foreground(fg)
                state["override"] = key
            except Exception as exc:  # noqa: BLE001 - deprecated VTE API
                dbg(f"CursorMotion override: {exc}")

    def rect_for(self, term):
        vte = term.get_vte()
        try:
            column, row = vte.get_cursor_position()
            width = vte.get_char_width()
            height = vte.get_char_height()
        except Exception:  # noqa: BLE001 - widget may be mid-teardown
            return None
        if column < 0 or row < 1 or width <= 0 or height <= 0:
            return None
        origin_x, origin_y = _origin(vte)
        # get_cursor_position() returns an absolute row in the scrollback,
        # not the visible row. The vertical adjustment value is the first
        # visible row, so subtract it (VTE does the same internally).
        scroll = 0.0
        adjustment = vte.get_vadjustment()
        if adjustment is not None:
            scroll = adjustment.get_value()
            if vte.get_scroll_unit_is_pixels():
                scroll /= height
        x = origin_x + column * width
        y = origin_y + (row - scroll) * height
        if y + height <= 0 or y >= vte.get_allocated_height():
            return None
        return x, y, width, height, (column, row)

    def reset_position(self, state):
        rect = self.rect_for(state["term"])
        if rect:
            x, y, _width, _height, position = rect
            state["current"] = (x, y)
            state["target"] = (x, y)
            state["last"] = position
        state["velocity"] = (0.0, 0.0)
        state["last_step"] = time.monotonic()
        state["animating"] = False
        state["trail"] = []

    def on_size_changed(self, _vte, _width, _height, vte):
        state = self.states.get(vte)
        if state:
            self.reset_position(state)
            vte.queue_draw()

    def on_focus_change(self, vte, _event, state):
        self.reset_position(state)
        self.ensure_override(state, force=True)
        vte.queue_draw()
        return False

    def on_draw(self, vte, cr, term):
        state = self.states.get(vte)
        if not state or not self.active:
            return
        try:
            self.draw_state(state, cr)
        except Exception as exc:  # noqa: BLE001 - drawing must never kill Terminator
            dbg(f"CursorMotion draw: {exc}")

    def draw_state(self, state, cr):
        if self.style == "smooth":
            # VTE clears the cursor override on some state changes; keep it
            # applied so the real cursor cannot sit next to the animated one.
            self.ensure_override(state, force=True)
        focused = self.is_focused(state)
        state["focused"] = focused

        rect = self.rect_for(state["term"])
        if not rect:
            return
        x, y, _width, _height, position = rect
        target = (x, y)
        now = time.monotonic()

        if self.style == "smooth":
            if state["last"] != position:
                previous = state["last"]
                if state["current"] is None or previous is None:
                    state["current"] = target
                    state["target"] = target
                    state["velocity"] = (0.0, 0.0)
                    state["last_step"] = now
                    state["animating"] = False
                    state["last"] = position
                    state["trail"].clear()
                elif position[1] != previous[1]:
                    # Do not slide between lines: a prompt/newline move
                    # would otherwise leave the custom cursor on the old row
                    # while VTE has already moved the real cursor.
                    state["current"] = target
                    state["target"] = target
                    state["velocity"] = (0.0, 0.0)
                    state["last_step"] = now
                    state["animating"] = False
                    state["last"] = position
                    state["trail"].clear()
                    state["vte"].queue_draw()
                else:
                    if self.streak and state["current"] is not None:
                        state["trail"].append(
                            (state["current"][0], state["current"][1], now)
                        )
                        del state["trail"][:-STREAK_MAX]
                    state["target"] = target
                    state["last"] = position
                    state["animating"] = True
                    self.ensure_frame_timer()

            current = state["current"] or target
            if self.streak:
                self.prune_trail(state, now, STREAK_SECONDS)
                self.paint_streak(cr, state, current, state["target"])
            shear = 0.0
            if self.slant and state["target"]:
                delta = state["target"][0] - current[0]
                if abs(delta) >= 1:
                    direction = -1.0 if delta > 0 else 1.0
                    width = state["vte"].get_char_width()
                    lag = min(1.0, abs(delta) / max(1.0, width * 8))
                    amount = 0.35 + 0.65 * lag
                    shear = (
                        direction * self.slant * state["vte"].get_char_height() * amount
                    )
            self.paint_cursor(cr, state, current, 1.0 if focused else 0.45, shear)

        else:
            if state["last"] != position:
                previous = state["last"]
                if (
                    previous is not None
                    and position[1] == previous[1]
                    and state["current"] is not None
                ):
                    dbg(
                        f"CursorMotion trail add {state['current']} "
                        f"for move {previous}->{position}"
                    )
                    state["trail"].append(
                        (state["current"][0], state["current"][1], now)
                    )
                    del state["trail"][:-TRAIL_MAX]
                else:
                    # Never leave ghosts on an old line: they read as a
                    # second cursor one row above the prompt.
                    if state["trail"]:
                        dbg(f"CursorMotion trail clear for {previous}->{position}")
                    state["trail"].clear()
                    state["vte"].queue_draw()
                state["current"] = target
                state["last"] = position
                self.ensure_frame_timer()
            self.prune_trail(state, now)
            current_y = state["current"][1] if state["current"] else None
            for tx, ty, when in state["trail"]:
                # Never paint a ghost on another line; stale points from a
                # prompt/line change otherwise look like a second cursor.
                if current_y is not None and ty != current_y:
                    continue
                amount = max(0.0, 1.0 - (now - when) / TRAIL_SECONDS)
                self.paint_cursor(cr, state, (tx, ty), amount * 0.35)

    def prune_trail(self, state, now, lifetime=TRAIL_SECONDS):
        state["trail"] = [
            point for point in state["trail"] if now - point[2] < lifetime
        ]

    def paint_streak(self, cr, state, current, target):
        """Paint a continuous fading smear behind the smooth cursor."""
        if not state["trail"] or current is None:
            return
        current_y = current[1]
        points = [point for point in state["trail"] if point[1] == current_y]
        if not points:
            return
        head = target if target and target[1] == current_y else current
        xs = [point[0] for point in points] + [current[0], head[0]]
        left = min(xs)
        right = max(xs)
        span = right - left
        if span < 1:
            return

        vte = state["vte"]
        height = vte.get_char_height()
        width = vte.get_char_width()
        if height <= 0 or width <= 0:
            return
        term = state["term"]
        color = _rgba(term.config["cursor_bg_color"] or term.config["foreground_color"])
        shape = vte.get_cursor_shape()
        top = current_y
        bar_height = height
        if shape == Vte.CursorShape.UNDERLINE:
            top = current_y + height - 2
            bar_height = 2

        newest = max(point[2] for point in points)
        age = max(0.0, time.monotonic() - newest)
        age_alpha = max(0.0, 1.0 - age / STREAK_SECONDS) ** 0.6
        if age_alpha <= 0.0:
            return

        cr.save()
        for x in range(int(left), int(right) + 1):
            distance = abs(x - head[0]) / span
            alpha = max(0.0, 1.0 - distance) ** 1.5 * age_alpha * 0.50
            if alpha <= 0.0:
                continue
            cr.set_source_rgba(color.red, color.green, color.blue, alpha)
            cr.rectangle(x, top, 1, bar_height)
            cr.fill()
        cr.restore()

    @staticmethod
    def parallelogram(cr, x, y, width, height, shear):
        # Anchor the bottom edge on the cursor and let the top lean back.
        cr.move_to(x + shear, y)
        cr.line_to(x + width + shear, y)
        cr.line_to(x + width, y + height)
        cr.line_to(x, y + height)
        cr.close_path()

    def paint_cursor(self, cr, state, point, alpha, shear=0.0):
        vte = state["vte"]
        term = state["term"]
        width = vte.get_char_width()
        height = vte.get_char_height()
        if width <= 0 or height <= 0:
            return
        color = _rgba(term.config["cursor_bg_color"] or term.config["foreground_color"])
        shape = vte.get_cursor_shape()
        x, y = point
        cr.save()
        if shape == Vte.CursorShape.BLOCK:
            red, green, blue, _ = color.red, color.green, color.blue, color.alpha
            cr.set_source_rgba(red, green, blue, alpha * 0.20)
            self.parallelogram(cr, x, y, width, height, shear)
            cr.fill()
            cr.set_source_rgba(red, green, blue, alpha * 0.95)
            cr.set_line_width(2)
            self.parallelogram(cr, x + 1, y + 1, width - 2, height - 2, shear)
            cr.stroke()
        elif shape == Vte.CursorShape.UNDERLINE:
            cr.set_source_rgba(color.red, color.green, color.blue, alpha)
            self.parallelogram(cr, x, y + height - 2, width, 2, shear)
            cr.fill()
        elif shape == Vte.CursorShape.IBEAM:
            bar = max(2.0, width * 0.12)
            cr.set_source_rgba(color.red, color.green, color.blue, alpha)
            self.parallelogram(cr, x + (width - bar) / 2, y, bar, height, shear)
            cr.fill()
            cap = max(3.0, width * 0.30)
            cr.rectangle(x + (width - cap) / 2 + shear, y, cap, 2)
            cr.fill()
            cr.rectangle(x + (width - cap) / 2, y + height - 2, cap, 2)
            cr.fill()
        else:  # BEAM
            cr.set_source_rgba(color.red, color.green, color.blue, alpha)
            self.parallelogram(cr, x, y, 2, height, shear)
            cr.fill()
        cr.restore()

    def step_smooth(self, state, now):
        current = state["current"]
        target = state["target"]
        if current is None or target is None:
            return False
        dt = max(0.001, min(0.05, now - state["last_step"]))
        state["last_step"] = now
        stiffness = SPRING_OMEGA * SPRING_OMEGA
        damping = 2.0 * SPRING_OMEGA
        vx, vy = state["velocity"]
        ax = (target[0] - current[0]) * stiffness - vx * damping
        ay = (target[1] - current[1]) * stiffness - vy * damping
        vx += ax * dt
        vy += ay * dt
        x = current[0] + vx * dt
        y = current[1] + vy * dt
        if abs(target[0] - x) < 0.25 and abs(vx) < 2.0:
            x = target[0]
            vx = 0.0
        if abs(target[1] - y) < 0.25 and abs(vy) < 2.0:
            y = target[1]
            vy = 0.0
        state["current"] = (x, y)
        state["velocity"] = (vx, vy)
        moving = (
            abs(target[0] - x) > 0.1
            or abs(target[1] - y) > 0.1
            or abs(vx) > 1.0
            or abs(vy) > 1.0
        )
        state["animating"] = moving
        return moving

    def ensure_frame_timer(self):
        if self.frame_id is None and self.active:
            self.frame_id = GLib.timeout_add(FRAME_MS, self.on_frame)

    def on_frame(self):
        if not self.active:
            self.frame_id = None
            return False
        now = time.monotonic()
        busy = False
        for state in self.states.values():
            if self.style == "smooth":
                if self.step_smooth(state, now):
                    busy = True
                if self.streak:
                    self.prune_trail(state, now, STREAK_SECONDS)
                    if state["trail"]:
                        busy = True
            else:
                self.prune_trail(state, now)
                if state["trail"]:
                    busy = True
            # Queue even the final frame so a finished slide snaps to the
            # target and the last trail ghost is erased.
            state["vte"].queue_draw()
        if busy:
            return True
        self.frame_id = None
        return False
