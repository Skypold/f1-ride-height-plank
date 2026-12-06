"""
Two-axle ride-height model (heave + pitch): front and rear plank heights, rake,
aero balance, braking / acceleration load transfer, wear at the 3 plank holes.

x axis: metres REARWARD from the front axle (FIA convention: X grows rearward).
Ride heights hF, hR (mm): height of the plank's lower surface, extended to the
front and rear axle lines. Plank height at x: hF + (hR - hF) * x / L.

Tags:
  [REG]        FIA 2026 F1 Technical Regulations (Section C, issue 17) or official F1 figures
  [PUBLIC]     order of magnitude from published articles / research, not team data
  [ASSUMPTION] chosen for teaching
"""
import math

G, RHO = 9.81, 1.20

# --- Regulation -------------------------------------------------------------
WHEELBASE_M = 3.40          # [REG] 2026 maximum wheelbase (3400 mm); teams run near the max
CAR_MASS_KG = 768.0         # [REG] 2026 minimum mass incl. driver
PLANK_NEW_MM, PLANK_MIN_MM = 10.0, 8.0     # [REG] C3.6.1(d)
WEAR_LIMIT_MM = PLANK_NEW_MM - PLANK_MIN_MM
HOLES = {                   # name: (x position m, skid material)
    "front": (0.50, "titanium"),   # [REG] C3.6.1(c) XF = 500 -> 500 mm behind the front axle; skid mandatory C3.6.3
    "middle": (1.80, "plank"),     # [ASSUMPTION] middle hole, exact XC reference not modelled
    "rear": (2.90, "titanium"),    # [REG] on or ahead of XR = -500 -> 500 mm ahead of rear axle; skid optional [ASSUMPTION] fitted
}

# --- Mass and geometry [ASSUMPTION] ----------------------------------------
WEIGHT_FRONT = 0.45         # static front weight share
CG_HEIGHT_M = 0.28          # centre of gravity height
FUEL_X_M = 1.55             # fuel cell behind the driver
FUEL_START_KG = 70.0
CDA_M2 = 1.0                # drag area (2026 cars, straight-line mode off) [ASSUMPTION]
DRAG_HEIGHT_M = 0.45        # height where drag acts

# --- Springs [ASSUMPTION] (per axle, both wheels together) ------------------
K_SUSP_F, K_SUSP_R = 900.0, 450.0     # N/mm suspension rate at the axle: stiff front platform, softer rear for traction
K_TYRE_F, K_TYRE_R = 550.0, 550.0     # N/mm two tyres
ANTI_DIVE, ANTI_SQUAT = 0.30, 0.30    # share of load transfer taken by the wishbone geometry
K_CONTACT = 3000.0                    # N/mm plank / skid on the track when a hole goes below 0 (track takes the load)

# --- Static set-up [ASSUMPTION] --------------------------------------------
H_FRONT_STATIC, H_REAR_STATIC = 22.0, 40.0   # mm, car at rest, no fuel

# --- Aero map [ASSUMPTION], shape from ground-effect wind-tunnel research [PUBLIC]
# Wings: fixed ClA at fixed x. Floor: ClA rises as the floor gets closer to the
# ground, peaks, then stalls (force reduction). The floor 'sees' a weighted
# height near its throat; its centre of pressure moves forward with rake.
FW_CLA, FW_X = 0.55, -0.70     # front wing
RW_CLA, RW_X = 0.85, 3.95      # rear wing + beam wing
FLOOR_CLA, FLOOR_DECAY_MM = 2.60, 40.0
FLOOR_THROAT_X = 1.20          # m, where the floor height matters most
STALL_MM, STALL_DEPTH = 6.0, 0.45
FLOOR_XCP_M = 1.95             # floor centre of pressure at reference rake
FLOOR_XCP_PER_MM = 0.005       # m forward per mm of extra rake
RAKE_REF_MM = 15.0

# --- 2026 active aero [REG principle, ASSUMPTION values] ----------------------
# Straight-line mode: front and rear wing flaps open on straights -> less wing
# downforce and drag. The floor is not active. In the wet the FIA can restrict it,
# which is the plank-wear scenario raised before the season (The Race, Nov 2025).
SLM_WING_FACTOR = 0.35         # wings keep 35 % of their downforce with flaps open [ASSUMPTION]
SLM_DRAG_FACTOR = 0.65         # drag area with flaps open [ASSUMPTION]


def plank_height(hF, hR, x):
    return hF + (hR - hF) * x / WHEELBASE_M


def floor_cla(h_throat):
    h = max(h_throat, 0.0)
    f = FLOOR_CLA * math.exp(-h / FLOOR_DECAY_MM)
    if h < STALL_MM:
        u = (STALL_MM - h) / STALL_MM
        f *= 1 - STALL_DEPTH * u * u
    return f


