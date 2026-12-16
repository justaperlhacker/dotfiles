"""Terminator plugin: follow the system light/dark mode across sessions.

The packaged AutoTheme plugin reads GtkSettings, which Terminator itself
mutates from ``window_decoration_style`` and which only changes when the GTK
theme name changes. That does not work reliably across KDE Plasma, niri/DMS
and i3, and it never applies a profile at startup.

This plugin detects the session's mode from:

* DMS's ``dms-colors.json`` while the DMS shell runtime directory exists (niri)
* the XDG desktop portal ``org.freedesktop.appearance`` colour scheme
* ``org.gnome.desktop.interface`` ``color-scheme`` (i3/niri sync scripts)
* KDE's ``kdeglobals`` colour scheme / look-and-feel
* the GTK theme name as a last resort

It applies the configured light/dark source at startup, when the mode
changes, and to new terminals that still start on the ``default`` profile.
Sources can be a profile name or ``Gogh: <theme>`` from the generated
``gogh-themes.json`` catalog.  If ``target`` is configured, the active source's
colours are copied into that profile in memory so the active profile name can
indicate an auto-managed theme (for example ``_Default_SystemTheme``).
"""

import copy
import json
import os
from typing import ClassVar

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gio, GLib, Gtk  # noqa: I001

from terminatorlib import plugin
from terminatorlib.config import Config
from terminatorlib.util import dbg, err

AVAILABLE = ["SystemTheme"]

POLL_SECONDS = 2
CONFIG_SECTIONS = ("SystemTheme", "AutoTheme")
GOGH_PREFIX = "Gogh: "
_GOGH_CACHE = {"key": None, "themes": {}}
THEME_KEYS = (
    "background_color",
    "foreground_color",
    "palette",
    "cursor_bg_color",
    "cursor_fg_color",
    "cursor_color_default",
    "use_theme_colors",
)
STATE = {
    "initialized": False,
    "mode": None,
    "source": None,
    "target": None,
    "seen": set(),
    "last_error": None,
}


def _runtime_dir():
    return GLib.get_user_runtime_dir() or os.environ.get("XDG_RUNTIME_DIR")


def _dms_running():
    try:
        entries = os.listdir("/proc")
    except OSError:
        return False
    for entry in entries:
        if not entry.isdigit():
            continue
        try:
            with open(f"/proc/{entry}/cmdline", "rb") as handle:
                raw = handle.read()
        except OSError:
            continue
        args = [part.decode("utf-8", "replace") for part in raw.split(b"\0") if part]
        if args and os.path.basename(args[0]) == "dms" and "run" in args[1:]:
            return True
    return False


def _dms_mode():
    runtime = _runtime_dir()
    if (
        not runtime
        or not os.path.isdir(os.path.join(runtime, "dms-shell"))
        or not _dms_running()
    ):
        return None
    path = os.path.join(GLib.get_user_cache_dir(), "dms", "dms-colors.json")
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    mode = data.get("mode") if isinstance(data, dict) else None
    return mode if mode in ("dark", "light") else None


def _portal_mode():
    try:
        connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        reply = connection.call_sync(
            "org.freedesktop.portal.Desktop",
            "/org/freedesktop/portal/desktop",
            "org.freedesktop.portal.Settings",
            "Read",
            GLib.Variant("(ss)", ("org.freedesktop.appearance", "color-scheme")),
            GLib.VariantType("(v)"),
            Gio.DBusCallFlags.NONE,
            500,
            None,
        )
        value = reply.unpack()[0]
        while isinstance(value, GLib.Variant):
            value = value.unpack()
    except Exception:  # noqa: BLE001 - portal may be unavailable or restarting
        return None
    if value == 1:
        return "dark"
    if value == 2:
        return "light"
    return None


def _gsettings_mode():
    try:
        settings = Gio.Settings.new("org.gnome.desktop.interface")
        value = settings.get_string("color-scheme")
    except Exception:  # noqa: BLE001 - schema/dconf may be unavailable
        return None
    if value == "prefer-dark":
        return "dark"
    if value == "prefer-light":
        return "light"
    return None


