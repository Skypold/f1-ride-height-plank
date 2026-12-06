"""
Export real 2026 lap profiles from FastF1 (measured data) for the ride-height model.

For each Grand Prix: the race's fastest lap, resampled every 10 m:
    distance_m, speed_kmh, ax_g (longitudinal acceleration, + = accelerating),
    ay_g (lateral acceleration from the X/Y trajectory), throttle, brake
Written to data/tracks/<slug>.csv, plus data/tracks/index.json (name, laps, lap length).

[MEASURED] speed, throttle, brake, position (FastF1 car_data / pos_data, ~4-5 Hz).
[DERIVED]  ax and ay: computed from speed and trajectory, smoothed -> approximate.
FastF1 does NOT provide ride height or suspension data.

Run (Windows, from this folder):  python src\\fastf1_profile.py
Optional: python src\\fastf1_profile.py "Italian Grand Prix" "Las Vegas Grand Prix"
"""
import json
import sys
from pathlib import Path

import numpy as np
import fastf1

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "tracks"
CACHE = ROOT / "data" / "cache"
YEAR = 2026
DEFAULT_GPS = [
    "Italian Grand Prix", "Las Vegas Grand Prix", "Belgian Grand Prix", "United States Grand Prix",
    "Chinese Grand Prix", "Bahrain Grand Prix", "Monaco Grand Prix", "Azerbaijan Grand Prix",
    "British Grand Prix", "Qatar Grand Prix",
]
STEP_M = 10.0


def smooth(x, n=5):
    k = np.ones(n) / n
    return np.convolve(np.pad(x, n // 2, mode="edge"), k, mode="valid")


def profile(gp):
    s = fastf1.get_session(YEAR, gp, "R")
    s.load(laps=True, telemetry=True, weather=False, messages=False)
    lap = s.laps.pick_quicklaps().pick_fastest()
    tel = lap.get_telemetry().add_distance()
    d = tel["Distance"].to_numpy(float)
    keep = np.r_[True, np.diff(d) > 0.1]                    # strictly increasing distance
    tel, d = tel[keep], d[keep]
    grid = np.arange(0, d[-1], STEP_M)
    v = np.interp(grid, d, tel["Speed"].to_numpy(float)) / 3.6           # m/s
    x = np.interp(grid, d, tel["X"].to_numpy(float)) / 10                # FastF1 X/Y in 1/10 m
    y = np.interp(grid, d, tel["Y"].to_numpy(float)) / 10
    thr = np.interp(grid, d, tel["Throttle"].to_numpy(float))
    brk = np.interp(grid, d, tel["Brake"].to_numpy(float).astype(float))
    vs = smooth(v, 5)
    ax = vs * np.gradient(vs, STEP_M) / 9.81                             # a = v dv/ds
    xs, ys = smooth(x, 9), smooth(y, 9)
    dx, dy = np.gradient(xs, STEP_M), np.gradient(ys, STEP_M)
    ddx, ddy = np.gradient(dx, STEP_M), np.gradient(dy, STEP_M)
    curv = np.abs(dx * ddy - dy * ddx) / np.maximum((dx * dx + dy * dy) ** 1.5, 1e-9)
    ay = np.clip(smooth(vs * vs * curv, 5) / 9.81, 0, 6)
    rows = np.column_stack([grid, v * 3.6, np.clip(ax, -6, 3), ay, thr, brk])
    slug = gp.lower().replace(" grand prix", "").replace(" ", "_")
    np.savetxt(OUT / f"{slug}.csv", rows, delimiter=",", fmt="%.3f",
               header="distance_m,speed_kmh,ax_g,ay_g,throttle,brake", comments="")
    return {"slug": slug, "name": gp, "laps": int(s.total_laps or s.laps["LapNumber"].max()),
            "lap_m": round(float(d[-1]), 1), "lap_time_s": round(lap["LapTime"].total_seconds(), 3),
            "driver": str(lap["Driver"]), "vmax_kmh": round(float(v.max() * 3.6), 1)}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    fastf1.Cache.enable_cache(str(CACHE))
    gps = sys.argv[1:] or DEFAULT_GPS
    idx_path = OUT / "index.json"
    index = {t["slug"]: t for t in json.loads(idx_path.read_text())} if idx_path.exists() else {}
    for gp in gps:
        try:
            info = profile(gp)
            index[info["slug"]] = info
            print(f"OK   {gp}: {info['lap_m']:.0f} m, {info['laps']} laps, vmax {info['vmax_kmh']} km/h")
        except Exception as e:                               # keep going if one GP fails
            print(f"FAIL {gp}: {e}")
    idx_path.write_text(json.dumps(list(index.values()), indent=1))
    print("written to", OUT)


if __name__ == "__main__":
    main()
