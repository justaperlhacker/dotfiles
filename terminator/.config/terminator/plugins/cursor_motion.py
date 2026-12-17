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

import math
import os
import subprocess
import time
from pathlib import Path
from typing import ClassVar

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gdk, GLib, Gtk, Vte  # noqa: I001

from terminatorlib import plugin
from terminatorlib.config import Config
from terminatorlib.util import dbg

AVAILABLE = ["CursorMotion"]
VERSION = "cursor-motion-33"

STYLES = ("smooth", "trail")
FRAME_MS = 15
SPRING_OMEGA = 30.0
TRAIL_SECONDS = 0.30
STREAK_SECONDS = 0.75
STREAK_CELLS = 3.0
STREAK_MAX = 32
TRAIL_MAX = 16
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
        try:
            cells = float(config.get("streak_cells", STREAK_CELLS))
            self.streak_cells = None if cells <= 0 else max(0.5, min(20.0, cells))
        except (TypeError, ValueError):
            self.streak_cells = STREAK_CELLS
        try:
            self.streak_seconds = max(
                0.05, min(10.0, float(config.get("streak_seconds", STREAK_SECONDS)))
            )
        except (TypeError, ValueError):
            self.streak_seconds = STREAK_SECONDS
        try:
            self.spring = max(
                5.0, min(200.0, float(config.get("spring", SPRING_OMEGA)))
            )
        except (TypeError, ValueError):
            self.spring = SPRING_OMEGA
        exclude = config.get("exclude", "")
        if isinstance(exclude, str):
            exclude = exclude.replace(",", " ").split()
        self.exclude = frozenset(
            str(name).strip().lower() for name in exclude if str(name).strip()
        )
        try:
            self.only_shells = str(
                config.get("only_shells", "false")
            ).strip().lower() in (
                "1",
                "true",
                "yes",
                "on",
            )
        except Exception:  # noqa: BLE001
            self.only_shells = False
        allow = config.get("allow", "")
        if isinstance(allow, str):
            allow = allow.replace(",", " ").split()
        self.allow = frozenset(
            str(name).strip().lower() for name in allow if str(name).strip()
        )
        self.shells = SHELLS | self.allow
        dbg(
            f"CursorMotion {VERSION} style={self.style} "
            f"streak={self.streak} cells={self.streak_cells} "
            f"seconds={self.streak_seconds} spring={self.spring} "
            f"only_shells={self.only_shells} allow={sorted(self.allow)} "
            f"exclude={sorted(self.exclude)} slant={self.slant}"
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
                self.refresh_cursor(state)
        except Exception as exc:  # noqa: BLE001 - a plugin must never kill Terminator
            dbg(f"CursorMotion sync: {exc}")
        return False

    def watch(self):
        if not self.active:
            return False
        self.sync_terminals()
        for state in self.states.values():
            if self.style == "smooth":
                self.refresh_cursor(state)
                if state.get("tmux"):
                    # tmux cursor changes can arrive between VTE repaints;
                    # apply the refreshed position even if the widget is idle.
                    state["vte"].queue_draw()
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

    def show_native_cursor(self, state):
        vte = state["vte"]
        if state["override"] is None:
            return
        try:
            vte.override_cursor(None, None)
            state["term"].set_cursor_color()
            # VTE does not always repaint a cursor it just made visible
            # again; force it so no stale block is left behind.
            vte.queue_draw()
        except Exception as exc:  # noqa: BLE001 - widget may be closing
            dbg(f"CursorMotion restore cursor: {exc}")
        state["override"] = None

    def ensure_override(self, state, force=False):
        vte = state["vte"]
        if self.style != "smooth":
            self.show_native_cursor(state)
            return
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
                    vte.queue_draw()
            except Exception as exc:  # noqa: BLE001 - deprecated VTE API
                dbg(f"CursorMotion override: {exc}")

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
        """Show or hide the native cursor according to the current mode."""
        if self.style != "smooth":
            self.show_native_cursor(state)
            return
        if self.is_excluded(state):
            self.show_native_cursor(state)
            return
        if self.rect_for(state):
            self.ensure_override(state, force=True)
        elif state.get("tmux_native") or not state.get("tmux"):
            # Copy mode and the tmux command prompt use the native cursor.
            # Under tmux VTE's own cursor otherwise sits on an invisible
            # scrollback row; showing it would only flash a stale block.
            self.show_native_cursor(state)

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
                dbg(f"CursorMotion tmux: {exc}")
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

    def reset_position(self, state):
        rect = self.rect_for(state)
        if rect:
            x, y, _width, _height, position = rect
            state["current"] = (x, y)
            state["target"] = (x, y)
            state["last"] = position
        state["velocity"] = (0.0, 0.0)
        state["last_step"] = time.monotonic()
        state["animating"] = False
        state["pane_switch"] = False
        state["move_dir"] = 0
        state["trail"] = []

    def on_size_changed(self, _vte, _width, _height, vte):
        state = self.states.get(vte)
        if state:
            self.reset_position(state)
            vte.queue_draw()

    def on_focus_change(self, vte, _event, state):
        self.reset_position(state)
        self.refresh_cursor(state)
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
        focused = self.is_focused(state)
        state["focused"] = focused

        rect = self.rect_for(state)
        if self.is_excluded(state):
            # Full-screen apps such as editors get the plain native cursor.
            state["trail"].clear()
            state["current"] = None
            state["target"] = None
            state["velocity"] = (0.0, 0.0)
            state["animating"] = False
            state["last"] = None
            state["pane_switch"] = False
            self.show_native_cursor(state)
            if state["painted"]:
                state["painted"] = False
                state["vte"].queue_draw()
            return
        if not rect:
            # A clear/reset can briefly leave no usable cursor position.
            # Drop the old motion state so a stale cursor or streak cannot
            # survive until the next real position arrives.
            state["trail"].clear()
            state["current"] = None
            state["target"] = None
            state["velocity"] = (0.0, 0.0)
            state["animating"] = False
            state["last"] = None
            state["pane_switch"] = False
            if state["painted"]:
                # Losing the position must not leave the last overlay
                # behind; repaint once without it.
                state["painted"] = False
                state["vte"].queue_draw()
            if self.style == "smooth" and (
                state.get("tmux_native") or not state.get("tmux")
            ):
                self.show_native_cursor(state)
            return
        if self.style == "smooth":
            # VTE clears the cursor override on some state changes; keep it
            # applied so the real cursor cannot sit next to the animated one.
            self.ensure_override(state, force=True)
        x, y, _width, _height, position = rect
        target = (x, y)
        now = time.monotonic()

        if self.style == "smooth":
            if state["last"] != position:
                previous = state["last"]
                pane_switch = state["pane_switch"]
                state["pane_switch"] = False
                if state["current"] is None or previous is None:
                    state["current"] = target
                    state["target"] = target
                    state["velocity"] = (0.0, 0.0)
                    state["last_step"] = now
                    state["animating"] = False
                    state["last"] = position
                    state["move_dir"] = 0
                    state["trail"].clear()
                elif position[1] != previous[1] and position[0] != previous[0]:
                    # Diagonal jump: snap the cursor, then leave the streak
                    # as a fading connector from the old position to the new.
                    state["trail"].clear()
                    state["move_dir"] = 1 if position[0] > previous[0] else -1
                    if self.streak and state["current"] is not None:
                        state["trail"].append(
                            (state["current"][0], state["current"][1], now)
                        )
                    state["current"] = target
                    state["target"] = target
                    state["velocity"] = (0.0, 0.0)
                    state["last_step"] = now
                    state["animating"] = False
                    state["last"] = position
                    self.ensure_frame_timer()
                elif position[1] != previous[1] and pane_switch:
                    # A pane switch can land anywhere on screen. Keep the
                    # spring running vertically and start a fresh trail so
                    # the streak follows the jump rather than the old row.
                    state["trail"].clear()
                    state["move_dir"] = (
                        (1 if position[0] > previous[0] else -1)
                        if position[0] != previous[0]
                        else 0
                    )
                    if self.streak:
                        state["trail"].append(
                            (state["current"][0], state["current"][1], now)
                        )
                    state["target"] = target
                    state["last"] = position
                    state["animating"] = True
                    self.ensure_frame_timer()
                elif position[1] != previous[1]:
                    # Do not slide between lines for prompt/newline moves:
                    # that would leave the custom cursor on the old row
                    # while VTE has already moved the real cursor.
                    state["current"] = target
                    state["target"] = target
                    state["velocity"] = (0.0, 0.0)
                    state["last_step"] = now
                    state["animating"] = False
                    state["last"] = position
                    state["move_dir"] = 0
                    state["trail"].clear()
                    state["vte"].queue_draw()
                else:
                    direction = 1 if position[0] > previous[0] else -1
                    if state["move_dir"] and direction != state["move_dir"]:
                        # Reversing direction: drop the streak left on the
                        # other side so it never reads as being ahead of the
                        # cursor (most obvious when moving left).
                        state["trail"].clear()
                    state["move_dir"] = direction
                    if self.streak and state["current"] is not None:
                        state["trail"].append(
                            (state["current"][0], state["current"][1], now)
                        )
                        del state["trail"][:-STREAK_MAX]
                    state["target"] = target
                    state["last"] = position
                    state["animating"] = True
                    self.ensure_frame_timer()

            # Step the spring now too, so the draw triggered by the key
            # already shows the cursor moving toward the new target rather
            # than lingering on the previous cell (visible when moving left).
            self.step_smooth(state, now)
            current = state["current"] or target
            if self.streak:
                self.prune_trail(state, now, self.streak_seconds)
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
            state["painted"] = True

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
            if state["trail"]:
                state["painted"] = True

    def prune_trail(self, state, now, lifetime=TRAIL_SECONDS):
        state["trail"] = [
            point for point in state["trail"] if now - point[2] < lifetime
        ]

    def paint_streak(self, cr, state, current, target):
        """Paint a continuous fading smear behind the smooth cursor."""
        if not state["trail"] or current is None:
            return

        vte = state["vte"]
        height = vte.get_char_height()
        width = vte.get_char_width()
        if height <= 0 or width <= 0:
            return

        term = state["term"]
        color = _rgba(term.config["cursor_bg_color"] or term.config["foreground_color"])
        shape = vte.get_cursor_shape()

        newest = max(point[2] for point in state["trail"])
        age = max(0.0, time.monotonic() - newest)
        age_alpha = max(0.0, 1.0 - age / self.streak_seconds) ** 0.6
        if age_alpha <= 0.0:
            return

        head = target or current
        rows = {round(point[1]) for point in state["trail"]}
        rows.add(round(current[1]))
        rows.add(round(head[1]))
        if len(rows) <= 1:
            self.paint_horizontal_streak(
                cr, state, current, head, color, shape, width, height, age_alpha
            )
        else:
            self.paint_path_streak(
                cr, state, current, head, color, width, height, age_alpha
            )

    def paint_horizontal_streak(
        self, cr, state, current, head, color, shape, width, height, age_alpha
    ):
        """Paint the familiar horizontal smear used for same-row moves."""
        current_y = current[1]
        xs = [point[0] for point in state["trail"]] + [current[0], head[0]]
        left = min(xs)
        right = max(xs)
        if self.streak_cells is not None:
            max_span = self.streak_cells * width
            left = max(left, head[0] - max_span)
            right = min(right, head[0] + max_span)
        span = right - left
        if span < 1:
            return

        top = current_y
        bar_height = height
        if shape == Vte.CursorShape.UNDERLINE:
            top = current_y + height - 2
            bar_height = 2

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
    def paint_path_streak(cr, state, current, head, color, width, height, age_alpha):
        """Paint a fading ribbon along a multi-row cursor path."""
        points = [(point[0], point[1]) for point in state["trail"]]
        points.append((current[0], current[1]))
        points.append((head[0], head[1]))

        path = []
        for point in points:
            centered = (point[0] + width / 2, point[1] + height / 2)
            if not path or (
                abs(centered[0] - path[-1][0]) + abs(centered[1] - path[-1][1]) > 0.5
            ):
                path.append(centered)
        if len(path) < 2:
            return

        tail = path[0]
        end = path[-1]
        if abs(end[0] - tail[0]) < 0.5 and abs(end[1] - tail[1]) < 0.5:
            return

        gradient = cairo.LinearGradient(tail[0], tail[1], end[0], end[1])
        gradient.add_color_stop_rgba(0.0, color.red, color.green, color.blue, 0.0)
        gradient.add_color_stop_rgba(
            1.0, color.red, color.green, color.blue, age_alpha * 0.50
        )

        cr.save()
        cr.set_source(gradient)
        # One cell wide: the vertical streak reads like the horizontal one
        # without covering the destination line.
        cr.set_line_width(max(2.0, width))
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        cr.set_line_join(cairo.LINE_JOIN_ROUND)
        cr.move_to(tail[0], tail[1])
        for point in path[1:]:
            cr.line_to(point[0], point[1])
        cr.stroke()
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

        # Closed-form integration of the critically damped spring:
        # x(t) = (x0 + (v0 + omega*x0)*t) * exp(-omega*t)
        # This stays stable on large jumps (for example a pane switch
        # across the screen) where a coarse Euler step would explode.
        omega = self.spring
        decay = math.exp(-omega * dt)
        vx, vy = state["velocity"]
        dx = current[0] - target[0]
        dy = current[1] - target[1]
        nx = (dx + (vx + omega * dx) * dt) * decay
        ny = (dy + (vy + omega * dy) * dt) * decay
        vx = (vx - omega * (vx + omega * dx) * dt) * decay
        vy = (vy - omega * (vy + omega * dy) * dt) * decay
        x = target[0] + nx
        y = target[1] + ny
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
                    self.prune_trail(state, now, self.streak_seconds)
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
