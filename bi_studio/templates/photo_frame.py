"""Photo frame: the photo, whole, over a blurred and zoomed copy of itself (#OTD, #TBT style posts).

Takes several photos at once: the page makes one post per photo and offers them as JPEGs or a ZIP.
"""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..brand import W, H, logo
from ..fields import Photos, Template, Text
from ..primitives import as_image, fit_text, slug, tagline

MAX_PHOTO_H = 1080        # the photo always spans the full width; taller than this, its top/bottom are cut
BLUR = 11                 # background blur radius (post pixels)
TOP_SHADE = (0, 330, 0.42)       # (y0, y1, darkness at y0): darkens the background behind the hashtag/logo
BOTTOM_SHADE = (1000, H, 0.55)   # (y0, y1, darkness at y1): behind the tagline
LOGO_H = 118
DIM = 0.2                 # overall darkening of the blurred background


def _blurred_cover(photo: Image.Image) -> Image.Image:
    """The photo scaled to cover the post, blurred. Blurred at quarter size (same look, much faster)."""
    q = 4
    qw, qh = W // q, H // q
    s = max(qw / photo.width, qh / photo.height)
    small = photo.resize((max(qw, round(photo.width * s)), max(qh, round(photo.height * s))), Image.BILINEAR)
    left, top = (small.width - qw) // 2, (small.height - qh) // 2
    small = small.crop((left, top, left + qw, top + qh)).filter(ImageFilter.GaussianBlur(BLUR / q))
    return small.resize((W, H), Image.BICUBIC)


def _shade() -> Image.Image:
    """Black "L" mask: smooth fades at the top and bottom so the texts stay readable."""
    y = np.arange(H, dtype=np.float32)
    t0, t1, top = TOP_SHADE
    b0, b1, bottom = BOTTOM_SHADE
    a = DIM + (1 - DIM) * np.maximum(top * np.clip((t1 - y) / (t1 - t0), 0, 1) ** 1.6,
                                     bottom * np.clip((y - b0) / (b1 - b0), 0, 1) ** 1.3)
    col = (a * 255).round().astype(np.uint8)
    return Image.fromarray(np.repeat(col[:, None], W, axis=1), "L")


def render_photo_frame(photo, hashtag: str = "#OTD") -> Image.Image:
    """One post: `photo` across the full width, in the middle, over a blurred, zoomed copy of itself.
    A photo taller than 1080 px at full width (portrait) loses equal parts of its top and bottom.

    photo: PIL image, path or file. hashtag: top-left text, e.g. "#OTD" (leave empty for none).
    """
    photo = as_image(photo).convert("RGB")
    canvas = _blurred_cover(photo)
    canvas = Image.composite(Image.new("RGB", (W, H)), canvas, _shade()).convert("RGBA")

    # full width, edge to edge; a photo taller than MAX_PHOTO_H at that width is cut equally top and bottom
    s = W / photo.width
    ph = min(MAX_PHOTO_H, round(photo.height * s))
    src_h = min(photo.height, ph / s)            # rounding ph up must not reach outside the photo
    src_top = max(0.0, (photo.height - src_h) / 2)
    framed = photo.resize((W, ph), Image.LANCZOS, box=(0, src_top, photo.width, src_top + src_h))
    canvas.paste(framed, (0, (H - ph) // 2))

    d = ImageDraw.Draw(canvas)
    if hashtag.strip():
        text, f = fit_text(d, hashtag.strip(), "Montserrat-Italic.ttf", 40, 700, min_size=26)
        d.text((33, 81), text, font=f, fill="white", anchor="ls")

    mark = logo()
    lw = round(mark.width * LOGO_H / mark.height)
    canvas.alpha_composite(mark.resize((lw, LOGO_H), Image.LANCZOS), (W - 23 - lw, 10))

    tagline(canvas, 1310, 31, 0.4)
    return canvas.convert("RGB")


TEMPLATE = Template(
    key="t7",
    name="Photo frame",
    order=200,
    category="Photo posts",
    description="Upload one or more photos: each becomes a post, framed over a blurred copy of itself (#OTD, #TBT).",
    render=render_photo_frame,
    filename=lambda v: slug(v.get("hashtag", "").lstrip("#") or "photo"),
    fields=[
        Text("hashtag", "Hashtag (top left)", "#OTD", help="e.g. #OTD, #TBT. Leave empty for none."),
        Photos("photo", "Photos (one post per photo)", title="Photos", max_files=20,
               help="Select several files at once. Each photo becomes its own post."),
    ],
)
