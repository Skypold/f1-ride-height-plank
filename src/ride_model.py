"""
Ride height vs. plank wear - simplified aero-mechanical model (1D heave).

One vertical degree of freedom: the height of the plank's lower surface above
the track, h (mm). No pitch / rake, no roll, no tyre growth with speed.

Every input is tagged:
  [REG]        = FIA 2026 Formula 1 Technical Regulations (Section C, Issue 17,
                 28 Apr 2026) or official F1 communication
  [ASSUMPTION] = plausible order of magnitude chosen for teaching, NOT team data
"""
import math

# --- Regulation inputs -----------------------------------------------------
PLANK_NEW_MM = 10.0        # [REG] C3.6.1(d) thickness when new: 10 mm +/- 0.2 mm
PLANK_MIN_MM = 8.0         # [REG] C3.6.1(d) minimum accepted due to wear, checked at hole peripheries
WEAR_LIMIT_MM = PLANK_NEW_MM - PLANK_MIN_MM   # 2 mm of allowed wear
CAR_MASS_KG = 768.0        # [REG] 2026 minimum mass incl. driver (formula1.com, 2026 rule changes)

# --- Physical constants ----------------------------------------------------
RHO = 1.20                 # kg/m3 air density (sea level, ~20 C)
G = 9.81                   # m/s2

# --- Aero map: downforce coefficient ClA (m2) vs plank height h (mm) -------
# Ground effect: the closer the floor is to the track, the faster the air
# under it, the lower the pressure, the more downforce - until the flow
# chokes / separates and the floor "stalls" (the root of porpoising).
CLA_BODY = 1.50            # m2 [ASSUMPTION] wings + bodywork, height-insensitive
CLA_FLOOR = 2.60           # m2 [ASSUMPTION] floor contribution scale
FLOOR_DECAY_MM = 40.0      # mm [ASSUMPTION] how fast floor downforce fades with height
H_STALL_MM = 6.0           # mm [ASSUMPTION] below this the floor starts to stall
STALL_DEPTH = 0.45         # [ASSUMPTION] fraction of floor load lost when h reaches 0

# --- Mechanical platform ---------------------------------------------------
K_SUSP_N_MM = 1200.0       # N/mm [ASSUMPTION] total heave rate of the suspension (4 wheels)
K_TYRE_N_MM = 1100.0       # N/mm [ASSUMPTION] total vertical stiffness of the 4 tyres
H_STATIC_MM = 35.0         # mm [ASSUMPTION] static plank height, car at rest, no fuel
FUEL_START_KG = 70.0       # kg [ASSUMPTION] race start fuel load


def k_total(k_susp=None, k_tyre=None):
    """Suspension and tyres act as two springs in series (N/mm)."""
    k_susp = K_SUSP_N_MM if k_susp is None else k_susp
    k_tyre = K_TYRE_N_MM if k_tyre is None else k_tyre
    return 1.0 / (1.0 / k_susp + 1.0 / k_tyre)


def cla(h_mm):
    """Downforce coefficient ClA (m2) at plank height h (mm)."""
    h = max(h_mm, 0.0)  # the plank is on the ground: floor cannot get closer
    floor = CLA_FLOOR * math.exp(-h / FLOOR_DECAY_MM)
    if h < H_STALL_MM:
        x = (H_STALL_MM - h) / H_STALL_MM          # 0 at onset, 1 on the ground
        floor *= 1.0 - STALL_DEPTH * x * x
    return CLA_BODY + floor


def downforce_n(h_mm, v_kmh):
    """Downforce (N) = 1/2 rho v^2 ClA(h)."""
    v = v_kmh / 3.6
    return 0.5 * RHO * v * v * cla(h_mm)


def dfdh(h_mm, v_kmh, dh=0.01):
    """Aero 'stiffness' dF/dh (N/mm). Negative = downforce rises as the car drops."""
    return (downforce_n(h_mm + dh, v_kmh) - downforce_n(h_mm - dh, v_kmh)) / (2 * dh)


def equilibrium_height(v_kmh, h_static=H_STATIC_MM, k=None, fuel_kg=0.0):
    """
    Dynamic plank height (mm) where spring force balances downforce:
        k * (h_static_loaded - h) = F(h, v)
    Downforce compresses the springs, the car drops, downforce rises again...
    We look for the first (highest) height where both forces match, found by
    walking down from the static height then refining by bisection.
    Returns (h_mm, bottomed) - bottomed=True if no balance above the ground.
    """
    k = k_total() if k is None else k
    h0 = h_static - fuel_kg * G / k            # extra sag from the fuel load
    def residual(h):                           # > 0 : springs win, car stays higher
        return k * (h0 - h) - downforce_n(h, v_kmh)
    if residual(0.0) < 0 and residual(h0) <= 0:
        return 0.0, True
    step, hi = 0.25, h0
    while hi > 0:
        lo = hi - step
        if residual(max(lo, 0.0)) >= 0:
            lo = max(lo, 0.0)
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                if residual(mid) >= 0:
                    lo = mid
                else:
                    hi = mid
            return 0.5 * (lo + hi), False
        hi = lo
    return 0.0, True


def platform_stiffness(h_mm, v_kmh, k=None):
    """
    Effective heave stiffness felt by the car (N/mm) = springs + aero.
    Aero adds a NEGATIVE stiffness (dF/dh < 0): the faster and the lower,
    the softer the car really is. If it reaches 0, any bump sends the car
    to the ground: static aero-elastic instability.
    """
    k = k_total() if k is None else k
    return k + dfdh(h_mm, v_kmh)


if __name__ == "__main__":
    k = k_total()
    print(f"Series stiffness k = {k:.0f} N/mm  (susp {K_SUSP_N_MM:.0f}, tyres {K_TYRE_N_MM:.0f})")
    print(f"Weight = {CAR_MASS_KG * G / 1000:.2f} kN   wear limit = {WEAR_LIMIT_MM:.1f} mm [REG]")
    for v in (0, 100, 200, 250, 300, 330):
        h, b = equilibrium_height(v)
        f = downforce_n(h, v)
        print(f"{v:3d} km/h  h = {h:5.1f} mm  F = {f/1000:5.2f} kN "
              f"({f / (CAR_MASS_KG * G):.2f} x weight)  k_eff = {platform_stiffness(h, v):5.0f} N/mm"
              + ("  BOTTOMED" if b else ""))
