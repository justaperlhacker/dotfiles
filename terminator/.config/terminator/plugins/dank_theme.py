"""Terminator plugin: follow the DankMaterialShell (matugen) palette.

DMS writes the full Material You palette to ``~/.cache/dms/dms-colors.json``
whenever the wallpaper, theme, or light/dark mode changes.  This plugin maps
that palette onto the ``DankMatugenDark`` and ``DankMatugenLight`` profiles,
then reconfigures Terminator so the change is applied live.

SystemTheme still owns the dark/light profile switch; this plugin only keeps
the two DankMatugen profiles' colours current and makes sure terminals already
on one of them follow the mode reported by DMS.  The profiles in the tracked
config are a fallback for sessions without DMS (for example i3).
"""

import copy
import json
import os
import re
from typing import ClassVar

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib  # noqa: I001

from terminatorlib import plugin
from terminatorlib.config import Config
from terminatorlib.util import dbg

AVAILABLE = ["DankTheme"]

PALETTE_PREFIX = "DankMatugen"
DARK_PROFILE = "DankMatugenDark"
LIGHT_PROFILE = "DankMatugenLight"
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def _cache_file():
    return os.path.join(GLib.get_user_cache_dir(), "dms", "dms-colors.json")


def _colour(value):
    value = str(value or "").strip().lower()
    return value if HEX.match(value) else None


def _build(mode, data):
    """Return (profile keys, selection colours) for one DMS mode."""
    dank16 = data["dank16"]
    roles = data["colors"][mode]

    palette = [_colour(dank16.get(f"color{i}", {}).get(mode)) for i in range(16)]
    background = _colour(roles.get("background"))
    foreground = _colour(roles.get("on_background") or roles.get("on_surface"))
    cursor = _colour(roles.get("primary") or palette[6])
    if not all(palette) or not (background and foreground and cursor):
        raise ValueError("incomplete DMS palette")

    profile = {
        "background_color": background,
        "foreground_color": foreground,
        "cursor_bg_color": cursor,
        "cursor_fg_color": background,
        "cursor_color_default": False,
        "palette": ":".join(palette),
        "use_theme_colors": False,
    }
    selection = (
        _colour(roles.get("primary_container")) or palette[5],
        _colour(roles.get("on_primary_container")) or foreground,
    )
    return profile, selection


def _load():
    runtime = GLib.get_user_runtime_dir()
    if not runtime or not os.path.isdir(os.path.join(runtime, "dms-shell")):
        return None
    try:
        with open(_cache_file(), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    if not isinstance(data.get("dank16"), dict) or not isinstance(
        data.get("colors"), dict
    ):
        return None
    if data.get("mode") not in ("dark", "light"):
        return None
    return data


class DankTheme(plugin.Plugin):
    """Keep Terminator's DankMatugen profiles in sync with DMS."""

    capabilities: ClassVar[list[str]] = []

    def __init__(self):
        plugin.Plugin.__init__(self)
        self.timeout_id = None
        self.active = True
        GLib.idle_add(self.apply_once)
        self.timeout_id = GLib.timeout_add_seconds(2, self.poll)

    def unload(self):
        self.active = False
        if self.timeout_id is not None:
            GLib.source_remove(self.timeout_id)
            self.timeout_id = None

    def poll(self):
        self.apply_once()
        return True

    def profile_names(self):
        config = Config()
        auto = (
            config.plugin_get_config("SystemTheme")
            or config.plugin_get_config("AutoTheme")
            or {}
        )
        names = {
            "dark": auto.get("dark") or DARK_PROFILE,
            "light": auto.get("light") or LIGHT_PROFILE,
        }
        # Only touch profiles owned by this plugin; if the user pointed
        # SystemTheme at something else, leave that profile alone.
        return {
            mode: name
            for mode, name in names.items()
            if isinstance(name, str) and name.startswith(PALETTE_PREFIX)
        }

    @staticmethod
    def target_name():
        config = Config()
        auto = (
            config.plugin_get_config("SystemTheme")
            or config.plugin_get_config("AutoTheme")
            or {}
        )
        target = str(auto.get("target") or "").strip()
        return target or None

    def apply_once(self):
        if not self.active:
            return False

        try:
            data = _load()
            if data is None:
                return False
            names = self.profile_names()
            if not names:
                return False

            state = {}
            for mode, name in names.items():
                profile, selection = _build(mode, data)
                state[mode] = {
                    "name": name,
                    "profile": profile,
                    "selection": selection,
                }

            wanted = state.get(data["mode"]) or state.get("dark") or state.get("light")
            terminator = plugin.Terminator()
            config = terminator.config
            changed = False

            for item in state.values():
                profile = config.base.profiles.get(item["name"])
                if profile is None:
                    profile = copy.deepcopy(config.base.profiles["default"])
                    config.base.profiles[item["name"]] = profile
                    changed = True
                for key, value in item["profile"].items():
                    if profile.get(key) != value:
                        profile[key] = value
                        changed = True

            if changed:
                terminator.reconfigure()

            target = self.target_name()
            managed = {item["name"] for item in state.values()}
            if target:
                managed.add(target)

            # New terminals are created from the default layout; keep its
            # profile aligned with the current DMS mode.
            if wanted:
                layout = getattr(config.base, "layouts", {}).get("default") or {}
                child = layout.get("child1")
                layout_profile = target or wanted["name"]
                if child is not None and child.get("profile") != layout_profile:
                    child["profile"] = layout_profile

            for terminal in terminator.terminals:
                current = terminal.get_profile()
                if current not in managed:
                    continue
                if target is None and wanted and current != wanted["name"]:
                    terminal.force_set_profile(terminal.get_vte(), wanted["name"])
                self.apply_selection(terminal, wanted or state[current])
        except Exception as exc:  # noqa: BLE001 - theme errors must not kill Terminator
            dbg(f"DankTheme: {exc}")

        # One-shot when scheduled through GLib.idle_add; repeated when called
        # from the timeout (the timeout ignores the return value).
        return False

    @staticmethod
    def apply_selection(terminal, item):
        if not item:
            return
        try:
            background = Gdk.RGBA()
            background.parse(item["selection"][0])
            foreground = Gdk.RGBA()
            foreground.parse(item["selection"][1])
            terminal.get_vte().set_color_highlight(background)
            terminal.get_vte().set_color_highlight_foreground(foreground)
        except Exception:  # noqa: BLE001, S110 - VTE may lack highlight colours
            pass