def _kdeglobals_mode():
    path = os.path.join(GLib.get_user_config_dir(), "kdeglobals")
    color_scheme = ""
    look_and_feel = ""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            section = ""
            for raw in handle:
                line = raw.strip()
                if not line or line.startswith("#"):
                    continue
                if line.startswith("[") and line.endswith("]"):
                    section = line[1:-1].strip()
                    continue
                if "=" not in line:
                    continue
                key, value = line.split("=", 1)
                key = key.strip()
                value = value.strip()
                if section == "General" and key == "ColorScheme":
                    color_scheme = value
                elif section == "KDE" and key == "LookAndFeelPackage":
                    look_and_feel = value
    except OSError:
        return None
    for value in (color_scheme, look_and_feel):
        name = value.lower()
        if "dark" in name:
            return "dark"
        if "light" in name:
            return "light"
    if look_and_feel.lower().endswith("breeze.desktop"):
        return "light"
    return None


def _gtk_theme_mode():
    try:
        settings = Gtk.Settings.get_default()
        if settings is None:
            return None
        name = str(settings.get_property("gtk-theme-name") or "").lower()
    except Exception:  # noqa: BLE001 - GTK settings may be gone during teardown
        return None
    if "dark" in name:
        return "dark"
    if "light" in name:
        return "light"
    return None


def detect_mode():
    for provider in (
        _dms_mode,
        _portal_mode,
        _gsettings_mode,
        _kdeglobals_mode,
        _gtk_theme_mode,
    ):
        try:
            mode = provider()
        except Exception:  # noqa: BLE001 - keep trying fallbacks
            continue
        if mode in ("dark", "light"):
            return mode
    return "dark"


def _gogh_catalog_path():
    return os.path.join(GLib.get_user_config_dir(), "terminator", "gogh-themes.json")


def _gogh_catalog():
    path = _gogh_catalog_path()
    try:
        stat = os.stat(path)
        key = (stat.st_mtime_ns, stat.st_size)
    except OSError:
        return {}
    if _GOGH_CACHE["key"] == key:
        return _GOGH_CACHE["themes"]
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    themes = data.get("themes") if isinstance(data, dict) else None
    if not isinstance(themes, dict):
        themes = {}
    _GOGH_CACHE["key"] = key
    _GOGH_CACHE["themes"] = themes
    return themes


def _gogh_profile(name):
    if not isinstance(name, str) or not name.startswith(GOGH_PREFIX):
        return None
    theme_name = name[len(GOGH_PREFIX) :].strip()
    theme = _gogh_catalog().get(theme_name)
    if not isinstance(theme, dict):
        return None
    background = str(theme.get("background") or "").strip().lower()
    foreground = str(theme.get("foreground") or "").strip().lower()
    cursor = str(theme.get("cursor") or "").strip().lower()
    palette = str(theme.get("palette") or "").strip().lower()
    if not (background and foreground and palette):
        return None
    return {
        "background_color": background,
        "foreground_color": foreground,
        "palette": palette,
        "cursor_bg_color": cursor or foreground,
        "cursor_fg_color": background,
        "cursor_color_default": False,
        "use_theme_colors": False,
    }


def _source_exists(source, profiles):
    if not source:
        return False
    return source in profiles or _gogh_profile(source) is not None


def _plugin_config():
    config = Config()
    for name in CONFIG_SECTIONS:
        section = config.plugin_get_config(name)
        if section:
            return section
    return {}


def _choose_target(section, mode, profiles):
    light = str(section.get("light") or "").strip()
    dark = str(section.get("dark") or "").strip()
    setting = str(section.get("mode") or "Auto").strip().lower()
    if setting == "light":
        target = light
    elif setting == "dark":
        target = dark
    else:
        target = dark if mode == "dark" else light
    if not _source_exists(target, profiles):
        return None
    return target


def _set_layout_profile(config, target):
    layouts = getattr(config.base, "layouts", {}) or {}
    layout = layouts.get("default")
    if not isinstance(layout, dict):
        return

    def walk(node):
        if not isinstance(node, dict):
            return
        if str(node.get("type") or "").lower() == "terminal":
            node["profile"] = target
        for value in node.values():
            if isinstance(value, dict):
                walk(value)

    walk(layout)


