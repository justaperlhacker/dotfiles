"""Terminator plugin: Neovide-style elastic cursor for VTE terminals.

Mimics Neovide's cursor animation: the cursor is a quadrilateral whose four
corners are independent critically damped springs. Short moves (typing,
arrow keys) settle quickly; larger jumps stretch the cursor, with corners in
front leading and rear corners lagging by trail_size.

Configure in ~/.config/terminator/config:

    [plugins]
      [[CursorNeovide]]
        animation_length = 0.150
        short_animation_length = 0.04
        trail_size = 1.0
        only_shells = true
"""

import math
import os
import subprocess
import time
from pathlib import Path
from typing import ClassVar

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gdk, GLib, Gtk, Vte  # noqa: I001

from terminatorlib import plugin
from terminatorlib.config import Config
from terminatorlib.util import dbg

AVAILABLE = ["CursorNeovide"]
VERSION = "cursor-neovide-1"

CORNERS = ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))
FRAME_MS = 16
ANIMATION_LENGTH = 0.150
SHORT_ANIMATION_LENGTH = 0.04
TRAIL_SIZE = 1.0
CELL_PERCENTAGE = 0.125
FILL_ALPHA = 0.35
OUTLINE_WIDTH = 2.0
WATCH_MS = 500
TMUX_POLL_SECONDS = 0.0
TMUX_CACHE_SECONDS = 0.02
TMUX_STALE_SECONDS = 2.0
TMUX_SESSION_SECONDS = 1.0
DEFAULT_COLOR = "#c0c0c0"
SHELLS = frozenset(
    {
        "ash",
        "bash",
        "csh",
        "dash",
        "elvish",
        "fish",
        "ksh",
        "mksh",
        "nu",
        "pdksh",
        "sh",
        "tcsh",
        "xonsh",
        "zsh",
    }
)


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


