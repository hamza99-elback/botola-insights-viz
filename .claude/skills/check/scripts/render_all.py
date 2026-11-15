"""Render every BI Studio template from its default values, for every competition, and save the PNGs.

Usage (from the repo root):  python .claude/skills/check/scripts/render_all.py [out_dir]

Exit code 1 if a template fails to import or render, has the wrong size, or a competition lists a team
that is missing from teams.json or has no crest file.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import logging  # noqa: E402

logging.getLogger("streamlit").setLevel(logging.ERROR)

from bi_studio.brand import ASSETS, H, W, league_logo, load_competitions, load_teams  # noqa: E402
from bi_studio.page import _sample_values  # noqa: E402
from bi_studio.templates import load_templates_with_errors  # noqa: E402


def main() -> int:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(tempfile.gettempdir(), "bi_render_check")
    os.makedirs(out_dir, exist_ok=True)
    templates, errors = load_templates_with_errors()
    failed = False
    for name, err in errors.items():
        print(f"IMPORT FAIL  {name}: {err}")
        failed = True

    teams = load_teams()
    competitions = load_competitions()
    for comp in competitions.values():
        problems = [f"{t}: not in teams.json" for t in comp.teams if t not in teams]
        problems += [f"{t}: crest file {teams[t]['crest']} missing" for t in comp.teams
                     if t in teams and not os.path.exists(os.path.join(ASSETS, "crests", teams[t]["crest"]))]
        if league_logo(comp.key) is None:
            problems.append(f"logo file {comp.logo!r} missing")
        print(f"{'OK' if not problems else 'FAIL'}  competition {comp.key:<22} {len(comp.teams):>2} teams")
        for p in problems:
            print(f"      {p}")
        failed |= bool(problems)

    count = 0
    for comp in competitions.values():
        for t in templates:
            start = time.perf_counter()
            try:
                img = t.render(**_sample_values(t, comp.key))
            except Exception as e:  # noqa: BLE001
                print(f"RENDER FAIL  {comp.key} {t.key}: {type(e).__name__}: {e}")
                failed = True
                continue
            ms = (time.perf_counter() - start) * 1000
            path = os.path.join(out_dir, f"{comp.key}_{t.key}.png")
            img.save(path)
            count += 1
            size_ok = img.size == (W, H)
            failed |= not size_ok
            print(f"{'OK' if size_ok else 'BAD SIZE'}  {comp.key:<22} {t.key:<4} {t.name:<15} {ms:5.0f} ms  -> {path}")
    print(f"\n{count} renders ({len(templates)} templates x {len(competitions)} competitions), "
          f"{len(errors)} import errors -> {'FAIL' if failed else 'PASS'}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
