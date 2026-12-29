#!/usr/bin/env python3
"""
Generate Tokyo Night (Dark / Light) GitHub Profile README SVGs in English and Spanish
for Eduardo Mango, featuring an ASCII portrait derived from a studio photo.
"""

from collections import deque
import datetime
import math
from pathlib import Path
import sys
from dateutil import relativedelta
from lxml import etree
from PIL import Image, ImageEnhance, ImageFilter, ImageOps

SVG_NS = "http://www.w3.org/2000/svg"
NSMAP = {None: SVG_NS}

SVG_WIDTH = 1020
SVG_HEIGHT = 515
PANEL_X = 395
PANEL_WIDTH = 62
ASCII_X = 15
ASCII_COLS = 38
ASCII_ROWS = 24
START_DATE = datetime.datetime(2022, 3, 1)

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PHOTO = REPO_ROOT / "WhatsApp Image 2026-12-17 at 19.10.51.jpeg"

THEMES = {
    "dark": {
        "bg": "#1a1b26",
        "fg": "#c0caf5",
        "header": "#7aa2f7",
        "key": "#ff9e64",
        "value": "#7dcfff",
        "cc": "#565f89",
        "add": "#9ece6a",
        "del": "#f7768e",
        "ramp": " .:-=+*#%@",
        "gamma": 0.78,
        "invert_clamp": "min",
    },
    "light": {
        "bg": "#e1e2e7",
        "fg": "#343b58",
        "header": "#2e7de9",
        "key": "#b15c00",
        "value": "#007197",
        "cc": "#848cb5",
        "add": "#587539",
        "del": "#f52a65",
        "ramp": "@%#*+=-:. ",
        "gamma": 1.0,
        "invert_clamp": "max",
    },
}

LANG_CONFIG = {
    "en": {
        "contact_header": "- Contact",
        "stats_header": "- GitHub Stats",
        "host": "UTN & Instituto Hilet (Professor) / Independent",
        "kernel": "Backend Software Engineer (Java & Spring Boot)",
        "lang_code_key": ("Languages", "Code"),
        "lang_code_val": "Java, C#, TypeScript, SQL, Python, C",
        "stack_key": ("Stack", "Backend"),
        "stack_val": "Spring Boot, ASP.NET Core, Kafka, REST",
        "arch_key": ("Architecture",),
        "arch_val": "Hexagonal, Layered, Microservices, SOLID",
        "data_key": ("Data", "DevOps"),
        "data_val": "PostgreSQL, Docker, GitHub Actions, Linux",
        "ai_key": ("AI", "Engineering"),
        "ai_val": "Claude Code, Antigravity, Cursor, MCP",
        "spoken_key": ("Languages", "Real"),
        "spoken_val": "Spanish (Native), English (C1)",
        "location_key": "Location",
        "contrib_label": "Contributed",
        "stars_label": "Stars",
        "followers_label": "Followers",
        "loc_prefix": ". Lines of Code on GitHub:",
    },
    "es": {
        "contact_header": "- Contacto",
        "stats_header": "- Estadísticas GitHub",
        "host": "UTN e Instituto Hilet (Docente) / Independiente",
        "kernel": "Ingeniero Backend (Java & Spring Boot)",
        "lang_code_key": ("Lenguajes", "Código"),
        "lang_code_val": "Java, C#, TypeScript, SQL, Python, C",
        "stack_key": ("Stack", "Backend"),
        "stack_val": "Spring Boot, ASP.NET Core, Kafka, REST",
        "arch_key": ("Arquitectura",),
        "arch_val": "Hexagonal, Capas, Microservicios, SOLID",
        "data_key": ("Datos", "DevOps"),
        "data_val": "PostgreSQL, Docker, GitHub Actions, Linux",
        "ai_key": ("Ingeniería", "IA"),
        "ai_val": "Claude Code, Antigravity, Cursor, MCP",
        "spoken_key": ("Idiomas",),
        "spoken_val": "Español (Nativo), Inglés (C1)",
        "location_key": "Ubicación",
        "contrib_label": "Contribuidos",
        "stars_label": "Stars",
        "followers_label": "Seguidores",
        "loc_prefix": ". Líneas de Código:",
    },
}


