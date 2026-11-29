"""BI Studio: Streamlit page that generates Botola Insights Instagram posts.

    from bi_studio.page import bi_studio_page
    bi_studio_page()

The page opens on a catalog: templates grouped by category, each card with a thumbnail rendered
from the template's defaults. Choosing one opens its editor (form on the left, preview on the
right); only that template runs, so adding templates doesn't slow the page down. Each form is
built from the template's declared fields, so templates contain no Streamlit code.

Finished posts are cached by their inputs: only a post whose inputs changed is rendered again.
"""
from __future__ import annotations

import base64
import glob
import hashlib
import inspect
import io
import json
import os
import zipfile

import pandas as pd
import streamlit as st
from PIL import Image, ImageOps

from .brand import Competition, background, competition, load_competitions, load_teams
from .fields import Check, Color, CsvImport, Data, Photo, Photos, Row, Table, Team, Template, Text
from .photo_editor import photo_editor
from .primitives import guides, rotated_image, rotated_placement
from .templates import load_templates_with_errors

MAX_PHOTO_SIDE = 3600   # enough for zoom 2.5 on a full-height photo; bigger uploads are shrunk
EDITOR_PHOTO_SIDE = 1000
BATCH_PHOTO_SIDE = 1600   # Photos fields: enough for a 1080-wide post, small enough to keep 20 in memory
BATCH_JPEG_QUALITY = 92
PHOTO_TYPES = ["png", "jpg", "jpeg", "jfif", "pjpeg", "pjp", "webp"]   # jfif / pjpeg / pjp are JPEGs too
PREVIEW_WIDTH = 900
THUMB_WIDTH = 360
CATALOG_KEY = "bi_template"   # session key of the template being edited (None = catalog)
SAMPLE_PHOTO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "samples", "ganvoula.jpg")


def _wide(fn, *args, **kwargs):
    """Call a Streamlit element full-width on both new (width="stretch") and older versions."""
    params = inspect.signature(fn).parameters
    width = params.get("width")
    if width is not None and isinstance(width.default, str):  # new API: width="stretch" / "content"
        return fn(*args, width="stretch", **kwargs)
    if "use_container_width" in params:
        return fn(*args, use_container_width=True, **kwargs)
    if "use_column_width" in params:  # older st.image
        return fn(*args, use_column_width=True, **kwargs)
    return fn(*args, **kwargs)


def _jpeg(img: Image.Image, width: int = PREVIEW_WIDTH, quality: int = 88) -> bytes:
    buf = io.BytesIO()
    img.resize((width, round(img.height * width / img.width)), Image.LANCZOS).save(buf, "JPEG", quality=quality)
    return buf.getvalue()


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG", compress_level=1)  # ~3x faster than the default; Instagram re-encodes anyway
    return buf.getvalue()


def _code_version() -> tuple[float, ...]:
    """Modification times of the BI Studio code and data files (teams, competitions), so cached posts
    refresh after an edit."""
    here = os.path.dirname(os.path.abspath(__file__))
    files = [p for ext in ("*.py", "*.json") for p in glob.glob(os.path.join(here, "**", ext), recursive=True)]
    return tuple(os.path.getmtime(p) for p in sorted(files))


# --------------------------------------------------------------------------- competition
class _Context:
    """What the chosen competition changes in a template's form: its teams and default texts."""

    def __init__(self, comp: Competition, t: Template):
        self.comp = comp
        known = load_teams()
        self.team_names = sorted(n for n in comp.teams if n in known) or sorted(known)
        self.team_map = _team_map(t, self.team_names, list(comp.teams))

    def team(self, name):
        """A template's sample team -> a team of this competition (unchanged if it plays in it)."""
        return self.team_map.get(name, name)


def _flat(t: Template):
    for f in t.fields:
        yield from (f.fields if isinstance(f, Row) else (f,))


def _team_map(t: Template, team_names: list[str], ordered: list[str]) -> dict:
    """{sample team: competition team} for the teams in the template's defaults.

    The templates' samples use Botola clubs. In another competition each one is swapped for one of that
    competition's teams (always the same one), so dropdowns and thumbnails start with valid teams.
    """
    samples = []
    for f in _flat(t):
        if isinstance(f, Team):
            samples.append(f.default)
        elif isinstance(f, Table):
            samples += [r.get(c.key) for r in f.default_rows for c in f.columns if c.kind == "team"]
    samples = [s for s in dict.fromkeys(samples) if s]
    free = [n for n in ordered if n in team_names and n not in samples]
    mapping = {}
    for s in samples:
        if s in team_names:
            mapping[s] = s
        elif free:
            mapping[s] = free.pop(0)
        elif team_names:
            mapping[s] = team_names[0]
    return mapping


