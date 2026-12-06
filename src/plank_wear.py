"""
Plank wear over a race and the ride-height trade-off.

Chain of the model:
  1. A generic lap = a few speed bands, each covering a share of the lap distance.
  2. In each band the car sits at its equilibrium height h_eq(v) (ride_model.py).
  3. Around h_eq the real height moves: bumps, kerbs, braking pitch (sigma_road)
     plus downforce fluctuations (gusts, yaw) divided by the effective stiffness.
     Modelled as a Gaussian of mean h_eq and std sigma.
  4. Plank wears only when h < 0 (contact). Wear rate is proportional to how
     deep the springs push the plank into the track (Archard-type law), i.e.
     to E[max(0, -h)], which has a closed form for a Gaussian.
  5. Race wear varies from race to race (track surface, kerb use, wind):
     log-normal spread -> probability of ending below 8 mm = disqualification.
  6. Lap-time gain from the extra downforce of running lower.

Tags: [REG] FIA 2026 rules, [ASSUMPTION] teaching value, not team data.
"""
import math
import ride_model as rm

# --- Generic circuit [ASSUMPTION] -------------------------------------------
LAP_KM = 5.0
LAPS = 57
SPEED_BANDS = [   # (speed km/h, share of lap distance)
    (100, 0.08), (150, 0.12), (200, 0.15), (250, 0.20), (300, 0.30), (330, 0.15),
]

SIGMA_ROAD_MM = 3.0        # [ASSUMPTION] std of height variation from bumps / kerbs / pitch
AERO_FLUCT = 0.05          # [ASSUMPTION] std of downforce fluctuation, 5 % of mean
K_WEAR = 0.010             # mm of wear per km driven with 1 mm mean penetration [ASSUMPTION]
RACE_SPREAD = 0.35         # [ASSUMPTION] log-normal std of race-to-race wear variation
LAPTIME_S_PER_PCT = 0.02   # s/lap per 1 % of downforce [ASSUMPTION]
H_REF_MM = 45.0            # reference static height for lap-time deltas
MECH_PENALTY_S = 0.15      # s/lap lost per +100 % heave stiffness vs reference (tyre load
                           # variation over bumps -> less mechanical grip) [ASSUMPTION]
K_SUSP_REF = 1200.0        # N/mm reference suspension heave rate


def _phi(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2 * math.pi)


def _Phi(x):
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def mean_penetration(mu, sigma):
    """E[max(0, -h)] for h ~ N(mu, sigma) (mm)."""
    z = mu / sigma
    return sigma * _phi(z) - mu * (1 - _Phi(z))


def band_state(v, h_static, k, fuel_kg):
    h, bottomed = rm.equilibrium_height(v, h_static, k, fuel_kg)
    # Effective stiffness, kept between 25 % of the springs (near-unstable platform)
    # and 100 % (in the stall zone dF/dh > 0, but bump stops are not modelled).
    k_eff = min(max(rm.platform_stiffness(h, v, k), 0.25 * k), k)
    sigma = math.hypot(SIGMA_ROAD_MM, AERO_FLUCT * rm.downforce_n(h, v) / k_eff)
    return h, sigma, bottomed


def race_wear_mm(h_static, k=None, laps=LAPS):
    """Expected plank wear over a race (mm), fuel burning linearly to zero."""
    k = rm.k_total() if k is None else k
    wear = 0.0
    for lap in range(laps):
        fuel = rm.FUEL_START_KG * (1 - (lap + 0.5) / laps)
        for v, share in SPEED_BANDS:
            h, sigma, _ = band_state(v, h_static, k, fuel)
            wear += K_WEAR * share * LAP_KM * mean_penetration(h, sigma)
    return wear


def dsq_probability(expected_wear):
    """P(race wear > 2 mm [REG]) with log-normal race-to-race spread."""
    if expected_wear <= 0:
        return 0.0
    mu_ln = math.log(expected_wear) - 0.5 * RACE_SPREAD ** 2   # keeps the mean
    z = (math.log(rm.WEAR_LIMIT_MM) - mu_ln) / RACE_SPREAD
    return 1 - _Phi(z)


def lap_cla(h_static, k=None, fuel_kg=None):
    """Distance-weighted ClA over the lap (aero-relevant bands, v >= 200 km/h)."""
    k = rm.k_total() if k is None else k
    fuel = rm.FUEL_START_KG / 2 if fuel_kg is None else fuel_kg
    num = den = 0.0
    for v, share in SPEED_BANDS:
        if v < 200:
            continue
        h, _, _ = band_state(v, h_static, k, fuel)
        num += share * rm.cla(h)
        den += share
    return num / den


def laptime_delta_s(h_static, k_susp=None):
    """
    Lap-time change (s) vs the reference car (H_REF_MM, K_SUSP_REF).
    Negative = faster. Aero gain from ClA + mechanical-grip penalty of stiff springs.
    """
    k_susp = rm.K_SUSP_N_MM if k_susp is None else k_susp
    k = rm.k_total(k_susp)
    ref = lap_cla(H_REF_MM, rm.k_total(K_SUSP_REF))
    aero = -LAPTIME_S_PER_PCT * 100 * (lap_cla(h_static, k) / ref - 1)
    mech = MECH_PENALTY_S * (k_susp / K_SUSP_REF - 1)
    return aero + mech


if __name__ == "__main__":
    k = rm.k_total()
    print(f"k_susp = {rm.K_SUSP_N_MM:.0f} N/mm -> series k = {k:.0f} N/mm")
    print(" h_static | wear (mm) | P(DSQ) | lap delta (s)")
    for hs in range(15, 51, 5):
        w = race_wear_mm(hs, k)
        print(f"   {hs:3d} mm |   {w:5.2f}   | {100*dsq_probability(w):5.1f} % | {laptime_delta_s(hs):+.3f}")
