"""Botola Insights brand: post size, colors, tagline, fonts, logo, background, competitions and teams.

Shared by every template so all posts look like one series.
"""
from __future__ import annotations

import glob
import json
import logging
import os
import re
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from PIL import Image, ImageFilter, ImageFont

W, H = 1080, 1350
NAVY = (4, 21, 42)
CYAN = (25, 183, 244)
TAGLINE = "EMPOWERING MOROCCAN LEAGUE WITH DATA"

logger = logging.getLogger(__name__)

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")


@lru_cache(maxsize=None)
def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(os.path.join(ASSETS, "fonts", name), size)


@lru_cache(maxsize=1)
def logo() -> Image.Image:
    return Image.open(os.path.join(ASSETS, "botola_logo.png")).convert("RGBA")


@lru_cache(maxsize=1)
def background() -> Image.Image:
    return Image.open(os.path.join(ASSETS, "background.jpg")).convert("RGB").resize((W, H), Image.LANCZOS)


DEFAULT_COMPETITION = "botola_pro"
COMPETITIONS_DIR = os.path.join(HERE, "competitions")


@dataclass(frozen=True)
class Competition:
    """A competition the posts can be made for: its texts, logo and teams (one JSON file in competitions/)."""
    key: str                      # file name without .json, e.g. "caf_champions_league"
    name: str                     # shown in the app, e.g. "CAF Champions League"
    title: str                    # printed on posts, e.g. "CAF CHAMPIONS LEAGUE"
    season: str                   # "2026-27", or one year like "2027"
    logo: str                     # file in assets/, e.g. "competitions/afcon.png"
    logo_drop_frame: bool         # True for a badge logo with a thin outer frame to remove (Botola Pro)
    teams: tuple[str, ...]        # team names, as in teams.json
    order: int = 100

    def fill(self, text: str) -> str:
        """Replace the placeholders of a template's default text.

        {competition} -> BOTOLA PRO, {season} -> 2026-27, {season_long} -> 2026-2027, {season_short} -> 26/27.
        A one-year season ("2027") stays the same in all three forms.
        """
        m = re.fullmatch(r"(\d{4})-(\d{2})", self.season)
        long_, short = (f"{m[1]}-{m[1][:2]}{m[2]}", f"{m[1][2:]}/{m[2]}") if m else (self.season, self.season)
        for token, value in (("{competition}", self.title), ("{season_long}", long_),
                             ("{season_short}", short), ("{season}", self.season)):
            text = text.replace(token, value)
        return text


def load_competitions() -> dict[str, Competition]:
    """All competitions by key, in their display order. A broken file is skipped."""
    found = []
    for path in glob.glob(os.path.join(COMPETITIONS_DIR, "*.json")):
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
            found.append(Competition(
                key=os.path.splitext(os.path.basename(path))[0], name=d["name"], title=d["title"],
                season=str(d["season"]), logo=d.get("logo", ""), logo_drop_frame=bool(d.get("logo_drop_frame", False)),
                teams=tuple(d["teams"]), order=int(d.get("order", 100))))
        except (OSError, ValueError, KeyError, TypeError):
            logger.exception("Competition file %s could not be loaded", path)
    return {c.key: c for c in sorted(found, key=lambda c: (c.order, c.name))}


def competition(key: str | None = None) -> Competition:
    """The competition with this key; Botola Pro when the key is None or unknown."""
    all_ = load_competitions()
    return all_.get(key) or all_.get(DEFAULT_COMPETITION) or next(iter(all_.values()))


@lru_cache(maxsize=None)
def _white_logo(path: str, drop_frame: bool, mtime: float) -> Image.Image:
    src = Image.open(path).convert("RGBA")
    rgba = np.asarray(src).astype(np.float32)
    ink = np.clip((255 - rgba[..., :3].min(-1)) / 60, 0, 1)  # 0 for white, 1 for any real color or black
    alpha = rgba[..., 3] * ink
    if drop_frame:
        # keep only what's inside the frame: the badge outline shrunk by a bit more than the frame (~4 px)
        alpha = alpha * np.asarray(src.getchannel("A").filter(ImageFilter.MinFilter(13))).astype(np.float32) / 255
    out = np.zeros_like(rgba)
    out[..., :3] = 255
    out[..., 3] = alpha
    img = Image.fromarray(out.astype(np.uint8), "RGBA")
    return img.crop(img.getbbox())


def league_logo(competition_key: str | None = None) -> Image.Image | None:
    """White one-color version of the competition's logo (as in the designs), or None if the file is missing.

    Colored and dark parts become white; white parts become transparent (so "inwi" shows the background).
    competition_key: None = Botola Pro.
    """
    comp = competition(competition_key)
    path = os.path.join(ASSETS, comp.logo)
    if not comp.logo or not os.path.exists(path):
        return None
    return _white_logo(path, comp.logo_drop_frame, os.path.getmtime(path))


def load_teams() -> dict:
    with open(os.path.join(HERE, "teams.json"), encoding="utf-8") as f:
        data = json.load(f)
    data.pop("_help", None)
    return data


def crest_image(team: str, teams: dict | None = None) -> Image.Image | None:
    teams = teams or load_teams()
    info = teams.get(team)
    if not info:
        return None
    path = os.path.join(ASSETS, "crests", info["crest"])
    return Image.open(path).convert("RGBA") if os.path.exists(path) else None