def _add_competition(t: Template, values: dict, comp: Competition) -> dict:
    """Pass the competition to templates whose render() takes it (the ones that draw its logo)."""
    if "competition" in inspect.signature(t.render).parameters:
        values["competition"] = comp.key
    return values


@st.cache_resource(max_entries=8, show_spinner=False)
def _load_photo(data: bytes) -> tuple[Image.Image, str, str]:
    """Uploaded file bytes -> (photo for rendering, small data URL for the editor, photo id)."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")  # phone photos: apply rotation
    if max(img.size) > MAX_PHOTO_SIDE:
        img.thumbnail((MAX_PHOTO_SIDE, MAX_PHOTO_SIDE), Image.LANCZOS)
    small = img.copy()
    small.thumbnail((EDITOR_PHOTO_SIDE, EDITOR_PHOTO_SIDE), Image.LANCZOS)
    buf = io.BytesIO()
    small.save(buf, "JPEG", quality=82)
    url = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    return img, url, hashlib.sha1(data).hexdigest()


@st.cache_resource(max_entries=24, show_spinner=False)
def _load_batch_photo(data: bytes) -> tuple[Image.Image, str]:
    """Uploaded file bytes (a Photos field) -> (photo, shrunk to BATCH_PHOTO_SIDE, photo id)."""
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    img.thumbnail((BATCH_PHOTO_SIDE, BATCH_PHOTO_SIDE), Image.LANCZOS)
    return img, hashlib.sha1(data).hexdigest()


@st.cache_data(max_entries=48, show_spinner=False)
def _render_batch_item(template_key: str, values: dict, photo_key: str, photo_id: str, code_version: tuple,
                       _template: Template, _photo: Image.Image) -> tuple[bytes, bytes]:
    """One post of a Photos template: (preview JPEG, full-size JPEG). Cached per photo and inputs."""
    img = _template.render(**values, **{photo_key: _photo})
    full = io.BytesIO()
    img.save(full, "JPEG", quality=BATCH_JPEG_QUALITY, subsampling=0)
    return _jpeg(img, width=540, quality=85), full.getvalue()


@st.cache_resource(max_entries=4, show_spinner=False)
def _rotated_photo(photo_id: str, angle: float, _photo: Image.Image) -> Image.Image:
    """The uploaded photo turned by `angle` degrees (cached: rotating a big photo takes a moment)."""
    return rotated_image(_photo, angle)


@st.cache_data(max_entries=32, show_spinner=False)
def _render_cached(template_key: str, values: dict, photo_ids: dict, boxes: list, code_version: tuple,
                   _template: Template, _photos: dict) -> tuple[bytes, bytes | None, bytes]:
    """(preview JPEG, preview JPEG with safe-area guides or None, download PNG).

    Cached by everything except the `_`-prefixed arguments (photos are keyed by photo_ids).
    """
    img = _template.render(**values, **_photos)
    with_guides = None
    if boxes:
        g = img.convert("RGBA")
        guides(g, boxes)
        with_guides = _jpeg(g.convert("RGB"))
    return _jpeg(img), with_guides, _png(img)


def _clean_rows(df: pd.DataFrame, required: list[str]) -> list[dict]:
    """Table rows -> list of dicts, skipping rows with an empty required cell."""
    rows = []
    for rec in df.to_dict("records"):
        if all(str(rec.get(k, "") or "").strip() and str(rec.get(k)) != "nan" for k in required):
            rows.append(rec)
    return rows


# --------------------------------------------------------------------------- field widgets
def _text(f: Text, prefix: str, ctx: _Context) -> dict:
    return {f.key: st.text_input(f.label, ctx.comp.fill(f.default), key=f"{prefix}_{f.key}", help=f.help)}


def _team(f: Team, prefix: str, ctx: _Context) -> dict:
    default = ctx.team(f.default)
    index = ctx.team_names.index(default) if default in ctx.team_names else 0
    return {f.key: st.selectbox(f.label, ctx.team_names, index=index, key=f"{prefix}_{f.key}", help=f.help)}


def _color(f: Color, prefix: str, values: dict) -> dict:
    k = f"{prefix}_{f.key}"
    label = f.label(values) if callable(f.label) else f.label
    if f.default is not None:
        # a CsvImport may give a new color: a fresh widget (new key) then starts from it, with no state warning
        version = st.session_state.get(f"{k}_version", 0)
        default = st.session_state.get(f"{k}_imported") or f.default
        return {f.key: st.color_picker(label, default, key=f"{k}_v{version}" if version else k, help=f.help)}
    if not st.checkbox(f"Custom {label.lower()}", key=f"{k}_on", help=f.help):
        return {f.key: None}
    return {f.key: st.color_picker(label, "#FFFFFF", key=k)}


def _column_config(f: Table, team_names: list[str]) -> dict:
    config = {}
    for c in f.columns:
        if c.kind == "team":
            config[c.key] = st.column_config.SelectboxColumn(c.label, options=team_names, required=True, help=c.help)
        elif c.kind == "check":
            config[c.key] = st.column_config.CheckboxColumn(c.label, help=c.help, default=False)
        elif c.kind == "number":
            config[c.key] = st.column_config.NumberColumn(
                c.label, min_value=c.min_value, max_value=c.max_value, step=c.step, help=c.help)
        else:
            config[c.key] = st.column_config.TextColumn(c.label, help=c.help)
    return config


def _default_rows(f: Table, ctx: _Context) -> list[dict]:
    """The table's sample rows, with their teams swapped for teams of the chosen competition."""
    team_keys = {c.key for c in f.columns if c.kind == "team"}
    return [{k: (ctx.team(v) if k in team_keys else v) for k, v in r.items()} for r in f.default_rows]


