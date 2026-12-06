"""Generates every figure of the README into figures/. Run: python src/make_figures.py"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

import ride_model as rm
import plank_wear as pw

OUT = Path(__file__).resolve().parent.parent / "figures"
OUT.mkdir(exist_ok=True)

SERIES = ["#257de0", "#f47230", "#00b894"]     # categorical slots 1-3, fixed order
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
CRIT = "#d03b3b"                               # regulation limit / contact zone
AERO = "#191919"

plt.rcParams.update({
    "figure.dpi": 150, "savefig.dpi": 200, "font.size": 10,
    "axes.edgecolor": GRID, "axes.labelcolor": INK2, "axes.titlecolor": INK,
    "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlelocation": "left",
    "xtick.color": INK2, "ytick.color": INK2, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "lines.linewidth": 2,
})

STATICS = [25, 35, 45]                          # static plank heights compared (mm)
K = rm.k_total()


def note(fig, text):
    fig.text(0.01, -0.03, text, fontsize=7.5, color=INK2, ha="left", va="bottom")


def save(fig, name):
    fig.savefig(OUT / name, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def frange(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]


# 1 - Graphical equilibrium at 300 km/h -----------------------------------
def fig_equilibrium():
    hs = frange(0, 50, 251)
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    ax.plot(hs, [rm.downforce_n(h, 300) / 1000 for h in hs], color=AERO, lw=2.4,
            label="Downforce F(h) at 300 km/h")
    for c, h0 in zip(SERIES, STATICS):
        ax.plot(hs, [max(K * (h0 - h), 0) / 1000 for h in hs], color=c, lw=2,
                label=f"Spring force, static height {h0} mm")
        he, _ = rm.equilibrium_height(300, h0)
        fe = rm.downforce_n(he, 300) / 1000
        ax.plot(he, fe, "o", ms=8, color=c, mec="white", mew=2, zorder=5)
        off = (10, -14) if he < rm.H_STALL_MM else (8, 6)
        ax.annotate(f"{he:.1f} mm", (he, fe), xytext=off, textcoords="offset points",
                    fontsize=9, color=INK)
    ax.axvspan(0, rm.H_STALL_MM, color=GRID, alpha=0.6, lw=0)
    ax.text(rm.H_STALL_MM / 2, 1.0, "floor\nstall", ha="center", fontsize=8, color=INK2)
    ax.set_xlim(0, 50); ax.set_ylim(0, 28)
    ax.set_xlabel("Plank height above the track, h (mm)")
    ax.set_ylabel("Force (kN)")
    ax.set_title("Where springs and downforce balance at 300 km/h")
    ax.legend(loc="upper right", fontsize=8.5)
    note(fig, "Dots = dynamic ride height. Lower = more downforce = more compression: the two "
              "curves meet much lower than a fixed load would suggest. All values [ASSUMPTION].")
    save(fig, "01_equilibrium_300kmh.png")


# 2 - Ride height vs speed ---------------------------------------------------
def fig_height_vs_speed():
    vs = frange(0, 340, 69)
    fig, ax = plt.subplots(figsize=(7.5, 4.4))
    for c, h0 in zip(SERIES, STATICS):
        ax.plot(vs, [rm.equilibrium_height(v, h0)[0] for v in vs], color=c,
                label=f"Static {h0} mm")
    ax.axhline(0, color=CRIT, lw=1.5)
    ax.text(5, 0.8, "track surface: plank contact = wear", color=INK, fontsize=8.5)
    ax.axvline(300, color=INK2, lw=1, ls="--")
    ax.set_xlim(0, 340); ax.set_ylim(-1, 50)
    ax.set_xlabel("Speed (km/h)"); ax.set_ylabel("Mean plank height (mm)")
    ax.set_title("The car sinks faster than linearly with speed")
    ax.legend(loc="upper right", fontsize=9)
    note(fig, "Mean height only, no bumps. Downforce grows with v² AND with the lower height it "
              "causes. No fuel on board. [ASSUMPTION]")
    save(fig, "02_height_vs_speed.png")


# 3 - Wear and disqualification risk vs static height ------------------------
def fig_wear_risk():
    hs = frange(12, 50, 77)
    wear = [pw.race_wear_mm(h) for h in hs]
    risk = [100 * pw.dsq_probability(w) for w in wear]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10, 4.2))
    a1.plot(hs, wear, color=SERIES[0])
    a1.axhline(rm.WEAR_LIMIT_MM, color=CRIT, lw=1.5)
    a1.text(49, rm.WEAR_LIMIT_MM + 0.07, "limit 10 → 8 mm [REG]", ha="right", fontsize=8.5)
    a1.set_xlabel("Static plank height (mm)"); a1.set_ylabel("Expected race wear (mm)")
    a1.set_title("Plank wear over a race")
    a2.plot(hs, risk, color=SERIES[0])
    a2.set_xlabel("Static plank height (mm)"); a2.set_ylabel("Probability (%)")
    a2.set_title("Risk of ending below 8 mm (DSQ)")
    for a in (a1, a2):
        a.set_xlim(12, 50)
    fig.tight_layout()
    note(fig, "57 laps x 5 km, bumps σ = 3 mm, ±5 % downforce noise, race-to-race spread ±35 %. "
              "Wear law and every coefficient are [ASSUMPTION]; only the 2 mm limit is [REG].")
    save(fig, "03_wear_and_dsq_risk.png")


# 4 - The trade-off: lap time vs static height, by suspension stiffness -------
def fig_tradeoff():
    hs = frange(12, 50, 77)
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for c, ks in zip(SERIES, (800, 1200, 1800)):
        k = rm.k_total(ks)
        lt = [pw.laptime_delta_s(h, ks) for h in hs]
        ok = [(h, t) for h, t in zip(hs, lt) if pw.dsq_probability(pw.race_wear_mm(h, k)) <= 0.01]
        hb, tb = min(ok, key=lambda p: p[1])
        ax.plot(hs, lt, color=c, label=f"Heave rate {ks} N/mm  ·  best legal {hb:.1f} mm, {tb:+.2f} s")
        ax.plot(hb, tb, "o", ms=9, color=c, mec="white", mew=2, zorder=5)
    ax.axhline(0, color=INK2, lw=1)
    ax.set_xlim(12, 50)
    ax.set_xlabel("Static plank height (mm)"); ax.set_ylabel("Lap time vs reference (s)")
    ax.set_title("Fastest legal set-up: run as low as the plank allows")
    ax.legend(loc="upper left", fontsize=9)
    note(fig, "Dot = fastest static height with DSQ risk ≤ 1 %. Reference: 45 mm, 1200 N/mm. "
              "0.02 s per 1 % downforce, 0.15 s per +100 % stiffness. All [ASSUMPTION].")
    save(fig, "04_tradeoff_laptime.png")


if __name__ == "__main__":
    fig_equilibrium()
    fig_height_vs_speed()
    fig_wear_risk()
    fig_tradeoff()
    print("figures written to", OUT)
