"""Building blocks a template uses to declare its form.

These are plain declarations (no Streamlit here): `page.py` turns them into widgets and
passes the values to the template's `render()` as keyword arguments named after `key`.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Literal

from PIL import Image


@dataclass(frozen=True)
class Text:
    """One-line text input -> render(key=str).

    The default may use {competition}, {season}, {season_long} and {season_short}: they are replaced
    with the chosen competition's texts (e.g. "{competition} {season}" -> "BOTOLA PRO 2026-27").
    """
    key: str
    label: str
    default: str = ""
    help: str | None = None


@dataclass(frozen=True)
class Team:
    """Team dropdown (the chosen competition's teams) -> render(key=str)."""
    key: str
    label: str
    default: str | None = None
    help: str | None = None


@dataclass(frozen=True)
class Color:
    """Color picker -> render(key="#RRGGBB").

    With default=None the color is optional: a checkbox turns the picker on, and render
    gets key=None until it is ticked (e.g. "use the team's color").
    label may be a function values -> str (e.g. the name typed above); visible(values) can hide it.
    """
    key: str
    label: str | Callable[[dict], str]
    default: str | None = None
    help: str | None = None
    visible: Callable[[dict], bool] | None = None


@dataclass(frozen=True)
class Check:
    """Checkbox -> render(key=bool)."""
    key: str
    label: str
    default: bool = False
    help: str | None = None


@dataclass(frozen=True)
class Column:
    """A column of a Table. `key` is the dict key the renderer reads in each row."""
    key: str
    label: str
    kind: Literal["text", "team", "number", "check"] = "text"  # "team" = dropdown of the competition's teams,
    #                                                           "check" = checkbox (True / False)
    help: str | None = None
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None


@dataclass(frozen=True)
class Table:
    """Editable table -> render(key=list[dict]). Rows with an empty `required` cell are skipped."""
    key: str
    label: str
    columns: list[Column]
    default_rows: list[dict]
    required: list[str]
    max_rows: int | None = None


Box = tuple[int, int, int, int]  # x0, y0, x1, y1 in post pixels


@dataclass(frozen=True)
class Placement:
    """Where a photo sits in the post for a given zoom / x / y.

    The renderer and the drag-and-drop editor both use this, so what you drag is exactly
    what gets drawn.

    height: photo height in post pixels at zoom 1.0; None = cover `area` (default: the whole post).
    anchor: post point (x, y) that the photo's `pivot` sits on at x = y = 0.
    pivot:  point of the photo, as fractions of its width / height (0.5, 0.5 = center).
    area:   (width, height) the photo covers at zoom 1.0 when height is None, e.g. one column of the post.
    """
    height: int | None = None
    anchor: tuple[float, float] = (540, 675)
    pivot: tuple[float, float] = (0.5, 0.5)
    min_height: int = 200
    area: tuple[int, int] | None = None

    def base_height(self, w: int, h: int, post: tuple[int, int] = (1080, 1350)) -> float:
        if self.height is not None:
            return self.height
        aw, ah = self.area or post
        return h * max(aw / w, ah / h)

    def box(self, w: int, h: int, zoom: float, x: float, y: float) -> tuple[int, int, int, int]:
        """(left, top, width, height) of a w x h photo in the post."""
        # round(…, 6) first: 1440 * 1.4 is 2015.9999… in floating point and must give 2016
        ph = max(self.min_height, int(round(self.base_height(w, h) * zoom, 6)))
        pw = round(w * ph / h)
        left = int(self.anchor[0]) - int(self.pivot[0] * pw) + int(x)
        top = int(self.anchor[1]) - int(self.pivot[1] * ph) + int(y)
        return left, top, pw, ph


@dataclass(frozen=True)
class Photo:
    """Image upload, positioned with a drag-and-zoom editor (plus fine-tune sliders).

    -> render(key=file, key_zoom=float, key_x=int, key_y=int). A rotation set in the editor is applied by
    the page before render() (primitives.rotate_photo), so templates never see the angle.
    guides: optional function values -> list of Box. The boxes are shown in the editor and,
            when "Show safe-area guides" is ticked, on the preview (never in the download).
    placement: a Placement, or a function values -> Placement when it depends on the form (e.g. the
            photo's column depends on how many entries there are). Use `placement_for(values)`.
    optional: the post can be made without this photo (render gets key=None).
    visible: optional function values -> bool; when False the field isn't shown and render gets nothing
            for it (its defaults apply).
    """
    key: str
    label: str
    title: str = "Photo"
    placement: Placement | Callable[[dict], Placement] = Placement()
    optional: bool = False
    visible: Callable[[dict], bool] | None = None
    guides: Callable[[dict], list[Box]] | None = None
    guides_help: str | None = None
    guides_on_preview: bool = True   # False: the guides only show in the photo editor, not on the preview
    zoom: tuple[float, float, float, float] = (0.5, 2.5, 1.0, 0.01)  # min, max, default, step
    x: tuple[int, int, int, int] = (-600, 600, 0, 1)
    y: tuple[int, int, int, int] = (-800, 600, 0, 1)
    angle: tuple[float, float, float, float] = (-180.0, 180.0, 0.0, 0.5)  # degrees, + = clockwise

    def placement_for(self, values: dict) -> Placement:
        return self.placement(values) if callable(self.placement) else self.placement


@dataclass(frozen=True)
class Photos:
    """Several image uploads at once: the template makes one post per photo.

    -> render(key=one PIL image) is called once for each uploaded photo, with the same other values.
    The page shows every post and offers each one, or all of them as a ZIP, as JPEG.
    A template has at most one Photos field (and then no Photo field).
    """
    key: str
    label: str
    title: str = "Photos"
    max_files: int = 20
    help: str | None = None


@dataclass(frozen=True)
class CsvImport:
    """CSV upload that fills the form's tables (it is not passed to render).

    parse: function DataFrame -> (values per field key, message or None), e.g. ({"stats": [...], "color1": "#FF0000"},
           "Only the first 4 rows are used."): a list fills a Table, anything else sets a simple field placed
           below the import (e.g. a Color). Raise ValueError with a readable message when the file can't be used.
    sample: the text of an example CSV, offered as a download.
    The separator (; or ,) is detected; decimal commas and "%" signs in numbers are handled by parse.
    """
    key: str
    label: str
    parse: Callable[["object"], tuple[dict[str, list[dict]], str | None]]
    sample: str | None = None
    sample_name: str = "example.csv"
    help: str | None = None


@dataclass(frozen=True)
class Data:
    """JSON data, uploaded as a file or pasted -> render(key=list).

    keys: top-level keys holding the list, tried in order (e.g. ("heatmap", "points")); a JSON that is
    itself a list works too. sample: returns sample data for the catalog thumbnail.
    validate: optional check of the list; returns an error message to show, or None if it's usable.
    """
    key: str
    label: str
    keys: tuple[str, ...] = ()
    sample: Callable[[], list] | None = None
    validate: Callable[[list], str | None] | None = None
    help: str | None = None


@dataclass(frozen=True)
class Row:
    """Puts several small fields (Text, Team, Color, Check) side by side."""
    fields: tuple[Text | Team | Color | Check, ...]

    def __init__(self, *fields: Text | Team | Color | Check):
        object.__setattr__(self, "fields", fields)


Field = Text | Team | Color | Check | Table | Photo | Photos | CsvImport | Data | Row


@dataclass(frozen=True)
class Template:
    """A post template: what the form asks for and how to draw the post.

    Put one in a module of `bi_studio/templates/` as `TEMPLATE = Template(...)` and it shows
    up in the BI Studio catalog automatically, with a thumbnail rendered from the field defaults.
    """
    key: str                                  # unique, used for widget keys
    name: str                                 # card title in the catalog
    render: Callable[..., Image.Image]
    fields: list[Field]
    filename: Callable[[dict], str]           # values -> download file name (without .png)
    order: int = 100                          # position in the catalog (lower = first)
    description: str = ""                     # one line on the catalog card
    category: str = "Other"                   # catalog group, e.g. "Match" or "Rankings"
