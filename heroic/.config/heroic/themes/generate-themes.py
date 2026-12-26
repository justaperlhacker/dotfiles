#!/usr/bin/env python3
"""Generate Catppuccin custom themes for Heroic Games Launcher.

The generated files are self-contained Heroic custom themes.  Each file's
body selector matches the filename Heroic derives after stripping ``.css``.
``catppuccin-auto.css`` follows the desktop light/dark preference with Latte
and Mocha; the other files are fixed-flavour themes.
"""

from __future__ import annotations

import argparse
from pathlib import Path

FLAVORS = {
    "latte": {
        "name": "Latte",
        "kind": "light",
        "colors": {
            "rosewater": "dc8a78",
            "flamingo": "dd7878",
            "pink": "ea76cb",
            "mauve": "8839ef",
            "red": "d20f39",
            "maroon": "e64553",
            "peach": "fe640b",
            "yellow": "df8e1d",
            "green": "40a02b",
            "teal": "179299",
            "sky": "04a5e5",
            "sapphire": "209fb5",
            "blue": "1e66f5",
            "lavender": "7287fd",
            "text": "4c4f69",
            "subtext1": "5c5f77",
            "subtext0": "6c6f85",
            "overlay2": "7c7f93",
            "overlay1": "8c8fa1",
            "overlay0": "9ca0b0",
            "surface2": "acb0be",
            "surface1": "bcc0cc",
            "surface0": "ccd0da",
            "base": "eff1f5",
            "mantle": "e6e9ef",
            "crust": "dce0e8",
        },
    },
    "frappe": {
        "name": "Frappé",
        "kind": "dark",
        "colors": {
            "rosewater": "f2d5cf",
            "flamingo": "eebebe",
            "pink": "f4b8e4",
            "mauve": "ca9ee6",
            "red": "e78284",
            "maroon": "ea999c",
            "peach": "ef9f76",
            "yellow": "e5c890",
            "green": "a6d189",
            "teal": "81c8be",
            "sky": "99d1db",
            "sapphire": "85c1dc",
            "blue": "8caaee",
            "lavender": "babbf1",
            "text": "c6d0f5",
            "subtext1": "b5bfe2",
            "subtext0": "a5adce",
            "overlay2": "949cbb",
            "overlay1": "838ba7",
            "overlay0": "737994",
            "surface2": "626880",
            "surface1": "51576d",
            "surface0": "414559",
            "base": "303446",
            "mantle": "292c3c",
            "crust": "232634",
        },
    },
    "macchiato": {
        "name": "Macchiato",
        "kind": "dark",
        "colors": {
            "rosewater": "f4dbd6",
            "flamingo": "f0c6c6",
            "pink": "f5bde6",
            "mauve": "c6a0f6",
            "red": "ed8796",
            "maroon": "ee99a0",
            "peach": "f5a97f",
            "yellow": "eed49f",
            "green": "a6da95",
            "teal": "8bd5ca",
            "sky": "91d7e3",
            "sapphire": "7dc4e4",
            "blue": "8aadf4",
            "lavender": "b7bdf8",
            "text": "cad3f5",
            "subtext1": "b8c0e0",
            "subtext0": "a5adcb",
            "overlay2": "939ab7",
            "overlay1": "8087a2",
            "overlay0": "6e738d",
            "surface2": "5b6078",
            "surface1": "494d64",
            "surface0": "363a4f",
            "base": "24273a",
            "mantle": "1e2030",
            "crust": "181926",
        },
    },
    "mocha": {
        "name": "Mocha",
        "kind": "dark",
        "colors": {
            "rosewater": "f5e0dc",
            "flamingo": "f2cdcd",
            "pink": "f5c2e7",
            "mauve": "cba6f7",
            "red": "f38ba8",
            "maroon": "eba0ac",
            "peach": "fab387",
            "yellow": "f9e2af",
            "green": "a6e3a1",
            "teal": "94e2d5",
            "sky": "89dceb",
            "sapphire": "74c7ec",
            "blue": "89b4fa",
            "lavender": "b4befe",
            "text": "cdd6f4",
            "subtext1": "bac2de",
            "subtext0": "a6adc8",
            "overlay2": "9399b2",
            "overlay1": "7f849c",
            "overlay0": "6c7086",
            "surface2": "585b70",
            "surface1": "45475a",
            "surface0": "313244",
            "base": "1e1e2e",
            "mantle": "181825",
            "crust": "11111b",
        },
    },
}

