"""
VeloClick — Material 3 Expressive + Liquid Glass Theme Engine.
Supports:
- 6 Material You tonal palettes (Dark, AMOLED, Light)
- Liquid Glass translucency & specular highlights (works with Hyprland/KDE/Picom blur)
- Tactile press/hover/checked animations & soft elevation shadows
- Grouped M3E list tiles (22px outer / 6px inner corners, 3px gap)
"""

PALETTES = {
    "slate": {
        "name": "Синий",
        "swatch": "#A8C7FA",
        "dark": {
            "surface": (16, 19, 24),
            "surface_low": (25, 29, 36),
            "surface_high": (36, 41, 51),
            "on_surface": "#E3E6EE",
            "on_surface_var": "#9AA0AE",
            "primary": "#A8C7FA",
            "on_primary": "#062E6F",
            "primary_hover": "#BDD5FC",
            "secondary_container": (40, 56, 82),
            "on_secondary_container": "#D6E4FF",
            "armed_bg": (27, 37, 54),
            "active_bg": (22, 43, 31),
            "active_dot": "#81C995",
            "stop_bg": "#3E2022",
            "stop_fg": "#FFB4AB",
            "stop_hover": "#4E292B",
        },
        "light": {
            "surface": (243, 245, 251),
            "surface_low": (255, 255, 255),
            "surface_high": (232, 236, 245),
            "on_surface": "#191C20",
            "on_surface_var": "#5A5F6B",
            "primary": "#38609E",
            "on_primary": "#FFFFFF",
            "primary_hover": "#2D528C",
            "secondary_container": (216, 229, 253),
            "on_secondary_container": "#0D3263",
            "armed_bg": (228, 238, 255),
            "active_bg": (220, 243, 226),
            "active_dot": "#25733E",
            "stop_bg": "#FFDAD6",
            "stop_fg": "#690005",
            "stop_hover": "#F8C8C3",
        },
    },
    "sage": {
        "name": "Шалфей",
        "swatch": "#A6D3A0",
        "dark": {
            "surface": (16, 20, 16),
            "surface_low": (24, 29, 24),
            "surface_high": (35, 42, 35),
            "on_surface": "#E1E5DF",
            "on_surface_var": "#98A496",
            "primary": "#A6D3A0",
            "on_primary": "#103814",
            "primary_hover": "#B9E0B4",
            "secondary_container": (37, 59, 39),
            "on_secondary_container": "#D0EBC9",
            "armed_bg": (25, 41, 27),
            "active_bg": (29, 54, 32),
            "active_dot": "#A6D3A0",
            "stop_bg": "#3E2022",
            "stop_fg": "#FFB4AB",
            "stop_hover": "#4E292B",
        },
        "light": {
            "surface": (242, 247, 241),
            "surface_low": (255, 255, 255),
            "surface_high": (229, 237, 227),
            "on_surface": "#181D18",
            "on_surface_var": "#566155",
            "primary": "#356838",
            "on_primary": "#FFFFFF",
            "primary_hover": "#2A572D",
            "secondary_container": (212, 238, 208),
            "on_secondary_container": "#123815",
            "armed_bg": (224, 244, 221),
            "active_bg": (203, 238, 198),
            "active_dot": "#2A6B30",
            "stop_bg": "#FFDAD6",
            "stop_fg": "#690005",
            "stop_hover": "#F8C8C3",
        },
    },
    "terracotta": {
        "name": "Терракота",
        "swatch": "#F4B49A",
        "dark": {
            "surface": (21, 17, 16),
            "surface_low": (31, 26, 23),
            "surface_high": (43, 36, 32),
            "on_surface": "#EBE1DD",
            "on_surface_var": "#AD9E97",
            "primary": "#F4B49A",
            "on_primary": "#4C1F0E",
            "primary_hover": "#F8C6B1",
            "secondary_container": (69, 43, 33),
            "on_secondary_container": "#FFDBCD",
            "armed_bg": (41, 30, 25),
            "active_bg": (22, 43, 31),
            "active_dot": "#81C995",
            "stop_bg": "#3E2022",
            "stop_fg": "#FFB4AB",
            "stop_hover": "#4E292B",
        },
        "light": {
            "surface": (250, 244, 241),
            "surface_low": (255, 255, 255),
            "surface_high": (240, 229, 224),
            "on_surface": "#221A17",
            "on_surface_var": "#695A54",
            "primary": "#8D4B33",
            "on_primary": "#FFFFFF",
            "primary_hover": "#783E28",
            "secondary_container": (252, 224, 213),
            "on_secondary_container": "#3A1608",
            "armed_bg": (253, 232, 223),
            "active_bg": (220, 243, 226),
            "active_dot": "#25733E",
            "stop_bg": "#FFDAD6",
            "stop_fg": "#690005",
            "stop_hover": "#F8C8C3",
        },
    },
    "amber": {
        "name": "Песок",
        "swatch": "#E6C47A",
        "dark": {
            "surface": (20, 18, 14),
            "surface_low": (30, 27, 20),
            "surface_high": (42, 37, 28),
            "on_surface": "#EAE3D5",
            "on_surface_var": "#ACA493",
            "primary": "#E6C47A",
            "on_primary": "#3D2E00",
            "primary_hover": "#F0D495",
            "secondary_container": (62, 51, 26),
            "on_secondary_container": "#FBE1A6",
            "armed_bg": (40, 34, 21),
            "active_bg": (22, 43, 31),
            "active_dot": "#81C995",
            "stop_bg": "#3E2022",
            "stop_fg": "#FFB4AB",
            "stop_hover": "#4E292B",
        },
        "light": {
            "surface": (249, 245, 234),
            "surface_low": (255, 255, 255),
            "surface_high": (239, 232, 216),
            "on_surface": "#1E1B13",
            "on_surface_var": "#655E4E",
            "primary": "#745B18",
            "on_primary": "#FFFFFF",
            "primary_hover": "#604A10",
            "secondary_container": (249, 228, 176),
            "on_secondary_container": "#2A1F00",
            "armed_bg": (250, 240, 212),
            "active_bg": (220, 243, 226),
            "active_dot": "#25733E",
            "stop_bg": "#FFDAD6",
            "stop_fg": "#690005",
            "stop_hover": "#F8C8C3",
        },
    },
    "lavender": {
        "name": "Лаванда",
        "swatch": "#C9BFFF",
        "dark": {
            "surface": (19, 18, 24),
            "surface_low": (28, 27, 35),
            "surface_high": (40, 38, 50),
            "on_surface": "#E6E2EE",
            "on_surface_var": "#A39FB2",
            "primary": "#C9BFFF",
            "on_primary": "#2E2163",
            "primary_hover": "#D8D0FF",
            "secondary_container": (52, 46, 78),
            "on_secondary_container": "#E7E0FF",
            "armed_bg": (34, 31, 51),
            "active_bg": (22, 43, 31),
            "active_dot": "#81C995",
            "stop_bg": "#3E2022",
            "stop_fg": "#FFB4AB",
            "stop_hover": "#4E292B",
        },
        "light": {
            "surface": (247, 244, 252),
            "surface_low": (255, 255, 255),
            "surface_high": (236, 230, 245),
            "on_surface": "#1C1B20",
            "on_surface_var": "#605C6B",
            "primary": "#5B4E96",
            "on_primary": "#FFFFFF",
            "primary_hover": "#4B3F80",
            "secondary_container": (231, 224, 254),
            "on_secondary_container": "#1E1349",
            "armed_bg": (239, 234, 255),
            "active_bg": (220, 243, 226),
            "active_dot": "#25733E",
            "stop_bg": "#FFDAD6",
            "stop_fg": "#690005",
            "stop_hover": "#F8C8C3",
        },
    },
    "mono": {
        "name": "Графит",
        "swatch": "#D4D4D8",
        "dark": {
            "surface": (17, 17, 19),
            "surface_low": (26, 26, 29),
            "surface_high": (39, 39, 43),
            "on_surface": "#ECECF0",
            "on_surface_var": "#9B9BA6",
            "primary": "#E4E4E7",
            "on_primary": "#18181B",
            "primary_hover": "#F4F4F5",
            "secondary_container": (49, 49, 55),
            "on_secondary_container": "#F4F4F5",
            "armed_bg": (32, 32, 37),
            "active_bg": (22, 41, 30),
            "active_dot": "#81C995",
            "stop_bg": "#3E2022",
            "stop_fg": "#FFB4AB",
            "stop_hover": "#4E292B",
        },
        "light": {
            "surface": (243, 243, 245),
            "surface_low": (255, 255, 255),
            "surface_high": (231, 231, 236),
            "on_surface": "#18181B",
            "on_surface_var": "#60606B",
            "primary": "#27272A",
            "on_primary": "#FFFFFF",
            "primary_hover": "#3F3F46",
            "secondary_container": (226, 226, 231),
            "on_secondary_container": "#18181B",
            "armed_bg": (234, 234, 239),
            "active_bg": (220, 243, 226),
            "active_dot": "#25733E",
            "stop_bg": "#FFDAD6",
            "stop_fg": "#690005",
            "stop_hover": "#F8C8C3",
        },
    },
}