def make_dots_exact(space: int) -> str:
    if space <= 0:
        return ""
    if space == 1:
        return " "
    if space == 2:
        return "  "
    return " " + ("." * (space - 2)) + " "


def format_uptime(start_date: datetime.datetime, lang: str = "en") -> str:
    diff = relativedelta.relativedelta(datetime.datetime.today(), start_date)
    if lang == "es":
        years_label = "año" if diff.years == 1 else "años"
        months_label = "mes" if diff.months == 1 else "meses"
    else:
        years_label = "year" if diff.years == 1 else "years"
        months_label = "month" if diff.months == 1 else "months"
    return f"{diff.years} {years_label}, {diff.months} {months_label}"


def generate_ascii_grid(photo_path: Path):
    """Segment the studio blue background and build a stylized, symmetric 38x24 portrait grid."""
    im = Image.open(photo_path).convert("RGB")
    w, h = im.size
    im_crop = im.crop((int(w * 0.05), int(h * 0.06), int(w * 0.95), int(h * 0.76)))

    mw, mh = 220, 220
    small = im_crop.resize((mw, mh), Image.Resampling.LANCZOS)
    px = small.load()

    def is_bg_color(r: int, g: int, b: int) -> bool:
        return (b > r + 20) and (r < 30) and (b > 30) and (b < 150)

    mask = [[False] * mw for _ in range(mh)]
    queue = deque()
    for x in range(mw):
        for y in (0, 1):
            if is_bg_color(*px[x, y]):
                mask[y][x] = True
                queue.append((x, y))
    for y in range(int(mh * 0.72)):
        for x in (0, mw - 1):
            if not mask[y][x] and is_bg_color(*px[x, y]):
                mask[y][x] = True
                queue.append((x, y))

    while queue:
        cx, cy = queue.popleft()
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < mw and 0 <= ny < mh and not mask[ny][nx]:
                if is_bg_color(*px[nx, ny]):
                    mask[ny][nx] = True
                    queue.append((nx, ny))

    # Enforce a smooth, symmetric stylized bust/shoulder silhouette
    cx_bust = mw * 0.49
    y_neck = int(mh * 0.65)
    for y in range(y_neck, mh):
        t = max(0.0, (y - y_neck) / (mh - y_neck))
        s = t * t * (3 - 2 * t)
        half_width = mw * (0.17 + 0.30 * (s ** 0.75))
        for x in range(mw):
            if abs(x - cx_bust) <= half_width:
                mask[y][x] = False
            elif y >= int(mh * 0.72):
                mask[y][x] = True

    # Stylize grayscale for clean tonal transitions
    gray = ImageOps.grayscale(small)
    gray = gray.filter(ImageFilter.GaussianBlur(radius=2.3))
    gray = ImageEnhance.Contrast(gray).enhance(1.12)
    gpx = gray.load()
    for y in range(y_neck, mh):
        for x in range(mw):
            if not mask[y][x] and is_bg_color(*px[x, y]):
                gpx[x, y] = 22

    grid = []
    for row in range(ASCII_ROWS):
        y0, y1 = int(row * mh / ASCII_ROWS), int((row + 1) * mh / ASCII_ROWS)
        line = []
        for col in range(ASCII_COLS):
            x0, x1 = int(col * mw / ASCII_COLS), int((col + 1) * mw / ASCII_COLS)
            vals = [
                gpx[xx, yy]
                for yy in range(y0, y1)
                for xx in range(x0, x1)
                if not mask[yy][xx]
            ]
            total = (y1 - y0) * (x1 - x0)
            line.append(None if len(vals) < total * 0.50 else sum(vals) / len(vals))
        grid.append(line)

    # Despeckle rows with <= 2 non-None cells (removes stray pixels at top)
    for r in range(ASCII_ROWS):
        non_none = [c for c in range(ASCII_COLS) if grid[r][c] is not None]
        if len(non_none) <= 2:
            for c in non_none:
                grid[r][c] = None

    # Subtle horizontal 3-tap smoothing on rows 10..15 (mouth/beard zone)
    for r in range(10, 16):
        orig = grid[r][:]
        for c in range(1, ASCII_COLS - 1):
            if orig[c] is not None:
                neigh = [orig[k] for k in (c - 1, c, c + 1) if orig[k] is not None]
                grid[r][c] = sum(neigh) / len(neigh)

    return grid