ACCENTS = (
    "rosewater",
    "flamingo",
    "pink",
    "mauve",
    "red",
    "maroon",
    "peach",
    "yellow",
    "green",
    "teal",
    "sky",
    "sapphire",
    "blue",
    "lavender",
)
DEFAULT_ACCENT = "mauve"

PALETTE_ORDER = (
    "rosewater",
    "flamingo",
    "pink",
    "mauve",
    "red",
    "maroon",
    "peach",
    "yellow",
    "green",
    "teal",
    "sky",
    "sapphire",
    "blue",
    "lavender",
    "text",
    "subtext1",
    "subtext0",
    "overlay2",
    "overlay1",
    "overlay0",
    "surface2",
    "surface1",
    "surface0",
    "base",
    "mantle",
    "crust",
)


def rgb(hex_color: str) -> tuple[int, int, int]:
    return tuple(int(hex_color[i : i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


def to_hex(channels: tuple[float, float, float]) -> str:
    return "".join(f"{max(0, min(255, round(c))):02x}" for c in channels)


def mix(color: str, other: str, amount: float) -> str:
    """Mix ``amount`` of ``color`` with ``1 - amount`` of ``other``."""
    a, b = rgb(color), rgb(other)
    return to_hex(tuple(a[i] * amount + b[i] * (1 - amount) for i in range(3)))


def derived(flavor: str, accent: str = DEFAULT_ACCENT) -> dict[str, str]:
    """Return the palette plus accessible role colours for a flavour.

    Dark flavours can use the pastel Catppuccin colours directly: they have
    strong contrast against the dark backgrounds.  On Latte the pastel greens,
    yellows and peaches are too light for text on base/mantle, so the role
    colours used for fills, buttons and text are mixed toward Latte's dark text
    colour.  This keeps the hue while keeping normal-size text readable.
    """
    data = FLAVORS[flavor]
    c = dict(data["colors"])
    light = data["kind"] == "light"
    text = c["text"]

    if light:
        accent_strong = mix(c[accent], text, 0.80)
        accent_hover = mix(c[accent], text, 0.66)
        accent_ink = mix(c[accent], text, 0.45)
        accent_soft = mix(c[accent], c["surface0"], 0.14)
        success = mix(c["green"], text, 0.45)
        success_hover = mix(c["green"], text, 0.33)
        warning = mix(c["peach"], text, 0.42)
        warning_hover = mix(c["peach"], text, 0.30)
        danger = mix(c["red"], text, 0.78)
        danger_hover = mix(c["red"], text, 0.65)
        lavender = mix(c["lavender"], text, 0.80)
        lavender_hover = mix(c["lavender"], text, 0.66)
        placeholder = mix(text, c["surface0"], 0.95)
        muted = mix(c["subtext0"], text, 0.30)
        disabled = c["overlay2"]
        on_accent = c["base"]
    else:
        accent_strong = c[accent]
        accent_hover = mix(c[accent], text, 0.84)
        accent_ink = c[accent]
        accent_soft = mix(c[accent], c["surface0"], 0.20)
        success = c["green"]
        success_hover = mix(c["green"], text, 0.84)
        warning = c["yellow"]
        warning_hover = mix(c["yellow"], text, 0.84)
        danger = c["red"]
        danger_hover = mix(c["red"], text, 0.84)
        lavender = c["lavender"]
        lavender_hover = mix(c["lavender"], text, 0.84)
        placeholder = c["subtext0"]
        muted = c["subtext0"]
        disabled = c["overlay0"]
        on_accent = c["crust"]

    return {
        **c,
        "kind": data["kind"],
        "accent_name": accent,
        "accent_strong": accent_strong,
        "accent_hover": accent_hover,
        "accent_ink": accent_ink,
        "accent_soft": accent_soft,
        "on_accent": on_accent,
        "success": success,
        "success_hover": success_hover,
        "warning": warning,
        "warning_hover": warning_hover,
        "danger": danger,
        "danger_hover": danger_hover,
        "lavender_strong": lavender,
        "lavender_hover": lavender_hover,
        "placeholder": placeholder,
        "muted": muted,
        "disabled": disabled,
        "shadow": "11111b",
        "red_rgb": ", ".join(str(x) for x in rgb(danger)),
    }


def variables(d: dict[str, str]) -> str:
    """CSS custom properties for one Catppuccin flavour/accent."""
    palette = "\n".join(f"  --ctp-{key}: #{d[key]};" for key in PALETTE_ORDER)
    role = f"""  /* Catppuccin role colours (light flavours use contrast-safe shades) */
  --ctp-accent: #{d[d["accent_name"]]};
  --ctp-accent-strong: #{d["accent_strong"]};
  --ctp-accent-hover: #{d["accent_hover"]};
  --ctp-accent-ink: #{d["accent_ink"]};
  --ctp-accent-soft: #{d["accent_soft"]};
  --ctp-on-accent: #{d["on_accent"]};
  --ctp-success: #{d["success"]};
  --ctp-success-hover: #{d["success_hover"]};
  --ctp-warning: #{d["warning"]};
  --ctp-warning-hover: #{d["warning_hover"]};
  --ctp-danger: #{d["danger"]};
  --ctp-danger-hover: #{d["danger_hover"]};
  --ctp-danger-rgb: {d["red_rgb"]};
  --ctp-lavender-strong: #{d["lavender_strong"]};
  --ctp-lavender-hover: #{d["lavender_hover"]};
  --ctp-placeholder: #{d["placeholder"]};
  --ctp-muted: #{d["muted"]};
  --ctp-disabled: #{d["disabled"]};
  --ctp-shadow: #{d["shadow"]};

  /* Heroic text */
  color-scheme: {d["kind"]};
  --text-default: var(--ctp-text);
  --text-primary: var(--ctp-text);
  --text-title: var(--ctp-text);
  --text-gametitle: var(--ctp-text);
  --text-secondary: var(--ctp-subtext1);
  --text-tertiary: var(--ctp-on-accent);
  --text-quartenary: var(--ctp-on-accent);
  --text-hover: var(--ctp-accent-ink);
  --text-danger: var(--ctp-danger);
  --text-warning: var(--ctp-warning);
  --text-log: var(--ctp-warning-hover);
  --text-muted: var(--ctp-muted);
  --link-highlight: var(--ctp-accent-ink);

  /* Heroic backgrounds and surfaces */
  --background: var(--ctp-base);
  --background-darker: var(--ctp-mantle);
  --background-lighter: var(--ctp-surface0);
  --background-light: var(--ctp-base);
  --background-secondary: var(--ctp-surface0);
  --background-hover: var(--ctp-surface0);
  --background-darker-80: color-mix(in srgb, var(--ctp-mantle) 82%, transparent);
  --background-gradient: transparent;
  --bg-primary: var(--ctp-surface0);
  --body-background: var(--ctp-base);
  --current-background: var(--ctp-base);
  --gradient-body-background: linear-gradient(90deg, var(--ctp-mantle) -32px, var(--ctp-base) 64px, var(--ctp-base) 100%);
  --eighty-percent-black: color-mix(in srgb, var(--ctp-shadow) 80%, transparent);
  --sixty-percent-black: color-mix(in srgb, var(--ctp-shadow) 60%, transparent);
  --input-background: var(--ctp-surface0);
  --search-bar-background: var(--ctp-surface0);
  --search-bar-border: var(--ctp-accent-strong);
  --modal-background: var(--ctp-mantle);
  --modal-border: color-mix(in srgb, var(--ctp-accent-strong) 55%, var(--ctp-surface1));
  --modal-backdrop: color-mix(in srgb, var(--ctp-shadow) 68%, transparent);
  --osk-background: var(--ctp-base);
  --osk-button-background: var(--ctp-surface0);
  --osk-button-border: var(--ctp-surface1);
  --controller-hints-background: transparent;

  /* Sidebar */
  --navbar-background: var(--ctp-mantle);
  --navbar-active-background: var(--ctp-surface0);
  --navbar-active: var(--ctp-accent-ink);
  --navbar-inactive: var(--ctp-text);
  --navbar-accent: var(--ctp-accent-strong);
  --divider: var(--ctp-surface1);

  /* Icons and controls */
  --icons-background: var(--ctp-surface0);
  --action-icon: var(--ctp-subtext0);
  --action-icon-hover: var(--ctp-accent-ink);
  --action-icon-active: var(--ctp-accent-ink);
  --icon-disabled: var(--ctp-disabled);
  --icon-disabled-overlay: var(--ctp-muted);
  --border-color: var(--ctp-surface1);

  /* Brand and buttons */
  --accent: var(--ctp-accent-strong);
  --accent-overlay: var(--ctp-accent-hover);
  --accent-02: var(--ctp-accent-soft);
  --primary: var(--ctp-accent-strong);
  --primary-hover: var(--ctp-accent-hover);
  --primary-active: var(--ctp-accent-hover);
  --secondary: var(--ctp-accent-strong);
  --secondary-hover: var(--ctp-accent-hover);
  --secondary-active: var(--ctp-accent-hover);
  --brand-primary: var(--ctp-accent-strong);
  --brand-primary-hover: var(--ctp-accent-hover);
  --brand-secondary: var(--ctp-lavender-strong);
  --brand-secondary-hover: var(--ctp-lavender-hover);
  --brand-text-01: var(--ctp-text);
  --brand-text-02: var(--ctp-subtext1);
  --brand-text-03: var(--ctp-accent-ink);
  --brand-text-04: var(--ctp-lavender-strong);
  --brand-text-05: var(--ctp-accent-ink);
  --button-stroke: var(--ctp-lavender-strong);
  --play-button: var(--ctp-success);
  --download-button: var(--ctp-accent-strong);
  --download-button-overlay: var(--ctp-accent-hover);
  --install-button: var(--ctp-accent-strong);
  --install-button-hover: var(--ctp-accent-hover);
  --primary-button: var(--ctp-accent-strong);
  --primary-button-overlay: var(--ctp-accent-hover);
  --secondary-button: var(--ctp-accent-strong);
  --secondary-button-overlay: var(--ctp-accent-hover);
  --tertiary-button: var(--ctp-warning);
  --tertiary-button-overlay: var(--ctp-warning-hover);
  --success-button: var(--ctp-success);
  --disabled-button: var(--ctp-surface0);
  --disabled-button-overlay: var(--ctp-surface1);
  --stop-button: var(--ctp-surface0);
  --cancel-button: var(--ctp-danger);
  --cancel-button-hover: var(--ctp-danger-hover);
  --cancel-button-overlay: var(--ctp-danger-hover);

  /* Status colours */
  --success: var(--ctp-success);
  --success-hover: var(--ctp-success-hover);
  --status-success: var(--ctp-success);
  --status-success-hover: var(--ctp-success-hover);
  --status-warning: var(--ctp-warning);
  --status-warning-hover: var(--ctp-warning-hover);
  --status-danger: var(--ctp-danger);
  --status-danger-hover: var(--ctp-danger-hover);
  --status-info: var(--ctp-accent-strong);
  --status-info-hover: var(--ctp-accent-hover);
  --status-default: var(--ctp-overlay1);
  --status-default-hover: var(--ctp-overlay2);
  --danger: var(--ctp-danger);
  --danger-hover: var(--ctp-danger-hover);
  --danger-rgb: var(--ctp-danger-rgb);
  --warning: var(--ctp-warning);
  --warning-hover: var(--ctp-warning-hover);
  --error: var(--ctp-danger);

  /* Anti-cheat statuses */
  --anticheat-denied: var(--ctp-danger);
  --anticheat-broken: var(--ctp-warning);
  --anticheat-running: var(--ctp-warning);
  --anticheat-supported: var(--ctp-success);
  --anticheat-planned: var(--ctp-lavender-strong);
  --anticheat-unknown: var(--ctp-overlay2);

  /* Neutrals */
  --neutral-01: var(--ctp-on-accent);
  --neutral-02: var(--ctp-base);
  --neutral-03: var(--ctp-surface0);
  --neutral-04: var(--ctp-overlay0);
  --neutral-05: var(--ctp-muted);
  --neutral-06: var(--ctp-text);
  --neutral-07: var(--ctp-subtext1);
  --neutral-08: var(--ctp-base);

  /* Guided tour */
  --tour-popup-background: var(--ctp-surface0);
  --tour-popup-title: var(--ctp-accent-ink);
  --tour-popup-skip-color: var(--ctp-subtext0);
  --tour-popup-skip-color-hover: var(--ctp-text);
  --tour-bullet-active: var(--ctp-accent-strong);
  --tour-bullet-inactive: var(--ctp-surface2);

  /* Game cards */
  --gamecard-title-color: color-mix(in srgb, var(--ctp-mantle) 96%, transparent);
  --gradient-gamecard: linear-gradient(180deg, color-mix(in srgb, var(--ctp-crust) 20%, transparent) 1.8%, var(--gamecard-title-color) 55%);"""
    return palette + "\n" + role


def component_rules(prefix: str) -> str:
    """Shared component polish; every rule is scoped to the theme body class."""
    p = prefix
    return f"""
/* Text selection and focus rings */
{p} ::selection {{
  background: var(--ctp-accent-strong);
  color: var(--ctp-on-accent);
}}
{p} :focus-visible {{
  outline-color: var(--ctp-accent-strong);
}}

/* Scrollbars */
{p} ::-webkit-scrollbar-thumb {{
  background: var(--ctp-surface2);
  border-color: var(--current-background);
}}
{p} ::-webkit-scrollbar-thumb:hover {{
  background: var(--ctp-overlay0);
}}
{p} ::-webkit-scrollbar-thumb:active {{
  background: var(--ctp-accent-strong);
}}

/* Flat, legible inputs */
{p} .textInputFieldWrapper input[type='text'],
{p} .textInputFieldWrapper input[type='password'],
{p} .selectFieldWrapper .MuiOutlinedInput-root,
{p} .selectStyle,
{p} .selectFieldWrapper select,
{p} .FormControl__input,
{p} .FormControl__select,
{p} .FormControl__button,
{p} .searchBarInput {{
  color: var(--text-default);
}}
{p} .textInputFieldWrapper input[type='text'],
{p} .textInputFieldWrapper input[type='password'],
{p} .selectFieldWrapper .MuiOutlinedInput-root,
{p} .selectStyle,
{p} .selectFieldWrapper select {{
  background-color: var(--input-background);
  border: 1px solid var(--ctp-surface1);
  box-shadow: none;
}}
{p} .selectFieldWrapper .MuiOutlinedInput-root,
{p} .selectStyle {{
  background-image:
    linear-gradient(45deg, transparent 50%, var(--ctp-subtext0) 50%),
    linear-gradient(135deg, var(--ctp-subtext0) 50%, transparent 50%),
    linear-gradient(to right, var(--ctp-surface2) 0%, var(--ctp-surface2) 100%);
}}
{p} .selectFieldWrapper .MuiOutlinedInput-notchedOutline {{
  border: 0 !important;
}}
{p} .textInputFieldWrapper input[type='text']:focus,
{p} .textInputFieldWrapper input[type='password']:focus,
{p} .selectFieldWrapper .MuiOutlinedInput-root.Mui-focused,
{p} .selectFieldWrapper .MuiOutlinedInput-root:focus-within,
{p} .selectStyle:focus,
{p} .selectFieldWrapper select:focus {{
  border-color: var(--ctp-accent-strong);
  outline: none;
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--ctp-accent-strong) 35%, transparent);
}}
{p} .textInputFieldWrapper input::placeholder,
{p} .FormControl__input::placeholder,
{p} .searchBarInput::placeholder {{
  color: var(--ctp-placeholder);
  opacity: 1;
}}
{p} .selectFieldWrapper select > option {{
  background: var(--ctp-surface0);
  color: var(--text-default);
}}
{p} .SearchBar .autoComplete li span {{
  color: var(--text-secondary);
  opacity: 0.8;
}}

/* Material UI menus, popovers, tooltips and dialogs */
{p} .MuiPopover-root .MuiPaper-root,
{p} .MuiMenu-paper {{
  background-color: var(--ctp-surface0);
  color: var(--text-default);
  border: 1px solid var(--ctp-surface1);
}}
{p} .MuiMenuItem-root {{
  color: var(--text-default);
}}
{p} .MuiMenuItem-root:hover {{
  background-color: var(--ctp-base);
  color: var(--text-default);
}}
{p} .MuiMenuItem-root.Mui-selected {{
  background-color: var(--ctp-base);
  color: var(--ctp-accent-ink);
}}
{p} .MuiMenuItem-root.Mui-selected:hover {{
  background-color: var(--ctp-base);
  color: var(--ctp-accent-ink);
}}
{p} .MuiTooltip-tooltip {{
  background-color: var(--ctp-surface1) !important;
  color: var(--text-default) !important;
  border: 1px solid var(--ctp-surface2);
}}
{p} .MuiDialog-paper {{
  background-color: var(--modal-background);
  color: var(--text-default);
}}
{p} .MuiBackdrop-root {{
  background-color: color-mix(in srgb, var(--ctp-shadow) 58%, transparent);
}}
{p} .MuiTabs-indicator {{
  background-color: var(--ctp-accent-strong);
}}
{p} .MuiTab-root {{
  color: var(--ctp-subtext1);
}}
{p} .MuiTab-root.Mui-selected,
{p} .MuiTab-root:hover {{
  color: var(--ctp-accent-ink);
}}

/* Links inside info boxes sit on surface0, so use the deeper ink shade */
{p} .helpLink {{
  color: var(--ctp-accent-ink);
}}
{p} .helpLink:hover {{
  color: var(--ctp-text);
}}

/* Library context menu */
{p} .contextMenu > .MuiPaper-root,
{p} .contextMenu > .MuiPaper-root > .MuiMenu-list {{
  background-color: var(--ctp-surface0);
  color: var(--text-default);
}}
{p} .contextMenu > .MuiPaper-root > .MuiMenu-list > .MuiMenuItem-root:hover {{
  background-color: var(--ctp-base);
  color: var(--ctp-accent-ink);
}}
{p} .contextMenu .MuiSvgIcon-root {{
  color: var(--text-default);
}}

/* Sidebar */
{p} .Sidebar .Sidebar__item {{
  color: var(--ctp-text);
}}
{p} .Sidebar .Sidebar__item:hover {{
  color: var(--ctp-accent-ink);
}}
{p} .Sidebar .Sidebar__item.active {{
  background-color: var(--ctp-surface0);
  color: var(--ctp-accent-ink);
}}
{p} .Sidebar .divider {{
  background-color: var(--ctp-surface1);
}}

/* Library cards */
{p} .gameCard {{
  border-radius: 10px;
  box-shadow: 0 4px 14px color-mix(in srgb, var(--ctp-shadow) 42%, transparent);
}}
{p} .gameCard > .gameCardStatus {{
  background: color-mix(in srgb, var(--ctp-shadow) 82%, transparent);
  color: var(--ctp-green);
}}
{p} .gameCard > .gameCardStatus svg {{
  color: var(--ctp-green);
}}
{p} .gameCard.notAvailable > .gameCardStatus {{
  color: var(--ctp-yellow);
}}
{p} .gameListItem {{
  border-bottom-color: var(--ctp-surface1);
}}

/* Game details */
{p} .gameConfigContainer .mainInfo,
{p} .gameConfigContainer .extraInfo {{
  outline-color: var(--ctp-surface1);
}}
{p} .gameConfigContainer .backButton {{
  background-color: var(--ctp-surface0);
  color: var(--text-default);
}}
{p} .gameConfigContainer .backButton:hover {{
  background-color: var(--ctp-surface1);
  color: var(--ctp-accent-ink);
}}
{p} .gameConfigContainer .settings-icon,
{p} .gameConfigContainer .game-actions .toggle {{
  background-color: var(--ctp-surface0);
  color: var(--ctp-text);
}}
{p} .gameConfigContainer .settings-icon:hover,
{p} .gameConfigContainer .game-actions .toggle:hover,
{p} .gameConfigContainer .game-actions:focus-within .toggle {{
  color: var(--ctp-accent-ink);
}}
{p} .gameConfigContainer .game-actions .gameTools {{
  background-color: var(--ctp-surface0);
  border: 1px solid var(--ctp-surface1);
  box-shadow: 0 8px 20px color-mix(in srgb, var(--ctp-shadow) 45%, transparent);
}}
{p} .gameConfigContainer .game-actions .gameTools .link {{
  color: var(--ctp-text);
}}
{p} .gameConfigContainer .game-actions .gameTools .link:hover {{
  color: var(--ctp-accent-ink);
}}
{p} .gameConfigContainer .genre {{
  background: var(--ctp-accent-soft);
  border-color: color-mix(in srgb, var(--ctp-accent-strong) 40%, var(--ctp-surface0));
  color: var(--ctp-accent-ink);
}}
{p} .gameConfigContainer .wikiLink,
{p} .gameConfigContainer .wikiLink a {{
  color: var(--ctp-on-accent);
}}
{p} .gameConfigContainer .mainInfo .MuiLinearProgress-root {{
  background-color: var(--ctp-surface1);
}}

/* Settings and accessibility */
{p} .Settings .appName {{
  color: var(--text-secondary);
}}
{p} .toggleSwitchWrapper:hover span {{
  color: var(--ctp-accent-ink);
}}
{p} .hiddenCheckbox[disabled] + .toggleSwitchWrapper {{
  color: var(--ctp-disabled);
}}
{p} .dropdownContainer .dropdown {{
  background: var(--ctp-surface0);
  border: 1px solid var(--ctp-surface1);
  box-shadow: 0 8px 20px color-mix(in srgb, var(--ctp-shadow) 45%, transparent);
}}
{p} .dropdownContainer .dropdown .toggleWithOnly .only {{
  color: var(--ctp-text);
}}
{p} .dropdownContainer .dropdown .toggleSwitchWrapper {{
  color: var(--ctp-text);
}}
{p} .dropdownContainer .dropdown .toggleSwitchWrapper:hover {{
  color: var(--ctp-accent-ink);
}}

/* Downloads and progress bars */
{p} .linearProgress:not(.progressDialog) {{
  background-color: var(--ctp-surface1) !important;
}}
{p} .linearProgress:not(.progressDialog) > .MuiLinearProgress-bar {{
  background-color: var(--ctp-success) !important;
}}
{p} .downLabel,
{p} .diskLabel {{
  color: var(--ctp-accent-ink);
}}
{p} .progressDialog.log-box,
{p} .errorDialog.error-box,
{p} .logs-wrapper .setting.log-box {{
  background-color: var(--ctp-crust);
  border: 1px solid var(--ctp-surface1);
  color: var(--text-default);
}}
{p} .log-error {{
  color: var(--text-danger);
}}
{p} .log-warning,
{p} .long-log-hint {{
  color: var(--text-log);
}}
{p} .log-info {{
  color: var(--text-default);
}}

/* Wine Manager */
{p} .wineManager .tabsWrapper {{
  background: var(--ctp-surface0);
}}
{p} .wineManager .tabsWrapper .MuiTab-root {{
  color: var(--ctp-text);
}}
{p} .wineManager .tabsWrapper .MuiTab-root.Mui-selected {{
  background: var(--ctp-base);
  color: var(--ctp-accent-ink);
}}
{p} .wineManager .wineList {{
  background: var(--ctp-base);
  box-shadow: 0 8px 24px color-mix(in srgb, var(--ctp-shadow) 18%, transparent);
}}
{p} .wineManager .wineList .gameListHeader {{
  background: var(--ctp-surface0);
  border-bottom-color: var(--ctp-surface1);
}}
{p} .wineManager .wineList .gameListHeader span {{
  color: var(--ctp-text);
}}
{p} .wineManager .wineItem {{
  border-bottom-color: var(--ctp-surface1);
}}

/* Discounts screen */
{p} .discountsScreen__regionCurrency {{
  background: var(--ctp-surface1);
  color: var(--text-secondary);
}}
{p} .discountsScreen__storeTab:hover:not(.discountsScreen__storeTab--active) {{
  background-color: var(--ctp-surface1);
  color: var(--text-default);
}}
{p} .discountCard {{
  border-radius: 10px;
  box-shadow: 0 4px 14px color-mix(in srgb, var(--ctp-shadow) 42%, transparent);
}}

/* Guided tour */
{p} .heroic-tour-highlight {{
  background: color-mix(in srgb, var(--ctp-accent-strong) 15%, transparent) !important;
  border-color: var(--ctp-accent-strong) !important;
}}
{p} .introjs-tooltip {{
  background: var(--ctp-surface0);
  border-color: var(--ctp-surface1);
}}
{p} .introjs-tooltipbuttons {{
  border-top-color: var(--ctp-surface1);
}}
{p} .introjs-button {{
  background: var(--ctp-surface1);
  border-color: var(--ctp-surface2);
  color: var(--ctp-text);
}}
{p} .introjs-button:hover,
{p} .introjs-button:focus {{
  background-color: var(--ctp-surface2);
  border-color: var(--ctp-overlay0);
  color: var(--ctp-text);
}}
{p} .introjs-nextbutton {{
  background-color: var(--ctp-accent-strong);
  border-color: var(--ctp-accent-hover);
  color: var(--ctp-on-accent);
}}
{p} .introjs-nextbutton:hover,
{p} .introjs-nextbutton:focus {{
  background-color: var(--ctp-accent-hover);
  color: var(--ctp-on-accent);
}}
"""


def header(title: str, description: str) -> str:
    return (
        f"/* {title} for Heroic Games Launcher\n"
        " * Generated by generate-themes.py from the Catppuccin palette.\n"
        " *\n"
        f" * {description}\n"
        " * https://catppuccin.com/palette/\n"
        " */\n"
    )


def fixed_theme(flavor: str, accent: str = DEFAULT_ACCENT) -> str:
    d = derived(flavor, accent)
    cls = f"catppuccin-{flavor}" + (f"-{accent}" if accent != DEFAULT_ACCENT else "")
    name = FLAVORS[flavor]["name"]
    title = f"Catppuccin {name}"
    if accent != DEFAULT_ACCENT:
        title += f" ({accent.capitalize()})"
    prefix = f"body.{cls}"
    desc = (
        f"{name} flavour, {accent.capitalize()} accent. "
        "Fixed light/dark variant; select catppuccin-auto.css to follow the system."
        if d["kind"] == "light"
        else f"{name} flavour, {accent.capitalize()} accent. Fixed dark variant; "
        "select catppuccin-auto.css to follow the system."
    )
    return (
        header(title, desc)
        + f"\n{prefix} {{\n{variables(d)}\n}}\n"
        + component_rules(prefix)
    )


def auto_theme(accent: str = DEFAULT_ACCENT) -> str:
    light = derived("latte", accent)
    dark = derived("mocha", accent)
    suffix = "" if accent == DEFAULT_ACCENT else f"-{accent}"
    prefix = f"body.catppuccin-auto{suffix}"
    title = "Catppuccin Auto"
    if accent != DEFAULT_ACCENT:
        title += f" ({accent.capitalize()})"
    desc = (
        f"Latte (light) / Mocha (dark) with {accent.capitalize()} accent. "
        "Follows prefers-color-scheme live, matching the desktop light/dark mode."
    )
    return (
        header(title, desc)
        + f"\n/* Light: Catppuccin Latte */\n{prefix} {{\n{variables(light)}\n}}\n"
        + "\n/* Dark: Catppuccin Mocha */\n"
        + f"@media (prefers-color-scheme: dark) {{\n  {prefix} {{\n"
        + "\n".join(
            "  " + line if line else "" for line in variables(dark).splitlines()
        )
        + "\n  }\n}\n"
        + component_rules(prefix)
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "outdir",
        nargs="?",
        default=str(Path(__file__).resolve().parent),
        help="directory for generated .css files (default: next to this script)",
    )
    parser.add_argument(
        "--all-accents",
        action="store_true",
        help="also emit fixed themes for every Catppuccin accent",
    )
    args = parser.parse_args()

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)

    files: dict[str, str] = {}
    for flavor in FLAVORS:
        files[f"catppuccin-{flavor}.css"] = fixed_theme(flavor)
    files["catppuccin-auto.css"] = auto_theme()
    if args.all_accents:
        for accent in ACCENTS:
            if accent == DEFAULT_ACCENT:
                continue
            for flavor in FLAVORS:
                files[f"catppuccin-{flavor}-{accent}.css"] = fixed_theme(flavor, accent)
            files[f"catppuccin-auto-{accent}.css"] = auto_theme(accent)

    for name, content in sorted(files.items()):
        dest = outdir / name
        dest.write_text(content, encoding="utf-8")
        print(f"wrote {dest} ({len(content)} bytes)")


if __name__ == "__main__":
    main()
