"""
EduAnalytics-KG: descriptive analysis of ORT representation and grant concentration (RQ1-RQ2)
=============================================================================================
Main-text evidence of the article. Uses only CEATM-transcribed tables that reconcile to the
national totals (see scripts/validate_package.py):

1. National participation and grant series, 2002-2025.
2. Nine-territory grant HHI, 2003-2025: Kendall rank trend test, Sen slope, and an exact
   decomposition of the 2003->2025 HHI change into territory-level share contributions.
3. Rural grant-share series with the 2021/2022 classification break made explicit
   (high-altitude schools reported separately from 2022 onward).
4. School-location representation indices, 2022-2025, and the 2025 nine-territory cross-section.
5. 2025 cross-section of 56 CEATM locality reporting units: Global Moran's I and exploratory
   Local Moran's I with conditional permutation p-values and Benjamini-Hochberg q-values.

Outputs: data/descriptive_results_summary.json, data/ort_grant_share_by_territory_2003_2025.csv,
data/ort_hhi_change_decomposition_2003_2025.csv, data/ort_rural_grant_share_series_with_break_2002_2025.csv,
data/ort_2025_locality_56_spatial_lisa.csv and main-text figures fig1-fig5.
"""

import json
import os
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib_cache")

import numpy as np
import pandas as pd
from scipy import stats
from scipy.spatial.distance import cdist

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.cm as cm
import matplotlib.colors as mcolors
from matplotlib.patches import Polygon

plt.rcParams.update({
    "font.sans-serif": "DejaVu Sans",
    "font.family": "sans-serif",
    "font.size": 10,
    "axes.labelsize": 10,
    "axes.titlesize": 11,
    "xtick.labelsize": 9,
    "ytick.labelsize": 9,
    "legend.fontsize": 8.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
})

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
FIG_DIR = ROOT_DIR / "figures"
OVERLEAF_FIG_DIR = FIG_DIR  # single output folder in the replication package
FIG_DIR.mkdir(parents=True, exist_ok=True)
OVERLEAF_FIG_DIR.mkdir(parents=True, exist_ok=True)

TERRITORY_COLS = {
    "grant_bishkek": "Bishkek city",
    "grant_osh_oblast": "Osh oblast",
    "grant_jalalabad": "Jalal-Abad oblast",
    "grant_issyk_kul": "Issyk-Kul oblast",
    "grant_batken": "Batken oblast",
    "grant_naryn": "Naryn oblast",
    "grant_chuy": "Chuy oblast",
    "grant_osh_city": "Osh city",
    "grant_talas": "Talas oblast",
}

# Approximate administrative-centre coordinates (lon, lat) for the 56 CEATM 2025 reporting units.
# Hand-assigned from public gazetteers; combined city/district units use the district centre.
# Accuracy is sufficient for k-nearest-neighbour weights, not for distance-based inference.
# "г. Манас" is the former Jalal-Abad city (renamed in September 2025).
LOCALITY_COORDS_56 = {
    "г. Баткен и Баткенский район": (70.82, 40.06),
    "г. Кызыл-Кия": (72.13, 40.26),
    "г. Сулюкта и Ляйлякский район": (69.85, 39.88),
    "Кадамжайский район": (71.72, 40.13),
    "Ленинский район": (74.54, 42.86),
    "Октябрьский район": (74.62, 42.84),
    "Первомайский район": (74.58, 42.88),
    "Свердловский район": (74.63, 42.89),
    "г. Ош": (72.80, 40.53),
    "Аксыский район": (71.95, 41.55),
    "Ала-Букинский район": (71.45, 41.40),
    "Базар-Коргонский район": (72.75, 41.03),
    "г. Кара-Куль": (72.67, 41.63),
    "г. Кок-Янгак": (73.09, 41.04),
    "г. Майлуу-Суу": (72.45, 41.27),
    "г. Манас": (73.00, 40.93),
    "г. Таш-Кумыр": (72.22, 41.35),
    "Ноокенский район": (72.62, 41.08),
    "Сузакский район": (72.90, 40.90),
    "Тогуз-Тороусский район": (74.05, 41.30),
    "Токтогульский район": (72.95, 41.87),
    "Чаткальский район": (71.05, 41.75),
    "Ак-Суйский район": (78.75, 42.48),
    "г. Балыкчи": (76.19, 42.46),
    "г. Каракол": (78.39, 42.49),
    "Джети-Огузский район": (78.05, 42.25),
    "Иссык-Кульский район": (77.08, 42.65),
    "Тонский район": (76.95, 42.12),
    "Тюпский район": (78.36, 42.73),
    "Ак-Талинский район": (74.90, 41.40),
    "Ат-Башинский район": (75.80, 41.17),
    "г. Нарын": (75.99, 41.43),
    "Жумгальский район": (74.50, 41.95),
    "Кочкорский район": (75.75, 42.22),
    "Нарынский район": (76.10, 41.50),
    "Алайский район": (73.50, 39.95),
    "Араванский район": (72.50, 40.52),
    "Кара-Кульджинский район": (73.60, 40.63),
    "Кара-Суйский район": (72.88, 40.70),
    "Ноокатский район": (72.62, 40.27),
    "Узгенский район и г. Узген": (73.30, 40.77),
    "Чон-Алайский район": (72.20, 39.48),
    "Байка-Атинский район": (72.00, 42.38),
    "г. Талас": (72.24, 42.52),
    "Кара-Бууринский район": (71.55, 42.55),
    "Манасский район": (71.85, 42.68),
    "Таласский район": (72.55, 42.45),
    "Аламединский район": (74.66, 42.78),
    "г. Токмок": (75.30, 42.84),
    "Жайылский район и г. Кара-Балта": (73.85, 42.81),
    "Иссык-Атинский район и г. Кант": (74.85, 42.89),
    "Кеминский район": (75.70, 42.78),
    "Московский район": (74.10, 42.83),
    "Панфиловский район": (73.65, 42.80),
    "с. Чуй": (75.35, 42.83),
    "Сокулукский район": (74.30, 42.86),
}

