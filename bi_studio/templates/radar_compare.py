"""Radar comparison: 2 to 4 teams or players on one radar, their photos side by side at the top.

Each entry (team or player) has a name, a color and an optional photo; the photos share the top of the
post in equal columns, with the name and a color bar as the legend. Stats come from the form or a CSV.
"""
from __future__ import annotations

import math
import re

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter

from ..brand import W, H, background, font, logo
from ..fields import Check, Color, Column, CsvImport, Photo, Placement, Row, Table, Template
from ..primitives import as_image, blend_photo, fit_text, num, photo_backdrop, spaced, spaced_len, tagline

MAX_ENTRIES = 4
PALETTE = ["#EBE12A", "#1FA6DC", "#F0503C", "#F59A23"]   # entry 1..4 when no color is given
TOP_H = 600                      # photo area height; the photos fade out between FADE_Y0 and TOP_H
FADE_Y0 = 330
CENTER = (540, 905)              # radar center
R = 262                          # radar outer radius
R0 = 0.18 * R                    # center circle: a stat's minimum sits on its edge
RINGS = 4
RING_COLORS = [(30, 45, 98), (18, 28, 70)]   # alternating bands, outer band first
CENTER_COLOR = (10, 16, 45)
LABEL_R = R + 66                 # stat names (values stay inside R + VALUE_MAX)
VALUE_MAX = 34
SS = 2                           # radar drawn at 2x, then scaled down (smooth edges)
LOWER_IS_BETTER = re.compile(r"conceded|against|lost|error|foul|card|offside", re.I)


# --------------------------------------------------------------------------- inputs
def _entries(entries: list[dict], colors: list | None = None) -> list[dict]:
    """The first 4 entries with a name, each with an RGB color: colors[i] (the form's pickers), else the
    entry's own "color", else the palette."""
    out = []
    colors = colors or []
    for i, e in enumerate([e for e in entries if str(e.get("name", "")).strip()][:MAX_ENTRIES]):
        picked = colors[i] if i < len(colors) else None
        try:
            rgb = ImageColor.getrgb(str(picked or e.get("color") or "").strip())[:3]
        except ValueError:
            rgb = ImageColor.getrgb(PALETTE[i])
        out.append({"name": str(e["name"]).strip(), "rgb": rgb, "line": _readable(rgb)})
    return out


def _color_label(k: int):
    """The color picker's label: the k-th name typed in the table."""
    def label(values: dict) -> str:
        names = [e["name"] for e in _entries(values.get("entries") or [])]
        return names[k - 1] if k <= len(names) else f"Color {k}"
    return label


def _count(values: dict) -> int:
    return max(1, len(_entries(values.get("entries") or [])))


def _scale(row: dict, n: int) -> tuple[float, float]:
    """(low, high) of a stat: the Min / Max cells when filled, else 0 (or the lowest value) to the highest."""
    vals = [v for v in (num(row.get(f"v{i + 1}"), None) for i in range(n)) if v is not None]
    lo = num(row.get("min"), None)
    hi = num(row.get("max"), None)
    lo = lo if lo is not None else min([0.0] + vals)
    hi = hi if hi is not None else max(vals + [lo])
    return (lo, hi) if hi > lo else (lo, lo + 1)