def _table(f: Table, prefix: str, ctx: _Context) -> dict:
    st.markdown(f"**{f.label}**")
    keys = [c.key for c in f.columns]
    k = f"{prefix}_{f.key}"
    rows = st.session_state.get(f"{k}_imported")   # rows from a CsvImport replace the sample rows
    rows = rows if rows is not None else _default_rows(f, ctx)
    default = pd.DataFrame([{c: r.get(c) for c in keys} for r in rows], columns=keys)
    for c in f.columns:  # empty text cells as "" so they stay editable as text
        if c.kind == "check":
            default[c.key] = default[c.key].fillna(False).astype(bool)
        elif c.kind != "number":
            # object dtype, not pandas 3's arrow "str": Streamlit 1.32 can't add a row to a 1-column table of
            # arrow strings ("Length of indexer and values mismatch"). pandas 2.2 uses object anyway.
            default[c.key] = default[c.key].fillna("").astype(object)
    version = st.session_state.get(f"{k}_version", 0)   # a new import starts a fresh editor
    df = _wide(st.data_editor, default, key=f"{k}_v{version}" if version else k, num_rows="dynamic",
               column_config=_column_config(f, ctx.team_names))
    if f.max_rows and len(df) > f.max_rows:
        st.warning(f"Only the first {f.max_rows} rows are drawn.")
    return {f.key: _clean_rows(df, f.required)}


def _photo_keys(f: Photo, k: str) -> tuple[dict, dict]:
    """Session-state keys of the zoom / x / y / angle values, and their defaults."""
    keys = {"zoom": f"{k}_zoom", "x": f"{k}_x", "y": f"{k}_y", "angle": f"{k}_angle"}
    defaults = {"zoom": float(f.zoom[2]), "x": int(f.x[2]), "y": int(f.y[2]), "angle": float(f.angle[2])}
    return keys, defaults


def _wrap_angle(a: float) -> float:
    """Angle in degrees -> the same angle in [-180, 180)."""
    return float((a + 180) % 360 - 180)


def _apply_editor_event(event, f: Photo, k: str) -> bool:
    """Copy a new editor change into the zoom / x / y / angle values. Returns True if it was new."""
    if not event or event.get("seq") == st.session_state.get(f"{k}_seq"):
        return False
    keys, _ = _photo_keys(f, k)
    st.session_state[f"{k}_seq"] = event["seq"]
    st.session_state[keys["zoom"]] = float(min(max(event["zoom"], f.zoom[0]), f.zoom[1]))
    st.session_state[keys["x"]] = int(min(max(event["x"], f.x[0]), f.x[1]))
    st.session_state[keys["y"]] = int(min(max(event["y"], f.y[0]), f.y[1]))
    st.session_state[keys["angle"]] = float(min(max(_wrap_angle(event.get("angle", 0)), f.angle[0]), f.angle[1]))
    return True


