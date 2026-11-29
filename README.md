# Botola Insights Viz

The tool the Botola Insights team uses to make its Instagram posts (1080 × 1350) about Moroccan football:
the Botola Pro, the CAF Champions League, the CAF Confederation Cup and AFCON 2027.

**Live app:** https://botola-insights-viz.streamlit.app/ (team login required)

It is a [Streamlit](https://streamlit.io/) app with two pages:

- **BI Studio**: fill-in-the-blanks post templates. Pick a competition and a template, fill the form,
  place the photo, download the post.
- **Charts**: the older chart tools (heatmap, shot map, radar, stacked bars, goal locations) built with
  matplotlib and mplsoccer.

## BI Studio templates

| Category | Template | What it makes |
|---|---|---|
| Rankings | Team ranking | Teams ranked on one stat, with crests |
| Rankings | Player top 5 | Top 5 players on one stat, with the leader's photo |
| Rankings | Player list | Top 10 players on one stat, list + photo |
| Match | Match stats | Home vs away stats as bars over a match photo |
| Match | Player stats | One player's numbers in a match, score and rating |
| Players | Player heatmap | A player's heatmap (Sofascore JSON) and key stats |
| Comparisons | Radar comparison | 2 to 4 teams or players on one radar, from a form or a CSV |
| Photo posts | Photo frame | #OTD / #TBT posts: several photos at once, downloaded as JPEGs or a ZIP |

The **Competition** dropdown at the top of BI Studio sets the teams in every form, the competition logo
and the default texts (e.g. "CAF CHAMPIONS LEAGUE 2026-27").

The photo editor lets you drag, zoom and rotate a photo; what you see in the editor is what the post shows.

The full user guide (every template's fields, adding a team, adding a template) is in
[`bi_studio/README.md`](bi_studio/README.md).

## Run it locally

Requirements: **Python 3.11**. The versions in `requirements.txt` are pinned and only tested on 3.11;
newer Python versions can't install some of them.

```bash
git clone https://github.com/hamza99-elback/botola-insights-viz.git
cd botola-insights-viz
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The app is locked until a login is configured:

```bash
python -m botola_insights_app.auth   # asks for a username and password, prints a [auth_basic] block
```

Put that block in `.streamlit/secrets.toml` (ignored by git; `.streamlit/secrets.toml.example` shows the
shape), then start the app:

```bash
streamlit run streamlit_app.py
```

It opens on http://localhost:8501. Edits to the code reload the page automatically.

A dev container (`.devcontainer/`) is also provided for GitHub Codespaces or VS Code.

## Deployment

The app runs on Streamlit Community Cloud and follows the `dev` branch: **every push to `dev` redeploys
the live app.** The login block goes in the app's Settings > Secrets on the Cloud.

After a push that changes Python modules other than `streamlit_app.py`, use **Reboot app** in the Cloud
dashboard: the Cloud can keep the old modules in memory while serving the new files.

## Project structure

```
streamlit_app.py          Entry point (must stay at the root)
botola_insights_app/      App shell: login, sidebar, the Charts page
bi_studio/                BI Studio
  page.py                 The engine: competition picker, catalog, forms, preview, downloads
  templates/              One file per post template, found automatically
  fields.py               The form building blocks a template declares (text, team, table, photo, CSV, ...)
  primitives.py           Shared drawing helpers (text that fits, tagline, photo blending, rotation)
  brand.py                Post size, colors, fonts, logo, teams and competitions
  photo_editor/           The drag / zoom / rotate photo editor (plain HTML and JavaScript)
  teams.json              Every club and national team: crest, color
  competitions/           One JSON file per competition: season, logo, teams
  assets/                 Crests, flags, competition logos, fonts, background
charts/                   Chart classes used by the Charts page (and the Player heatmap template)
data_processing/          Data preparation for the shot map
tools/                    Small helpers (JSON loading)
samples/                  A sample photo for the template previews
```

## Contributing

- **Branches:** work on `dev` (it deploys). `master` is for releases, through a pull request from `dev`.
- **A new post template:** one new file in `bi_studio/templates/`, no UI code; see
  "Adding a template" in [`bi_studio/README.md`](bi_studio/README.md).
- **A new team or season:** edit `bi_studio/teams.json` and `bi_studio/competitions/*.json`, add the crest
  to `bi_studio/assets/crests/` (lowercase file name). No code.
- **Before pushing:** open every template you touched in BI Studio and check the post. Python files must
  compile (`python -m compileall -q bi_studio botola_insights_app charts`).
- **Dependencies:** don't change the pinned versions casually; test the whole set in a clean Python 3.11
  environment. `pyarrow` must stay pinned (a newer one needs numpy 2 and breaks BI Studio).
- **Never commit secrets:** `.streamlit/secrets.toml` and `.env` are ignored; the repository is public.
- **Commit messages:** a short lowercase subject in the imperative ("add radar comparison template"),
  then a plain-English body explaining what and why.
- **Asset file names are case-sensitive** on the Cloud (Linux), even if Windows doesn't care.

## Changelog

See [CHANGELOG.md](CHANGELOG.md).