def _fmt(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else f"{v:.2f}".rstrip("0").rstrip(".")


# --------------------------------------------------------------------------- photos (top columns)
def _slot(k: int, n: int) -> tuple[int, int]:
    """x0, x1 of entry k's column (k = 1..n)."""
    return round((k - 1) * W / n), round(k * W / n)


def _slot_placement(k: int, n: int) -> Placement:
    """Entry k's photo covers its column at zoom 1.0, centered."""
    x0, x1 = _slot(k, n)
    return Placement(area=(x1 - x0, TOP_H), anchor=((x0 + x1) / 2, TOP_H / 2))


def _placement(k: int):
    return lambda values: _slot_placement(k, _count(values))


def _guides(k: int):
    """The other columns (pink in the photo editor): photo k only shows in its own column."""
    def guides(values: dict) -> list[tuple[int, int, int, int]]:
        n = _count(values)
        return [(_slot(j, n)[0], 0, _slot(j, n)[1], TOP_H) for j in range(1, n + 1) if j != k]
    return guides


def _fade_mask(size: tuple[int, int]) -> Image.Image:
    y = np.arange(size[1], dtype=np.float32)
    a = np.clip((TOP_H - y) / (TOP_H - FADE_Y0), 0, 1) ** 1.4
    return Image.fromarray(np.repeat((a * 255).astype(np.uint8)[:, None], size[0], axis=1), "L")


def _photos(canvas: Image.Image, photos: list[tuple], n: int):
    """Each entry's photo in its column, fading into the background at the bottom of the photo area."""
    for k, (photo, zoom, x, y) in enumerate(photos[:n], start=1):
        if photo is None:
            continue
        photo = as_image(photo).convert("RGB")
        x0, x1 = _slot(k, n)
        left, top, pw, ph = _slot_placement(k, n).box(photo.width, photo.height, zoom, x, y)
        covers = left <= x0 and top <= 0 and left + pw >= x1 and top + ph >= TOP_H
        col = Image.new("RGB", (x1 - x0, TOP_H)) if covers else photo_backdrop(photo, (x1 - x0, TOP_H))
        col = blend_photo(col, photo, (left - x0, top, pw, ph))
        canvas.paste(col, (x0, 0), _fade_mask(col.size))


def _legend(canvas: Image.Image, entries: list[dict]):
    """A frosted-glass pill under each photo: colored dot + name. The glass blurs and darkens what is behind it."""
    n = len(entries)
    size = {1: 22, 2: 22, 3: 19, 4: 17}[n]
    pill_h, dot = {1: 50, 2: 50, 3: 44, 4: 40}[n], {1: 13, 2: 13, 3: 11, 4: 10}[n]
    pad, gap, cy = 22, 12, 500
    d = ImageDraw.Draw(canvas, "RGBA")   # blend the thin semi-transparent outline
    for k, e in enumerate(entries, start=1):
        x0, x1 = _slot(k, n)
        room = x1 - x0 - 28 - 2 * pad - dot - gap
        text, f = fit_text(d, e["name"].upper(), "Montserrat-Bold.ttf", size, room, sp=1.2, min_size=12)
        tw = spaced_len(d, text, f, 1.2)
        pw = round(2 * pad + dot + gap + tw)
        box = (round((x0 + x1) / 2 - pw / 2), cy - pill_h // 2, round((x0 + x1) / 2 + pw / 2), cy + pill_h // 2)
        mask = Image.new("L", (box[2] - box[0], pill_h), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, pill_h - 1), pill_h // 2, fill=255)
        glass = canvas.crop(box).filter(ImageFilter.GaussianBlur(10))
        glass = Image.alpha_composite(glass, Image.new("RGBA", glass.size, (6, 14, 36, 150)))
        canvas.paste(glass, box[:2], mask)
        d.rounded_rectangle(box, pill_h // 2, outline=(255, 255, 255, 46), width=1)
        dx = box[0] + pad
        d.ellipse((dx, cy - dot / 2, dx + dot, cy + dot / 2), fill=e["line"])
        spaced(d, (dx + dot + gap, cy), text, f, (245, 248, 252), 1.2, anchor="lm")


# --------------------------------------------------------------------------- radar
def _unit(i: int, m: int) -> tuple[float, float]:
    """Direction of axis i of m: the first axis points up, then clockwise."""
    a = -math.pi / 2 + 2 * math.pi * i / m
    return math.cos(a), math.sin(a)


def _radar_layer(stats: list[dict], entries: list[dict]) -> tuple[Image.Image, list[list]]:
    """Rings and filled polygons at SS x size; returns the layer and each entry's points (post pixels)."""
    n, m = len(entries), len(stats)
    size = 2 * R * SS + 8
    c = size / 2
    layer = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for b in range(RINGS):   # outer band first
        r = (R - b * (R - R0) / RINGS) * SS
        d.ellipse((c - r, c - r, c + r, c + r), fill=RING_COLORS[b % 2])
    d.ellipse((c - R0 * SS, c - R0 * SS, c + R0 * SS, c + R0 * SS), fill=CENTER_COLOR)
    for i in range(m):       # faint axis lines
        ux, uy = _unit(i, m)
        d.line((c + ux * R0 * SS, c + uy * R0 * SS, c + ux * R * SS, c + uy * R * SS), fill=(40, 54, 100), width=SS)

    points = []
    for k, e in enumerate(entries, start=1):
        pts = []
        for i, row in enumerate(stats):
            lo, hi = _scale(row, n)
            v = num(row.get(f"v{k}"), None)
            t = 0.0 if v is None else min(1.0, max(0.0, (v - lo) / (hi - lo)))
            if row.get("lower") in (True, "True", "true", 1):
                t = 1 - t
            r = R0 + t * (R - R0)
            ux, uy = _unit(i, m)
            pts.append((CENTER[0] + ux * r, CENTER[1] + uy * r, v, r, i))
        points.append(pts)
    for k, e in enumerate(entries):   # fills, then outlines, then dots: no outline hidden under a fill
        poly = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        xy = [(c + (p[0] - CENTER[0]) * SS, c + (p[1] - CENTER[1]) * SS) for p in points[k]]
        ImageDraw.Draw(poly).polygon(xy, fill=(*e["rgb"], {1: 112, 2: 112, 3: 84}.get(n, 66)))
        layer.alpha_composite(poly)
    for b in range(RINGS + 1):   # ring lines over the fills, so the scale stays visible
        r = (R - b * (R - R0) / RINGS) * SS
        d.ellipse((c - r, c - r, c + r, c + r), outline=(255, 255, 255, 38), width=SS)
    for k, e in enumerate(entries):
        xy = [(c + (p[0] - CENTER[0]) * SS, c + (p[1] - CENTER[1]) * SS) for p in points[k]]
        d.line(xy + xy[:1], fill=(*e["line"], 255), width=3 * SS, joint="curve")
    for k, e in enumerate(entries):
        for p in points[k]:
            px, py = c + (p[0] - CENTER[0]) * SS, c + (p[1] - CENTER[1]) * SS
            rr = 7 * SS
            d.ellipse((px - rr, py - rr, px + rr, py + rr), fill=(*e["line"], 255), outline=(8, 12, 40), width=SS)
    return layer.resize((size // SS, size // SS), Image.LANCZOS), points


def _wrap(d: ImageDraw.ImageDraw, text: str, f, max_w: float) -> list[str]:
    words, lines = text.split(), [""]
    for w in words:
        trial = f"{lines[-1]} {w}".strip()
        if d.textlength(trial, font=f) <= max_w or not lines[-1]:
            lines[-1] = trial
        else:
            lines.append(w)
    if len(lines) > 1 and len(lines[-1]) <= 2:   # no lonely "%" on its own line
        lines[-2:] = [f"{lines[-2]} {lines[-1]}"]
    return lines


def _stat_labels(canvas: Image.Image, stats: list[dict]):
    """Stat names around the radar, turned to follow the circle (upright on the lower half)."""
    m = len(stats)
    size = 24 if m <= 10 else 21 if m <= 13 else 18
    f = font("Montserrat-Regular.ttf", size)
    probe = ImageDraw.Draw(canvas)
    room = min(230, 2 * math.pi * LABEL_R / m - 18)   # arc length between two neighbouring names
    for i, row in enumerate(stats):
        lines = _wrap(probe, str(row.get("stat", "")).strip(), f, room)[:2]
        lh = round(size * 1.18)
        tw = round(max(probe.textlength(s, font=f) for s in lines)) + 8
        img = Image.new("RGBA", (tw, lh * len(lines) + 8), (0, 0, 0, 0))
        di = ImageDraw.Draw(img)
        for j, s in enumerate(lines):
            di.text((tw / 2, 4 + lh * j + lh / 2), s, font=f, fill=(235, 240, 248), anchor="mm")
        deg = 360 * i / m                         # clockwise from the top
        rot = -deg if (deg <= 90 or deg >= 270) else 180 - deg
        img = img.rotate(rot, Image.BICUBIC, expand=True)
        ux, uy = _unit(i, m)
        r = LABEL_R + (lh * (len(lines) - 1)) / 2
        cx, cy = CENTER[0] + ux * r, CENTER[1] + uy * r
        canvas.alpha_composite(img, (round(cx - img.width / 2), round(cy - img.height / 2)))


def _readable(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """The entry color, lightened if it is too dark to read on navy."""
    lum = 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]
    if lum >= 120:
        return rgb
    t = (150 - lum) / (255 - lum)
    return tuple(round(c + (255 - c) * t) for c in rgb)


def _value_labels(canvas: Image.Image, points: list[list], entries: list[dict], m: int,
                  outline: tuple[int, int, int] = (0, 0, 0)):
    """Each entry's value beside its point (on the clockwise side of the axis, so it never covers the dot or
    the stat names); labels on the same axis are pushed apart along it."""
    n = len(entries)
    size = 20 if n <= 2 else 17
    f = font("Montserrat-Bold.ttf", size)
    d = ImageDraw.Draw(canvas)
    th = size + 4
    for i in range(m):
        ux, uy = _unit(i, m)
        px, py = -uy, ux                                    # perpendicular, clockwise side
        labels = []
        for k in range(n):
            x, y, v, r, _ = points[k][i]
            if v is None:
                continue
            text = _fmt(v)
            tw = d.textlength(text, font=f) + 6
            along = abs(ux) * tw + abs(uy) * th             # box size along the axis
            side = abs(px) * tw + abs(py) * th              # box size across it
            labels.append([r, along, side, text, k])
        labels.sort()
        for a, b in zip(labels, labels[1:]):                # keep successive labels apart along the axis
            gap = (a[1] + b[1]) / 2
            if b[0] - a[0] < gap:
                b[0] = a[0] + gap
        over = max([0.0] + [lab[0] + lab[1] / 2 - (R + VALUE_MAX) for lab in labels])
        for r, _, side, text, k in labels:                  # never into the stat names
            r -= over
            off = 9 + side / 2
            x, y = CENTER[0] + ux * r + px * off, CENTER[1] + uy * r + py * off
            d.text((x, y), text, font=f, fill=entries[k]["line"], anchor="mm",
                   stroke_width=3, stroke_fill=outline)


# --------------------------------------------------------------------------- render
def render_radar_compare(
    entries: list[dict],
    stats: list[dict],
    show_values: bool = True,
    value_outline: str | None = "#000000",
    color1: str | None = None, color2: str | None = None, color3: str | None = None, color4: str | None = None,
    photo1=None, photo1_zoom: float = 1.0, photo1_x: int = 0, photo1_y: int = 0,
    photo2=None, photo2_zoom: float = 1.0, photo2_x: int = 0, photo2_y: int = 0,
    photo3=None, photo3_zoom: float = 1.0, photo3_x: int = 0, photo3_y: int = 0,
    photo4=None, photo4_zoom: float = 1.0, photo4_x: int = 0, photo4_y: int = 0,
) -> Image.Image:
    """Radar comparing 2-4 entries.

    entries: [{"name"}], at most 4 used. color1..color4: "#RRGGBB" per entry (None = the entry's own
             "color" key, else the palette: yellow, blue, red, orange).
    stats: [{"stat", "v1".."v4", "min", "max", "lower"}]; v<k> is entry k's value, min/max (optional) fix
           the scale, lower=True when a lower value is better (the axis is flipped).
    value_outline: "#RRGGBB" outline around the values on the radar (default black).
    photo<k>: optional photo of entry k (PIL image / path / file), placed in its column with zoom / x / y.
    """
    ents = _entries(entries, [color1, color2, color3, color4])
    rows = [r for r in stats if str(r.get("stat", "")).strip()]
    canvas = background().convert("RGBA")
    n = max(1, len(ents))
    _photos(canvas, [(photo1, photo1_zoom, photo1_x, photo1_y), (photo2, photo2_zoom, photo2_x, photo2_y),
                     (photo3, photo3_zoom, photo3_x, photo3_y), (photo4, photo4_zoom, photo4_x, photo4_y)], n)

    mark = logo()
    lh = 100
    lw = round(mark.width * lh / mark.height)
    canvas.alpha_composite(mark.resize((lw, lh), Image.LANCZOS), (W // 2 - lw // 2, 26))

    if ents:
        _legend(canvas, ents)
    if ents and len(rows) >= 3:
        layer, points = _radar_layer(rows, ents)
        canvas.alpha_composite(layer, (CENTER[0] - layer.width // 2, CENTER[1] - layer.height // 2))
        _stat_labels(canvas, rows)
        if show_values:
            try:
                outline = ImageColor.getrgb(value_outline or "#000000")[:3]
            except ValueError:
                outline = (0, 0, 0)
            _value_labels(canvas, points, ents, len(rows), outline)
    else:
        d = ImageDraw.Draw(canvas)
        d.text(CENTER, "Add at least 3 stats", font=font("Montserrat-Regular.ttf", 30), fill="white", anchor="mm")
    tagline(canvas, 1312, 26, 2.4)
    return canvas.convert("RGB")


# --------------------------------------------------------------------------- CSV
def _number(cell: str, where: str) -> float | None:
    s = str(cell).strip().replace("%", "").replace(" ", "").replace(" ", "")
    if not s:
        return None
    s = s.replace(",", ".") if s.count(",") == 1 and "." not in s else s.replace(",", "")
    try:
        return float(s)
    except ValueError:
        raise ValueError(f'"{cell}" in {where} is not a number.') from None


def parse_csv(df) -> tuple[dict[str, list[dict]], str | None]:
    """One row per team/player: first column = name, optional "Color" column, every other column = a stat."""
    if df.shape[1] < 2 or df.empty:
        raise ValueError("Expected one row per team/player: a name column, then one column per stat.")
    name_col = df.columns[0]
    color_col = next((c for c in df.columns[1:] if str(c).strip().lower() in ("color", "colour")), None)
    stat_cols = [c for c in df.columns[1:] if c != color_col]
    rows = df[df[name_col].astype(str).str.strip() != ""]
    note = (f"The file has {len(rows)} rows: only the first {MAX_ENTRIES} are used." if len(rows) > MAX_ENTRIES
            else None)
    rows = rows.head(MAX_ENTRIES)
    entries = [{"name": str(r[name_col]).strip()} for _, r in rows.iterrows()]
    colors = {}
    if color_col:
        for k, (_, r) in enumerate(rows.iterrows(), start=1):
            c = str(r[color_col]).strip()
            c = c if c.startswith("#") else f"#{c}"
            try:
                colors[f"color{k}"] = "#%02X%02X%02X" % ImageColor.getrgb(c)[:3]
            except ValueError:
                pass   # an empty or invalid cell keeps the picker's color
    stats = []
    for c in stat_cols:
        row = {"stat": str(c).strip(), "min": None, "max": None, "lower": bool(LOWER_IS_BETTER.search(str(c)))}
        for k, (_, r) in enumerate(rows.iterrows(), start=1):
            row[f"v{k}"] = _number(r[c], f'"{c}" for {r[name_col]}')
        stats.append(row)
    if len(stats) < 3:
        raise ValueError("A radar needs at least 3 stat columns.")
    return {"entries": entries, "stats": stats, **colors}, note


SAMPLE_ENTRIES = [{"name": "RS BERKANE", "color": PALETTE[0]}, {"name": "IR TANGER", "color": PALETTE[1]}]
SAMPLE_STATS = [  # (stat, entry 1, entry 2, lower is better)
    ("Goals scored", 14, 21, False), ("Goals conceded", 9, 4, True), ("Shots per goal", 11.9, 6.0, True),
    ("Ball possession %", 57.0, 58.4, False), ("Pass accuracy %", 82.1, 83.6, False),
    ("Long ball accuracy %", 54.0, 57.8, False), ("Cross accuracy %", 36.5, 27.4, False),
    ("Clean sheets rate", 42.0, 56.0, False), ("Saves per game", 1.7, 2.2, False),
    ("Duels won %", 49.0, 51.4, False), ("Aerial duels won %", 53.0, 52.0, False),
]
SAMPLE_CSV = "\n".join(
    ["Team;Color;" + ";".join(s[0] for s in SAMPLE_STATS)]
    + [f"{e['name']};{e['color']};" + ";".join(_fmt(s[1 + k]) for s in SAMPLE_STATS)
       for k, e in enumerate(SAMPLE_ENTRIES)]) + "\n"


TEMPLATE = Template(
    key="t8",
    name="Radar comparison",
    order=60,
    category="Comparisons",
    description="Compare 2 to 4 teams or players on one radar, with their photos on top.",
    render=render_radar_compare,
    filename=lambda v: "radar_" + "_vs_".join(
        re.sub(r"\W+", "_", e["name"].lower()).strip("_") for e in _entries(v.get("entries") or [])) or "radar",
    fields=[
        CsvImport("csv", "Import from CSV (optional)", parse=parse_csv, sample=SAMPLE_CSV,
                  sample_name="radar_example.csv",
                  help="One row per team/player: the name first, an optional Color column (#RRGGBB), then one "
                       "column per stat. ; or , separated. It fills the two tables below."),
        Table(
            "entries", "Teams / players (up to 4, in this order)",
            columns=[Column("name", "Name")],
            default_rows=[{"name": e["name"]} for e in SAMPLE_ENTRIES], required=["name"], max_rows=MAX_ENTRIES,
        ),
        Row(*[Color(f"color{k}", label=_color_label(k), default=PALETTE[k - 1],
                    visible=(lambda v, k=k: _count(v) >= k)) for k in range(1, MAX_ENTRIES + 1)]),
        Table(
            "stats", "Stats (one row per stat; Value 1 = first team/player above, ...)",
            columns=[Column("stat", "Stat")]
            + [Column(f"v{k}", f"Value {k}", kind="number") for k in range(1, MAX_ENTRIES + 1)]
            + [Column("min", "Min", kind="number", help="Scale start. Empty = 0 (or the lowest value)."),
               Column("max", "Max", kind="number", help="Scale end. Empty = the highest value."),
               Column("lower", "Lower is better", kind="check",
                      help="Tick when a lower value is better (e.g. goals conceded): the axis is flipped.")],
            default_rows=[{"stat": s, "v1": a, "v2": b, "lower": low} for s, a, b, low in SAMPLE_STATS],
            required=["stat"],
        ),
        Row(Check("show_values", "Show the values on the radar", default=True,
                  help="Each value next to its point, in the team/player's color."),
            Color("value_outline", "Outline of the values", default="#000000",
                  help="The contour around each value on the radar.")),
    ] + [
        Photo(f"photo{k}", f"Photo of team/player {k} (optional)", title=f"Photo {k}",
              placement=_placement(k), optional=True, visible=(lambda v, k=k: _count(v) >= k),
              guides=_guides(k), guides_on_preview=False,
              guides_help="Pink = the other columns: this photo only shows in its own column.",
              zoom=(0.5, 3.0, 1.0, 0.01))
        for k in range(1, MAX_ENTRIES + 1)
    ],
)