# GeoJSON ADM2 names -> 2025 CEATM reporting units (for the choropleth only)
ADM2_TO_2025_UNIT = {
    "Ak-Suu": "Ак-Суйский район", "Ak-Talaa": "Ак-Талинский район", "Aksy": "Аксыский район",
    "Ala-Buka": "Ала-Букинский район", "Alamudun": "Аламединский район", "Alay": "Алайский район",
    "Aravan": "Араванский район", "At-Bashy": "Ат-Башинский район", "Bakay-Ata": "Байка-Атинский район",
    "Batken": "г. Баткен и Баткенский район", "Bazar-Korgon": "Базар-Коргонский район",
    "Chatkal": "Чаткальский район", "Chong-Alay": "Чон-Алайский район", "Chuy": "с. Чуй",
    "City of Tomok": "г. Токмок", "Issyk Kul": "Иссык-Кульский район",
    "Jayyl": "Жайылский район и г. Кара-Балта", "Jeti-Oguz": "Джети-Огузский район",
    "Jumgal": "Жумгальский район", "Kadamjay": "Кадамжайский район",
    "Kara-Buura": "Кара-Бууринский район", "Kara-Kulja": "Кара-Кульджинский район",
    "Kara-Suu": "Кара-Суйский район", "Kemin": "Кеминский район", "Kochkor": "Кочкорский район",
    "Leilek": "г. Сулюкта и Ляйлякский район", "Manas": "Манасский район", "Moskva": "Московский район",
    "Naryn": "Нарынский район", "Nookat": "Ноокатский район", "Nooken": "Ноокенский район",
    "Panfilov": "Панфиловский район", "Sokuluk": "Сокулукский район", "Suzak": "Сузакский район",
    "Talas": "Таласский район", "Toguz-Toro": "Тогуз-Тороусский район",
    "Toktogul": "Токтогульский район", "Tong": "Тонский район", "Tup": "Тюпский район",
    "Uzgen": "Узгенский район и г. Узген", "Ysyk-Ata": "Иссык-Атинский район и г. Кант",
}

TERR_EN_TO_ID = {
    "Batken oblast": "kg_batken", "Bishkek city": "kg_bishkek", "Osh city": "kg_osh_city",
    "Jalal-Abad oblast": "kg_jalalabad", "Issyk-Kul oblast": "kg_issyk_kul",
    "Naryn oblast": "kg_naryn", "Osh oblast": "kg_osh",
    "Talas oblast": "kg_talas", "Chuy oblast": "kg_chuy",
}


