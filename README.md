# Ride Height vs. Plank Wear — Aero-Mechanical Balance

[![live demo](https://img.shields.io/badge/live-demo-e10600?style=flat-square)](https://skypold.github.io/f1-ride-height-plank/dashboard/) ![MIT](https://img.shields.io/badge/licence-MIT-blue?style=flat-square) ![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white) [![FastF1](https://img.shields.io/badge/data-FastF1-ff8000?style=flat-square)](https://github.com/theOehrly/Fast-F1) ![No build](https://img.shields.io/badge/HTML-single%20file%2C%20no%20build-555?style=flat-square)

**[▶ Open the interactive dashboard](https://skypold.github.io/f1-ride-height-plank/dashboard/)** · one self-contained HTML file, nothing to install.

How low can a 2026 Formula 1 car run its floor without wearing the plank below the legal limit?
A transparent model of ground-effect downforce, front/rear suspension compression and plank wear, run on **real 2026 laps from FastF1**, with an interactive dashboard.

> Learning project. Every input is tagged **[REG]** (FIA regulation), **[MEASURED]** (FastF1), **[PUBLIC]** (published articles or research) or **[ASSUMPTION]** (order of magnitude chosen for teaching). No value here is team data.

## Version 2 — front/rear model on real laps

**What it adds to the 1D model below**
- Two ride heights (front / rear axle), rake, aero balance whose centre of pressure moves with rake.
- Pitch from braking and acceleration (load transfer through a 0.28 m CoG, 30 % anti-dive / anti-squat) and from drag.
- Wear computed at the **3 plank holes** at their regulation positions [REG C3.6.1(c)]: front hole 500 mm behind the front axle, rear hole 500 mm ahead of the rear axle, titanium skids front and rear.
- **2026 straight-line mode**: wing flaps open on straights (wings keep 35 % of their load [ASSUMPTION]), the floor stays active.
- Real lap profiles: speed, throttle and trajectory of the fastest race lap of 9 Grands Prix 2026 [MEASURED], acceleration derived.
- Track bumpiness: 3 mm, 4 mm on tracks described as bumpy in the 2023-2025 plank disqualification reports (Austin, Las Vegas, Bahrain) [PUBLIC qualitative / ASSUMPTION value].
- Wear law scaled so the reference car wears 0.5-1.3 mm on fast tracks. [PUBLIC] anchor: cars disqualified in 2025 measured 8.4-8.9 mm against a 9 mm limit, i.e. teams run close to the allowed wear.

**Results, reference set-up (22 mm front / 40 mm rear static)**

| Track | Worst hole | Race wear | DSQ risk |
|---|---|---|---|
| Las Vegas | middle | 2.03 mm | 51 % |
| Spa | middle | 1.29 mm | 13 % |
| Monza | middle | 0.52 mm | < 1 % |
| Baku | middle | 0.27 mm | < 1 % |
| Silverstone, Bahrain, Austin, Qatar, Shanghai | — | < 0.2 mm | ~0 % |

**Takeaways**
- Wear comes from the **highest-speed phases with the wings closed**: the lift before a braking zone and fast corners (Spa). On long straights, straight-line mode unloads the wings and the car rises.
- **Without straight-line mode** (wet race, FIA restriction), Monza wear jumps from 0.5 to 2.7 mm and Las Vegas from 2.0 to 3.3 mm. This is the scenario teams raised before the 2026 season (The Race, Nov 2025).
- One set-up does not fit all tracks: the fastest legal set-up in Las Vegas is about 20 / 48 mm, much higher at the rear than at Monza.
- **Qualitative check against real cases**: Las Vegas comes out the riskiest track, consistent with McLaren's 2025 double disqualification (porpoising on a bumpy track). Even without the bumpiness tag it ranks second (1.1 mm). Austin 2023 (Hamilton, Leclerc) is **not** reproduced: the FIA blamed a sprint weekend with little set-up time, which this model cannot represent.

![Lap trace](figures/05_lap_trace_heights.png)
![Wear by track](figures/06_wear_by_track.png)
![Set-up map](figures/07_setup_map_las_vegas.png)

**Regenerate**: run `export_circuits.bat` (Windows, uses FastF1, writes `data/tracks/`), then `python src/make_figures2d.py` and `python src/build_dashboard.py`.

## Version 1 — 1D teaching model

The first version keeps one ride height and a generic circuit. It shows the core mechanism with the fewest parameters.

## The question

Ground-effect downforce rises as the floor gets closer to the track. But downforce compresses the springs, which lowers the floor, which adds downforce... The car settles much lower at speed than a fixed-load calculation suggests. Run too low and the plank touches the track, wears, and the car is disqualified if any reference hole measures below 8 mm after the race.

## Regulation inputs [REG]

| Item | Value | Source |
|---|---|---|
| Plank thickness when new | 10 mm ± 0.2 mm | FIA 2026 F1 Technical Regulations, Section C issue 17 (28 Apr 2026), art. C3.6.1(d) |
| Minimum thickness after wear | 8 mm, checked at the periphery of the reference holes | same article |
| Metallic skid | mandatory around the forward hole (Ti6Al4V or 17-4PH) | art. C3.6.3 |
| Minimum car mass | 768 kg | 2026 rules, formula1.com |

## Model

1. **Aero map** — `ClA(h) = 1.5 + 2.6·exp(−h/40)` m², with a floor stall below 6 mm (up to −45 % of the floor load when touching). [ASSUMPTION]
2. **Springs** — suspension heave rate (1200 N/mm) and tyres (1100 N/mm) in series → 574 N/mm. [ASSUMPTION]
3. **Equilibrium** — `k·(h_static − h) = ½ρv²·ClA(h)`, solved by bisection. Fuel load adds static sag.
4. **Effective stiffness** — `k + dF/dh`. Aero adds a negative stiffness: the platform gets softer as it gets faster and lower.
5. **Height variation** — Gaussian around the equilibrium: bumps/kerbs/pitch (σ = 3 mm) plus ±5 % downforce noise divided by the effective stiffness. [ASSUMPTION]
6. **Wear** — Archard-type: wear ∝ mean penetration below the track surface × distance, over a generic 57 × 5 km race split in speed bands. [ASSUMPTION]
7. **DSQ risk** — race-to-race spread of wear (log-normal, ±35 %), probability of exceeding 2 mm. [ASSUMPTION]
8. **Lap time** — 0.02 s per 1 % downforce, plus 0.15 s per +100 % heave rate (stiffer springs, less mechanical grip). [ASSUMPTION]

## Results (reference set-up, 1200 N/mm)

| Static plank height | Race wear | DSQ risk | Lap time vs 45 mm |
|---|---|---|---|
| 20 mm | 1.94 mm | 40 % | −0.22 s |
| 25 mm | 1.33 mm | 9 % | −0.31 s |
| 30 mm | 0.66 mm | < 0.1 % | −0.37 s |
| 35 mm | 0.19 mm | 0 % | −0.34 s |
| 45 mm | 0.00 mm | 0 % | reference |

Fastest set-up with DSQ risk ≤ 1 %:

| Heave rate | Static height | Lap time | Race wear | What limits it |
|---|---|---|---|---|
| 800 N/mm | 39.0 mm | −0.38 s | 0.47 mm | floor stall at top speed |
| 1200 N/mm | 32.5 mm | −0.39 s | 0.38 mm | floor stall at top speed |
| 1800 N/mm | 28.0 mm | −0.35 s | 0.34 mm | plank wear risk |

**Takeaways**
- At 300 km/h the reference car squats ~27 mm, from 35 mm parked to ~8 mm: downforce doubles the car's weight, and the aero feedback makes the squat non-linear with speed.
- Below a certain height, lap time gets *worse*: the floor stalls at top speed and the car drags its plank. Running lower is not always faster.
- A stiffer car can run lower, but in this model the extra downforce is roughly cancelled by the mechanical-grip penalty. The real trade-off depends on numbers only teams have.

## Limits (v1)

- One vertical degree of freedom: no rake, pitch, roll, tyre growth with speed, or bump stops / heave elements.
- The real plank is checked at three holes, and the front hole has a titanium skid. This model treats the plank as one surface.
- Aero map, wear law and lap-time sensitivities are assumptions. Validating them needs ride-height telemetry, which FastF1 does not provide.

## Files

```
src/ride_model.py       v1: aero map, springs, equilibrium, effective stiffness
src/plank_wear.py       v1: wear over a race, DSQ probability, lap-time delta
src/make_figures.py     v1 figures 01-04
src/car2d.py            v2: front/rear model, pitch, straight-line mode, 3 holes
src/race2d.py           v2: wear on real laps, DSQ risk, lap-time delta
src/make_figures2d.py   v2 figures 05-07
src/fastf1_profile.py   exports real 2026 lap profiles (run on a PC with FastF1)
src/build_dashboard.py  embeds the profiles into dashboard/index.html
dashboard/index.html    interactive dashboard (single file, no build, v2)
data/tracks/            exported lap profiles (CSV) + index.json
```

Run: `pip install -r requirements.txt`, then `python src/make_figures.py` (v1) or `python src/make_figures2d.py` (v2).

![Equilibrium](figures/01_equilibrium_300kmh.png)
![Height vs speed](figures/02_height_vs_speed.png)
![Wear and risk](figures/03_wear_and_dsq_risk.png)
![Trade-off](figures/04_tradeoff_laptime.png)

## License

MIT

<!-- portfolio -->
## Other F1 projects

- [Pit Wall Strategy](https://github.com/Skypold/pit-wall-strategy) · race strategy simulator calibrated on the 2026 season
- [Race Engineer](https://github.com/Skypold/f1-race-engineer) · 2026 session replay, pit stops, strategy and analyst
- [Prediction from free practice](https://github.com/Skypold/f1-prediction-essais-libres) · qualifying and race prediction from FP1–FP3 (in French)
- [Braking Lab](https://github.com/Skypold/f1-braking-lab) · two drivers' braking compared corner by corner
- [Twin Garage](https://github.com/Skypold/f1-twin-garage) · 3D garage for an F1 2026 digital twin
- [PU Thermal Efficiency](https://github.com/Skypold/f1-pu-thermal-efficiency) · what one point of ICE efficiency is worth
- [Le Muret](https://github.com/Skypold/le-muret-releases) · simracing telemetry and strategy app (formerly Pit Wall Télémétrie) for AC EVO, F1 25, Forza Horizon 6 and F1 Manager 2024

**Author:** Paul-Émile Ducatel, industrial engineer (EILCO), working towards race strategy and performance engineering in Formula 1.