def _sync_profile(config, target, source):
    """Copy the active source profile's colours into the managed target."""
    profiles = config.base.profiles
    if source in profiles and isinstance(profiles.get(source), dict):
        source_data = profiles[source]
    else:
        source_data = _gogh_profile(source)
    if not isinstance(source_data, dict):
        return False
    target_data = profiles.get(target)
    if not isinstance(target_data, dict):
        base = profiles.get("default")
        target_data = copy.deepcopy(base) if isinstance(base, dict) else {}
        profiles[target] = target_data
        changed = True
    else:
        changed = False
    for key in THEME_KEYS:
        if key not in source_data:
            continue
        value = source_data[key]
        if target_data.get(key) != value:
            target_data[key] = copy.deepcopy(value)
            changed = True
    return changed


class SystemTheme(plugin.Plugin):
    """Keep Terminator on the configured light/dark profile."""

    capabilities: ClassVar[list[str]] = []

    def __init__(self):
        plugin.Plugin.__init__(self)
        _patch_prefseditor()
        self.active = True
        self.timeout_id = GLib.timeout_add_seconds(POLL_SECONDS, self.poll)
        GLib.idle_add(self.apply_once)

    def unload(self):
        self.active = False
        if self.timeout_id is not None:
            GLib.source_remove(self.timeout_id)
            self.timeout_id = None

    def poll(self):
        self.apply_once()
        return True

    def apply_once(self):
        if not self.active:
            return False

        try:
            terminator = plugin.Terminator()
            config = terminator.config
            section = _plugin_config()
            mode = detect_mode()
            profiles = config.list_profiles()
            source = _choose_target(section, mode, profiles)
            if source is None:
                dbg(f"SystemTheme: no valid profile for {mode} mode")
                return False

            alias = str(section.get("target") or "").strip()
            if alias:
                active = alias
                sync_changed = _sync_profile(config, alias, source)
            elif source in profiles:
                active = source
                sync_changed = False
            else:
                dbg("SystemTheme: a Gogh source requires a managed target profile")
                return False

            light = str(section.get("light") or "").strip()
            dark = str(section.get("dark") or "").strip()
            managed = {name for name in (light, dark, active, "default") if name}
            terminals = list(terminator.terminals)
            current_ids = {id(terminal) for terminal in terminals}
            STATE["seen"].intersection_update(current_ids)

            first = not STATE["initialized"]
            changed = (
                first
                or STATE["mode"] != mode
                or STATE["source"] != source
                or STATE["target"] != active
            )
            if alias and (sync_changed or changed):
                terminator.reconfigure()

            selected = []
            for terminal in terminals:
                try:
                    current = terminal.get_profile()
                    if current == active:
                        continue
                    if changed or current in managed:
                        terminal.force_set_profile(terminal.get_vte(), active)
                        selected.append(terminal)
                except Exception as exc:  # noqa: BLE001 - keep other terminals
                    dbg(f"SystemTheme: could not switch terminal: {exc}")

            if changed or selected:
                detail = f" from {source}" if active != source else ""
                dbg(
                    f"SystemTheme: {mode} -> {active}{detail} "
                    f"({len(selected)} terminal(s))"
                )
            _set_layout_profile(config, active)
            STATE["seen"].update(current_ids)
            STATE["mode"] = mode
            STATE["source"] = source
            STATE["target"] = active
            STATE["last_error"] = None
            if first and terminals:
                STATE["initialized"] = True
        except Exception as exc:  # noqa: BLE001 - theme errors must not kill Terminator
            message = str(exc)
            if message != STATE.get("last_error"):
                err(f"SystemTheme: {message}")
                STATE["last_error"] = message

        return False


PREFS_NONE = "(none - switch profiles)"
_PREFS_PATCHED = False