def render_ascii_lines(grid, theme_name: str) -> list[str]:
    theme = THEMES[theme_name]
    ramp = theme["ramp"]
    gamma = theme["gamma"]
    clamp_mode = theme["invert_clamp"]

    flat = [v for row in grid for v in row if v is not None]
    lo, hi = min(flat), max(flat)
    denom = (hi - lo) + 1e-6
    last_idx = len(ramp) - 1

    lines = []
    for row in grid:
        chars = []
        for v in row:
            if v is None:
                chars.append(" ")
            else:
                norm = (v - lo) / denom
                idx = int((norm ** gamma) * last_idx)
                if clamp_mode == "min":
                    idx = max(1, min(last_idx, idx))
                else:
                    idx = max(0, min(last_idx - 1, idx))
                chars.append(ramp[idx])
        line = "".join(chars)
        assert len(line) == ASCII_COLS, f"ASCII line width mismatch: {len(line)}"
        lines.append(line)
    return lines


def add_tspan(parent, text: str = "", cls: str | None = None,
              x: int | None = None, y: int | None = None,
              elem_id: str | None = None):
    attrs = {}
    if x is not None:
        attrs["x"] = str(x)
    if y is not None:
        attrs["y"] = str(y)
    if cls is not None:
        attrs["class"] = cls
    if elem_id is not None:
        attrs["id"] = elem_id
    el = etree.SubElement(parent, f"{{{SVG_NS}}}tspan", attrs)
    el.text = text
    return el


def append_text(parent, text: str) -> None:
    if len(parent) == 0:
        parent.text = (parent.text or "") + text
    else:
        parent[-1].tail = (parent[-1].tail or "") + text


def append_header_line(panel, y: int, label: str) -> None:
    add_tspan(panel, label, cls="header", x=PANEL_X, y=y)
    dashes_count = PANEL_WIDTH - len(label) - 2 - 3
    if dashes_count < 0:
        raise ValueError(f"Header too long for {PANEL_WIDTH} cols: {label!r}")
    append_text(panel, " -" + ("—" * dashes_count) + "-—-\n")


def append_kv_line(panel, y: int, key_parts: tuple[str, ...], value: str,
                   dots_id: str | None = None, val_id: str | None = None) -> None:
    add_tspan(panel, ". ", cls="cc", x=PANEL_X, y=y)
    key_text_len = 0
    for idx, part in enumerate(key_parts):
        if idx > 0:
            append_text(panel, ".")
            key_text_len += 1
        add_tspan(panel, part, cls="key")
        key_text_len += len(part)
    append_text(panel, ":")
    prefix_len = 2 + key_text_len + 1
    space = PANEL_WIDTH - prefix_len - len(value)
    if space < 1:
        raise ValueError(
            f"Line too wide ({prefix_len + len(value)} > {PANEL_WIDTH}): {key_parts} -> {value!r}"
        )
    add_tspan(panel, make_dots_exact(space), cls="cc", elem_id=dots_id)
    add_tspan(panel, value, cls="value", elem_id=val_id)
    append_text(panel, "\n")


