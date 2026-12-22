"""Figure 5 of the article.

Panel A: the same choropleth of 2025 mean ORT scores as before.
Panel B: Global Moran's I with 95% permutation band under three treatments of Bishkek
(4 districts, one city unit, excluded) for k = 4, 5, 6, 8; legend placed below the plot.

Run from the package root: python scripts/make_figure_4_2.py
"""
import json, sys
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import matplotlib.colors as mcolors
from matplotlib.patches import Polygon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_descriptive_analysis import ADM2_TO_2025_UNIT, knn_row_standardized  # noqa: E402

OUT = ROOT / "figures" / "fig4_2_spatial_scores_moran_robustness_2025.png"
loc = pd.read_csv(ROOT / "data" / "ort_2025_locality_56_spatial_lisa.csv")
isb = loc["territory"].str.contains("Bishkek")
b = loc[isb]
one = pd.concat([loc[~isb], pd.DataFrame([{
    "mean_ort_score": np.average(b.mean_ort_score, weights=b.participants_n),
    "lon": b.lon.mean(), "lat": b.lat.mean()}])], ignore_index=True)
variants = {"56 units (Bishkek as 4 districts)": loc,
            "53 units (Bishkek as one unit)": one,
            "52 units (Bishkek excluded)": loc[~isb]}


def moran(df, k, n=9999, seed=42):
    y = df["mean_ort_score"].values; z = (y - y.mean()) / y.std(ddof=0)
    W = knn_row_standardized(df[["lon", "lat"]].values, k)
    I = float((z * (W @ z)).mean())
    rng = np.random.default_rng(seed)
    perm = np.array([float((zp * (W @ zp)).mean()) for zp in (rng.permutation(z) for _ in range(n))])
    p = float((np.sum(np.abs(perm) >= abs(I)) + 1) / (n + 1))
    return I, p, np.percentile(perm, [2.5, 97.5])


rows = []
for name, df in variants.items():
    for k in (4, 5, 6, 8):
        I, p, band = moran(df, k)
        rows.append({"variant": name, "k": k, "I": I, "p": p, "lo": band[0], "hi": band[1]})
res = pd.DataFrame(rows)
res.round(4).to_csv(ROOT / "data" / "moran_i_by_treatment_of_bishkek_2025.csv", index=False)

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.6), gridspec_kw={"width_ratios": [1.35, 1]})
with open(ROOT / "data" / "kgz_adm2.geojson", encoding="utf-8") as f:
    geo = json.load(f)
score = dict(zip(loc["locality_reporting_unit"], loc["mean_ort_score"]))
norm = mcolors.Normalize(vmin=117, vmax=138); cmap = matplotlib.colormaps["RdYlBu"]
for feat in geo["features"]:
    unit = ADM2_TO_2025_UNIT.get(feat["properties"]["shapeName"])
    col = cmap(norm(score[unit])) if unit in score else "#dddddd"
    g = feat["geometry"]
    for poly in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
        for ring in poly:
            ax1.add_patch(Polygon(ring, closed=True, facecolor=col, edgecolor="#333333", lw=0.4))
for _, row in loc[loc["urban_city_flag"] == 1].iterrows():
    ax1.scatter(row["lon"], row["lat"], s=60, color=cmap(norm(row["mean_ort_score"])), edgecolor="black", lw=1.0, zorder=6)
ax1.set_xlim(69.0, 80.6); ax1.set_ylim(39.0, 43.6); ax1.set_aspect("equal"); ax1.axis("off")
sm = cm.ScalarMappable(cmap=cmap, norm=norm); sm.set_array([])
cb = fig.colorbar(sm, ax=ax1, orientation="horizontal", fraction=0.045, pad=0.03)
cb.set_label("Mean ORT score, 2025 (districts shaded; cities shown as circles)", fontsize=8.5)
ax1.set_title("A. Mean ORT score by reporting unit, 2025", fontweight="bold")

colors = {"56 units (Bishkek as 4 districts)": "#d7191c", "53 units (Bishkek as one unit)": "#2c7bb6",
          "52 units (Bishkek excluded)": "#7f7f7f"}
offs = {"56 units (Bishkek as 4 districts)": -0.22, "53 units (Bishkek as one unit)": 0.0,
        "52 units (Bishkek excluded)": 0.22}
xs = {4: 0, 5: 1, 6: 2, 8: 3}
for name, g in res.groupby("variant", sort=False):
    x = np.array([xs[k] for k in g.k]) + offs[name]
    ax2.vlines(x, g.lo, g.hi, color="#bbbbbb", lw=5, alpha=0.7)
    ax2.scatter(x, g.I, color=colors[name], s=55, zorder=3, edgecolor="black", lw=0.6, label=name)
    for xi, I, p in zip(x, g.I, g.p):
        ax2.text(xi, I + 0.022, f"p={p:.2f}" if p >= 0.01 else "p<.01", ha="center", fontsize=6.8)
ax2.axhline(0, color="black", lw=0.8)
ax2.set_xticks(range(4)); ax2.set_xticklabels([f"k = {k}" for k in xs])
ax2.set_ylabel("Global Moran's I of locality mean scores")
ax2.set_title("B. Moran's I by treatment of Bishkek", fontweight="bold")
ax2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=1, fontsize=8, frameon=False,
           title="Grey bars: 95% permutation range under no clustering", title_fontsize=7.5)
plt.tight_layout()
fig.savefig(OUT, dpi=300, bbox_inches="tight")
print(res.round(3).to_string(index=False)); print("saved", OUT)
