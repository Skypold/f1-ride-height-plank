"""
Race-long plank wear on a real lap profile (FastF1 export) or on a generic lap.

For every 10 m of the lap: speed and longitudinal acceleration -> front / rear
plank heights (car2d.solve) -> height of each of the 3 holes -> expected
penetration below the track with bumps (Gaussian) -> wear.

Wear law not measured: K and the reference static heights (22 / 40 mm) are chosen
together so that the reference car wears about 0.5-1.3 mm at its worst hole on
real 2026 laps. [PUBLIC] anchor:
cars disqualified in 2025 measured 8.4-8.9 mm against a 9 mm limit (10 mm new),
i.e. teams normally run close to the allowed wear.
"""
import csv
import json
import math
from pathlib import Path

import car2d as car

DATA = Path(__file__).resolve().parent.parent / "data" / "tracks"

SIGMA_ROAD_MM = 3.0          # [ASSUMPTION] bumps / kerbs at the axles on an average track
BUMPY = {"united_states": 4.0, "las_vegas": 4.0, "bahrain": 4.0}
# [PUBLIC] these tracks are described as bumpy in the 2023-2025 plank DSQ reports
# (FIA bulletin COTA 2023, Sauber Bahrain 2025, McLaren Las Vegas 2025); the 4 mm value is [ASSUMPTION].
AERO_FLUCT = 0.05            # [ASSUMPTION] downforce noise (gusts, yaw, porpoising onset)
K_WEAR = {"plank": 0.040, "titanium": 0.016}   # mm per km per mm of mean penetration [ASSUMPTION, calibrated]
RACE_SPREAD = 0.35           # [ASSUMPTION] race-to-race spread of wear (log-normal)
LAPTIME_S_PER_PCT = 0.02     # [ASSUMPTION] s/lap per 1 % downforce where grip is aero-limited
BALANCE_TARGET = 0.40        # [ASSUMPTION] front aero balance the driver wants in fast corners
BALANCE_S_PER_PCT2 = 0.010   # [ASSUMPTION] s/lap per (1 % balance error)^2


# --- Lap profiles ---------------------------------------------------------------
def slm_flag(v, ax, ay, throttle):
    """Straight-line mode open: full throttle, fast, (almost) no cornering. [ASSUMPTION] zones"""
    return v > 220 and throttle > 95 and ay < 0.8 and ax > -0.3


def load_track(slug):
    """Real lap: list of (distance m, speed km/h, ax g, ay g, straight-line mode open)."""
    with open(DATA / f"{slug}.csv") as f:
        rows = []
        for r in csv.DictReader(f):
            d, v, ax, ay, th = (float(r[k]) for k in ("distance_m", "speed_kmh", "ax_g", "ay_g", "throttle"))
            rows.append((d, v, ax, ay, slm_flag(v, ax, ay, th)))
    info = {t["slug"]: t for t in json.loads((DATA / "index.json").read_text())}[slug]
    return rows, info


def generic_lap(step=10.0):
    """
    Synthetic 5.2 km lap from straights and corners (quasi-steady lap simulation),
    used until FastF1 profiles are available. [ASSUMPTION]
    """
    layout = [(900, 60, 90), (300, 25, 120), (500, 150, 60), (700, 40, 90), (250, 300, 45),
              (400, 80, 70), (800, 20, 150), (300, 120, 60), (200, 200, 40)]   # straight m, radius m, angle deg
    s, vmax, R = [], [], []
    d = 0.0
    for straight, r, ang in layout:
        for _ in range(int(straight / step)):
            s.append(d); R.append(math.inf); d += step
        for _ in range(max(1, int(r * math.radians(ang) / step))):
            s.append(d); R.append(r); d += step
    mu, m = 1.7, car.CAR_MASS_KG + 35
    def corner_v(r):            # mu*(m g + q ClA) = m v^2 / r, ClA ~ 3
        if math.isinf(r):
            return 340 / 3.6
        k = 0.5 * car.RHO * 3.0 * mu / m
        return min(math.sqrt(mu * car.G / (1 / r - k)) if 1 / r > k else 340 / 3.6, 340 / 3.6)
    vlim = [corner_v(r) for r in R]
    n = len(s)
    v = vlim[:]
    for i in range(1, n):       # acceleration: power and grip limited
        a = min(1.2, 520e3 / (m * max(v[i - 1], 5)) / car.G) * car.G - 0.5 * car.RHO * car.CDA_M2 * v[i - 1] ** 2 / m
        v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * max(a, 0) * step))
    for i in range(n - 2, -1, -1):  # braking: grip + downforce + drag
        a = (mu * (m * car.G + 0.5 * car.RHO * 3.0 * v[i + 1] ** 2) + 0.5 * car.RHO * car.CDA_M2 * v[i + 1] ** 2) / m
        v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * a * step))
    rows = []
    for i in range(n):
        vn = v[(i + 1) % n]
        ax = (vn ** 2 - v[i] ** 2) / (2 * step) / car.G
        ay = 0 if math.isinf(R[i]) else v[i] ** 2 / R[i] / car.G
        rows.append((s[i], v[i] * 3.6, ax, ay, slm_flag(v[i] * 3.6, ax, ay, 100 if ax > 0 else 0)))
    return rows, {"slug": "generic", "name": "Generic circuit", "laps": 57, "lap_m": d}