def aero(hF, hR, v_kmh, slm=False):
    """Return (front axle aero load N, rear axle aero load N, total ClA, drag N).
    slm=True: straight-line mode, wing flaps open."""
    q = 0.5 * RHO * (v_kmh / 3.6) ** 2
    wf = SLM_WING_FACTOR if slm else 1.0
    cf = floor_cla(plank_height(hF, hR, FLOOR_THROAT_X))
    xcp_floor = FLOOR_XCP_M - FLOOR_XCP_PER_MM * ((hR - hF) - RAKE_REF_MM)
    parts = [(FW_CLA * wf, FW_X), (RW_CLA * wf, RW_X), (cf, xcp_floor)]
    front = sum(q * c * (WHEELBASE_M - x) / WHEELBASE_M for c, x in parts)
    total = q * sum(c for c, _ in parts)
    cda = CDA_M2 * (SLM_DRAG_FACTOR if slm else 1.0)
    return front, total - front, total / q if q else sum(c for c, _ in parts), q * cda


def contact_axle_loads(hF, hR):
    """Track reaction on the plank (N) when a hole is below the track, split to the axles."""
    f_front = f_rear = 0.0
    for x, _ in HOLES.values():
        pen = -plank_height(hF, hR, x)
        if pen > 0:
            f = K_CONTACT * pen
            f_front += f * (WHEELBASE_M - x) / WHEELBASE_M
            f_rear += f * x / WHEELBASE_M
    return f_front, f_rear


def compliance(k_susp, k_tyre, anti):
    """mm of ride-height change per N of load transfer (geometry takes 'anti' share)."""
    return (1 - anti) / k_susp + 1 / k_tyre


def solve(v_kmh, ax_g=0.0, fuel_kg=0.0, hF0=None, hR0=None, kF=None, kR=None, slm=False, tol=1e-4):
    """
    Equilibrium front / rear plank heights (mm) at speed v and longitudinal
    acceleration ax (g, negative = braking). Newton iteration on 2 unknowns.
    """
    hF0 = H_FRONT_STATIC if hF0 is None else hF0
    hR0 = H_REAR_STATIC if hR0 is None else hR0
    kF = K_SUSP_F if kF is None else kF
    kR = K_SUSP_R if kR is None else kR
    L = WHEELBASE_M
    cF_aero, cR_aero = 1 / kF + 1 / K_TYRE_F, 1 / kR + 1 / K_TYRE_R     # aero load: full spring
    fuel_w = fuel_kg * G
    m = CAR_MASS_KG + fuel_kg

    def residual(h):
        hF, hR = h
        aF, aR, _, drag = aero(hF, hR, v_kmh, slm)
        dF = (-m * ax_g * G * CG_HEIGHT_M - drag * DRAG_HEIGHT_M) / L       # to front axle
        antiF = ANTI_DIVE if ax_g < 0 else ANTI_SQUAT
        cF_lt = compliance(kF, K_TYRE_F, antiF)
        cR_lt = compliance(kR, K_TYRE_R, antiF)
        fuelF = fuel_w * (L - FUEL_X_M) / L
        fuelR = fuel_w - fuelF
        cF_g, cR_g = contact_axle_loads(hF, hR)            # track pushing the plank up
        tF = hF0 - cF_aero * (aF + fuelF - cF_g) - cF_lt * dF
        tR = hR0 - cR_aero * (aR + fuelR - cR_g) + cR_lt * dF
        return [hF - tF, hR - tR]

    h = [hF0, hR0]
    for _ in range(60):
        r = residual(h)
        if abs(r[0]) + abs(r[1]) < tol:
            break
        e = 0.01
        J = []
        for j in range(2):
            hp = list(h); hp[j] += e
            rp = residual(hp)
            J.append([(rp[i] - r[i]) / e for i in range(2)])
        a, b, c, d = J[0][0], J[1][0], J[0][1], J[1][1]          # J[col][row]
        det = a * d - b * c
        dx = (-r[0] * d + b * r[1]) / det
        dy = (-a * r[1] + c * r[0]) / det
        h = [h[0] + 0.8 * dx, h[1] + 0.8 * dy]
    return h[0], h[1]


def aero_balance(hF, hR, v_kmh=250):
    aF, aR, _, _ = aero(hF, hR, v_kmh)
    return aF / (aF + aR)


if __name__ == "__main__":
    print(f"Static: front {H_FRONT_STATIC} mm, rear {H_REAR_STATIC} mm, rake {H_REAR_STATIC - H_FRONT_STATIC} mm")
    for v, ax, label in [(100, 0, "slow corner"), (200, 0, ""), (300, 0, "straight"),
                         (330, 0, "top speed"), (320, -4.5, "braking 4.5 g"), (150, 0.8, "traction")]:
        hF, hR = solve(v, ax, 35)
        holes = {k: plank_height(hF, hR, x) for k, (x, _) in HOLES.items()}
        _, _, cla, _ = aero(hF, hR, v)
        print(f"{v:3d} km/h {ax:+.1f} g  hF {hF:5.1f}  hR {hR:5.1f}  "
              + "  ".join(f"{k} {h:5.1f}" for k, h in holes.items())
              + f"  ClA {cla:.2f}  bal {100 * aero_balance(hF, hR, v):.1f}% {label}")