def save_both(fig, filename):
    fig.savefig(FIG_DIR / filename, bbox_inches="tight", dpi=300)
    fig.savefig(OVERLEAF_FIG_DIR / filename, bbox_inches="tight", dpi=300)
    plt.close(fig)


def bh_fdr(pvals):
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    running = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        running = min(running, p[i] * n / (rank + 1))
        q[i] = min(running, 1.0)
    return q


def knn_row_standardized(coords, k, eps=0.08):
    d = cdist(coords, coords)
    np.fill_diagonal(d, np.inf)
    W = np.zeros_like(d)
    for i in range(len(coords)):
        nn = np.argsort(d[i])[:k]
        w = 1.0 / (d[i, nn] + eps)
        W[i, nn] = w / w.sum()
    return W


# ==============================================================================
# 1. NATIONAL SERIES, HHI TREND AND DECOMPOSITION
# ==============================================================================
def national_and_concentration():
    print("1. National series, HHI trend test and decomposition ...")
    nat = pd.read_csv(DATA_DIR / "ort_official_national_region_series_2002_2025.csv")
    hhi = pd.read_csv(DATA_DIR / "ort_official_grant_concentration_2003_2025.csv")
    reg25 = pd.read_csv(DATA_DIR / "ort_2025_region_appendix_v.csv")

    sub = nat[nat["year"] >= 2003].copy()
    shares = sub[["year"]].copy()
    for col, name in TERRITORY_COLS.items():
        shares[name] = sub[col] / sub["grant_admits_n"]
    shares_long = shares.melt(id_vars="year", var_name="territory", value_name="grant_share")
    shares_long["grant_share_pct"] = 100 * shares_long["grant_share"]
    shares_long.to_csv(DATA_DIR / "ort_grant_share_by_territory_2003_2025.csv", index=False, float_format="%.6f")

    # Kendall rank trend test and Theil-Sen slope for the 23-year HHI series
    tau, tau_p = stats.kendalltau(hhi["year"], hhi["hhi_9_territories"])
    sen = stats.theilslopes(hhi["hhi_9_territories"], hhi["year"])
    hhi_pre = hhi[hhi["year"] <= 2023]
    tau_pre, tau_pre_p = stats.kendalltau(hhi_pre["year"], hhi_pre["hhi_9_territories"])

    # Exact decomposition: HHI_2025 - HHI_2003 = sum_i (s_i,2025^2 - s_i,2003^2)
    s03 = shares[shares["year"] == 2003].iloc[0]
    s25 = shares[shares["year"] == 2025].iloc[0]
    rows = []
    for name in TERRITORY_COLS.values():
        rows.append({
            "territory": name,
            "grant_share_2003_pct": 100 * s03[name],
            "grant_share_2025_pct": 100 * s25[name],
            "share_change_pp": 100 * (s25[name] - s03[name]),
            "hhi_contribution_change": s25[name] ** 2 - s03[name] ** 2,
        })
    decomp = pd.DataFrame(rows)
    d_hhi = float(hhi.loc[hhi.year == 2025, "hhi_9_territories"].iloc[0] - hhi.loc[hhi.year == 2003, "hhi_9_territories"].iloc[0])
    decomp["share_of_total_hhi_change_pct"] = 100 * decomp["hhi_contribution_change"] / d_hhi
    decomp = decomp.sort_values("hhi_contribution_change", ascending=False)
    assert np.isclose(decomp["hhi_contribution_change"].sum(), d_hhi), "HHI decomposition does not sum to the total change"
    decomp.to_csv(DATA_DIR / "ort_hhi_change_decomposition_2003_2025.csv", index=False, float_format="%.6f")

    # 2025 participant-pool HHI from the regional appendix
    ps = reg25["ort_participants_n"] / reg25["ort_participants_n"].sum()
    gs = reg25["grant_admits_n"] / reg25["grant_admits_n"].sum()
    hhi_part_2025 = float(np.sum(ps ** 2))
    hhi_grant_2025 = float(np.sum(gs ** 2))

    # Rural grant-share series with explicit classification break
    cat = pd.read_csv(DATA_DIR / "ort_school_category_participation_grants_2022_2025.csv")
    rural = nat[["year", "rural_grant_share_pct_reported"]].copy()
    rural["classification"] = np.where(rural["year"] <= 2021, "rural incl. high-altitude (pre-2022 tables)", "rural excl. high-altitude (2022+ tables)")
    cat_piv = cat.pivot(index="year", columns="school_location_category", values="grant_share_pct")
    rural["rural_from_category_table_pct"] = rural["year"].map(cat_piv["Rural schools"])
    rural["rural_plus_high_altitude_from_category_table_pct"] = rural["year"].map(cat_piv["Rural schools"] + cat_piv["High-altitude schools"])
    rural["comparable_rural_incl_high_altitude_pct"] = np.where(
        rural["year"] <= 2021, rural["rural_grant_share_pct_reported"], rural["rural_plus_high_altitude_from_category_table_pct"])
    rural["note"] = np.where(rural["year"] == 2025,
                             "Historical table prints 38.3 (= rural contract share); detailed tables give 48.2 rural grants",
                             "")
    rural.to_csv(DATA_DIR / "ort_rural_grant_share_series_with_break_2002_2025.csv", index=False, float_format="%.4f")

    def val(y, col):
        return float(nat.loc[nat.year == y, col].iloc[0])

    summary = {
        "participants_2003": int(val(2003, "ort_participants_n")),
        "participants_2025": int(val(2025, "ort_participants_n")),
        "participants_change_2003_2025_pct": round(100 * (val(2025, "ort_participants_n") / val(2003, "ort_participants_n") - 1), 1),
        "grants_2003": int(val(2003, "grant_admits_n")),
        "grants_2025": int(val(2025, "grant_admits_n")),
        "grants_change_2003_2025_pct": round(100 * (val(2025, "grant_admits_n") / val(2003, "grant_admits_n") - 1), 1),
        "grants_change_2023_2024_pct": round(100 * (val(2024, "grant_admits_n") / val(2023, "grant_admits_n") - 1), 1),
        "participants_change_2023_2024_pct": round(100 * (val(2024, "ort_participants_n") / val(2023, "ort_participants_n") - 1), 1),
        "national_mean_score_2023": val(2023, "mean_ort_score"),
        "national_mean_score_2024": val(2024, "mean_ort_score"),
        "hhi_2003": round(float(hhi.loc[hhi.year == 2003, "hhi_9_territories"].iloc[0]), 4),
        "hhi_2025": round(float(hhi.loc[hhi.year == 2025, "hhi_9_territories"].iloc[0]), 4),
        "neff_2003": round(float(hhi.loc[hhi.year == 2003, "effective_number_equal_territories"].iloc[0]), 2),
        "neff_2025": round(float(hhi.loc[hhi.year == 2025, "effective_number_equal_territories"].iloc[0]), 2),
        "hhi_kendall_tau_2003_2025": round(float(tau), 3),
        "hhi_kendall_p_2003_2025": float(f"{tau_p:.2e}"),
        "hhi_kendall_tau_2003_2023": round(float(tau_pre), 3),
        "hhi_kendall_p_2003_2023": float(f"{tau_pre_p:.2e}"),
        "hhi_theil_sen_slope_per_year": float(f"{sen.slope:.6f}"),
        "hhi_change_2003_2025": round(d_hhi, 4),
        "hhi_decomposition": decomp.round(4).to_dict(orient="records"),
        "participant_hhi_2025": round(hhi_part_2025, 4),
        "grant_hhi_2025": round(hhi_grant_2025, 4),
        "participant_neff_2025": round(1 / hhi_part_2025, 2),
        "rural_share_2021_reported": val(2021, "rural_grant_share_pct_reported"),
        "rural_share_2022_reported": val(2022, "rural_grant_share_pct_reported"),
        "rural_plus_high_altitude_2022_pct": round(float(cat_piv.loc[2022, "Rural schools"] + cat_piv.loc[2022, "High-altitude schools"]), 1),
        "rural_plus_high_altitude_2025_pct": round(float(cat_piv.loc[2025, "Rural schools"] + cat_piv.loc[2025, "High-altitude schools"]), 1),
    }
    print(f"   -> HHI {summary['hhi_2003']} -> {summary['hhi_2025']}; Kendall tau = {tau:.3f} (p = {tau_p:.2g}); "
          f"Sen slope = {sen.slope:.5f}/yr")
    print(f"   -> Rural+high-altitude grant share 2022 = {summary['rural_plus_high_altitude_2022_pct']}% vs 2021 rural = {summary['rural_share_2021_reported']}%")
    return nat, hhi, shares, decomp, cat, reg25, summary


