# BI Studio

Generates the Botola Insights Instagram posts (1080 x 1350 PNG) from values typed into a table.
Runs fully offline, with no AI service or subscription needed.

Opened from the **BI Studio** section in the app sidebar. It starts on a catalog of templates grouped by
category (**Match**, **Rankings**, **Players**); **Create** opens a template's editor, **← All templates** goes back.
The **Competition** dropdown at the top chooses Botola Pro, CAF Champions League, CAF Confederation Cup or AFCON 2027:

```bash
streamlit run streamlit_app.py
```

## Templates

| Template | Renderer |
|---|---|
| Team ranking | `render_team_ranking` |
| Player top 5 | `render_top5` |
| Match stats | `render_match_stats` |
| Player stats | `render_player_stats` |
| Player list | `render_player_list` |
| Player heatmap | `render_player_heatmap` |
| Radar comparison (Comparisons) | `render_radar_compare` |
| Photo frame (Photo posts) | `render_photo_frame` |

The renderers can be used without the UI (e.g. for batch generation):

```python
from bi_studio import render_team_ranking, render_top5

img = render_team_ranking("BALL", "POSSESSION", rows=[
    {"team": "RS BERKANE", "value": "68.0%"},
    {"team": "AS FAR", "value": "58.9%"},
])
img.save("ball_possession.png")

img = render_top5("UP TO GW04", "SHOTS PER MATCH",
                  rows=[{"name": "S. Ganvoula", "team": "WYDAD AC", "value": "5.0"}],
                  photo="samples/ganvoula.jpg", photo_zoom=1.0, photo_x=0, photo_y=0)
```

## Competitions

The **Competition** dropdown at the top of BI Studio sets, for every template:

