# Changelog

All notable changes to this project. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/)
and versions follow [Semantic Versioning](https://semver.org/). Dates are when the change reached `dev`
(and so the live app).

## [Unreleased]

### Added
- `README.md` at the repository root and this changelog (issue #4).

## [0.5.0] - 2026-11-29

### Added
- **Radar comparison** template (new "Comparisons" category, issue #6): 2 to 4 teams or players on one
  radar, their photos side by side on top with a name pill as the legend. Stats from a table or a CSV
  import; each value shown beside its point with a choice of outline color; "Lower is better" flips an
  axis; optional Min / Max per stat.
- Form building blocks any template can use: a checkbox field and table column, a CSV import that fills
  tables and color pickers, photos that are optional or only shown when needed, photo slots, and color
  pickers labeled with a typed name.

### Fixed
- Adding a row to a one-column table crashed with pandas 3.

### Removed
- `plan.md` from the repository (the owner keeps it privately).

## [0.4.0] - 2026-11-28

### Added
- **Photo frame** template (new "Photo posts" category): #OTD / #TBT style. Upload several photos at once;
  each becomes a post, shown full width over a blurred copy of itself. Download each as a JPEG or all as a ZIP.
- `.jfif`, `.pjpeg` and `.pjp` photo uploads.

### Changed
- The template categories in the catalog are a dropdown instead of buttons.

## [0.3.0] - 2026-11-18

### Added
- Photo rotation: a round handle and Shift + scroll in the photo editor, a Rotation slider and ±90° buttons
  in "Fine-tune position".

### Fixed
- The photo editor no longer crashes when the server still runs older code after a deploy.

## [0.2.0] - 2026-11-15

### Added
- **Competitions:** a Competition dropdown in BI Studio with the Botola Pro, the CAF Champions League,
  the CAF Confederation Cup and AFCON 2027. It sets the teams, the competition logo and the default texts.
  One JSON file per competition; a new season needs no code.
- 27 CAF club crests and 48 national team flags.

## [0.1.0] - 2026-11-07

First version deployed for the team on Streamlit Community Cloud.

### Added
- **BI Studio:** a template catalog with previews and six templates: Team ranking, Player top 5,
  Match stats, Player stats, Player list and Player heatmap. A drag-and-zoom photo editor with safe-area guides.
- Team login with a hashed password stored in Streamlit secrets, a log-out button and "Remember me (7 days)".
- Botola Pro logo on the posts.

### Fixed
- The Cloud health check timing out at start-up.
- Deployment blockers: pinned dependencies for Python 3.11, no secrets in the repository.

## Before 0.1.0 (2024 - 2026-10)

The Charts app: heatmap, shot map, radar, pizza chart, stacked bar chart and goal location charts with
matplotlib and mplsoccer, first as scripts, then as a Streamlit app. BI Studio was added on 2026-10-31.

[Unreleased]: https://github.com/hamza99-elback/botola-insights-viz/compare/dcabc06...dev
[0.5.0]: https://github.com/hamza99-elback/botola-insights-viz/compare/145a7e9...dcabc06
[0.4.0]: https://github.com/hamza99-elback/botola-insights-viz/compare/b8c9d6e...145a7e9
[0.3.0]: https://github.com/hamza99-elback/botola-insights-viz/compare/8bebdd4...b8c9d6e
[0.2.0]: https://github.com/hamza99-elback/botola-insights-viz/compare/d78ab1c...8bebdd4
[0.1.0]: https://github.com/hamza99-elback/botola-insights-viz/compare/49cd7e4...d78ab1c