def _prefs_update_status(panel):
    try:
        section = _plugin_config()
        mode = detect_mode()
        target = str(section.get("target") or "").strip()
        target_text = f", target {target}" if target else ""
        panel._status.set_text(
            f"Detected desktop mode: {mode}{target_text}. "
            "The target profile's colours are updated from the selected template."
        )
    except Exception:  # noqa: BLE001 - prefs status is best effort
        pass


def _prefs_commit(editor, panel):
    if getattr(panel, "_loading", False):
        return
    try:
        mode = panel._mode.get_active_text() or "Auto"
        light = panel._light.get_active_text() or ""
        dark = panel._dark.get_active_text() or ""
        target_text = panel._target.get_active_text() or ""
        target = "" if target_text == PREFS_NONE else target_text

        config = editor.config
        section = dict(config.plugin_get_config("SystemTheme") or {})
        section["light"] = light
        section["dark"] = dark
        section["mode"] = mode
        if target:
            section["target"] = target
        else:
            section.pop("target", None)
        config.plugin_set_config("SystemTheme", section)

        registry = plugin.PluginRegistry()
        instance = registry.get_all_plugins().get("SystemTheme")
        if instance is not None:
            instance.apply_once()
        config.save()
        _prefs_update_status(panel)
    except Exception as exc:  # noqa: BLE001 - don't break the prefs dialog
        dbg(f"SystemTheme prefs: {exc}")


def _prefs_apply_gogh(editor, theme_name):
    theme = _gogh_catalog().get(theme_name)
    if not isinstance(theme, dict):
        return
    try:
        config = editor.config
        section = dict(config.plugin_get_config("SystemTheme") or {})
        target = str(section.get("target") or "").strip()
        current_profile = config.get_profile()
        registry = plugin.PluginRegistry()
        instance = registry.get_all_plugins().get("SystemTheme")

        selected_source = f"{GOGH_PREFIX}{theme_name}"
        if target and current_profile == target:
            mode_key = "dark" if detect_mode() == "dark" else "light"
            section[mode_key] = selected_source
            config.plugin_set_config("SystemTheme", section)
            if instance is not None:
                instance.apply_once()
        else:
            config["background_color"] = str(theme.get("background") or "").lower()
            config["foreground_color"] = str(theme.get("foreground") or "").lower()
            config["palette"] = str(theme.get("palette") or "").lower()
            config["use_theme_colors"] = False
            if (
                current_profile
                in (
                    str(section.get("light") or "").strip(),
                    str(section.get("dark") or "").strip(),
                )
                and instance is not None
            ):
                instance.apply_once()
            else:
                plugin.Terminator().reconfigure()

        guiget = editor.builder.get_object
        editor._gogh_loading = True
        try:
            use_system = guiget("use_theme_colors_checkbutton")
            if use_system is not None and use_system.get_active():
                use_system.set_active(False)
        finally:
            editor._gogh_loading = False
        config.save()

        fore = guiget("foreground_colorbutton")
        back = guiget("background_colorbutton")
        if fore is not None:
            fore.set_sensitive(True)
            fore.queue_draw()
        if back is not None:
            back.set_sensitive(True)
            back.queue_draw()
        for palette_id in range(1, 17):
            widget = guiget(f"palette_colorpicker_{palette_id}")
            if widget is not None:
                widget.queue_draw()
        _prefs_refresh_gogh_combo(editor)
        plugin.Terminator().reconfigure()
    except Exception as exc:  # noqa: BLE001 - don't break the prefs dialog
        dbg(f"SystemTheme Gogh prefs: {exc}")


