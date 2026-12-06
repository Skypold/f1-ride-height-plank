"""Figures of the two-axle model on real 2026 laps. Run: python src/make_figures2d.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import car2d as car
import race2d as rc
from make_figures import INK, INK2, GRID, CRIT, SERIES, note, save

OUT = Path(__file__).resolve().parent.parent / "figures"
HOLE_COL = {"front": SERIES[0], "middle": SERIES[2], "rear": SERIES[1]}


def tracks():
    p = rc.DATA / "index.json"
    return [t["slug"] for t in json.loads(p.read_text())] if p.exists() else []


def fig_lap_trace(slug="italian"):
    rows, info = rc.load_track(slug)
    st = rc.lap_state(rows, car.FUEL_START_KG / 2, rc.default_setup())
    d = [s[0] / 1000 for s in st]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True, gridspec_kw={"height_ratios": [1, 1.6]})
    a1.plot(d, [s[1] for s in st], color=INK, lw=1.6)
    a1.set_ylabel("Speed (km/h)")
    a1.set_title(f"{info['name']} 2026: where the plank gets close to the track")
    for name in car.HOLES:
        a2.plot(d, [s[8][name][0] for s in st], color=HOLE_COL[name], lw=1.8, label=f"{name} hole")
    a2.axhline(0, color=CRIT, lw=1.5)
    a2.set_ylabel("Mean plank height (mm)")
    a2.set_xlabel("Distance along the lap (km)")
    a2.legend(loc="upper right", fontsize=9, ncol=3)
    a2.set_ylim(min(-2, a2.get_ylim()[0]), None)
    fig.tight_layout()
    note(fig, f"[MEASURED] speed of {info['driver']}'s fastest race lap (FastF1). [DERIVED] acceleration. "
              "Heights from the model, half fuel, reference set-up [ASSUMPTION]. Rear hole lowest at top speed, front hole under braking.")
    save(fig, "05_lap_trace_heights.png")


def fig_tracks():
    res = []
    for slug in tracks():
        rows, info = rc.load_track(slug)
        r = rc.race(rows, info)
        res.append((info["name"].replace(" Grand Prix", ""), r["wear"], r["p_dsq"]))
    res.sort(key=lambda t: max(t[1].values()))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 0.45 * len(res) + 1.6), sharey=True,
                                 gridspec_kw={"width_ratios": [1.6, 1]})
    y = range(len(res))
    for i, name in enumerate(car.HOLES):
        a1.barh([j + (i - 1) * 0.26 for j in y], [r[1][name] for r in res], height=0.24,
                color=HOLE_COL[name], label=f"{name} hole")
    a1.axvline(car.WEAR_LIMIT_MM, color=CRIT, lw=1.5)
    a1.set_yticks(list(y)); a1.set_yticklabels([r[0] for r in res])
    a1.set_xlabel("Expected race wear (mm)"); a1.set_title("Same set-up, different tracks")
    a1.legend(loc="lower right", fontsize=8.5)
    a2.barh(list(y), [100 * r[2] for r in res], height=0.5, color=SERIES[0])
    for j, r in enumerate(res):
        a2.text(100 * r[2] + 0.5, j, f"{100 * r[2]:.0f} %", va="center", fontsize=8.5, color=INK)
    a2.set_xlabel("DSQ risk (%)"); a2.set_title("Risk of ending below 8 mm")
    a1.grid(axis="y", visible=False); a2.grid(axis="y", visible=False)
    fig.tight_layout()
    note(fig, "Real lap profiles [MEASURED], bumps σ = 3 mm, 4 mm on tracks reported bumpy [PUBLIC/ASSUMPTION]. "
              "FastF1 does not measure bumpiness.")
    save(fig, "06_wear_by_track.png")
    return res


def fig_setup_map(slug="las_vegas"):
    rows, info = rc.load_track(slug)
    ref = rc.aero_score(rc.race(rows, info)["mid"])[0]
    hFs = [14 + 2 * i for i in range(12)]
    hRs = [30 + 3 * i for i in range(13)]
    lt, ok = [], []
    for hF in hFs:
        row_t, row_ok = [], []
        for hR in hRs:
            s = dict(hF0=hF, hR0=hR, kF=car.K_SUSP_F, kR=car.K_SUSP_R)
            r = rc.race(rows, info, s)
            row_t.append(rc.laptime_delta(r["mid"], ref)); row_ok.append(r["p_dsq"] <= 0.01)
        lt.append(row_t); ok.append(row_ok)
    fig, ax = plt.subplots(figsize=(8, 5))
    im = ax.imshow(lt, origin="lower", cmap="Blues_r", aspect="auto",
                   extent=[hRs[0] - 1.5, hRs[-1] + 1.5, hFs[0] - 1, hFs[-1] + 1])
    for i, hF in enumerate(hFs):
        for j, hR in enumerate(hRs):
            if not ok[i][j]:
                ax.plot(hR, hF, "x", color=CRIT, ms=6, mew=1.5)
    best = min(((lt[i][j], hFs[i], hRs[j]) for i in range(len(hFs)) for j in range(len(hRs)) if ok[i][j]))
    ax.plot(best[2], best[1], "o", ms=11, mfc="none", mec=INK, mew=2)
    ax.annotate(f"fastest legal: {best[1]} / {best[2]} mm, {best[0]:+.2f} s", (best[2], best[1]),
                xytext=(10, 10), textcoords="offset points", fontsize=9, color=INK)
    cb = fig.colorbar(im, ax=ax); cb.set_label("Lap time vs reference (s)", color=INK2)
    ax.grid(False)
    ax.set_xlabel("Static rear height (mm)"); ax.set_ylabel("Static front height (mm)")
    ax.set_title(f"{info['name']}: front / rear set-up map")
    note(fig, "× = DSQ risk above 1 %. Darker = faster. Reference: 22 / 40 mm. All aero and wear coefficients [ASSUMPTION].")
    save(fig, f"07_setup_map_{slug}.png")
    return best


if __name__ == "__main__":
    fig_lap_trace()
    for name, wear, p in fig_tracks():
        print(f"{name:15s}", {k: round(v, 2) for k, v in wear.items()}, f"{100 * p:.1f} %")
    print("best Las Vegas", fig_setup_map())