- the **teams** offered in the team dropdowns (only that competition's teams),
- the **logo** drawn on Match stats and Player list (a white one-color version of the competition's logo),
- the **default texts**, e.g. the subtitle "CAF CHAMPIONS LEAGUE 2026-27".

Each competition keeps its own form, so switching competition doesn't overwrite what you typed in another one.

| Competition | File | Teams |
|---|---|---|
| Botola Pro | `competitions/botola_pro.json` | the 16 clubs of 2026-27 |
| CAF Champions League | `competitions/caf_champions_league.json` | the 16 clubs of the 2026-27 group stage |
| CAF Confederation Cup | `competitions/caf_confederation_cup.json` | the 2026-27 group stage (15 clubs; one place in Group C was still open on 2026-11-14) |
| AFCON 2027 | `competitions/afcon.json` | the 48 national teams of the qualifying groups (trim to the 24 qualified teams in March 2027) |

A competition file:

```json
{
  "name": "CAF Champions League",
  "order": 20,
  "title": "CAF CHAMPIONS LEAGUE",
  "season": "2026-27",
  "logo": "competitions/caf_champions_league.png",
  "logo_drop_frame": false,
  "teams": ["ESPERANCE TUNIS", "RS BERKANE"]
}
```

- `name` is shown in the dropdown, `title` is printed on posts, `order` sorts the dropdown.
- `season` is `"2026-27"` or one year (`"2027"`).
- `logo` is a file in `bi_studio/assets/`. Any logo works: colored and dark parts become white, white parts
  become transparent. `logo_drop_frame: true` removes a thin outer frame (only the Botola Pro badge needs it).
- `teams` are names from `teams.json`. A club in two competitions (RS Berkane, AS FAR...) is listed in both
  files and has one entry and one crest in `teams.json`.

**New season:** edit `season` and the `teams` list of each file. **New competition:** add a file here, its logo
in `bi_studio/assets/competitions/`, and any missing teams (see "Adding a team").

The CAF crests and the three competition logos come from Sofascore (150 px). They are sharp enough at the
sizes used, but an HD transparent PNG with the same file name will look better in Team ranking. National
teams use their flags (`bi_studio/assets/crests/nations/`, from flagcdn.com).

## Positioning a photo (Player top 5, Match stats)

After uploading the photo, an editor shows the post frame with the photo, the template's
safe areas (pink boxes) and the photo's outline with corner handles:

| Action | What it does |
|---|---|
| **Drag the photo** | Moves it. The part outside the post is shown dimmed. |
| **Scroll** (or trackpad pinch) | Zooms in/out around the cursor. |
| **Drag a corner handle** | Resizes; the opposite corner stays put. |
| **Drag the round handle** (above the photo) | Rotates around the photo's center. It snaps to 0 / 90 / 180°; hold Shift for 15° steps. |
| **Shift + scroll** | Rotates 1° per notch. |
| **Double-click** | Back to the default placement (rotation 0). |

The preview on the right re-renders when you release the mouse (or stop scrolling).
Keep faces out of the pink boxes; they are never in the downloaded PNG.

**Fine-tune position (exact values)** under the editor has Zoom / Horizontal / Vertical /
Rotation sliders, synced with the editor, **↺ 90°** / **↻ 90°** buttons and **Reset position**.
Zoom 1.0 = the template's default size; Horizontal / Vertical are shifts in post pixels (post is
1080 x 1350; negative = left / up); Rotation is in degrees (+ = clockwise). When a photo looks
right, note the values: a photo from the same photographer usually needs similar values next time.

A rotated photo leaves empty corners; they get a blurred copy of the photo (like any gap). Zoom in
a little if a corner shows inside the post.

Without the UI, pass the same settings as `photo_zoom`, `photo_x` and `photo_y` to the render
function (`render_top5`, `render_match_stats`). To rotate, first call
`primitives.rotate_photo(photo, PLACEMENT, zoom, x, y, angle)`: it returns the turned photo and the
zoom / x / y to pass instead. Templates never see the angle.

## Match stats

Background photo with a card showing the two crests, the Botola Insights logo, and one
stacked bar per stat (home share = home / (home + away)).

- **Stats table:** values are printed as typed (`61%`, `12`, `1.84`); the bar uses the number
  inside each value. `0`–`0` or text without a number gives a 50/50 bar.
- **Bar colors:** the home bar uses the home team's color from `teams.json` unless you tick
  "Custom home bar color". The away bar is white by default.
- **Background photo:** positioned with the same editor as Player top 5.
  Zoom 1.0 = the photo covers the whole post. If you zoom out or move it past an edge, the
  gap is filled with a blurred copy of the photo. The guides mark the card, league logo and tagline.
- **League logo (top-left):** the chosen competition's logo (Botola Pro: `bi_studio/assets/botolapro_logo.png`),
  turned into a white one-color version automatically. Skipped if the file is missing.

## Player stats

One player's numbers in a match: photo on the right, name and stats on the left, score and rating at the bottom.
Everything is editable in the form:

- **Name and title:** first name (light), last name (bold) and a title such as "PLAYER BY NUMBERS".
  Long names shrink to fit the column.
- **Colors:** "Title color" (default gold `#DFC448`) and "Stat numbers color" (default red `#C4313C`).
- **Stats:** up to 10 rows of value + label, printed as typed (`0.75`, `85`, `7 (5)`). Values are
  right-aligned; a wider value moves the labels to the right.
- **Score:** home and away teams (crests from `teams.json`) and the two scores.
- **Rating:** the number and its label (default "Sofascore Rating"). The badge color follows the rating
  (approximate Sofascore scale: 9+ dark blue, 8+ blue, 7+ green, 6.5+ yellow, 6+ orange, below red) unless
  you tick "Custom rating color". Leave the rating empty to hide the badge.
- **Photo:** positioned with the photo editor. Zoom 1.0 = as tall as the post; it fades into the background
  behind the text column, and its edges blend in when zoomed out.

## Player list

Top 10 players for one stat: list panel on the left (the first row is highlighted), photo on the right.

- **Title, subtitle and the three column headers** (player / team / stat), all editable.
- **Players:** up to 10 rows of first name, last name, team (crest from `teams.json`) and value, in order.
  Long names and values shrink to fit.
- **Footnote:** the small line above the tagline (e.g. "* z-value shows ..."). Leave it empty to hide it.
- **Photo:** positioned with the photo editor; it only shows right of the list panel.
- **Logos:** the chosen competition's logo top-right (white version), and an
  optional `bi_studio/assets/partner_logo.png` bottom-right, next to the Botola Insights logo, when the file exists.
- The big text uses Bebas Neue squeezed to 86% width to match the design's narrower letters.

## Player heatmap

A player's heatmap and key stats (one match or a season), in a card over the photo.

- **Title and subtitle:** e.g. the player's name, and "VS RCAZ | BOTOLA PRO 26/27" or a season.
- **Theme color:** heatmap, panel border and stat labels (default green `#0FC94E`).
- **Heatmap data:** the Sofascore heatmap JSON, uploaded or pasted (same data as Charts > Heatmap):
  `{"heatmap": [{"x": 52.1, "y": 40.3}, ...]}` (`"points"` or a plain list also work). x runs along the
  pitch (0 = own goal), so the player attacks upwards, as the arrows show. Drawn by `charts/heatmap.py`.
- **Stats:** up to 9 rows of label + value, printed as typed.
- **Photo:** positioned with the photo editor; zoom 1.0 = the photo covers the post.

## Radar comparison (Comparisons)

Compares **2 to 4 teams or players** on one radar. Their photos share the top of the post in equal
columns (2 = halves, 4 = quarters), each with a frosted-glass name pill as the legend.

- **Teams / players table:** the names, up to 4. The order matters: row 1 is "Value 1" in the stats table.
- **Colors:** one color picker per team/player, labeled with its name (defaults: yellow, blue, red, orange).
  A very dark color is lightened for its lines, dots and values so it stays readable on navy.
- **Legend:** a frosted-glass pill under each photo with a dot in the team/player's color and the name.
- **Stats table:** one row per stat (at least 3). **Min / Max** fix the scale (empty = 0 to the highest
  value). Tick **Lower is better** for stats like goals conceded: the axis is flipped so "better" is
  always further out.
- **Import from CSV (optional):** one row per team/player, the name first, an optional `Color` column
  (`#RRGGBB`), then one column per stat; `;` or `,` separated, decimal commas and `%` are fine. It fills
  both tables and the color pickers, which you can still edit. Stats whose name contains "conceded", "lost", "error", "foul", "card" or
  "offside" are ticked as lower-is-better automatically. **Download an example CSV** shows the format.
- **Show the values on the radar:** each value beside its point in the entry's color. Untick it for
  crowded radars (4 entries and many stats). **Outline of the values** sets the contour around them
  (default black).
- **Photos (optional):** one per entry, shown only for the entries you have. Each covers its own column at
  zoom 1.0; in the photo editor the pink boxes are the other columns.

## Photo frame (Photo posts)

For #OTD / #TBT style posts. Upload **one or more photos** at once (up to 20): each photo becomes its
own post, shown in the middle across the full width (edge to edge) over a blurred, zoomed and slightly
darkened copy of itself. A landscape or square photo is shown whole; a photo taller than square
(portrait) is cut equally at the top and bottom to 1080 px high. The hashtag at the top left is editable
(empty = none); the logo and tagline are always there.

The preview shows every post. Download them one by one (**Download JPEG**) or all at once
(**Download all ... (ZIP of JPEGs)**). File names are `<hashtag>_<original file name>.jpg`. Uploads are
shrunk to 1600 px on their longest side, which is plenty for a 1080 px wide post.

## Adjusting a crest (Team ranking)

Crests are zoomed and clipped into the badge shape. Each team has default settings in `teams.json`. To change one post only, use the table columns:
- **Crest zoom**: bigger = more zoomed in (default 1.18; AS FAR uses 1.6).
- **Crest focus Y**: which part of the crest fills the badge (0.3 = top, 0.5 = middle, 0.7 = bottom).

Leave a cell empty to use the team's default.

## Adding a team

1. Put its transparent PNG crest in `bi_studio/assets/crests/` (e.g. `husa.png`). A national team's flag goes in
   `bi_studio/assets/crests/nations/` (e.g. `ma.png`), and its entry uses `"crest": "nations/ma.png"` and `"crest_zoom": 1.0`.
2. Add a line to `bi_studio/teams.json` (one list for all competitions):
   ```json
   "HUS AGADIR": {"crest": "husa.png", "color": [225, 40, 45], "crest_zoom": 1.18, "crest_focus_y": 0.5}
   ```
   `color` is the accent line under the team's card (RGB).
3. Add its name to the `teams` list of each competition it plays in (`bi_studio/competitions/*.json`).

The team then appears in the team dropdowns when that competition is chosen.

## Adding a template

Create one file in `bi_studio/templates/` (e.g. `match_result.py`) with a render function and
a `TEMPLATE` declaration. It appears in the BI Studio catalog, under its `category`, with a
thumbnail rendered from the fields' default values. No UI code is needed. A new category name
creates a new filter in the catalog.

```python
from PIL import Image, ImageDraw

from ..brand import NAVY, W, H, font                  # brand colors, post size, fonts
from ..fields import Column, Photo, Placement, Row, Table, Template, Text
from ..primitives import fit_text, slug, tagline       # shared drawing helpers


def render_match_result(title: str, rows: list[dict]) -> Image.Image:
    img = Image.new("RGBA", (W, H), NAVY)
    d = ImageDraw.Draw(img)
    text, f = fit_text(d, title.upper(), "BebasNeue-Regular.ttf", 96, max_width=W - 80)
    d.text((W / 2, 240), text, font=f, fill="white", anchor="mm")
    ...
    tagline(img, 1315, 24, 2.6)
    return img.convert("RGB")


TEMPLATE = Template(
    key="match_result",                 # unique
    name="Match result",                # card title
    order=30,                           # position in the catalog
    category="Match",                   # catalog group: "Match", "Rankings", or a new one
    description="Final score and key stats of a match.",   # one line on the catalog card
    render=render_match_result,
    filename=lambda v: slug(v["title"]),
    fields=[                            # each field's key = a render() argument
        Text("title", "Title", "RAJA 2-1 WYDAD"),
        Text("subtitle", "Subtitle", "{competition} {season}"),   # -> "BOTOLA PRO 2026-27"
        Table("rows", "Stats", columns=[Column("team", "Team", kind="team"), Column("value", "Value")],
              default_rows=[], required=["team", "value"], max_rows=6),
    ],
)
```

Field types (`bi_studio/fields.py`):

| Field | Form widget | Passed to `render()` |
|---|---|---|
| `Text(key, label, default)` | text input. The default may use `{competition}`, `{season}` (2026-27), `{season_long}` (2026-2027), `{season_short}` (26/27) | `key=str` |
| `Team(key, label, default)` | team dropdown (the chosen competition's teams) | `key=str` |
| `Color(key, label, default)` | color picker; with `default=None` it is optional (checkbox) | `key="#RRGGBB"` or `None` |
| `Row(...)` | puts `Text` / `Team` / `Color` fields side by side | each field's value |
| `Table(key, label, columns, default_rows, required, max_rows)` | editable table; a `Column` is `text`, `team` (team dropdown) or `number` | `key=list[dict]`, one dict per filled row |
| `Data(key, label, keys=(...), sample=..., validate=...)` | JSON file upload or paste, with error messages | `key=list` (the list found under one of `keys`) |
| `Photo(key, label, placement=..., guides=..., optional=, visible=)` | upload + drag / zoom / rotate editor + fine-tune sliders (rotation is applied by the page). `placement` may be a function of the form values; `optional=True` allows no photo (`key=None`); `visible(values)` hides it |  `key` (PIL image), `key_zoom`, `key_x`, `key_y` |
| `Check(key, label, default)` | checkbox | `key=bool` |
| `CsvImport(key, label, parse=..., sample=...)` | CSV upload that **fills tables** of the form (`parse(df)` returns rows per table key); not passed to `render()` | nothing |
| `Photos(key, label, max_files=20)` | multi-file upload; the page renders the template **once per photo** and offers JPEGs + a ZIP (at most one per template, no `Photo` with it) | `key` (one PIL image per render) |

For a `Photo`, declare where it sits and what to keep clear, and use the same `Placement`
in the render function so the editor matches the post exactly:

```python
PLACEMENT = Placement(height=1430, anchor=(790, -30), pivot=(0.56, 0))  # or Placement() = cover the post

def guide_boxes(values):              # areas to keep faces out of, in post pixels (x0, y0, x1, y1)
    return [(54, 150, 511, 603)]

# in render(): left, top, pw, ph = PLACEMENT.box(photo.width, photo.height, photo_zoom, photo_x, photo_y)
Photo("photo", "Photo", placement=PLACEMENT, guides=guide_boxes)
```

Defaults are written with Botola clubs. In another competition the page swaps them for that competition's teams.

To draw the competition's logo, give `render()` a `competition: str | None = None` argument and call
`league_logo(competition)` (from `brand.py`); the page passes the chosen competition's key.

Use `fit_text()` for any text whose length depends on the input, so long names shrink and then
end with "…" instead of overflowing.

## Contents

- `bi_studio/templates/`: one file per template (`team_ranking.py`, `player_top5.py`, `match_stats.py`), auto-registered
- `bi_studio/fields.py`: the field types a template declares
- `bi_studio/brand.py`: post size, colors, tagline, fonts, logo, background, competitions, teams
- `bi_studio/competitions/`: one JSON file per competition (texts, logo, teams)
- `bi_studio/primitives.py`: shared drawing helpers (`fit_text`, letter-spaced text, tagline, guides)
- `bi_studio/page.py`: the Streamlit page (`bi_studio_page()`): template catalog, and an editor built from the chosen template's fields; caches finished posts and thumbnails
- `bi_studio/photo_editor/`: the drag-and-zoom photo editor (Streamlit component, plain HTML/JS, no build step)
- `bi_studio/teams.json`: every team of every competition (crest, color, crest crop defaults)
- `bi_studio/assets/`: fonts (Montserrat, Bebas Neue, SIL Open Font License), logo, background, crests, flags, competition logos
- `samples/ganvoula.jpg`: sample photo for testing
