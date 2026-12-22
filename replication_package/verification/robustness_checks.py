"""Robustness checks reported in the article.

Run from the package root:  python verification/robustness_checks.py
Uses only the package data; nothing in data/ is modified.
"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import kendalltau, theilslopes

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data"


def knn_w(coords, k, eps=0.08):  # identical to scripts/run_descriptive_analysis.py
    d = cdist(coords, coords); np.fill_diagonal(d, np.inf); W = np.zeros_like(d)
    for i in range(len(coords)):
        nn = np.argsort(d[i])[:k]; w = 1.0 / (d[i, nn] + eps); W[i, nn] = w / w.sum()
    return W


def moran(df, k, n=9999, seed=42):
    y = df["mean_ort_score"].values; z = (y - y.mean()) / y.std(ddof=0)
    W = knn_w(df[["lon", "lat"]].values, k); I = float((z * (W @ z)).mean())
    rng = np.random.default_rng(seed)
    perm = np.array([float((zp * (W @ zp)).mean()) for zp in (rng.permutation(z) for _ in range(n))])
    return I, float((np.sum(np.abs(perm) >= abs(I)) + 1) / (n + 1))


print("Moran's I, 2025 localities")
loc = pd.read_csv(D / "ort_2025_locality_56_spatial_lisa.csv")
isb = loc["territory"].str.contains("Bishkek")
b = loc[isb]
merged = pd.concat([loc[~isb], pd.DataFrame([{
    "locality_reporting_unit": "Bishkek (one unit)", "participants_n": b.participants_n.sum(),
    "mean_ort_score": np.average(b.mean_ort_score, weights=b.participants_n),
    "lon": b.lon.mean(), "lat": b.lat.mean()}])], ignore_index=True)
for k in (4, 5, 6, 8):
    a, m, e = moran(loc, k), moran(merged, k), moran(loc[~isb], k)
    print(f"  k={k}: 56 units I={a[0]:.3f} p={a[1]:.3f} | Bishkek as one unit (53) I={m[0]:.3f} p={m[1]:.3f}"
          f" | Bishkek excluded (52) I={e[0]:.3f} p={e[1]:.3f}")

print("\nHHI trend by sub-period")
g = pd.read_csv(D / "ort_official_grant_concentration_2003_2025.csv").set_index("year")["hhi_9_territories"]
rise = g[2025] - g[2003]
print(f"  rise 2003-2025 = {rise:.4f}; share after 2022 = {(g[2025] - g[2022]) / rise:.1%}")
for a, b_ in ((2003, 2025), (2003, 2012), (2012, 2022), (2022, 2025)):
    s = g.loc[a:b_]; t, p = kendalltau(s.index, s.values)
    print(f"  {a}-{b_}: Kendall tau={t:.2f} p={p:.3f}, Theil-Sen={theilslopes(s.values, s.index)[0]:.5f}/yr")

print("\n2025 territories: grants vs candidates above 110 points, total admission rate")
r = pd.read_csv(D / "ort_2025_region_appendix_v.csv")
T = r[["ort_participants_n", "above_110_n", "grant_admits_n", "contract_admits_n"]].sum()
r["ratio_vs_above110"] = (r.grant_admits_n / T.grant_admits_n) / (r.above_110_n / T.above_110_n)
r["admission_rate_pct"] = (r.grant_admits_n + r.contract_admits_n) / r.ort_participants_n * 100
print(r[["territory_en", "ratio_vs_above110", "admission_rate_pct"]].round(2).to_string(index=False))
print(f"  national admission rate = {(T.grant_admits_n + T.contract_admits_n) / T.ort_participants_n * 100:.1f}%")

print("\nrural grant share: historical table vs category table")
cat = pd.read_csv(D / "ort_school_category_participation_grants_2022_2025.csv")
rural = cat[cat.school_location_category == "Rural schools"].set_index("year")["grant_share_pct"]
hist = {2022: 48.8, 2023: 50.3, 2024: 49.6, 2025: 48.2}  # Table 4.3 (historical table; 2025 corrected)
for y in hist:
    print(f"  {y}: Table 4.3 = {hist[y]:.1f} | category table (Table 4.5) = {rural[y]:.1f}")

print("\nyear-on-year change")
nat = pd.read_csv(D / "ort_core_annual_series_2002_2025_with_hhi.csv").set_index("year")
for col in ("ort_participants_n", "grant_admits_n"):
    s = nat[col]; tot = s[2025] - s[2003]
    print(f"  {col}: 2003->2025 {s[2003]:,} -> {s[2025]:,}; 2023->2024 {s[2024] / s[2023] - 1:+.1%};"
          f" 2024->2025 {s[2025] / s[2024] - 1:+.1%}; share of total rise in 2023->2024 = {(s[2024] - s[2023]) / tot:.0%}")

print("\ndistrict panel regions and SHAP")
p = pd.read_csv(D / "ort_audited_clean_district_panel_2006_2025.csv")
print("  districts per region:", p.groupby("region_id").district_id.nunique().to_dict())
print("  Talas units kept:", sorted(p[p.region_id == "kg_talas"].district_name.unique()))
j = json.load(open(D / "exploratory_panel_results_summary.json"))
shap = j["prediction"]["oof_treeshap_mean_abs"]["groupkfold_district"]
tot = sum(shap.values())
for f, v in sorted(shap.items(), key=lambda x: -x[1]):
    print(f"  SHAP {f}: {v:.2f} ({v / tot:.0%})")