def _prefs_refresh_gogh_combo(editor):
    try:
        builder = editor.builder
        guiget = builder.get_object
        if not hasattr(editor, "_gogh_scheme_map"):
            themes = sorted(_gogh_catalog().keys(), key=str.casefold)
            scheme_combo = guiget("color_scheme_combobox")
            scheme_model = scheme_combo.get_model() if scheme_combo else None
            palette_combo = guiget("palette_combobox")
            palette_model = palette_combo.get_model() if palette_combo else None
            scheme_map = {}
            palette_map = {}
            if scheme_model is not None:
                base = len(scheme_model)
                for offset, name in enumerate(themes):
                    scheme_model.append([f"{GOGH_PREFIX}{name}"])
                    scheme_map[base + offset] = name
            if palette_model is not None:
                base = len(palette_model)
                for offset, name in enumerate(themes):
                    palette_model.append([f"{GOGH_PREFIX}{name}"])
                    palette_map[base + offset] = name
            editor._gogh_scheme_map = scheme_map
            editor._gogh_scheme_by_name = {v: k for k, v in scheme_map.items()}
            editor._gogh_palette_map = palette_map
            editor._gogh_palette_by_name = {v: k for k, v in palette_map.items()}
            editor._gogh_loading = False
            scheme_label = guiget("color_scheme_combobox_label")
            if scheme_label is not None:
                scheme_label.set_text("Color _schemes:")
            palette_label = guiget("palette_optionmenu_label")
            if palette_label is not None:
                palette_label.set_text("Palette _schemes:")

        config = editor.config
        background = str(config["background_color"] or "").lower()
        foreground = str(config["foreground_color"] or "").lower()
        palette = str(config["palette"] or "").lower()
        matched = None
        themes = _gogh_catalog()
        for name in editor._gogh_scheme_by_name:
            theme = themes.get(name)
            if not isinstance(theme, dict):
                continue
            if (
                str(theme.get("background") or "").lower() == background
                and str(theme.get("foreground") or "").lower() == foreground
                and str(theme.get("palette") or "").lower() == palette
            ):
                matched = name
                break
        if matched is None:
            return
        editor._gogh_loading = True
        try:
            scheme_combo = guiget("color_scheme_combobox")
            palette_combo = guiget("palette_combobox")
            if scheme_combo is not None:
                scheme_combo.set_active(editor._gogh_scheme_by_name[matched])
            if palette_combo is not None:
                palette_combo.set_active(editor._gogh_palette_by_name[matched])
        finally:
            editor._gogh_loading = False
    except Exception as exc:  # noqa: BLE001 - optional UI
        dbg(f"SystemTheme Gogh prefs refresh: {exc}")


def _build_system_theme_panel(editor):
    panel = Gtk.Grid()
    panel.set_row_spacing(8)
    panel.set_column_spacing(12)
    panel.set_margin_start(12)
    panel.set_margin_end(12)
    panel.set_margin_top(12)
    panel.set_margin_bottom(12)
    panel.set_valign(Gtk.Align.START)
    panel.set_hexpand(True)
    panel._loading = True

    mode = Gtk.ComboBoxText()
    for label in ("Auto", "Light", "Dark"):
        mode.append_text(label)

    profiles = sorted(editor.config.list_profiles(), key=str.lower)
    gogh_sources = [
        f"{GOGH_PREFIX}{name}"
        for name in sorted(_gogh_catalog().keys(), key=str.casefold)
    ]
    sources = profiles + gogh_sources
    light = Gtk.ComboBoxText()
    dark = Gtk.ComboBoxText()
    target = Gtk.ComboBoxText()
    for name in sources:
        light.append_text(name)
        dark.append_text(name)
    target.append_text(PREFS_NONE)
    for name in profiles:
        target.append_text(name)

    rows = (
        ("Mode", mode, "Auto follows the KDE/niri/i3 desktop colour scheme"),
        (
            "Light source",
            light,
            "Profile name or Gogh: <theme> palette used in light mode",
        ),
        (
            "Dark source",
            dark,
            "Profile name or Gogh: <theme> palette used in dark mode",
        ),
        (
            "Managed profile",
            target,
            "Profile kept in sync (or none to switch profiles)",
        ),
    )
    for row, (title, widget, tooltip) in enumerate(rows):
        label = Gtk.Label(label=title)
        label.set_xalign(0)
        widget.set_hexpand(True)
        widget.set_tooltip_text(tooltip)
        panel.attach(label, 0, row, 1, 1)
        panel.attach(widget, 1, row, 1, 1)

    status = Gtk.Label()
    status.set_xalign(0)
    status.set_line_wrap(True)
    status.set_hexpand(True)
    panel.attach(status, 0, len(rows), 2, 1)

    panel._mode = mode
    panel._light = light
    panel._dark = dark
    panel._target = target
    panel._status = status

    panel._loading = True
    section = editor.config.plugin_get_config("SystemTheme") or {}
    mode_value = str(section.get("mode") or "Auto").strip().lower()
    mode_index = {"auto": 0, "light": 1, "dark": 2}.get(mode_value, 0)
    mode.set_active(mode_index)

    def set_profile_combo(combo, value, allow_none=False):
        wanted = str(value or "").strip()
        if allow_none and not wanted:
            combo.set_active(0)
            return
        model = combo.get_model()
        for index, row in enumerate(model):
            if row[0] == wanted:
                combo.set_active(index)
                return
        if wanted:
            combo.append_text(wanted)
            combo.set_active(len(combo.get_model()) - 1)
        elif not allow_none and len(model):
            combo.set_active(0)

    set_profile_combo(light, section.get("light"))
    set_profile_combo(dark, section.get("dark"))
    set_profile_combo(target, section.get("target"), allow_none=True)
    panel._loading = False

    def changed(_widget):
        _prefs_commit(editor, panel)

    mode.connect("changed", changed)
    light.connect("changed", changed)
    dark.connect("changed", changed)
    target.connect("changed", changed)
    _prefs_update_status(panel)
    return panel