# ==============================================================================
# 2. 2025 LOCALITY CROSS-SECTION: MORAN'S I AND EXPLORATORY LISA
# ==============================================================================
def locality_spatial():
    print("2. 2025 locality cross-section: Moran's I and exploratory LISA ...")
    loc = pd.read_csv(DATA_DIR / "ort_2025_locality_reporting_units_56_cross_section.csv")
    loc["region_id"] = loc["territory"].map(TERR_EN_TO_ID)
    missing = set(loc["locality_reporting_unit"]) - set(LOCALITY_COORDS_56)
    assert not missing, f"Missing coordinates for {missing}"
    loc["lon"] = loc["locality_reporting_unit"].map(lambda u: LOCALITY_COORDS_56[u][0])
    loc["lat"] = loc["locality_reporting_unit"].map(lambda u: LOCALITY_COORDS_56[u][1])
    loc["urban_city_flag"] = [
        int((u.startswith("г.") and "район" not in u) or r in ("kg_bishkek", "kg_osh_city"))
        for u, r in zip(loc["locality_reporting_unit"], loc["region_id"])
    ]

    coords = loc[["lon", "lat"]].values
    y = loc["mean_ort_score"].values
    z = (y - y.mean()) / y.std(ddof=0)
    rng = np.random.default_rng(42)
    n_perm = 9999

    def global_moran(W):
        I = float((z * (W @ z)).mean())
        perm = np.array([float((zp * (W @ zp)).mean()) for zp in (rng.permutation(z) for _ in range(n_perm))])
        p = float((np.sum(np.abs(perm) >= abs(I)) + 1) / (n_perm + 1))
        zs = float((I - perm.mean()) / perm.std(ddof=1))
        return I, zs, p

    W = knn_row_standardized(coords, 5)
    moran_I, moran_z, moran_p = global_moran(W)
    moran_k = {}
    for k in (4, 6, 8):
        I_k, z_k, p_k = global_moran(knn_row_standardized(coords, k))
        moran_k[f"k={k}"] = {"moran_I": round(I_k, 4), "z": round(z_k, 2), "p": round(p_k, 4)}

    wz = W @ z
    local_I = z * wz
    local_p = []
    for i in range(len(z)):
        others = np.delete(z, i)
        w_nz = W[i][W[i] > 0]
        sim = np.array([np.dot(w_nz, rng.choice(others, size=len(w_nz), replace=False)) for _ in range(n_perm)])
        local_p.append(float((np.sum(np.abs(z[i] * sim) >= abs(local_I[i])) + 1) / (n_perm + 1)))
    local_p = np.array(local_p)
    q = bh_fdr(local_p)

    quad = np.where((z >= 0) & (wz >= 0), "High-High",
            np.where((z < 0) & (wz < 0), "Low-Low",
            np.where((z >= 0) & (wz < 0), "High-Low", "Low-High")))
    loc["z_score"] = z.round(3)
    loc["spatial_lag_z"] = wz.round(3)
    loc["local_moran_i"] = local_I.round(3)
    loc["local_perm_pvalue"] = local_p.round(4)
    loc["local_fdr_qvalue"] = q.round(4)
    loc["lisa_quadrant_exploratory"] = quad
    loc.to_csv(DATA_DIR / "ort_2025_locality_56_spatial_lisa.csv", index=False)

    sig = loc[loc["local_fdr_qvalue"] < 0.05]
    ratio = loc["grants_per_100_participants_descriptive"]
    summary = {
        "moran_I_k5": round(moran_I, 4), "moran_z_k5": round(moran_z, 2), "moran_p_k5": round(moran_p, 4),
        "moran_I_sensitivity": moran_k,
        "n_local_p_lt_005": int((local_p < 0.05).sum()),
        "n_local_fdr_q_lt_005": int((q < 0.05).sum()),
        "fdr_significant_units": sig[["locality_reporting_unit", "territory", "mean_ort_score", "lisa_quadrant_exploratory", "local_fdr_qvalue"]].to_dict(orient="records"),
        "quadrant_counts": loc["lisa_quadrant_exploratory"].value_counts().to_dict(),
        "grants_per_100_median": round(float(ratio.median()), 1),
        "grants_per_100_min": round(float(ratio.min()), 1),
        "grants_per_100_max": round(float(ratio.max()), 1),
        "chuy_units_in_bottom5": int((loc.nsmallest(5, "grants_per_100_participants_descriptive")["territory"] == "Chuy oblast").sum()),
        "score_range": [float(loc["mean_ort_score"].min()), float(loc["mean_ort_score"].max())],
    }
    print(f"   -> Moran's I (k=5) = {moran_I:.4f} (z = {moran_z:.2f}, p = {moran_p:.4f}); "
          f"local p<0.05: {summary['n_local_p_lt_005']}, FDR q<0.05: {summary['n_local_fdr_q_lt_005']}")
    return loc, summary