def _reset_position(f: Photo, k: str):
    keys, defaults = _photo_keys(f, k)
    for name, key in keys.items():
        st.session_state[key] = defaults[name]


def _turn(f: Photo, k: str, degrees: float):
    key = _photo_keys(f, k)[0]["angle"]
    st.session_state[key] = _wrap_angle(st.session_state[key] + degrees)


def _photo(f: Photo, prefix: str, values: dict) -> dict:
    st.markdown(f"**{f.title}**")
    k = f"{prefix}_{f.key}"
    keys, defaults = _photo_keys(f, k)
    for name, key in keys.items():
        st.session_state.setdefault(key, defaults[name])

    placement = f.placement_for(values)
    upload = st.file_uploader(f.label, type=PHOTO_TYPES, key=k)
    photo = photo_id = None
    if upload is not None:
        photo, url, photo_id = _load_photo(upload.getvalue())
        # the editor's last change arrives in session_state before it is drawn again:
        # apply it first so the editor and the sliders get the new values in this run
        _apply_editor_event(st.session_state.get(f"{k}_editor"), f, k)
        event = photo_editor(
            f, placement, url, photo_id, photo.size,
            st.session_state[keys["zoom"]], st.session_state[keys["x"]], st.session_state[keys["y"]],
            st.session_state[keys["angle"]],
            f.guides(values) if f.guides else [], key=f"{k}_editor",
        )
        if _apply_editor_event(event, f, k):
            st.rerun()  # fallback if the change wasn't in session_state yet: redraw with it

    with st.expander("Fine-tune position (exact values)"):
        st.slider("Zoom", f.zoom[0], f.zoom[1], step=f.zoom[3], key=keys["zoom"])
        st.slider("Horizontal (← left / right →)", f.x[0], f.x[1], step=f.x[3], key=keys["x"])
        st.slider("Vertical (↑ up / down ↓)", f.y[0], f.y[1], step=f.y[3], key=keys["y"])
        st.slider("Rotation (degrees, + = clockwise)", f.angle[0], f.angle[1], step=f.angle[3], key=keys["angle"])
        c1, c2, c3 = st.columns(3)
        c1.button("↺ 90°", key=f"{k}_turn_left", on_click=_turn, args=(f, k, -90), use_container_width=True)
        c2.button("↻ 90°", key=f"{k}_turn_right", on_click=_turn, args=(f, k, 90), use_container_width=True)
        c3.button("Reset position", key=f"{k}_reset", on_click=_reset_position, args=(f, k),
                  use_container_width=True)

    zoom, x, y, angle = (st.session_state[keys[n]] for n in ("zoom", "x", "y", "angle"))
    if photo is not None and angle % 360:
        # templates don't know about rotation: give them the turned photo, placed at the same scale and center
        turned = _rotated_photo(photo_id, angle, photo)
        zoom, x, y = rotated_placement(placement, photo.size, turned.size, zoom, x, y)
        photo, photo_id = turned, f"{photo_id}@{angle}"
    out = {f.key: photo, f"{f.key}_id": photo_id, f"{f.key}_zoom": zoom, f"{f.key}_x": x, f"{f.key}_y": y}
    if f.guides and f.guides_on_preview and "show_guides" not in values:
        out["show_guides"] = st.checkbox("Show safe-area guides on the preview (not exported)", value=True,
                                         key=f"{k}_guides", help=f.guides_help)
    return out


def _read_csv(data: bytes) -> pd.DataFrame:
    """CSV bytes -> DataFrame; ";" or "," separated (detected), UTF-8 with or without BOM, all cells as text."""
    text = data.decode("utf-8-sig", errors="replace")
    first = text.splitlines()[0] if text.strip() else ""
    sep = ";" if first.count(";") >= first.count(",") and ";" in first else ("	" if "	" in first else ",")
    return pd.read_csv(io.StringIO(text), sep=sep, dtype=str, keep_default_na=False)