def build_svg(theme_name: str, lang: str, ascii_lines: list[str]) -> etree._ElementTree:
    theme = THEMES[theme_name]
    cfg = LANG_CONFIG[lang]

    svg = etree.Element(
        f"{{{SVG_NS}}}svg",
        nsmap=NSMAP,
        attrib={
            "font-family": "ConsolasFallback,Consolas,monospace",
            "width": f"{SVG_WIDTH}px",
            "height": f"{SVG_HEIGHT}px",
            "font-size": "16px",
        },
    )

    style = etree.SubElement(svg, f"{{{SVG_NS}}}style")
    style.text = (
        "\n@font-face {\n"
        "src: local('Consolas'), local('Consolas Bold');\n"
        "font-family: 'ConsolasFallback';\n"
        "font-display: swap;\n"
        "-webkit-size-adjust: 109%;\n"
        "size-adjust: 109%;\n"
        "}\n"
        f".header {{fill: {theme['header']};}}\n"
        f".key {{fill: {theme['key']};}}\n"
        f".value {{fill: {theme['value']};}}\n"
        f".addColor {{fill: {theme['add']};}}\n"
        f".delColor {{fill: {theme['del']};}}\n"
        f".cc {{fill: {theme['cc']};}}\n"
        "text, tspan {white-space: pre;}\n"
    )

    etree.SubElement(
        svg,
        f"{{{SVG_NS}}}rect",
        attrib={
            "width": f"{SVG_WIDTH}px",
            "height": f"{SVG_HEIGHT}px",
            "fill": theme["bg"],
            "rx": "15",
        },
    )

    ascii_text = etree.SubElement(
        svg,
        f"{{{SVG_NS}}}text",
        attrib={
            "x": str(ASCII_X),
            "y": "30",
            "fill": theme["fg"],
            "class": "ascii",
            "{http://www.w3.org/XML/1998/namespace}space": "preserve",
        },
    )
    ascii_text.text = "\n"
    for i, line in enumerate(ascii_lines):
        y = 30 + i * 20
        ts = add_tspan(ascii_text, line, x=ASCII_X, y=y)
        ts.tail = "\n"

    panel = etree.SubElement(
        svg,
        f"{{{SVG_NS}}}text",
        attrib={
            "x": str(PANEL_X),
            "y": "30",
            "fill": theme["fg"],
            "{http://www.w3.org/XML/1998/namespace}space": "preserve",
        },
    )
    panel.text = "\n"

    # System / Identity section
    append_header_line(panel, 30, "eduardo@mango")
    append_kv_line(panel, 50, ("OS",), "Linux (Bazzite, Arch)")
    append_kv_line(
        panel, 70, ("Uptime",), format_uptime(START_DATE, lang),
        dots_id="age_data_dots", val_id="age_data",
    )
    append_kv_line(panel, 90, ("Host",), cfg["host"])
    append_kv_line(panel, 110, ("Kernel",), cfg["kernel"])
    append_kv_line(panel, 130, ("IDE",), "JetBrains Suite, VSCode, Antigravity")

    # Blank spacer line
    spacer = add_tspan(panel, ". ", cls="cc", x=PANEL_X, y=150)
    spacer.tail = "\n"

    # Tech stack section
    append_kv_line(panel, 170, cfg["lang_code_key"], cfg["lang_code_val"])
    append_kv_line(panel, 190, cfg["stack_key"], cfg["stack_val"])
    append_kv_line(panel, 210, cfg["arch_key"], cfg["arch_val"])
    append_kv_line(panel, 230, cfg["data_key"], cfg["data_val"])
    append_kv_line(panel, 250, cfg["ai_key"], cfg["ai_val"])
    append_kv_line(panel, 270, cfg["spoken_key"], cfg["spoken_val"])

    # Contact section
    append_header_line(panel, 310, cfg["contact_header"])
    append_kv_line(panel, 330, ("Email",), "eduardomango08@gmail.com")
    append_kv_line(panel, 350, ("LinkedIn",), "eduardo-mango")
    append_kv_line(panel, 370, ("Portfolio",), "eduardomango.com.ar")
    append_kv_line(panel, 390, (cfg["location_key"],), "Mar del Plata, Argentina")

    # GitHub Stats section (initialized to 0; populated by today.py)
    append_header_line(panel, 430, cfg["stats_header"])

    # y=450: Repos & Stars
    repo_str = "0"
    contrib_str = "0"
    star_str = "0"
    repo_prefix = ". Repos:"
    mid_repo = f" {{{cfg['contrib_label']}: "
    end_repo = f"}} | {cfg['stars_label']}:"
    repo_space = max(3, 8 - len(repo_str))
    star_space = PANEL_WIDTH - (
        len(repo_prefix) + repo_space + len(repo_str)
        + len(mid_repo) + len(contrib_str) + len(end_repo) + len(star_str)
    )
    add_tspan(panel, ". ", cls="cc", x=PANEL_X, y=450)
    add_tspan(panel, "Repos", cls="key")
    append_text(panel, ":")
    add_tspan(panel, make_dots_exact(repo_space), cls="cc", elem_id="repo_data_dots")
    add_tspan(panel, repo_str, cls="value", elem_id="repo_data")
    append_text(panel, " {")
    add_tspan(panel, cfg["contrib_label"], cls="key")
    append_text(panel, ": ")
    add_tspan(panel, contrib_str, cls="value", elem_id="contrib_data")
    append_text(panel, "} | ")
    add_tspan(panel, cfg["stars_label"], cls="key")
    append_text(panel, ":")
    add_tspan(panel, make_dots_exact(star_space), cls="cc", elem_id="star_data_dots")
    add_tspan(panel, star_str, cls="value", elem_id="star_data")
    append_text(panel, "\n")

    # y=470: Commits & Followers
    commit_str = "0"
    follower_str = "0"
    commit_prefix = ". Commits:"
    mid_commit = f" | {cfg['followers_label']}:"
    commit_space = max(3, 34 - len(commit_prefix) - len(commit_str))
    follower_space = PANEL_WIDTH - (
        len(commit_prefix) + commit_space + len(commit_str)
        + len(mid_commit) + len(follower_str)
    )
    add_tspan(panel, ". ", cls="cc", x=PANEL_X, y=470)
    add_tspan(panel, "Commits", cls="key")
    append_text(panel, ":")
    add_tspan(panel, make_dots_exact(commit_space), cls="cc", elem_id="commit_data_dots")
    add_tspan(panel, commit_str, cls="value", elem_id="commit_data")
    append_text(panel, " | ")
    add_tspan(panel, cfg["followers_label"], cls="key")
    append_text(panel, ":")
    add_tspan(panel, make_dots_exact(follower_space), cls="cc", elem_id="follower_data_dots")
    add_tspan(panel, follower_str, cls="value", elem_id="follower_data")
    append_text(panel, "\n")

    # y=490: Lines of Code
    loc_total = "0"
    loc_add = "0"
    loc_del = "0"
    loc_prefix = cfg["loc_prefix"]
    loc_label = loc_prefix[2:-1]  # strip leading ". " and trailing ":"
    loc_space = PANEL_WIDTH - (len(loc_prefix) + len(loc_total) + 3 + len(loc_add) + 4 + len(loc_del) + 4)
    add_tspan(panel, ". ", cls="cc", x=PANEL_X, y=490)
    add_tspan(panel, loc_label, cls="key")
    append_text(panel, ":")
    add_tspan(panel, make_dots_exact(loc_space), cls="cc", elem_id="loc_data_dots")
    add_tspan(panel, loc_total, cls="value", elem_id="loc_data")
    append_text(panel, " ( ")
    add_tspan(panel, loc_add, cls="addColor", elem_id="loc_add")
    add_tspan(panel, "++", cls="addColor")
    append_text(panel, ", ")
    add_tspan(panel, loc_del, cls="delColor", elem_id="loc_del")
    add_tspan(panel, "--", cls="delColor")
    append_text(panel, " )\n")

    return etree.ElementTree(svg)


def main():
    photo_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_PHOTO
    if not photo_path.exists():
        raise FileNotFoundError(f"Portrait image not found: {photo_path}")

    grid = generate_ascii_grid(photo_path)
    ascii_by_theme = {
        "dark": render_ascii_lines(grid, "dark"),
        "light": render_ascii_lines(grid, "light"),
    }

    outputs = [
        ("dark", "en", REPO_ROOT / "dark_mode.svg"),
        ("light", "en", REPO_ROOT / "light_mode.svg"),
        ("dark", "es", REPO_ROOT / "dark_mode_es.svg"),
        ("light", "es", REPO_ROOT / "light_mode_es.svg"),
    ]
    for theme_name, lang, out_path in outputs:
        tree = build_svg(theme_name, lang, ascii_by_theme[theme_name])
        tree.write(
            str(out_path),
            encoding="utf-8",
            xml_declaration=True,
            pretty_print=False,
        )
        print(f"Generated {out_path.name}")


if __name__ == "__main__":
    main()