def _prefs_show_panel(editor, plugin_name):
    try:
        builder = editor.builder
        paned = builder.get_object("hpaned3")
        label = builder.get_object("pluginpanelabel")
        panel = getattr(editor, "_system_theme_panel", None)
    except Exception:  # noqa: BLE001 - prefs builder layout changed
        return

    if plugin_name == "SystemTheme":
        if paned is None:
            return
        if label is not None and label.get_parent() is paned:
            paned.remove(label)
        if panel is None:
            panel = _build_system_theme_panel(editor)
            editor._system_theme_panel = panel
        if panel.get_parent() is not paned:
            paned.pack2(panel, True, True)
        panel.show_all()
    else:
        if paned is not None and panel is not None and panel.get_parent() is paned:
            paned.remove(panel)
        if label is not None:
            if paned is not None and label.get_parent() is not paned:
                paned.pack2(label, True, True)
            label.show()


def _patch_prefseditor():
    global _PREFS_PATCHED
    if _PREFS_PATCHED:
        return
    try:
        from terminatorlib import prefseditor
    except Exception:  # noqa: BLE001 - imported later during startup
        return

    cls = prefseditor.PrefsEditor
    if getattr(cls, "_system_theme_patched", False):
        _PREFS_PATCHED = True
        return

    original = cls.set_plugin
    original_set_profile_values = cls.set_profile_values
    original_color_scheme_changed = cls.on_color_scheme_combobox_changed
    original_palette_changed = cls.on_palette_combobox_changed

    def set_plugin(self, plugin_name):
        result = original(self, plugin_name)
        _prefs_show_panel(self, plugin_name)
        return result

    def set_profile_values(self, profile):
        result = original_set_profile_values(self, profile)
        _prefs_refresh_gogh_combo(self)
        return result

    def on_color_scheme_combobox_changed(self, widget):
        if getattr(self, "_gogh_loading", False):
            return
        theme = getattr(self, "_gogh_scheme_map", {}).get(widget.get_active())
        if theme:
            _prefs_apply_gogh(self, theme)
            return
        return original_color_scheme_changed(self, widget)

    def on_palette_combobox_changed(self, widget):
        if getattr(self, "_gogh_loading", False):
            return
        theme = getattr(self, "_gogh_palette_map", {}).get(widget.get_active())
        if theme:
            _prefs_apply_gogh(self, theme)
            return
        return original_palette_changed(self, widget)

    cls.set_plugin = set_plugin
    cls.set_profile_values = set_profile_values
    cls.on_color_scheme_combobox_changed = on_color_scheme_combobox_changed
    cls.on_palette_combobox_changed = on_palette_combobox_changed
    cls._system_theme_patched = True
    _PREFS_PATCHED = True


_patch_prefseditor()