def _csv_import(f: CsvImport, prefix: str) -> dict:
    """CSV upload -> rows put into the form's tables (see _table). Returns nothing for render()."""
    k = f"{prefix}_{f.key}"
    st.markdown(f"**{f.label}**")
    upload = st.file_uploader("CSV file", type=["csv", "txt"], key=k, help=f.help)
    if f.sample:
        st.download_button("Download an example CSV", f.sample.encode("utf-8"), file_name=f.sample_name,
                           mime="text/csv", key=f"{k}_sample")
    if upload is None:
        st.session_state.pop(f"{k}_last", None)   # removing the file allows importing it again later
        return {}
    data = upload.getvalue()
    digest = hashlib.sha1(data).hexdigest()
    if st.session_state.get(f"{k}_last") != digest:   # a new file: fill the tables once
        try:
            tables, note = f.parse(_read_csv(data))
        except Exception as e:  # noqa: BLE001 - show the problem, keep the form usable
            st.error(f"This CSV can't be used: {e}")
            return {}
        st.session_state[f"{k}_last"] = digest
        st.session_state[f"{k}_note"] = note
        for key, value in tables.items():
            tk = f"{prefix}_{key}"
            # rows for a Table, or a value for a simple field such as a Color: the field's widget is
            # recreated under a new key that starts from the imported value (see _table and _color)
            st.session_state[f"{tk}_imported"] = value
            st.session_state[f"{tk}_version"] = st.session_state.get(f"{tk}_version", 0) + 1
    st.caption(f"Imported `{upload.name}` into the tables below. You can still edit them.")
    if st.session_state.get(f"{k}_note"):
        st.warning(st.session_state[f"{k}_note"])
    return {}


def _photos(f: Photos, prefix: str) -> dict:
    """Several uploads -> {key: [(file name, photo, photo id), ...]}."""
    st.markdown(f"**{f.title}**")
    uploads = st.file_uploader(f.label, type=PHOTO_TYPES, accept_multiple_files=True,
                               key=f"{prefix}_{f.key}", help=f.help) or []
    if len(uploads) > f.max_files:
        st.warning(f"Only the first {f.max_files} photos are used.")
    items = []
    for u in uploads[:f.max_files]:
        try:
            img, photo_id = _load_batch_photo(u.getvalue())
        except Exception:  # noqa: BLE001 - one bad file must not break the others
            st.error(f"`{u.name}` could not be opened as an image and is skipped.")
            continue
        items.append((u.name, img, photo_id))
    return {f.key: items}


def _data(f: Data, prefix: str) -> dict:
    """JSON from an uploaded file or pasted text -> the list found under f.keys (None if missing/invalid)."""
    st.markdown(f"**{f.label}**")
    k = f"{prefix}_{f.key}"
    upload = st.file_uploader("JSON file", type=["json"], key=f"{k}_file", help=f.help)
    pasted = st.text_area("...or paste the JSON here", key=f"{k}_text", height=90)
    raw = upload.getvalue().decode("utf-8", errors="replace") if upload is not None else pasted
    if not raw.strip():
        return {f.key: None}
    try:
        data = json.loads(raw)
    except ValueError:
        st.error("This isn't valid JSON.")
        return {f.key: None}
    items = data if isinstance(data, list) else next(
        (data[key] for key in f.keys if isinstance(data, dict) and isinstance(data.get(key), list)), None)
    if not items:
        names = '" or "'.join(f.keys)
        where = f' under "{names}"' if f.keys else ""
        st.error(f"No data found{where}.")
        return {f.key: None}
    problem = f.validate(items) if f.validate else None
    if problem:
        st.error(problem)
        return {f.key: None}
    st.caption(f"{len(items)} items loaded.")
    return {f.key: items}


def _field(f, prefix: str, ctx: _Context, values: dict) -> dict:
    """Draw one field's widgets; `values` = what the fields above it returned (e.g. for guides)."""
    if getattr(f, "visible", None) is not None and not f.visible(values):
        return {}   # hidden for these values (e.g. a 3rd photo with only 2 teams): render gets its defaults
    if isinstance(f, Row):
        out = {}
        shown = [g for g in f.fields if getattr(g, "visible", None) is None or g.visible(values)]
        for col, sub in zip(st.columns(max(1, len(shown))), shown):
            with col:
                out.update(_field(sub, prefix, ctx, values))
        return out
    if isinstance(f, Text):
        return _text(f, prefix, ctx)
    if isinstance(f, Team):
        return _team(f, prefix, ctx)
    if isinstance(f, Color):
        return _color(f, prefix, values)
    if isinstance(f, Check):
        return {f.key: st.checkbox(f.label, value=f.default, key=f"{prefix}_{f.key}", help=f.help)}
    if isinstance(f, Table):
        return _table(f, prefix, ctx)
    if isinstance(f, Photo):
        return _photo(f, prefix, values)
    if isinstance(f, Photos):
        return _photos(f, prefix)
    if isinstance(f, CsvImport):
        return _csv_import(f, prefix)
    if isinstance(f, Data):
        return _data(f, prefix)
    raise TypeError(f"Unknown field type: {type(f).__name__}")


