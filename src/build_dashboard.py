"""Embed the FastF1 lap profiles into the dashboard. Run: python src/build_dashboard.py
Writes dashboard/index.html (complete page) from dashboard/template.html."""
import csv
import json
from pathlib import Path

import race2d as rc

ROOT = Path(__file__).resolve().parent.parent
STEP = 20.0     # m, coarser than the 10 m export to keep the page light


def short(name):
    n = name.replace(" Grand Prix", "")
    return {"United States": "Austin", "Italian": "Monza", "Belgian": "Spa", "Las Vegas": "Las Vegas",
            "British": "Silverstone", "Azerbaijan": "Baku", "Chinese": "Shanghai", "Bahrain": "Bahrain",
            "Monaco": "Monaco", "Qatar": "Qatar"}.get(n, n)


def build(full_page=True):
    index = json.loads((rc.DATA / "index.json").read_text())
    tracks = []
    for t in index:
        rows, _ = rc.load_track(t["slug"])
        k = max(1, round(STEP / (rows[1][0] - rows[0][0])))
        pts = [[round(d), round(v, 1), round(ax, 2), round(ay, 2), int(s)] for d, v, ax, ay, s in rows[::k]]
        tracks.append({"slug": t["slug"], "name": t["name"].replace(" Grand Prix", ""), "short": short(t["name"]),
                       "laps": t["laps"], "lap": pts[-1][0], "driver": t.get("driver", ""), "p": pts})
    tracks.sort(key=lambda t: t["short"])
    html = (ROOT / "dashboard" / "template.html").read_text(encoding="utf-8")
    html = html.replace("/*TRACKS*/[]", json.dumps(tracks, separators=(",", ":")))
    (ROOT / "dashboard" / "artifact.html").write_text(html, encoding="utf-8")
    head, rest = html.split("</style>", 1)
    page = ('<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n' + head + "</style>\n</head>\n<body>"
            + rest + "</body>\n</html>\n")
    (ROOT / "dashboard" / "index.html").write_text(page, encoding="utf-8")
    print(f"{len(tracks)} tracks embedded, {len(page) / 1024:.0f} KB")


if __name__ == "__main__":
    build()