DENSITY_MAP = {
    "compact": {"item_v": 9, "item_h": 14, "btn_v": 5, "pill_v": 10},
    "normal": {"item_v": 12, "item_h": 16, "btn_v": 7, "pill_v": 13},
    "comfortable": {"item_v": 15, "item_h": 18, "btn_v": 9, "pill_v": 15},
}


def rgba(rgb: tuple[int, int, int], alpha: float) -> str:
    return f"rgba({rgb[0]}, {rgb[1]}, {rgb[2]}, {alpha:.3f})"


def get_pill_colors(
    palette_key: str = "slate",
    theme_mode: str = "dark",
    opacity: float = 1.0,
    glass_mode: bool = False,
) -> dict:
    """Return normalized RGBA tuples for Cairo Liquid Glass sliding pill indicator."""
    pal = PALETTES.get(palette_key, PALETTES["slate"])
    base_mode = "light" if theme_mode == "light" else "dark"
    c = pal[base_mode]
    sr, sg, sb = c["secondary_container"]
    alpha = min(1.0, max(0.55, float(opacity)) * (0.86 if glass_mode else 1.0))
    if base_mode == "light":
        rim = (1.0, 1.0, 1.0, 0.85 if glass_mode else 0.55)
        shadow = (0.0, 0.0, 0.0, 0.12 if glass_mode else 0.08)
    else:
        rim = (1.0, 1.0, 1.0, 0.22 if glass_mode else 0.11)
        shadow = (0.0, 0.0, 0.0, 0.36 if glass_mode else 0.24)
    return {
        "fill": (sr / 255.0, sg / 255.0, sb / 255.0, alpha),
        "rim": rim,
        "shadow": shadow,
        "glass": glass_mode,
    }