def _sample_values(t: Template, competition_key: str | None = None) -> dict:
    """Render arguments made from the fields' defaults, for one competition (None = Botola Pro).

    Used for the catalog thumbnails and the render check script.
    """
    ctx = _Context(competition(competition_key), t)
    photo = Image.open(SAMPLE_PHOTO).convert("RGB") if os.path.exists(SAMPLE_PHOTO) else background()
    values = {}
    for g in _flat(t):
        if isinstance(g, Table):
            values[g.key] = _default_rows(g, ctx)
        elif isinstance(g, Data):
            values[g.key] = g.sample() if g.sample else []
        elif isinstance(g, CsvImport):
            continue                # fills tables in the form; render() doesn't take it
        elif isinstance(g, Photos):
            values[g.key] = photo   # one post, for the thumbnail
        elif isinstance(g, Photo):
            values[g.key] = photo
            values[f"{g.key}_zoom"], values[f"{g.key}_x"], values[f"{g.key}_y"] = g.zoom[2], g.x[2], g.y[2]
        elif isinstance(g, Team):
            values[g.key] = ctx.team(g.default)
        elif isinstance(g, Text):
            values[g.key] = ctx.comp.fill(g.default)
        else:
            values[g.key] = g.default
    return _add_competition(t, values, ctx.comp)


@st.cache_resource(show_spinner=False)
def _thumbnail(template_key: str, competition_key: str, code_version: tuple, _template: Template) -> bytes | None:
    """Small JPEG of the template with its default values, or None if it can't be rendered."""
    try:
        values = _sample_values(_template, competition_key)
        return _jpeg(_template.render(**values), width=THUMB_WIDTH, quality=85)
    except Exception:  # noqa: BLE001 - a broken default must not break the catalog
        return None


def _missing(t: Template, values: dict) -> str | None:
    """Message to show instead of the preview while required input is missing."""
    for f in t.fields:
        if isinstance(f, Photo) and not f.optional and f.key in values and values[f.key] is None:
            return f"Upload the {f.title.lower()} to see the preview."
        if isinstance(f, Photos) and not values.get(f.key):
            return f"Upload one or more {f.title.lower()} to see the posts."
        if isinstance(f, Table) and not values.get(f.key):
            return "Fill at least one row."
        if isinstance(f, Data) and not values.get(f.key):
            return f"Add the {f.label.lower()} to see the preview."
    return None


# --------------------------------------------------------------------------- template tab
def _template_ui(t: Template, comp: Competition):
    ctx = _Context(comp, t)
    prefix = f"{comp.key}_{t.key}"   # one form per competition: each keeps its own teams, texts and photo
    left, right = st.columns([1, 1], gap="large")
    with left:
        values = {}
        for f in t.fields:
            values.update(_field(f, prefix, ctx, values))

    with right:
        message = _missing(t, values)
        if message:
            st.info(message)
            return
        _add_competition(t, values, comp)
        batch = next((f for f in _flat(t) if isinstance(f, Photos)), None)
        if batch:
            _batch_ui(t, batch, values, prefix)
            return
        show_guides = values.pop("show_guides", False)
        photo_fields = [f for f in t.fields if isinstance(f, Photo) and f.key in values]   # shown ones
        photos = {f.key: values.pop(f.key) for f in photo_fields}
        photo_ids = {f.key: values.pop(f"{f.key}_id") for f in photo_fields}
        boxes = [b for f in photo_fields if f.guides and f.guides_on_preview for b in f.guides(values)]
        preview, preview_guides, png = _render_cached(
            t.key, values, photo_ids, boxes, _code_version(), _template=t, _photos=photos)
        _wide(st.image, preview_guides if show_guides and preview_guides else preview,
              caption="Preview (1080 x 1350)")
        st.download_button("Download PNG", png, file_name=f"{t.filename(values)}.png",
                           mime="image/png", type="primary", key=f"{prefix}_download")