class CursorNeovide(plugin.Plugin):
    """Animate the cursor like Neovide: elastic corners with spring physics."""

    capabilities: ClassVar[list[str]] = []

    def __init__(self):
        plugin.Plugin.__init__(self)
        self.active = True
        self.states = {}
        self.frame_id = None
        self.watch_id = GLib.timeout_add(WATCH_MS, self.watch)
        config = Config().plugin_get_config(self.__class__.__name__) or {}

        def _float(key, default, lo, hi):
            try:
                return max(lo, min(hi, float(config.get(key, default))))
            except (TypeError, ValueError):
                return default

        self.animation_length = _float(
            "animation_length", ANIMATION_LENGTH, 0.0, 5.0
        )
        self.short_animation_length = _float(
            "short_animation_length", SHORT_ANIMATION_LENGTH, 0.0, 5.0
        )
        self.trail_size = _float("trail_size", TRAIL_SIZE, 0.0, 1.0)
        self.cell_percentage = _float("cell_percentage", CELL_PERCENTAGE, 0.02, 1.0)
        self.fill_alpha = _float("fill_alpha", FILL_ALPHA, 0.0, 1.0)
        self.outline_width = _float("outline_width", OUTLINE_WIDTH, 0.0, 8.0)
        exclude = config.get("exclude", "")
        if isinstance(exclude, str):
            exclude = exclude.replace(",", " ").split()
        self.exclude = frozenset(
            str(name).strip().lower() for name in exclude if str(name).strip()
        )
        try:
            self.only_shells = str(
                config.get("only_shells", "true")
            ).strip().lower() in (
                "1",
                "true",
                "yes",
                "on",
            )
        except Exception:  # noqa: BLE001
            self.only_shells = True
        allow = config.get("allow", "")
        if isinstance(allow, str):
            allow = allow.replace(",", " ").split()
        self.allow = frozenset(
            str(name).strip().lower() for name in allow if str(name).strip()
        )
        self.shells = SHELLS | self.allow
        dbg(
            f"CursorNeovide {VERSION} length={self.animation_length} "
            f"short={self.short_animation_length} trail={self.trail_size} "
            f"only_shells={self.only_shells} allow={sorted(self.allow)} "
            f"exclude={sorted(self.exclude)}"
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
            if state["draw_id"] and state.get("canvas") is not None:
                state["canvas"].disconnect(state["draw_id"])
            for key in ("size_id", "focus_in_id", "focus_out_id"):
                if state[key]:
                    vte.disconnect(state[key])
            vte.override_cursor(None, None)
            state["term"].set_cursor_color()
            overlay = state.get("overlay")
            if overlay is not None and vte.get_parent() is overlay:
                parent = overlay.get_parent()
                overlay.remove(vte)
                if isinstance(parent, Gtk.Box):
                    parent.remove(overlay)
                    parent.pack_start(vte, True, True, 0)
                    parent.reorder_child(vte, 0)
                    vte.show()
        except Exception as exc:  # noqa: BLE001 - teardown must not crash Terminator
            dbg(f"CursorNeovide detach: {exc}")

    def wrap_vte(self, vte):
        """Put a transparent drawing area over the VTE so old frames clear."""
        try:
            parent = vte.get_parent()
            if not isinstance(parent, Gtk.Box):
                return None, None
            children = parent.get_children()
            index = next((i for i, child in enumerate(children) if child is vte), 0)
            parent.remove(vte)
            overlay = Gtk.Overlay()
            overlay.add(vte)
            canvas = Gtk.DrawingArea()
            canvas.set_can_focus(False)
            canvas.set_hexpand(True)
            canvas.set_vexpand(True)
            overlay.add_overlay(canvas)
            try:
                overlay.set_overlay_pass_through(canvas, True)
            except Exception as exc:  # noqa: BLE001 - older GTK
                dbg(f"CursorNeovide overlay pass-through: {exc}")
            parent.pack_start(overlay, True, True, 0)
            parent.reorder_child(overlay, index)
            overlay.show_all()
            return overlay, canvas
        except Exception as exc:  # noqa: BLE001 - never break Terminator
            dbg(f"CursorNeovide wrap: {exc}")
            return None, None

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
                    "overlay": None,
                    "canvas": None,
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
                    "corners": [self.new_corner() for _ in range(4)],
                    "shape_key": None,
                    "initialized": False,
                    "target_rect": None,
                    "paint_rect": None,
                    "focused": None,
                    "trail": [],
                    "override": None,
                    "painted": False,
                    "tmux": None,
                    "tmux_native": False,
                    "tmux_pane": None,
                    "tmux_cmd": None,
                    "fg_comm": None,
                    "fg_time": 0.0,
                    "pane_switch": False,
                    "move_dir": 0,
                    "tmux_pos": None,
                    "tmux_key": None,
                    "tmux_time": 0.0,
                    "tmux_try": 0.0,
                    "tmux_log": 0.0,
                    "tmux_session": None,
                    "tmux_session_key": None,
                    "tmux_session_time": 0.0,
                }
                overlay, canvas = self.wrap_vte(vte)
                state["overlay"] = overlay
                state["canvas"] = canvas or vte
                state["draw_id"] = state["canvas"].connect_after(
                    "draw", self.on_draw, state
                )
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
                self.refresh_cursor(state)
        except Exception as exc:  # noqa: BLE001 - a plugin must never kill Terminator
            dbg(f"CursorNeovide sync: {exc}")
        return False

    def watch(self):
        if not self.active:
            return False
        self.sync_terminals()
        for state in self.states.values():
            self.refresh_cursor(state)
            if state.get("animating"):
                self.ensure_frame_timer()
            if state.get("tmux") or self.is_excluded(state):
                state["canvas"].queue_draw()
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

    def show_native_cursor(self, state):
        vte = state["vte"]
        if state["override"] is None:
            return
        try:
            vte.override_cursor(None, None)
            state["term"].set_cursor_color()
            # VTE does not always repaint a cursor it just made visible
            # again; force it so no stale block is left behind.
            state["canvas"].queue_draw()
        except Exception as exc:  # noqa: BLE001 - widget may be closing
            dbg(f"CursorNeovide restore cursor: {exc}")
        state["override"] = None

    def ensure_override(self, state, force=False):
        vte = state["vte"]
        term = state["term"]
        background = term.config["background_color"]
        foreground = term.config["foreground_color"]
        key = (background, foreground)
        if force or state["override"] != key:
            changed = state["override"] != key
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
                if changed:
                    # Erase the native cursor cell when it is first hidden.
                    state["canvas"].queue_draw()
            except Exception as exc:  # noqa: BLE001 - deprecated VTE API
                dbg(f"CursorNeovide override: {exc}")

    def foreground_cmd(self, state):
        """Return the lowercased command owning the active pane/PTY."""
        if state.get("tmux"):
            return (state.get("tmux_cmd") or "").strip().lower()
        now = time.monotonic()
        if now - state.get("fg_time", 0.0) > 0.2:
            state["fg_time"] = now
            state["fg_comm"] = (
                (self.foreground_comm(state["vte"]) or "").strip().lower()
            )
        return state.get("fg_comm") or ""

    def is_excluded(self, state):
        """True when the foreground app should use the native cursor."""
        cmd = self.foreground_cmd(state)
        if self.only_shells:
            return cmd not in self.shells
        if not self.exclude:
            return False
        return cmd in self.exclude

    def refresh_cursor(self, state):
        """Hide the native cursor only while the custom cursor is active."""
        if self.is_excluded(state) or not self.rect_for(state):
            self.show_native_cursor(state)
        else:
            self.ensure_override(state, force=True)

    @staticmethod
    def foreground_comm(vte):
        """Return the command name of the terminal's foreground process."""
        try:
            fd = vte.get_pty().get_fd()
            pgid = os.tcgetpgrp(fd)
            return Path(f"/proc/{pgid}/comm").read_text().strip()
        except (OSError, AttributeError):
            return None

    def foreground_tmux(self, vte):
        """Return (pgid, tty, is_tmux) for the terminal foreground process."""
        try:
            fd = vte.get_pty().get_fd()
            pgid = os.tcgetpgrp(fd)
            try:
                tty = os.readlink(f"/proc/{pgid}/fd/0")
            except OSError:
                tty = os.ttyname(fd)
            comm = Path(f"/proc/{pgid}/comm").read_text().strip()
            return pgid, tty, comm.startswith("tmux")
        except (OSError, AttributeError):
            return None

    @staticmethod
    def proc_env(pgid, name):
        prefix = name.encode() + b"="
        try:
            for item in Path(f"/proc/{pgid}/environ").read_bytes().split(b"\0"):
                if item.startswith(prefix):
                    return item[len(prefix) :].decode(errors="replace")
        except OSError:
            pass
        return None

    @classmethod
    def tmux_socket(cls, pgid):
        # Prefer the actual client socket: the inherited TMUX environment can
        # point at a different server than the one this client attached to
        # (for example tmux -L used from inside another tmux session).
        tmpdir = cls.proc_env(pgid, "TMUX_TMPDIR") or "/tmp"
        try:
            args = [
                item.decode(errors="replace")
                for item in Path(f"/proc/{pgid}/cmdline").read_bytes().split(b"\0")
                if item
            ]
            for index, arg in enumerate(args):
                if arg == "-L" and index + 1 < len(args):
                    return f"{tmpdir}/tmux-{os.getuid()}/{args[index + 1]}"
                if arg == "-S" and index + 1 < len(args):
                    return args[index + 1]
        except OSError:
            pass
        uid_path = f"/tmux-{os.getuid()}/"
        candidates = []
        try:
            for fd in Path(f"/proc/{pgid}/fd").iterdir():
                try:
                    target = os.readlink(fd)
                except OSError:
                    continue
                if uid_path in target:
                    candidates.append(target)
        except OSError:
            pass
        env_socket = cls.proc_env(pgid, "TMUX")
        if env_socket:
            candidates.append(env_socket.split(",")[0])
        if not candidates:
            return None
        # Nested tmux clients can inherit a socket fd for another server; the
        # active connection is normally the most recently created socket.
        unique = list(dict.fromkeys(candidates))

        def mtime(path):
            try:
                return os.stat(path).st_mtime
            except OSError:
                return 0.0

        return max(unique, key=mtime, default=None)

    def tmux_cursor(self, state, column, row):
        """Return tmux's visible cursor position as (column, row)."""
        info = self.foreground_tmux(state["vte"])
        if info is None:
            state["tmux"] = False
            state["tmux_native"] = False
            state["tmux_pane"] = None
            state["pane_switch"] = False
            return None
        pgid, tty, is_tmux = info
        state["tmux"] = is_tmux
        if not is_tmux:
            state["tmux_native"] = False
            state["tmux_pane"] = None
            state["pane_switch"] = False
            return None

        now = time.monotonic()
        key = (pgid, column, row)
        if (
            state["tmux_key"] == key
            and state["tmux_pos"] is not None
            and now - state["tmux_time"] < TMUX_CACHE_SECONDS
        ):
            return state["tmux_pos"]
        # Do not spawn tmux on every animation frame while the cursor moves;
        # reuse the last position briefly.
        if (
            state["tmux_pos"] is not None
            and now - state["tmux_try"] < TMUX_POLL_SECONDS
        ):
            return state["tmux_pos"]
        state["tmux_try"] = now

        command = ["tmux"]
        socket = self.tmux_socket(pgid)
        if socket:
            command += ["-S", socket]
        try:
            session = state["tmux_session"]
            session_key = (pgid, tty)
            if (
                not session
                or state["tmux_session_key"] != session_key
                or now - state["tmux_session_time"] > TMUX_SESSION_SECONDS
            ):
                clients = subprocess.run(
                    command
                    + ["list-clients", "-F", "#{client_tty}\t#{client_session}"],
                    capture_output=True,
                    text=True,
                    timeout=0.25,
                    check=False,
                )
                if clients.returncode != 0:
                    raise ValueError(
                        clients.stderr.strip() or "tmux client query failed"
                    )
                session = None
                for line in clients.stdout.splitlines():
                    client_tty, _, client_session = line.partition("\t")
                    if client_tty == tty and client_session:
                        session = client_session
                        break
                if not session:
                    raise ValueError(f"tmux client for {tty} not found")
                state["tmux_session"] = session
                state["tmux_session_key"] = session_key
                state["tmux_session_time"] = now

            result = subprocess.run(
                command
                + [
                    "display-message",
                    "-p",
                    "-t",
                    session,
                    (
                        "#{pane_in_mode},#{pane_id},#{cursor_x},#{cursor_y},"
                        "#{pane_left},#{pane_top},#{pane_current_command}"
                    ),
                ],
                capture_output=True,
                text=True,
                timeout=0.25,
                check=False,
            )
            if result.returncode != 0:
                raise ValueError(result.stderr.strip() or "tmux query failed")
            parts = result.stdout.strip().split(",")
            if len(parts) != 7:
                raise ValueError("bad tmux cursor response")
            pane_id = parts[1]
            state["tmux_cmd"] = parts[6].strip().lower()
            try:
                cursor_x, cursor_y, pane_left, pane_top = (
                    int(part) for part in parts[2:6]
                )
            except ValueError:
                raise ValueError("bad tmux cursor response") from None
            pos = (pane_left + cursor_x, pane_top + cursor_y)
            pane_moved = state["tmux_pos"] is not None and pos != state["tmux_pos"]
            pane_changed = (
                state["tmux_pane"] is not None and pane_id != state["tmux_pane"]
            )
            vte_moved = state["tmux_key"] is not None and key != state["tmux_key"]
            if parts[0] not in ("", "0"):
                # Copy mode and other pane modes use the native cursor.
                state["tmux_native"] = True
            elif pane_moved:
                # The pane cursor moved: animate it.
                state["tmux_native"] = False
                if pane_changed:
                    state["pane_switch"] = True
            elif vte_moved:
                # The outer cursor moved without the pane cursor (the tmux
                # command prompt, a copy-mode cursor or scrolling): leave
                # the native cursor visible instead of covering it.
                state["tmux_native"] = True
            state["tmux_pane"] = pane_id
            state["tmux_pos"] = pos
            state["tmux_key"] = key
            state["tmux_time"] = now
            return state["tmux_pos"]
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            # Re-resolve the client session next time in case it changed.
            state["tmux_session"] = None
            # A transient failure (server starting, client not registered
            # yet) should not make the cursor vanish; keep the last known
            # position for a moment.
            if (
                state["tmux_pos"] is not None
                and now - state["tmux_time"] < TMUX_STALE_SECONDS
            ):
                return state["tmux_pos"]
            if now - state["tmux_log"] > 5.0:
                state["tmux_log"] = now
                dbg(f"CursorNeovide tmux: {exc}")
            return None

    @staticmethod
    def visible_lines(vte):
        """Return the visible screen as a list of lines, or None."""
        try:
            text = vte.get_text_format(Vte.Format.TEXT)
        except Exception:  # noqa: BLE001 - older VTE or mid-teardown
            return None
        if not text:
            return []
        return text.splitlines()

    @staticmethod
    def last_text_row(lines):
        """Index of the last non-empty visible row, or None."""
        for index in range(len(lines) - 1, -1, -1):
            if lines[index].strip():
                return index
        return None

    @staticmethod
    def absolute_row_text(vte, row):
        """Return the text VTE stores at an absolute row, right-stripped."""
        try:
            text = vte.get_text_range_format(
                Vte.Format.TEXT, int(row), 0, int(row), vte.get_column_count()
            )
        except Exception:  # noqa: BLE001 - older VTE or mid-teardown
            return None
        if isinstance(text, tuple):
            text = text[0]
        return (text or "").rstrip()

    def rect_for(self, state):
        vte = state["term"].get_vte()
        try:
            column, row = vte.get_cursor_position()
            width = vte.get_char_width()
            height = vte.get_char_height()
        except Exception:  # noqa: BLE001 - widget may be mid-teardown
            return None
        if column < 0 or row < 0 or width <= 0 or height <= 0:
            return None

        # tmux puts the outer terminal in its alternate screen, leaving VTE's
        # cursor row as a scrollback-absolute value that is offscreen. Ask
        # tmux for the active pane's visible cursor instead.
        tmux_pos = self.tmux_cursor(state, column, row)
        if state.get("tmux"):
            if state.get("tmux_native") or tmux_pos is None:
                return None
            column, visible_row = tmux_pos
        else:
            # Native terminals: VTE's row is absolute; subtract the first
            # visible scrollback row.
            scroll = 0.0
            adjustment = vte.get_vadjustment()
            if adjustment is not None:
                scroll = adjustment.get_value()
                if vte.get_scroll_unit_is_pixels():
                    scroll /= height
            visible_row = row - scroll
            rows = vte.get_row_count()
            columns = vte.get_column_count()
            lines = self.visible_lines(vte) or []
            text_row = self.last_text_row(lines)
            row_text = self.absolute_row_text(vte, row)
            # A wrapped line occupies several screen rows but only one entry
            # in get_text_format(), so line numbers become unreliable.
            wrapped = any(len(line) > columns for line in lines)
            # VTE's absolute cursor row can lag behind after scrollback
            # changes (notably the ED2/ED3 pair sent by `clear`). At a shell
            # prompt the cursor sits at the end of a non-empty prompt line, so
            # walk back to the row that actually holds text.
            if not row_text and column > 0 and self.foreground_comm(vte) in SHELLS:
                for candidate in range(int(row) - 1, int(row) - rows, -1):
                    if self.absolute_row_text(vte, candidate):
                        visible_row = candidate - scroll
                        break
            elif (
                not wrapped
                and text_row is not None
                and visible_row > text_row
                and row_text == lines[text_row].rstrip()
            ):
                # ED2 archives the viewport and ED3 drops it again, leaving
                # VTE's absolute cursor base shifted while the adjustment
                # reports no scrollback. Without wrapped lines the text row is
                # a reliable screen row; the cursor can be anywhere on that
                # line, not just at its end.
                visible_row = text_row
            if visible_row < 0 or visible_row >= rows:
                # clear/reset can erase the scrollback while leaving VTE's
                # absolute cursor row behind. With no scrollback left, the
                # cursor must be on the visible screen; find the prompt row
                # from the screen text.
                no_scrollback = (
                    adjustment is None
                    or adjustment.get_upper() <= adjustment.get_page_size()
                )
                if no_scrollback and text_row is not None:
                    visible_row = text_row

        origin_x, origin_y = _origin(vte)
        x = origin_x + column * width
        y = origin_y + visible_row * height
        if y + height <= 0 or y >= vte.get_allocated_height():
            return None
        return x, y, width, height, (column, round(visible_row))

    @staticmethod
    def new_corner():
        return {
            "x": 0.0,
            "y": 0.0,
            "tx": 0.0,
            "ty": 0.0,
            "dx": 0.0,
            "dy": 0.0,
            "vx": 0.0,
            "vy": 0.0,
            "anim_len": 0.0,
        }

    def clear_animation(self, state):
        state["initialized"] = False
        state["animating"] = False
        state["shape_key"] = None
        state["target_rect"] = None
        for corner in state["corners"]:
            for key in ("dx", "dy", "vx", "vy", "anim_len"):
                corner[key] = 0.0

    def reset_position(self, state):
        self.clear_animation(state)

    def corner_geometry(self, vte, x, y, width, height):
        """Return (targets, relative_positions) for the current cursor shape."""
        shape = vte.get_cursor_shape()
        cx = x + width / 2.0
        cy = y + height / 2.0
        if shape == Vte.CursorShape.UNDERLINE:
            bar = max(2.0, self.cell_percentage * height)
            top = y + height - bar
            targets = [(x, top), (x + width, top), (x + width, y + height), (x, y + height)]
        elif shape in (Vte.CursorShape.IBEAM, getattr(Vte.CursorShape, "BEAM", None)):
            bar = max(2.0, self.cell_percentage * width)
            right = x + bar
            targets = [(x, y), (right, y), (right, y + height), (x, y + height)]
        else:
            targets = [
                (x, y),
                (x + width, y),
                (x + width, y + height),
                (x, y + height),
            ]
        relative = [
            ((tx - cx) / width, (ty - cy) / height) for tx, ty in targets
        ]
        return targets, relative

    def update_destination(self, state, rect):
        """Set corner destinations; return True when the cursor jumped."""
        x, y, width, height, _position = rect
        vte = state["vte"]
        shape = vte.get_cursor_shape()
        key = (shape, width, height, self.cell_percentage)
        targets, relative = self.corner_geometry(vte, x, y, width, height)
        old = state["target_rect"]
        if not state["initialized"] or old is None or state["shape_key"] != key:
            for corner, (tx, ty) in zip(state["corners"], targets):
                corner.update(
                    x=tx, y=ty, tx=tx, ty=ty, dx=0.0, dy=0.0, vx=0.0, vy=0.0,
                    anim_len=0.0,
                )
            state["initialized"] = True
            state["shape_key"] = key
            state["target_rect"] = (x, y, width, height, key)
            state["animating"] = False
            return False

        if old[0] == x and old[1] == y:
            return False

        old_x, old_y = old[0], old[1]
        jump_x = (x - old_x) / width
        jump_y = (y - old_y) / height
        if abs(jump_x) <= 2.001 and abs(jump_y) <= 0.001:
            length = min(self.animation_length, self.short_animation_length)
            lengths = [length, length, length, length]
        else:
            travel_x = x - old_x
            travel_y = y - old_y
            norm = math.hypot(travel_x, travel_y)
            if norm <= 0.0:
                lengths = [self.animation_length] * 4
            else:
                tx_unit = travel_x / norm
                ty_unit = travel_y / norm
                dots = []
                for rx, ry in relative:
                    rnorm = math.hypot(rx, ry)
                    if rnorm <= 0.0:
                        dots.append(0.0)
                    else:
                        dots.append(tx_unit * rx / rnorm + ty_unit * ry / rnorm)
                low = min(dots)
                high = max(dots)
                span = high - low
                trailing = self.animation_length
                leading = self.animation_length * max(0.0, min(1.0, 1.0 - self.trail_size))
                lengths = []
                for dot in dots:
                    align = (dot - low) / span if span > 1e-9 else 1.0
                    align = max(0.0, min(1.0, align))
                    lengths.append(trailing + (leading - trailing) * align)

        for corner, (tx, ty), length in zip(state["corners"], targets, lengths):
            corner["tx"] = tx
            corner["ty"] = ty
            corner["dx"] = tx - corner["x"]
            corner["dy"] = ty - corner["y"]
            corner["anim_len"] = length
        state["target_rect"] = (x, y, width, height, key)
        return True

    @staticmethod
    def advance_corner(corner, dt):
        if corner["anim_len"] <= dt:
            corner["x"] = corner["tx"]
            corner["y"] = corner["ty"]
            corner["dx"] = corner["dy"] = 0.0
            corner["vx"] = corner["vy"] = 0.0
            return False
        if (
            abs(corner["dx"]) < 1e-9
            and abs(corner["dy"]) < 1e-9
            and abs(corner["vx"]) < 1e-9
            and abs(corner["vy"]) < 1e-9
        ):
            corner["x"] = corner["tx"]
            corner["y"] = corner["ty"]
            return False

        omega = 4.0 / corner["anim_len"]
        decay = math.exp(-omega * dt)

        ax = corner["dx"]
        bx = corner["dx"] * omega + corner["vx"]
        ndx = (ax + bx * dt) * decay
        nvx = decay * (-ax * omega - bx * dt * omega + bx)
        if abs(ndx) < 0.01:
            ndx = 0.0
            nvx = 0.0

        ay = corner["dy"]
        by = corner["dy"] * omega + corner["vy"]
        ndy = (ay + by * dt) * decay
        nvy = decay * (-ay * omega - by * dt * omega + by)
        if abs(ndy) < 0.01:
            ndy = 0.0
            nvy = 0.0

        corner["dx"] = ndx
        corner["dy"] = ndy
        corner["vx"] = nvx
        corner["vy"] = nvy
        corner["x"] = corner["tx"] - ndx
        corner["y"] = corner["ty"] - ndy
        return bool(ndx or ndy or nvx or nvy)

    def advance_corners(self, state, dt):
        if not state.get("initialized"):
            state["animating"] = False
            return False
        busy = False
        for corner in state["corners"]:
            if self.advance_corner(corner, dt):
                busy = True
        state["animating"] = busy
        return busy

    def paint_cursor(self, state, cr):
        if not state.get("initialized"):
            return
        term = state["term"]
        color = _rgba(term.config["cursor_bg_color"] or term.config["foreground_color"])
        focused = 1.0 if state.get("focused") else 0.45
        corners = state["corners"]
        cr.save()
        cr.new_path()
        cr.move_to(corners[0]["x"], corners[0]["y"])
        for corner in corners[1:]:
            cr.line_to(corner["x"], corner["y"])
        cr.close_path()
        if self.fill_alpha > 0.0:
            cr.set_source_rgba(
                color.red, color.green, color.blue, self.fill_alpha * focused
            )
            cr.fill_preserve()
        if self.outline_width > 0.0:
            cr.set_source_rgba(
                color.red, color.green, color.blue, 0.95 * focused
            )
            cr.set_line_width(self.outline_width)
            cr.stroke()
        else:
            cr.new_path()
        cr.restore()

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
            if state.get("initialized"):
                dt = max(0.001, min(0.05, now - state["last_step"]))
                state["last_step"] = now
                if self.advance_corners(state, dt):
                    busy = True
                state["canvas"].queue_draw()
        if busy:
            return True
        self.frame_id = None
        return False

    def on_size_changed(self, _vte, _width, _height, vte):
        state = self.states.get(vte)
        if state:
            self.reset_position(state)
            state["canvas"].queue_draw()

    def on_focus_change(self, vte, _event, state):
        self.reset_position(state)
        self.refresh_cursor(state)
        state["canvas"].queue_draw()
        return False

    def on_draw(self, _widget, cr, state):
        if not state or not self.active:
            return
        try:
            self.draw_state(state, cr)
        except Exception as exc:  # noqa: BLE001 - drawing must never kill Terminator
            dbg(f"CursorNeovide draw: {exc}")

    def draw_state(self, state, cr):
        focused = self.is_focused(state)
        state["focused"] = focused
        rect = self.rect_for(state)
        if self.is_excluded(state) or not rect:
            self.show_native_cursor(state)
            self.clear_animation(state)
            if state["painted"]:
                state["painted"] = False
                state["canvas"].queue_draw()
            return
        self.ensure_override(state, force=True)
        changed = self.update_destination(state, rect)
        if changed:
            self.advance_corners(state, FRAME_MS / 1000.0)
            state["last_step"] = time.monotonic()
        if state["animating"]:
            self.ensure_frame_timer()
        self.paint_cursor(state, cr)
        state["painted"] = True