def build_css(
    palette_key: str = "slate",
    theme_mode: str = "dark",
    scale: float = 1.0,
    radius: int = 22,
    density: str = "normal",
    opacity: float = 1.0,
    glass_mode: bool = False,
) -> str:
    pal = PALETTES.get(palette_key, PALETTES["slate"])
    base_mode = "light" if theme_mode == "light" else "dark"
    c = dict(pal[base_mode])

    if theme_mode == "amoled":
        c["surface"] = (0, 0, 0)
        c["surface_low"] = (17, 18, 22)
        c["surface_high"] = (29, 31, 37)
        c["armed_bg"] = (19, 26, 38)
        c["active_bg"] = (14, 32, 22)

    d = DENSITY_MAP.get(density, DENSITY_MAP["normal"])
    s = max(0.80, min(1.30, float(scale)))
    op = max(0.55, min(1.0, float(opacity)))

    # When glass_mode is enabled, soften tile alpha and add specular rim + depth shadows
    win_alpha = op * (0.86 if glass_mode else 1.0)
    tile_alpha = min(1.0, op * (0.72 if glass_mode else 1.0))
    high_alpha = min(1.0, op * (0.78 if glass_mode else 1.0))
    pill_alpha = min(1.0, op * (0.88 if glass_mode else 1.0))

    bg_surface = rgba(c["surface"], win_alpha)
    bg_low = rgba(c["surface_low"], tile_alpha)
    bg_high = rgba(c["surface_high"], high_alpha)
    bg_sec = rgba(c["secondary_container"], pill_alpha)
    bg_armed = rgba(c["armed_bg"], tile_alpha)
    bg_active = rgba(c["active_bg"], tile_alpha)

    if base_mode == "light":
        hover_overlay = "rgba(0, 0, 0, 0.05)"
        glass_border = "1px solid rgba(255, 255, 255, 0.72)" if glass_mode else "1px solid transparent"
        glass_shadow = "inset 0 1px 0 rgba(255, 255, 255, 0.9)" if glass_mode else "none"
        checked_shadow = "0 2px 6px rgba(0, 0, 0, 0.09), inset 0 1px 0 rgba(255, 255, 255, 0.75)"
        press_shadow = "0 1px 2px rgba(0, 0, 0, 0.12)"
    else:
        hover_overlay = "rgba(255, 255, 255, 0.07)"
        glass_border = "1px solid rgba(255, 255, 255, 0.09)" if glass_mode else "1px solid transparent"
        glass_shadow = "inset 0 1px 0 rgba(255, 255, 255, 0.10)" if glass_mode else "none"
        checked_shadow = "0 2px 6px rgba(0, 0, 0, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.14)"
        press_shadow = "0 1px 3px rgba(0, 0, 0, 0.35)"

    def px(val: float) -> int:
        return max(1, int(round(val * s)))

    r_outer = px(radius)
    r_inner = px(max(4, min(8, radius // 3)))
    r_spin = px(14)

    return f"""
window, .md3-window {{
    background-color: {bg_surface};
    color: {c['on_surface']};
    font-family: "Google Sans", "Adwaita Sans", sans-serif;
    font-size: {px(13.5)}px;
}}

headerbar.md3-header {{
    background-color: transparent;
    border-bottom: none;
    box-shadow: none;
    min-height: {px(48)}px;
    padding-left: {px(6)}px;
    padding-right: {px(6)}px;
}}

.md3-title {{
    font-size: {px(17)}px;
    font-weight: 600;
    color: {c['on_surface']};
    letter-spacing: -0.015em;
}}

.md3-icon-btn {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    border-radius: 999px;
    color: {c['on_surface_var']};
    min-width: {px(36)}px;
    min-height: {px(36)}px;
    padding: {px(4)}px;
    transition: all 170ms cubic-bezier(0.2, 0, 0, 1);
}}

.md3-icon-btn:hover {{
    background-color: {hover_overlay};
    color: {c['on_surface']};
}}

.md3-icon-btn:active {{
    transform: scale(0.92);
}}

/* Expressive Hero Status Card */
.md3-status-bar {{
    background-color: {bg_low};
    border: {glass_border};
    box-shadow: {glass_shadow};
    border-radius: {px(min(28, radius + 4))}px;
    padding: {px(d['item_v'] + 2)}px {px(d['item_h'] + 2)}px;
    transition: background-color 240ms cubic-bezier(0.2, 0, 0, 1), box-shadow 200ms ease;
}}

.md3-status-bar.armed {{
    background-color: {bg_armed};
}}

.md3-status-bar.active {{
    background-color: {bg_active};
}}

.md3-dot {{
    min-width: {px(10)}px;
    min-height: {px(10)}px;
    border-radius: 999px;
    background-color: {c['on_surface_var']};
}}

.md3-dot.armed {{
    background-color: {c['primary']};
}}

.md3-dot.active {{
    background-color: {c['active_dot']};
}}

.md3-status-title {{
    font-size: {px(15)}px;
    font-weight: 600;
    color: {c['on_surface']};
}}

.md3-status-sub {{
    font-size: {px(12)}px;
    color: {c['on_surface_var']};
}}

.md3-mono {{
    font-family: "JetBrains Mono", "Adwaita Mono", monospace;
    font-feature-settings: "tnum";
}}

.md3-counter {{
    font-family: "JetBrains Mono", "Adwaita Mono", monospace;
    font-feature-settings: "tnum";
    font-size: {px(20)}px;
    font-weight: 600;
    color: {c['on_surface']};
}}

/* Group heading */
.md3-group-title {{
    font-size: {px(12.5)}px;
    font-weight: 500;
    color: {c['on_surface_var']};
    margin-left: {px(12)}px;
    margin-top: {px(6)}px;
    margin-bottom: {px(4)}px;
}}

/* Material 3 Expressive Grouped List Tiles */
.m3e-item {{
    background-color: {bg_low};
    border: {glass_border};
    box-shadow: {glass_shadow};
    border-radius: {r_inner}px;
    padding: {px(d['item_v'])}px {px(d['item_h'])}px;
    transition: background-color 180ms cubic-bezier(0.2, 0, 0, 1);
}}

.m3e-item.first {{
    border-top-left-radius: {r_outer}px;
    border-top-right-radius: {r_outer}px;
    border-bottom-left-radius: {r_inner}px;
    border-bottom-right-radius: {r_inner}px;
}}

.m3e-item.last {{
    border-top-left-radius: {r_inner}px;
    border-top-right-radius: {r_inner}px;
    border-bottom-left-radius: {r_outer}px;
    border-bottom-right-radius: {r_outer}px;
}}

.m3e-item.single {{
    border-radius: {r_outer}px;
}}

.md3-field-label {{
    font-size: {px(13.5)}px;
    font-weight: 500;
    color: {c['on_surface']};
}}

.md3-field-hint {{
    font-size: {px(11.5)}px;
    color: {c['on_surface_var']};
}}

.md3-cps-badge {{
    font-family: "JetBrains Mono", "Adwaita Mono", monospace;
    font-size: {px(12)}px;
    font-weight: 600;
    color: {c['on_secondary_container']};
    background-color: {bg_sec};
    border-radius: 999px;
    padding: {px(4)}px {px(11)}px;
}}

/* GPU-accelerated Liquid Glass sliding pill indicator */
.m3e-pill-indicator {{
    background-color: {bg_sec};
    border: {glass_border};
    box-shadow: {checked_shadow};
    border-radius: 999px;
}}

/* M3E + Liquid Glass Segmented Control */
.md3-segmented {{
    background-color: {bg_high};
    border: {glass_border};
    border-radius: 999px;
    padding: 3px;
}}

.md3-segmented button {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    border-radius: 999px;
    color: {c['on_surface_var']};
    font-size: {px(12.5)}px;
    font-weight: 500;
    padding: {px(d['btn_v'])}px {px(10)}px;
    min-height: {px(30)}px;
    transition: all 190ms cubic-bezier(0.2, 0, 0, 1);
}}

.md3-segmented button:hover {{
    color: {c['on_surface']};
    background-color: {hover_overlay};
}}

.md3-segmented button:active {{
    transform: scale(0.96);
}}

.md3-segmented button:checked {{
    background-color: transparent;
    color: {c['on_secondary_container']};
    font-weight: 600;
    box-shadow: none;
}}

/* M3E + Liquid Glass Top Navigation Pills */
.md3-tabs {{
    background-color: {bg_low};
    border: {glass_border};
    box-shadow: {glass_shadow};
    border-radius: 999px;
    padding: 4px;
}}

.md3-tabs button {{
    background-color: transparent;
    background-image: none;
    border: none;
    box-shadow: none;
    border-radius: 999px;
    color: {c['on_surface_var']};
    font-size: {px(13.5)}px;
    font-weight: 500;
    padding: {px(7)}px {px(12)}px;
    min-height: {px(34)}px;
    transition: all 200ms cubic-bezier(0.2, 0, 0, 1);
}}

.md3-tabs button:hover {{
    color: {c['on_surface']};
    background-color: {hover_overlay};
}}

.md3-tabs button:active {{
    transform: scale(0.96);
}}

.md3-tabs button:checked {{
    background-color: transparent;
    color: {c['on_secondary_container']};
    font-weight: 600;
    box-shadow: none;
}}

/* M3E Pill Chips */
.md3-chip {{
    background-color: {bg_high};
    background-image: none;
    border: {glass_border};
    box-shadow: none;
    border-radius: 999px;
    color: {c['on_surface_var']};
    font-size: {px(12)}px;
    font-weight: 500;
    padding: {px(5)}px {px(12)}px;
    min-height: {px(28)}px;
    transition: all 170ms cubic-bezier(0.2, 0, 0, 1);
}}

.md3-chip:hover {{
    background-color: {bg_sec};
    color: {c['on_secondary_container']};
    box-shadow: {checked_shadow};
}}

.md3-chip:active {{
    transform: scale(0.95);
    box-shadow: {press_shadow};
}}

.md3-chip.active-chip {{
    background-color: {bg_sec};
    color: {c['on_secondary_container']};
    font-weight: 600;
    box-shadow: {checked_shadow};
}}

/* M3E Tonal Pill Button */
.md3-tonal-btn {{
    background-color: {bg_sec};
    background-image: none;
    border: {glass_border};
    box-shadow: {checked_shadow};
    border-radius: 999px;
    color: {c['on_secondary_container']};
    font-size: {px(12.5)}px;
    font-weight: 600;
    padding: {px(7)}px {px(14)}px;
    min-height: {px(34)}px;
    transition: all 170ms cubic-bezier(0.2, 0, 0, 1);
}}

.md3-tonal-btn:hover {{
    opacity: 0.94;
}}

.md3-tonal-btn:active {{
    transform: scale(0.96);
    box-shadow: {press_shadow};
}}

.md3-tonal-btn.capturing {{
    background-color: #4A3818;
    color: #FFE082;
}}

/* M3E Primary Action Capsule */
.md3-primary-btn {{
    background-color: {c['primary']};
    background-image: none;
    border: none;
    box-shadow: {checked_shadow};
    border-radius: 999px;
    color: {c['on_primary']};
    font-size: {px(14.5)}px;
    font-weight: 600;
    padding: {px(d['pill_v'])}px {px(20)}px;
    min-height: {px(46)}px;
    transition: all 190ms cubic-bezier(0.2, 0, 0, 1);
}}

.md3-primary-btn:hover {{
    background-color: {c['primary_hover']};
}}

.md3-primary-btn:active {{
    transform: scale(0.98);
    box-shadow: {press_shadow};
}}

.md3-primary-btn.stop {{
    background-color: {c['stop_bg']};
    color: {c['stop_fg']};
}}

.md3-primary-btn.stop:hover {{
    background-color: {c['stop_hover']};
}}

/* Soft SpinButton */
spinbutton.md3-spin {{
    background-color: {bg_high};
    border: 1px solid transparent;
    border-radius: {r_spin}px;
    color: {c['on_surface']};
    font-family: "JetBrains Mono", "Adwaita Mono", monospace;
    font-size: {px(13)}px;
    min-height: {px(36)}px;
    transition: border-color 160ms ease;
}}

spinbutton.md3-spin:focus-within {{
    border-color: {c['primary']};
}}

spinbutton.md3-spin text {{
    background: transparent;
    color: {c['on_surface']};
}}

spinbutton.md3-spin button {{
    background: transparent;
    border: none;
    box-shadow: none;
    color: {c['on_surface_var']};
}}

spinbutton.md3-spin button:hover {{
    background-color: {hover_overlay};
    color: {c['on_surface']};
}}

/* Soft Entry */
entry.md3-entry {{
    background-color: {bg_high};
    border: 1px solid transparent;
    border-radius: {r_spin}px;
    color: {c['on_surface']};
    padding: {px(6)}px {px(12)}px;
    min-height: {px(38)}px;
    transition: border-color 160ms ease;
}}

entry.md3-entry:focus {{
    border-color: {c['primary']};
}}

/* Macro step row */
.md3-step-row {{
    background-color: {bg_high};
    border-radius: {px(12)}px;
    padding: {px(6)}px {px(12)}px;
}}

/* M3E Switch */
switch.md3-switch {{
    background-color: {bg_high};
    border-radius: 999px;
}}

switch.md3-switch:checked {{
    background-color: {c['primary']};
}}

switch.md3-switch slider {{
    background-color: {c['on_surface_var']};
    border-radius: 999px;
}}

switch.md3-switch:checked slider {{
    background-color: {c['on_primary']};
}}

/* Color Swatches */
.md3-swatch {{
    min-width: {px(36)}px;
    min-height: {px(36)}px;
    border-radius: 999px;
    border: 2px solid transparent;
    padding: 0;
    box-shadow: {press_shadow};
    transition: transform 160ms cubic-bezier(0.2, 0, 0, 1);
}}

.md3-swatch:active {{
    transform: scale(0.90);
}}

.md3-swatch.selected {{
    border: 3px solid {c['on_surface']};
    box-shadow: {checked_shadow};
}}
"""