# ==============================================================================
# 3. MAIN-TEXT FIGURES
# ==============================================================================
def make_figures(nat, hhi, shares, decomp, cat, reg25, loc, desc):
    print("3. Generating main-text figures ...")

    # Figure 1: national participation and grants
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.6))
    ax1.plot(nat["year"], nat["ort_participants_n"] / 1000, marker="o", color="#1f4e78", lw=2.2, ms=4)
    ax1.set_title("A. ORT participants, 2002–2025", fontweight="bold")
    ax1.set_xlabel("Year")
    ax1.set_ylabel("Participants (thousands)")
    ax2.plot(nat["year"], nat["grant_admits_n"], marker="s", color="#b8332a", lw=2.2, ms=4)
    ax2.axvline(2023.5, color="#b8332a", linestyle="--", lw=1.2)
    ax2.annotate("2024 discontinuity\n4,353 → 7,021 (+61%)\ncoincides with voucher pilot;\ninstrument split not published",
                 xy=(2024, 7021), xytext=(2009, 6300), fontsize=8.3,
                 arrowprops=dict(arrowstyle="->", color="#b8332a", lw=1.1),
                 bbox=dict(boxstyle="round,pad=0.3", fc="#fff8f8", ec="#b8332a", lw=0.8))
    ax2.set_title("B. Reported state-grant admissions, 2002–2025", fontweight="bold")
    ax2.set_xlabel("Year")
    ax2.set_ylabel("Grant admissions")
    plt.tight_layout()
    save_both(fig, "fig1_national_participation_grants_2002_2025.png")

    # Figure 2: HHI trajectory and decomposition of the change
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.8), gridspec_kw={"width_ratios": [1.15, 1]})
    ax1.plot(hhi["year"], hhi["hhi_9_territories"], marker="o", color="#2b5c8f", lw=2.2, label="Grant HHI (nine territories)")
    ax1.axhline(1 / 9, color="#2ca02c", linestyle=":", lw=1.4, label="Equal shares (1/9 = 0.111)")
    ax1.scatter([2025], [desc["participant_hhi_2025"]], color="#d95f02", s=80, marker="D", zorder=5,
                label=f"2025 participant-pool HHI ({desc['participant_hhi_2025']:.3f})")
    ax1.text(2003.3, 0.152, f"Kendall τ = {desc['hhi_kendall_tau_2003_2025']:.2f}, p < 0.001", fontsize=8.5)
    ax1.set_ylim(0.105, 0.160)
    ax1.set_title("A. Grant concentration (HHI), 2003–2025", fontweight="bold")
    ax1.set_xlabel("Year")
    ax1.set_ylabel("HHI")
    ax1.legend(loc="lower right", fontsize=8)

    d = decomp.sort_values("share_change_pp")
    colors = ["#b8332a" if v < 0 else "#2b5c8f" for v in d["share_change_pp"]]
    bars = ax2.barh(d["territory"], d["share_change_pp"], color=colors, edgecolor="black", lw=0.5)
    for b, (_, r) in zip(bars, d.iterrows()):
        x = b.get_width()
        ax2.text(x + (0.15 if x >= 0 else -0.15), b.get_y() + b.get_height() / 2,
                 f"{r['grant_share_2003_pct']:.1f}% → {r['grant_share_2025_pct']:.1f}%",
                 va="center", ha="left" if x >= 0 else "right", fontsize=7.8)
    ax2.axvline(0, color="black", lw=0.8)
    ax2.set_xlim(-9.5, 8.8)
    ax2.set_xlabel("Change in share of national grant admissions, 2003→2025 (pp)")
    ax2.set_title("B. Sources of the HHI increase", fontweight="bold")
    plt.tight_layout()
    save_both(fig, "fig2_hhi_grant_concentration_2003_2025.png")

    # Figure 3: category representation and 2025 regional cross-section
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.9))
    cat_colors = {"High-altitude schools": "#d95f02", "Rural schools": "#1b9e77",
                  "Regional centres and small towns": "#7570b3", "Bishkek schools": "#e7298a", "Other": "#777777"}
    for name, g in cat.groupby("school_location_category"):
        g = g.sort_values("year")
        ax1.plot(g["year"], g["representation_index"], marker="o", lw=2.1, color=cat_colors.get(name, "gray"), label=name)
    ax1.axhline(1.0, color="black", linestyle="--", lw=1.1, label="Parity (RI = 1)")
    ax1.set_xticks([2022, 2023, 2024, 2025])
    ax1.set_ylim(0.35, 1.62)
    ax1.set_title("A. Representation index by school location, 2022–2025", fontweight="bold")
    ax1.set_xlabel("Year")
    ax1.set_ylabel("Grant share / participant share")
    ax1.legend(loc="lower left", fontsize=7.8)

    r = reg25.copy()
    r["ri"] = r["grant_share_pct"] / r["participant_share_pct"]
    sc = ax2.scatter(r["mean_ort_score"], r["ri"], s=r["ort_participants_n"] / 28, c=r["grant_admits_per_100_participants"],
                     cmap="viridis", edgecolors="black", lw=1, alpha=0.9)
    ax2.axhline(1.0, color="black", linestyle="--", lw=1.0)
    for _, row in r.iterrows():
        dx, dy = 0.25, 0.03
        if "Bishkek" in row["territory_en"]:
            dx, dy = -2.4, 0.05
        elif "Talas" in row["territory_en"]:
            dx, dy = 0.25, -0.08
        elif "Jalal" in row["territory_en"]:
            dx, dy = 0.25, -0.07
        ax2.text(row["mean_ort_score"] + dx, row["ri"] + dy, row["territory_en"].replace(" oblast", ""), fontsize=8)
    ax2.set_xlim(120.5, 138.5)
    ax2.set_ylim(0.45, 1.75)
    ax2.set_title("B. 2025 regions: mean score vs. representation ratio", fontweight="bold")
    ax2.set_xlabel("Mean ORT score, 2025")
    ax2.set_ylabel("Grant share / participant share")
    cb = fig.colorbar(sc, ax=ax2, pad=0.02)
    cb.set_label("Grants per 100 participants", fontsize=8.5)
    plt.tight_layout()
    save_both(fig, "fig3_category_and_regional_representation.png")

    # Figure 4: 2025 locality descriptive variation
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14, 5.1))
    terr_colors = {"Bishkek city": "#d7191c", "Osh city": "#e66101", "Naryn oblast": "#1b9e77",
                   "Talas oblast": "#7570b3", "Osh oblast": "#2b5c8f", "Batken oblast": "#a6761d",
                   "Issyk-Kul oblast": "#66a61e", "Jalal-Abad oblast": "#e7298a", "Chuy oblast": "#555555"}
    for terr, g in loc.groupby("territory"):
        ax1.scatter(g["mean_ort_score"], g["grants_per_100_participants_descriptive"], s=g["participants_n"] / 25 + 25,
                    color=terr_colors.get(terr, "gray"), edgecolors="black", lw=0.6, alpha=0.85, label=terr.replace(" oblast", ""))
    ax1.axhline(desc["grants_per_100_median"], color="black", linestyle=":", lw=1)
    ax1.set_xlabel("Mean ORT score, 2025")
    ax1.set_ylabel("Grant admissions per 100 participants")
    ax1.set_title("A. 56 reporting units: score vs. grant ratio", fontweight="bold")
    ax1.legend(loc="upper right", fontsize=7.4, ncol=2)

    srt = loc.sort_values("grants_per_100_participants_descriptive", ascending=False).reset_index(drop=True)
    ext = pd.concat([srt.head(6), srt.tail(6)]).iloc[::-1]
    yy = np.arange(len(ext))
    cols = ["#2b5c8f" if i >= 6 else "#d95f02" for i in range(len(ext))]
    ax2.barh(yy, ext["grants_per_100_participants_descriptive"], color=cols, edgecolor="black", lw=0.5, height=0.6)
    ax2.axvline(desc["grants_per_100_median"], color="black", linestyle="--", lw=1.1, label=f"Median ({desc['grants_per_100_median']:.1f})")
    ax2.set_yticks(yy)
    ax2.set_yticklabels([f"{u} ({t.replace(' oblast', '')})" for u, t in zip(ext["locality_reporting_unit"], ext["territory"])], fontsize=7.8)
    for yv, v in zip(yy, ext["grants_per_100_participants_descriptive"]):
        ax2.text(v + 0.4, yv, f"{v:.1f}", va="center", fontsize=8)
    ax2.set_xlim(0, 35)
    ax2.set_xlabel("Grant admissions per 100 participants")
    ax2.set_title("B. Six highest and six lowest units", fontweight="bold")
    ax2.legend(loc="lower right", fontsize=8)
    plt.tight_layout()
    save_both(fig, "fig4_2025_locality_descriptive_variation.png")

    # Figure 5: choropleth and Moran scatterplot
    with open(DATA_DIR / "kgz_adm2.geojson", encoding="utf-8") as f:
        geo = json.load(f)
    score = dict(zip(loc["locality_reporting_unit"], loc["mean_ort_score"]))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(14.5, 5.5), gridspec_kw={"width_ratios": [1.35, 1]})
    norm = mcolors.Normalize(vmin=117, vmax=138)
    cmap = matplotlib.colormaps["RdYlBu"]
    for feat in geo["features"]:
        unit = ADM2_TO_2025_UNIT.get(feat["properties"]["shapeName"])
        col = cmap(norm(score[unit])) if unit in score else "#dddddd"
        g = feat["geometry"]
        polys = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
        for poly in polys:
            for ring in poly:
                ax1.add_patch(Polygon(ring, closed=True, facecolor=col, edgecolor="#333333", lw=0.4))
    quad_colors = {"High-High": "#d7191c", "High-Low": "#fdae61", "Low-High": "#abd9e9", "Low-Low": "#2c7bb6"}
    for _, row in loc[loc["urban_city_flag"] == 1].iterrows():
        ax1.scatter(row["lon"], row["lat"], s=60, color=cmap(norm(row["mean_ort_score"])), edgecolor="black", lw=1.0, zorder=6)
    ax1.set_xlim(69.0, 80.6)
    ax1.set_ylim(39.0, 43.6)
    ax1.set_aspect("equal")
    ax1.axis("off")
    smap = cm.ScalarMappable(cmap=cmap, norm=norm)
    smap.set_array([])
    cb = fig.colorbar(smap, ax=ax1, orientation="horizontal", fraction=0.045, pad=0.03)
    cb.set_label("Mean ORT score, 2025 (districts shaded; cities shown as circles)", fontsize=8.5)
    ax1.set_title("A. Mean ORT score by reporting unit, 2025", fontweight="bold")

    for qn, g in loc.groupby("lisa_quadrant_exploratory"):
        sig = g["local_fdr_qvalue"] < 0.05
        ax2.scatter(g["z_score"], g["spatial_lag_z"], s=np.where(sig, 75, 40), color=quad_colors[qn],
                    edgecolor="black", lw=np.where(sig, 1.4, 0.5), alpha=0.9, label=qn)
    xl = np.linspace(-2, 3.2, 50)
    ax2.plot(xl, desc["moran_I_k5"] * xl, color="black", lw=1.8,
             label=f"Moran's I = {desc['moran_I_k5']:.2f} (p = {desc['moran_p_k5']:.3f})")
    ax2.axhline(0, color="gray", ls="--", lw=0.9)
    ax2.axvline(0, color="gray", ls="--", lw=0.9)
    ax2.set_xlabel("Standardized mean score (z)")
    ax2.set_ylabel("Spatial lag of z (k = 5 neighbours)")
    ax2.set_title("B. Moran scatterplot (bold outline: FDR q < 0.05)", fontweight="bold")
    ax2.legend(loc="upper left", fontsize=7.6)
    plt.tight_layout()
    save_both(fig, "fig5_spatial_lisa_map_2025.png")
    print("   -> Figures 1-5 written to figures/")


if __name__ == "__main__":
    nat, hhi, shares, decomp, cat, reg25, desc_nat = national_and_concentration()
    loc, desc_loc = locality_spatial()
    desc = {**desc_nat, **desc_loc}
    make_figures(nat, hhi, shares, decomp, cat, reg25, loc, desc)
    with open(DATA_DIR / "descriptive_results_summary.json", "w", encoding="utf-8") as f:
        json.dump(desc, f, ensure_ascii=False, indent=2)
    print("\nDescriptive analysis completed.")