# --- Wear -------------------------------------------------------------------------
def _phi(x): return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)
def _Phi(x): return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def mean_pen(mu, sigma):
    z = mu / sigma
    return sigma * _phi(z) - mu * (1 - _Phi(z))


USE_SLM = True                # False = straight-line mode forbidden (wet race scenario)


def lap_state(rows, fuel, setup, sigma_road=None):
    """Per point: hole heights and sigma. setup = dict(hF0, hR0, kF, kR)."""
    sigma_road = SIGMA_ROAD_MM if sigma_road is None else sigma_road
    out = []
    for d, v, ax, ay, slm in rows:
        slm = slm and USE_SLM
        hF, hR = car.solve(v, ax, fuel, slm=slm, **setup)
        aF, aR, cla, _ = car.aero(hF, hR, v, slm)
        sF = math.hypot(sigma_road, AERO_FLUCT * aF / setup["kF"])
        sR = math.hypot(sigma_road, AERO_FLUCT * aR / setup["kR"])
        holes = {}
        for name, (x, _) in car.HOLES.items():
            w = x / car.WHEELBASE_M
            holes[name] = (car.plank_height(hF, hR, x), (1 - w) * sF + w * sR)
        out.append((d, v, ax, ay, hF, hR, cla, aF / (aF + aR), holes))
    return out


def lap_wear(states, step_km):
    w = {k: 0.0 for k in car.HOLES}
    for st in states:
        for name, (h, s) in st[8].items():
            w[name] += K_WEAR[car.HOLES[name][1]] * step_km * mean_pen(h, s)
    return w


def race(rows, info, setup=None, laps=None):
    """Expected wear per hole over a race (mm), DSQ probability, lap-time delta inputs."""
    setup = setup or default_setup()
    laps = laps or info["laps"]
    step_km = (rows[1][0] - rows[0][0]) / 1000
    fuels = [car.FUEL_START_KG, car.FUEL_START_KG / 2, 0.0]
    sig = BUMPY.get(info["slug"], SIGMA_ROAD_MM)
    st = [lap_state(rows, f, setup, sig) for f in fuels]
    w3 = [lap_wear(s, step_km) for s in st]
    wear = {k: laps * (w3[0][k] + 4 * w3[1][k] + w3[2][k]) / 6 for k in car.HOLES}   # Simpson over fuel burn
    p_ok = 1.0
    for k, w in wear.items():
        p_ok *= 1 - dsq_prob(w)
    return {"wear": wear, "p_dsq": 1 - p_ok, "mid": st[1]}


def dsq_prob(w):
    if w <= 0:
        return 0.0
    mu = math.log(w) - 0.5 * RACE_SPREAD ** 2
    return 1 - _Phi((math.log(car.WEAR_LIMIT_MM) - mu) / RACE_SPREAD)


def aero_score(states):
    """Mean ClA and balance where the car is grip-limited by aero (fast corners, braking)."""
    n = c = b = 0.0
    for d, v, ax, ay, hF, hR, cla, bal, _ in states:
        if v > 150 and (ay > 1.5 or ax < -1.5):
            wgt = v * v
            n += wgt; c += wgt * cla; b += wgt * bal
    return (c / n, b / n) if n else (float("nan"), float("nan"))


def default_setup():
    return {"hF0": car.H_FRONT_STATIC, "hR0": car.H_REAR_STATIC, "kF": car.K_SUSP_F, "kR": car.K_SUSP_R}


def laptime_delta(states, ref):
    cla, bal = aero_score(states)
    return (-LAPTIME_S_PER_PCT * 100 * (cla / ref - 1)
            + BALANCE_S_PER_PCT2 * (100 * (bal - BALANCE_TARGET)) ** 2)


if __name__ == "__main__":
    import sys
    rows, info = load_track(sys.argv[1]) if len(sys.argv) > 1 else generic_lap()
    print(f"{info['name']}: {len(rows)} points, {rows[-1][0]:.0f} m, vmax {max(r[1] for r in rows):.0f} km/h, "
          f"min ax {min(r[2] for r in rows):.1f} g")
    r = race(rows, info)
    print("wear per hole (mm):", {k: round(v, 2) for k, v in r["wear"].items()}, f" P(DSQ) {100 * r['p_dsq']:.1f} %")
    cla, bal = aero_score(r["mid"])
    print(f"aero-limited ClA {cla:.2f}, balance {100 * bal:.1f} % front")
