"""Additional checks requested in the second methodological review (comments C16, C17, C32).

1. Theil-Sen slopes of the nine-territory grant HHI for 2003-2025 and the descriptive sub-periods.
2. Sensitivity of the 2025 locality spatial analysis to the approximate unit coordinates:
   every unit is displaced by 10 km in a random direction; we count how many units change
   their five-nearest-neighbour set (1,000 draws) and recompute Global Moran's I with Bishkek
   as four districts and as one unit (300 draws, 999 permutations each).
3. Number of locality reporting units without a boundary polygon in data/kgz_adm2.geojson.

Run from the package root: python scripts/robustness_checks_review2.py
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_descriptive_analysis import ADM2_TO_2025_UNIT, knn_row_standardized  # noqa: E402

D = ROOT / "data"

# 1. Theil-Sen slopes
hhi = pd.read_csv(D / "ort_official_grant_concentration_2003_2025.csv")
print("Theil-Sen slope of grant HHI (per year, 95% interval) and Kendall tau")
for a, b in [(2003, 2025), (2003, 2012), (2012, 2022), (2022, 2025)]:
    s = hhi[(hhi.year >= a) & (hhi.year <= b)]
    tau, p = stats.kendalltau(s.year, s.hhi_9_territories)
    slope, _, lo, hi = stats.theilslopes(s.hhi_9_territories, s.year)
    print(f"  {a}-{b}: slope {slope:.5f} [{lo:.5f}, {hi:.5f}], tau {tau:.2f}, p {p:.3f}")

# 2. Coordinate sensitivity
loc = pd.read_csv(D / "ort_2025_locality_56_spatial_lisa.csv")
isb = loc["territory"].str.contains("Bishkek")
b = loc[isb]
one = pd.concat([loc[~isb], pd.DataFrame([{
    "mean_ort_score": np.average(b.mean_ort_score, weights=b.participants_n),
    "lon": b.lon.mean(), "lat": b.lat.mean()}])], ignore_index=True)


def displace(c, rng, km=10.0):
    ang = rng.uniform(0, 2 * np.pi, len(c))
    dlon = km / (111.0 * np.cos(np.radians(c[:, 1]))) * np.cos(ang)
    dlat = km / 111.0 * np.sin(ang)
    return c + np.c_[dlon, dlat]


def neighbour_sets(c, k=5):
    W = knn_row_standardized(c, k)
    return [frozenset(np.nonzero(W[i])[0]) for i in range(len(c))]


def moran(c, y, k, rng, n=999):
    z = (y - y.mean()) / y.std(ddof=0)
    W = knn_row_standardized(c, k)
    I = float((z * (W @ z)).mean())
    perm = np.array([float((zp * (W @ zp)).mean()) for zp in (rng.permutation(z) for _ in range(n))])
    return I, (np.sum(np.abs(perm) >= abs(I)) + 1) / (n + 1)


rng = np.random.default_rng(1)
c56 = loc[["lon", "lat"]].values
base = neighbour_sets(c56)
changed = np.array([sum(x != y for x, y in zip(base, neighbour_sets(displace(c56, rng)))) for _ in range(1000)])
print(f"Units whose 5-NN set changes after a 10 km displacement: mean {changed.mean():.1f}, "
      f"95th percentile {np.percentile(changed, 95):.0f}, max {changed.max()} (of 56)")

rng = np.random.default_rng(7)
for name, df in [("Bishkek as 4 districts (56 units)", loc), ("Bishkek as one unit (53 units)", one)]:
    c = df[["lon", "lat"]].values
    y = df["mean_ort_score"].values
    res = np.array([moran(displace(c, rng), y, 5, rng) for _ in range(300)])
    print(f"  {name}: Moran's I {res[:, 0].min():.2f} to {res[:, 0].max():.2f}, "
          f"significant at 5% in {100 * (res[:, 1] < 0.05).mean():.0f}% of draws")

# 3. Units without a boundary polygon
geo = json.load(open(D / "kgz_adm2.geojson", encoding="utf-8"))
mapped = {ADM2_TO_2025_UNIT.get(f["properties"]["shapeName"]) for f in geo["features"]}
nopoly = loc[~loc["locality_reporting_unit"].isin(mapped)]
print(f"Units without a boundary polygon: {len(nopoly)} (all city units: {bool((nopoly.urban_city_flag == 1).all())}); "
      f"polygons not matched to a unit: {sum(1 for f in geo['features'] if ADM2_TO_2025_UNIT.get(f['properties']['shapeName']) not in set(loc.locality_reporting_unit))}")