def _batch_ui(t: Template, f: Photos, values: dict, prefix: str):
    """A Photos template: one post per uploaded photo, each downloadable as JPEG, or all as a ZIP."""
    items = values.pop(f.key)
    base = t.filename(values)
    posts, used = [], set()
    with st.spinner(f"Making {len(items)} post{'s' * (len(items) > 1)}..."):
        for name, photo, photo_id in items:
            try:
                preview, full = _render_batch_item(t.key, values, f.key, photo_id, _code_version(),
                                                   _template=t, _photo=photo)
            except Exception as e:  # noqa: BLE001 - one failing photo must not hide the other posts
                st.error(f"`{name}` could not be made into a post and is skipped: {e}")
                continue
            stem = os.path.splitext(name)[0]
            file_name, n = f"{base}_{stem}.jpg", 2
            while file_name in used:   # two uploads with the same name
                file_name, n = f"{base}_{stem}_{n}.jpg", n + 1
            used.add(file_name)
            posts.append((file_name, preview, full))

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:   # JPEGs don't compress further
        for file_name, _, full in posts:
            z.writestr(file_name, full)
    _wide(st.download_button, f"Download all {len(posts)} posts (ZIP of JPEGs)", buf.getvalue(),
          file_name=f"{base}_posts.zip", mime="application/zip", type="primary", key=f"{prefix}_zip")

    per_row = 2
    for i in range(0, len(posts), per_row):
        for col, (file_name, preview, full) in zip(st.columns(per_row), posts[i:i + per_row]):
            with col:
                _wide(st.image, preview, caption=file_name)
                _wide(st.download_button, "Download JPEG", full, file_name=file_name, mime="image/jpeg",
                      key=f"{prefix}_dl_{file_name}")


# --------------------------------------------------------------------------- catalog
def _open(key: str | None):
    st.session_state[CATALOG_KEY] = key


def _competition_picker() -> Competition:
    """Dropdown of the competitions; the choice sets the teams, logo and default texts of every template."""
    comps = load_competitions()
    if len(comps) < 2:
        return competition()
    col, _ = st.columns([1, 2])
    with col:
        name = st.selectbox("Competition", [c.name for c in comps.values()], key="bi_competition",
                            help="Sets the teams in the dropdowns, the competition logo and the default texts.")
    return next((c for c in comps.values() if c.name == name), competition())


def _catalog(templates: list[Template], comp: Competition):
    order = {}
    for t in templates:  # categories in the order of their first template
        order.setdefault(t.category, t.order)
    categories = ["All"] + sorted(order, key=order.get)
    col, _ = st.columns([1, 2])   # same width as the Competition dropdown above
    with col:
        chosen = st.selectbox("Category", categories, key="bi_category")
    shown = [t for t in templates if chosen == "All" or t.category == chosen]
    version = _code_version()
    with st.spinner("Preparing template previews..."):  # only slow the first time; thumbnails are cached
        thumbs = {t.key: _thumbnail(t.key, comp.key, version, _template=t) for t in shown}
    per_row = 4
    for i in range(0, len(shown), per_row):
        for col, t in zip(st.columns(per_row, gap="medium"), shown[i:i + per_row]):
            with col, st.container(border=True):
                if thumbs[t.key]:
                    _wide(st.image, thumbs[t.key])
                else:
                    st.caption("(no preview)")
                st.markdown(f"**{t.name}**")
                st.caption(f"{t.category} · {t.description}" if t.description else t.category)
                _wide(st.button, "Create", key=f"open_{t.key}", on_click=_open, args=(t.key,), type="primary")


def _editor_header(t: Template):
    back, title = st.columns([1, 5])
    with back:
        st.button("← All templates", key="back_to_catalog", on_click=_open, args=(None,))
    with title:
        st.subheader(t.name)
        st.caption(f"{t.category} · {t.description}" if t.description else t.category)


# --------------------------------------------------------------------------- entry
def bi_studio_page():
    st.header("BI Studio")
    st.caption("Generate Botola Insights Instagram posts (1080 x 1350 PNG).")
    comp = _competition_picker()
    templates, errors = load_templates_with_errors()
    for name, error in errors.items():
        st.error(f"Template `{name}.py` could not be loaded and is hidden: {error}\n\n"
                 "If the code looks right, restart Streamlit (Ctrl+C, then `streamlit run streamlit_app.py`).")
    if not templates:
        return
    current = {t.key: t for t in templates}.get(st.session_state.get(CATALOG_KEY))
    if current is None:
        _catalog(templates, comp)
        return
    _editor_header(current)
    _template_ui(current, comp)
