"""
EduAnalytics-KG: exploratory analysis of the restricted district panel (Appendix A)
==================================================================================
The district panel is a filtered subset of the legacy 889-row extraction. It excludes Bishkek
entirely, keeps only four Osh-city rows, and covers roughly half to two-thirds of ORT
participants per year (see audit/district_panel_coverage_by_year.csv). Every result produced
here therefore describes this named sample only and is reported as exploratory.

Corrections relative to the earlier version of this analysis:
 1. Variable construction
    - Urban flag: municipality = district label beginning with "г." (the earlier regex matched
      "Нарын"/"Талас"/"Ош" substrings and coded Naryn district as a city).
    - High-altitude flag removed: in the earlier version it equalled 1 for every oblast except Chuy and Osh
      city, i.e. a "not Chuy" dummy, not an altitude measure.
    - Regional ORT participation ratio is no longer top-coded at 100%: it is the ratio of
      regional ORT participants (incl. repeat takers) to current 11th-grade graduates.
    - The 2024 EMIS gymnasium/lyceum and private-school shares (r = 0.86) enter as one
      combined share; rows whose district share was imputed are flagged.
    - District coordinates use area-weighted polygon centroids instead of vertex means.
    - Jalal-Abad city is harmonized across its September 2025 renaming to Manas city.
 2. Panel econometrics
    - Wild cluster bootstrap (Webb six-point weights, null imposed, 9,999 draws) with the
      8 regions as clusters; region-specific linear trends as the preferred TWFE specification;
      region x year fixed effects; R^2 contribution of covariates; Chuy 2024-2025 robustness.
 3. Spatial lag model
    - Region x year fixed effects in addition to year effects; likelihood-ratio tests of rho = 0;
      parametric-bootstrap bias correction of rho for the fixed-effects specifications
      (incidental-parameter concern of Lee & Yu, 2010); share of neighbours in the same region.
 4. Forecasting and cross-sectional prediction
    - Naive baselines (persistence, persistence + drift, AR(1), region-year mean of other
      districts), district-cluster bootstrap intervals and Diebold-Mariano-type tests for loss
      differentials, deviation-from-national-mean target, within-year R^2, per-year errors,
      CatBoost seed sensitivity, and leave-one-region-out validation.
"""

import json
import os
import warnings
from pathlib import Path

os.environ.setdefault("MPLCONFIGDIR", "/tmp/matplotlib_cache")
warnings.filterwarnings("ignore")

import numpy as np
import pandas as pd
from scipy import stats, optimize
from scipy.spatial.distance import cdist
import statsmodels.formula.api as smf
from sklearn.linear_model import LinearRegression, Ridge, Lasso
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold
from catboost import CatBoostRegressor
import shap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    "font.sans-serif": "DejaVu Sans",
    "font.family": "sans-serif",
    "font.size": 10,
    "axes.titlesize": 11,
    "legend.fontsize": 8.5,
    "figure.dpi": 300,
    "savefig.dpi": 300,
    "axes.grid": True,
    "grid.alpha": 0.28,
    "grid.linestyle": "--",
})

ROOT_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = ROOT_DIR / "data"
AUDIT_DIR = ROOT_DIR / "audit"
FIG_DIR = ROOT_DIR / "figures"
OVERLEAF_FIG_DIR = FIG_DIR  # single output folder in the replication package
FIG_DIR.mkdir(parents=True, exist_ok=True)
OVERLEAF_FIG_DIR.mkdir(parents=True, exist_ok=True)

SEED = 42
REGION_COVS = ["students_per_school_reg", "students_per_female_teacher_reg", "ort_participation_ratio_reg_pct"]

ADM2_TO_PANEL_NAME = {
    "Ak-Suu": "Ак-Суйский район", "Ak-Talaa": "Ак-Талинский район", "Aksy": "Аксыйский район",
    "Ala-Buka": "Ала-Букинский район", "Alamudun": "Аламудунский район", "Alay": "Алайский район",
    "Aravan": "Араванский район", "At-Bashy": "Ат-Башинский район", "Bakay-Ata": "Бакай-Атинский район",
    "Batken": "Баткенский район", "Bazar-Korgon": "Базар-Коргонский район", "Chatkal": "Чаткальский район",
    "Chong-Alay": "Чон-Алайский район", "Chuy": "Чуйский район", "City of Tomok": "г. Токмок",
    "Issyk Kul": "Иссык-Кульский район", "Jayyl": "Жайылский район", "Jeti-Oguz": "Джети-Огузский район",
    "Jumgal": "Жумгальский район", "Kadamjay": "Кадамжайский район", "Kara-Buura": "Айтматовский район",
    "Kara-Kulja": "Кара-Кулжинский район", "Kara-Suu": "Кара-Сууский район", "Kemin": "Кеминский район",
    "Kochkor": "Кочкорский район", "Leilek": "Лейлекский район", "Manas": "Манасский район",
    "Moskva": "Московский район", "Naryn": "Нарынский район", "Nookat": "Ноокатский район",
    "Nooken": "Ноокенский район", "Panfilov": "Панфиловский район", "Sokuluk": "Сокулукский район",
    "Suzak": "Сузакский район", "Talas": "Таласский район", "Toguz-Toro": "Тогуз-Тороуский район",
    "Toktogul": "Токтогульский район", "Tong": "Тонский район", "Tup": "Тюпский район",
    "Uzgen": "Узгенский район", "Ysyk-Ata": "Ысык-Атинский район",
}

# Point locations for city municipalities (approximate city centres).
CITY_COORDS = {
    "г. Ош": (72.80, 40.53), "г. Каракол": (78.39, 42.49), "г. Нарын": (75.99, 41.43),
    "г. Токмок": (75.30, 42.84), "г. Джалал-Абад": (73.00, 40.93), "г. Кызыл-Кия": (72.13, 40.26),
    "г. Майлуу-Суу": (72.45, 41.27), "г. Таш-Кумыр": (72.22, 41.35), "г. Кара-Куль": (72.67, 41.63),
}


def save_both(fig, filename):
    fig.savefig(FIG_DIR / filename, bbox_inches="tight", dpi=300)
    fig.savefig(OVERLEAF_FIG_DIR / filename, bbox_inches="tight", dpi=300)
    plt.close(fig)


def polygon_centroid(geom):
    """Area-weighted centroid of the exterior rings of a (Multi)Polygon in lon/lat degrees."""
    polys = [geom["coordinates"]] if geom["type"] == "Polygon" else geom["coordinates"]
    a_tot, cx, cy = 0.0, 0.0, 0.0
    for poly in polys:
        ring = np.asarray(poly[0])
        x, y = ring[:, 0], ring[:, 1]
        cross = x[:-1] * y[1:] - x[1:] * y[:-1]
        a = cross.sum() / 2.0
        if a == 0:
            continue
        cx += ((x[:-1] + x[1:]) * cross).sum() / 6.0
        cy += ((y[:-1] + y[1:]) * cross).sum() / 6.0
        a_tot += a
    return cx / a_tot, cy / a_tot


def knn_weights(coords, k, mode="knn_inv_dist"):
    d = cdist(coords, coords)
    np.fill_diagonal(d, np.inf)
    W = np.zeros_like(d)
    if mode == "inv_dist_all":
        W = 1.0 / (d + 0.10)
        np.fill_diagonal(W, 0.0)
        return W / W.sum(axis=1, keepdims=True)
    for i in range(len(coords)):
        nn = np.argsort(d[i])[:k]
        w = 1.0 / (d[i, nn] + 0.05) if mode == "knn_inv_dist" else np.ones(k)
        W[i, nn] = w / w.sum()
    return W


# ==============================================================================
# STEP 1: BUILD THE RESTRICTED PANEL
# ==============================================================================
def build_panel():
    print("1. Building the restricted district panel ...")
    raw = pd.read_csv(AUDIT_DIR / "legacy_panel_all_rows_with_quality_flags.csv")
    loc56 = pd.read_csv(DATA_DIR / "ort_2025_locality_reporting_units_56_cross_section.csv")
    nat = pd.read_csv(DATA_DIR / "ort_official_national_region_series_2002_2025.csv")
    with open(DATA_DIR / "kgz_adm2.geojson", encoding="utf-8") as f:
        geo = json.load(f)

    # Exclusion rules: 2014 is a 4th-grade assessment file; rows where counts
    # are internally impossible or where the source label is not the district are dropped.
    # The Talas-oblast districts fail the source-label check because their grant column carries
    # score-like values (e.g. 129, 138, 127) in alternating years, i.e. a column shift; they can
    # only be restored from the primary CEATM reports.
    panel = raw[
        (raw["year"] != 2014)
        & (~raw["flag_passes_exceed_participants"].astype(bool))
        & (~raw["flag_grants_exceed_participants"].astype(bool))
        & (~raw["flag_raw_source_unexpected"].astype(bool))
        & (raw["participants_count"] >= 30)
    ].copy()
    panel = panel.drop(columns=[c for c in ["avg_monthly_salary_som", "pupil_teacher_ratio",
                                            "poverty_rate_pct", "teachers_higher_ed_pct"] if c in panel.columns])
    panel["harmonization_note"] = ""

    # Jalal-Abad city was renamed Manas city in September 2025; the 2025 CEATM appendix reports it
    # as "г. Манас" (1,247 participants), while the legacy 2025 row is a university. Add the 2025
    # observation from the CEATM appendix under the city's panel identifier.
    ja = panel[panel["district_name"] == "г. Джалал-Абад"].sort_values("year")
    manas = loc56[loc56["locality_reporting_unit"] == "г. Манас"].iloc[0]
    reg_ja_2025 = panel[(panel["region_id"] == "kg_jalalabad") & (panel["year"] == 2025)].iloc[0]
    if not ((panel["district_name"] == "г. Джалал-Абад") & (panel["year"] == 2025)).any():
        new = ja.iloc[-1].copy()
        new["year"] = 2025
        new["raw_source_name"] = "г. Манас (CEATM 2025 Appendix V)"
        new["participants_count"] = int(manas["participants_n"])
        new["mean_score"] = float(manas["mean_ort_score"])
        new["passed_110_count"] = int(manas["above_110_n"])
        new["pass_rate_pct"] = 100.0 * manas["above_110_n"] / manas["participants_n"]
        new["grant_admitted_count"] = int(manas["grant_admissions_n"])
        new["grant_mean_score"] = float(manas["mean_grant_admitted_score"])
        new["contract_admitted_count"] = int(manas["contract_admissions_n"])
        new["contract_mean_score"] = float(manas["mean_contract_admitted_score"])
        new["source_page"] = manas["ceatm_report_page"]
        for c in ["cohort_graduates_11th", "stat_schools_total", "stat_students_total",
                  "stat_female_teachers_total", "reg_participants_total", "regional_ort_coverage_rate_pct",
                  "students_per_school_reg", "female_teachers_per_school_reg", "rural_population_share"]:
            new[c] = reg_ja_2025[c]
        new["harmonization_note"] = "Jalal-Abad city renamed Manas city (Sept 2025); 2025 row taken from CEATM Appendix V"
        panel = pd.concat([panel, new.to_frame().T], ignore_index=True)
    panel["year"] = panel["year"].astype(int)
    for c in ["participants_count", "mean_score", "cohort_graduates_11th", "stat_schools_total",
              "stat_students_total", "stat_female_teachers_total", "reg_participants_total"]:
        panel[c] = pd.to_numeric(panel[c])

    # Regional NSC ratios (vary only by region-year)
    panel["students_per_school_reg"] = (panel["stat_students_total"] / panel["stat_schools_total"]).round(1)
    panel["students_per_female_teacher_reg"] = (panel["stat_students_total"] / panel["stat_female_teachers_total"]).round(2)
    panel["ort_participation_ratio_reg_pct"] = (100.0 * panel["reg_participants_total"] / panel["cohort_graduates_11th"]).round(2)
    panel["chuy_2024_2025_nsc_break"] = ((panel["region_id"] == "kg_chuy") & (panel["year"] >= 2024)).astype(int)

    # 2024 EMIS snapshot: combined selective/private share; flag imputed districts
    panel["emis_share_imputed"] = panel["specialized_schools_share"].isna().astype(int)
    for c in ["specialized_schools_share", "private_schools_share"]:
        panel[c] = pd.to_numeric(panel[c])
        panel[c] = panel[c].fillna(panel.groupby("region_id")[c].transform("mean"))
    panel["spec_share_pct"] = (100 * panel["specialized_schools_share"]).round(2)
    panel["priv_share_pct"] = (100 * panel["private_schools_share"]).round(2)
    panel["emis_selective_private_share_pct"] = panel["spec_share_pct"] + panel["priv_share_pct"]

    panel["log_participants"] = np.log(panel["participants_count"])
    panel["is_urban_municipality"] = panel["district_name"].str.startswith("г.").astype(int)

    # Coordinates: polygon centroids for districts, city centres for municipalities
    centroids = {ADM2_TO_PANEL_NAME[f["properties"]["shapeName"]]: polygon_centroid(f["geometry"])
                 for f in geo["features"] if f["properties"]["shapeName"] in ADM2_TO_PANEL_NAME}
    centroids.update(CITY_COORDS)
    missing = sorted(set(panel["district_name"]) - set(centroids))
    assert not missing, f"Missing coordinates for {missing}"
    panel["lon"] = panel["district_name"].map(lambda n: centroids[n][0])
    panel["lat"] = panel["district_name"].map(lambda n: centroids[n][1])
    rad = np.pi / 180
    a = (np.sin((panel["lat"] - 42.87) * rad / 2) ** 2
         + np.cos(42.87 * rad) * np.cos(panel["lat"] * rad) * np.sin((panel["lon"] - 74.59) * rad / 2) ** 2)
    panel["dist_to_bishkek_km"] = (6371 * 2 * np.arcsin(np.sqrt(a))).round(1)

    # Deviation from the national mean ORT score of the same year (removes test-scale shifts)
    nat_mean = nat.set_index("year")["mean_ort_score"]
    panel["national_mean_score"] = panel["year"].map(nat_mean)
    panel["score_dev_national"] = panel["mean_score"] - panel["national_mean_score"]

    panel = panel.sort_values(["year", "district_id"]).reset_index(drop=True)
    panel["region_year"] = panel["region_id"] + "_" + panel["year"].astype(str)

    # Contemporaneous spatial lag (k=5 inverse distance within year) - SAR use only
    wy, wy_dev = pd.Series(index=panel.index, dtype=float), pd.Series(index=panel.index, dtype=float)
    for _, g in panel.groupby("year"):
        W = knn_weights(g[["lon", "lat"]].values, 5)
        wy.loc[g.index] = W @ g["mean_score"].values
        wy_dev.loc[g.index] = W @ g["score_dev_national"].values
    panel["spatial_lag_score"] = wy.round(3)
    panel["spatial_lag_dev"] = wy_dev.round(3)

    # Exact one-year lags
    panel = panel.sort_values(["district_id", "year"]).reset_index(drop=True)
    prev_year = panel.groupby("district_id")["year"].shift(1)
    exact = (panel["year"] - prev_year) == 1
    for lag_col, src in {
        "lag1_mean_score": "mean_score", "lag1_score_dev": "score_dev_national",
        "lag1_spatial_neighbor_score": "spatial_lag_score", "lag1_spatial_neighbor_dev": "spatial_lag_dev",
        "lag1_log_participants": "log_participants",
        "lag1_students_per_school_reg": "students_per_school_reg",
        "lag1_students_per_female_teacher_reg": "students_per_female_teacher_reg",
        "lag1_ort_participation_ratio_reg_pct": "ort_participation_ratio_reg_pct",
    }.items():
        panel[lag_col] = np.where(exact, panel.groupby("district_id")[src].shift(1), np.nan)

    panel["audit_disposition"] = ("RESTRICTED SAMPLE: excludes Bishkek and most Osh-city/Talas-oblast units; "
                                  "use only for exploratory analysis reported in Appendix A")
    panel.to_csv(DATA_DIR / "ort_audited_clean_district_panel_2006_2025.csv", index=False)

    # Coverage of the restricted panel against national CEATM totals
    cov = panel.groupby("year").apply(lambda g: pd.Series({
        "units_n": len(g),
        "regions_n": g["region_id"].nunique(),
        "panel_participants_n": int(g["participants_count"].sum()),
        "panel_mean_score_weighted": float(np.average(g["mean_score"], weights=g["participants_count"])),
    })).reset_index()
    cov["national_participants_n"] = cov["year"].map(nat.set_index("year")["ort_participants_n"]).astype(int)
    cov["national_mean_score"] = cov["year"].map(nat_mean)
    cov["participant_coverage_pct"] = 100 * cov["panel_participants_n"] / cov["national_participants_n"]
    cov["panel_minus_national_mean"] = cov["panel_mean_score_weighted"] - cov["national_mean_score"]
    cov["bishkek_included"] = False
    cov.to_csv(AUDIT_DIR / "district_panel_coverage_by_year.csv", index=False, float_format="%.3f")

    n_lag = int(panel["lag1_mean_score"].notna().sum())
    info = {
        "n_obs": int(len(panel)), "n_districts": int(panel["district_id"].nunique()),
        "n_regions": int(panel["region_id"].nunique()), "n_region_year_cells": int(panel["region_year"].nunique()),
        "n_exact_one_year_lags": n_lag,
        "coverage_pct_min": round(float(cov["participant_coverage_pct"].min()), 1),
        "coverage_pct_min_year": int(cov.loc[cov["participant_coverage_pct"].idxmin(), "year"]),
        "coverage_pct_max": round(float(cov["participant_coverage_pct"].max()), 1),
        "coverage_pct_max_year": int(cov.loc[cov["participant_coverage_pct"].idxmax(), "year"]),
        "coverage_pct_2025": round(float(cov.loc[cov["year"] == 2025, "participant_coverage_pct"].iloc[0]), 1),
        "panel_minus_national_mean_range": [round(float(cov["panel_minus_national_mean"].min()), 1),
                                            round(float(cov["panel_minus_national_mean"].max()), 1)],
        "regions_present": sorted(panel["region_id"].unique().tolist()),
        "osh_city_rows": int((panel["region_id"] == "kg_osh_city").sum()),
        "urban_units": sorted(panel.loc[panel["is_urban_municipality"] == 1, "district_name"].unique().tolist()),
        "emis_imputed_districts": sorted(panel.loc[panel["emis_share_imputed"] == 1, "district_name"].unique().tolist()),
        "corr_spec_priv_share": round(float(panel[["spec_share_pct", "priv_share_pct"]].drop_duplicates().corr().iloc[0, 1]), 2),
        "participation_ratio_above_100_cells": int((panel.drop_duplicates("region_year")["ort_participation_ratio_reg_pct"] > 100).sum()),
        "unique_values_region_level_features": {c: int(panel[c].nunique()) for c in REGION_COVS},
    }
    print(f"   -> N = {info['n_obs']} rows, {info['n_districts']} districts, {info['n_regions']} regions, "
          f"{info['n_region_year_cells']} region-year cells; {n_lag} exact 1-year lags")
    print(f"   -> Participant coverage {info['coverage_pct_min']}% ({info['coverage_pct_min_year']}) to "
          f"{info['coverage_pct_max']}% ({info['coverage_pct_max_year']}); Bishkek absent")
    return panel, cov, info


# ==============================================================================
# STEP 2: PANEL REGRESSIONS WITH WILD CLUSTER BOOTSTRAP
# ==============================================================================
WEBB = np.array([-np.sqrt(1.5), -1.0, -np.sqrt(0.5), np.sqrt(0.5), 1.0, np.sqrt(1.5)])


def wild_cluster_bootstrap_p(df, formula, test_var, cluster_col, B=9999, seed=SEED):
    """Restricted (null-imposed) wild cluster bootstrap-t p-value with Webb weights."""
    full = smf.ols(formula, data=df)
    X = full.exog
    names = full.exog_names
    k = names.index(test_var)
    y = full.endog
    N, K = X.shape
    groups = pd.factorize(df[cluster_col])[0]
    G = groups.max() + 1
    X_pinv = np.linalg.pinv(X)
    c = X_pinv[k]                              # beta_k = c @ y
    K = np.linalg.matrix_rank(X)
    adj = G / (G - 1) * (N - 1) / (N - K)

    def t_stats(Y):
        beta = c @ Y
        E = Y - X @ (X_pinv @ Y)
        ce = c[:, None] * E if E.ndim == 2 else c * E
        sums = np.zeros((G,) + E.shape[1:])
        np.add.at(sums, groups, ce)
        se = np.sqrt(adj * (sums ** 2).sum(axis=0))
        return beta / se, beta, se

    t_obs, b_obs, se_obs = t_stats(y)
    Xr = np.delete(X, k, axis=1)
    fitted_r = Xr @ (np.linalg.pinv(Xr) @ y)
    u_r = y - fitted_r
    rng = np.random.default_rng(seed)
    t_boot = []
    for chunk in np.array_split(np.arange(B), 10):
        w = WEBB[rng.integers(0, 6, size=(G, len(chunk)))]
        Ystar = fitted_r[:, None] + u_r[:, None] * w[groups]
        t_boot.append(t_stats(Ystar)[0])
    t_boot = np.concatenate(t_boot)
    p = float(np.mean(np.abs(t_boot) >= abs(t_obs)))
    return {"beta": float(b_obs), "cr1_se_region": float(se_obs), "t": float(t_obs), "wcb_p": p}


def run_panel_regressions(panel):
    print("2. Panel regressions with region-level inference ...")
    df = panel.copy()
    df["trend"] = df["year"] - 2006
    x_reg = " + ".join(REGION_COVS)
    specs = {
        "pooled_ols": f"mean_score ~ is_urban_municipality + emis_selective_private_share_pct + {x_reg} + log_participants",
        "region_year_fe": f"mean_score ~ is_urban_municipality + emis_selective_private_share_pct + {x_reg} + log_participants + C(region_id) + C(year)",
        "twfe_district_year": f"mean_score ~ {x_reg} + log_participants + C(district_id) + C(year)",
        "twfe_region_trends": f"mean_score ~ {x_reg} + log_participants + C(district_id) + C(year) + C(region_id):trend",
        "twfe_region_x_year": "mean_score ~ log_participants + C(district_id) + C(region_year)",
    }
    test_vars = {
        "pooled_ols": ["is_urban_municipality", "emis_selective_private_share_pct"] + REGION_COVS + ["log_participants"],
        "region_year_fe": ["is_urban_municipality", "emis_selective_private_share_pct"] + REGION_COVS + ["log_participants"],
        "twfe_district_year": REGION_COVS + ["log_participants"],
        "twfe_region_trends": REGION_COVS + ["log_participants"],
        "twfe_region_x_year": ["log_participants"],
    }
    out = {}
    for name, f in specs.items():
        m_d = smf.ols(f, data=df).fit(cov_type="cluster", cov_kwds={"groups": df["district_id"]})
        m_ry = smf.ols(f, data=df).fit(cov_type="cluster", cov_kwds={"groups": df["region_year"]})
        res = {"n_obs": int(m_d.nobs), "r2": round(float(m_d.rsquared), 4), "coefficients": {}}
        for v in test_vars[name]:
            wcb = wild_cluster_bootstrap_p(df, f, v, "region_id")
            res["coefficients"][v] = {
                "beta": round(float(m_d.params[v]), 4),
                "se_district_cluster": round(float(m_d.bse[v]), 4), "p_district_cluster": round(float(m_d.pvalues[v]), 4),
                "se_region_year_cluster": round(float(m_ry.bse[v]), 4), "p_region_year_cluster": round(float(m_ry.pvalues[v]), 4),
                "se_region_cluster_cr1": round(wcb["cr1_se_region"], 4), "p_wild_cluster_bootstrap_region": round(wcb["wcb_p"], 4),
            }
        out[name] = res

    # Robustness: preferred specification without Chuy 2024-2025 (NSC school-count break)
    df_nc = df[df["chuy_2024_2025_nsc_break"] == 0]
    m = smf.ols(specs["twfe_region_trends"], data=df_nc).fit(cov_type="cluster", cov_kwds={"groups": df_nc["district_id"]})
    out["twfe_region_trends_excl_chuy_2024_2025"] = {
        "n_obs": int(m.nobs),
        "coefficients": {v: {"beta": round(float(m.params[v]), 4),
                             "p_wild_cluster_bootstrap_region": round(wild_cluster_bootstrap_p(df_nc, specs["twfe_region_trends"], v, "region_id")["wcb_p"], 4)}
                         for v in REGION_COVS + ["log_participants"]},
    }
    r2_fe_only = float(smf.ols("mean_score ~ C(district_id) + C(year)", data=df).fit().rsquared)
    out["r2_district_year_fe_only"] = round(r2_fe_only, 4)
    out["r2_added_by_covariates"] = round(out["twfe_district_year"]["r2"] - r2_fe_only, 4)
    out["n_region_clusters"] = int(df["region_id"].nunique())
    out["n_region_year_clusters"] = int(df["region_year"].nunique())
    tw, tr = out["twfe_district_year"]["coefficients"], out["twfe_region_trends"]["coefficients"]
    print(f"   -> TWFE school size: beta={tw['students_per_school_reg']['beta']}, district-cl p={tw['students_per_school_reg']['p_district_cluster']}, "
          f"WCB p={tw['students_per_school_reg']['p_wild_cluster_bootstrap_region']}; with region trends beta={tr['students_per_school_reg']['beta']} "
          f"(WCB p={tr['students_per_school_reg']['p_wild_cluster_bootstrap_region']})")
    print(f"   -> TWFE ln participants: WCB p={tw['log_participants']['p_wild_cluster_bootstrap_region']}; region trends WCB p={tr['log_participants']['p_wild_cluster_bootstrap_region']}; "
          f"R2 FE-only={r2_fe_only:.3f} vs {out['twfe_district_year']['r2']:.3f}")
    return out


# ==============================================================================
# STEP 3: SPATIAL AUTOREGRESSIVE MODEL (CONCENTRATED ML)
# ==============================================================================
class SARData:
    def __init__(self, df, x_cols, fe_cols, k=5, w_mode="knn_inv_dist"):
        self.df = df.sort_values(["year", "district_id"]).reset_index(drop=True)
        self.blocks = [g.index.values for _, g in self.df.groupby("year", sort=True)]
        self.W = [knn_weights(self.df.loc[idx, ["lon", "lat"]].values, k, w_mode) for idx in self.blocks]
        self.eigs = [np.linalg.eigvals(W) for W in self.W]
        X = self.df[x_cols].astype(float)
        fe = pd.get_dummies(self.df[fe_cols].astype(str), drop_first=True, dtype=float) if fe_cols else pd.DataFrame(index=self.df.index)
        Z = pd.concat([pd.Series(1.0, index=self.df.index, name="Intercept"), X, fe], axis=1)
        self.names = list(Z.columns)
        self.Z = Z.values
        self.Zpinv = np.linalg.pinv(self.Z)
        self.N, self.K = self.Z.shape
        self.x_cols = x_cols

    def wy(self, y):
        out = np.empty_like(y)
        for idx, W in zip(self.blocks, self.W):
            out[idx] = W @ y[idx]
        return out

    def loglik(self, rho, e0, e1):
        e = e0 - rho * e1
        s2 = e @ e / self.N
        logdet = sum(np.sum(np.log(np.abs(1.0 - rho * ev))) for ev in self.eigs)
        return -self.N / 2 * (np.log(2 * np.pi) + 1 + np.log(s2)) + logdet

    def fit_rho(self, y):
        wy = self.wy(y)
        b0, b1 = self.Zpinv @ y, self.Zpinv @ wy
        e0, e1 = y - self.Z @ b0, wy - self.Z @ b1
        opt = optimize.minimize_scalar(lambda r: -self.loglik(r, e0, e1), bounds=(-0.95, 0.95), method="bounded")
        rho = float(opt.x)
        return rho, b0 - rho * b1, -float(opt.fun), self.loglik(0.0, e0, e1), e0 - rho * e1

    def simulate(self, theta, rho, sigma2, rng):
        mu = self.Z @ theta
        y = np.empty(self.N)
        for idx, W in zip(self.blocks, self.W):
            eps = rng.normal(0, np.sqrt(sigma2), len(idx))
            y[idx] = np.linalg.solve(np.eye(len(idx)) - rho * W, mu[idx] + eps)
        return y


def estimate_sar(df, x_cols, fe_cols, k=5, w_mode="knn_inv_dist", n_boot=0, seed=SEED):
    d = SARData(df, x_cols, fe_cols, k, w_mode)
    y = d.df["mean_score"].values.astype(float)
    rho, theta, ll, ll0, e = d.fit_rho(y)
    sigma2 = float(e @ e / d.N)

    # Joint asymptotic information matrix for (theta, rho, sigma2) (Anselin 1988)
    trG = trG2 = trGtG = 0.0
    Gzt = np.empty(d.N)
    zt = d.Z @ theta
    for idx, W in zip(d.blocks, d.W):
        G = W @ np.linalg.inv(np.eye(len(idx)) - rho * W)
        trG += np.trace(G)
        trG2 += np.trace(G @ G)
        trGtG += np.sum(G * G)
        Gzt[idx] = G @ zt[idx]
    K = d.K
    info = np.zeros((K + 2, K + 2))
    info[:K, :K] = d.Z.T @ d.Z / sigma2
    info[:K, K] = info[K, :K] = d.Z.T @ Gzt / sigma2
    info[K, K] = trG2 + trGtG + Gzt @ Gzt / sigma2
    info[K, K + 1] = info[K + 1, K] = trG / sigma2
    info[K + 1, K + 1] = d.N / (2 * sigma2 ** 2)
    se = np.sqrt(np.maximum(np.diag(np.linalg.pinv(info)), 1e-12))
    lr = 2 * (ll - ll0)

    res = {
        "fixed_effects": " + ".join(fe_cols) if fe_cols else "none", "k": k, "w_mode": w_mode,
        "rho": round(rho, 4), "rho_se": round(float(se[K]), 4),
        "rho_p_wald": round(float(2 * (1 - stats.norm.cdf(abs(rho / se[K])))), 4),
        "lr_stat_rho0": round(float(lr), 2), "lr_p_rho0": round(float(1 - stats.chi2.cdf(lr, 1)), 4),
        "logLik": round(ll, 2), "pseudo_r2": round(float(1 - e @ e / np.sum((y - y.mean()) ** 2)), 4),
        "n_parameters": int(K + 2),
        "coefficients": {c: {"beta": round(float(theta[d.names.index(c)]), 4), "se": round(float(se[d.names.index(c)]), 4)} for c in x_cols},
    }
    if n_boot:
        rng = np.random.default_rng(seed)
        boot = np.array([d.fit_rho(d.simulate(theta, rho, sigma2, rng))[0] for _ in range(n_boot)])
        bias = float(boot.mean() - rho)
        res.update({"bootstrap_reps": n_boot, "rho_bootstrap_bias": round(bias, 4),
                    "rho_bias_corrected": round(rho - bias, 4), "rho_bootstrap_sd": round(float(boot.std(ddof=1)), 4)})
    return res


def run_sar(panel):
    print("3. Spatial autoregressive models (concentrated ML) ...")
    df = panel.copy()
    x_reg_fe = ["is_urban_municipality", "emis_selective_private_share_pct"] + REGION_COVS + ["log_participants"]
    x_twfe = REGION_COVS + ["log_participants"]
    out = {
        "region_year_fe": estimate_sar(df, x_reg_fe, ["region_id", "year"]),
        "district_year_fe": estimate_sar(df, x_twfe, ["district_id", "year"], n_boot=199),
        "district_region_x_year_fe": estimate_sar(df, ["log_participants"], ["district_id", "region_year"], n_boot=199),
        "w_sensitivity": {},
    }
    for label, k, mode in [("k=3", 3, "knn_inv_dist"), ("k=7", 7, "knn_inv_dist"),
                           ("k=5 binary", 5, "knn_binary"), ("inverse distance, all units", 5, "inv_dist_all")]:
        a = estimate_sar(df, x_twfe, ["district_id", "year"], k, mode)
        b = estimate_sar(df, ["log_participants"], ["district_id", "region_year"], k, mode)
        out["w_sensitivity"][label] = {"district_year_rho": a["rho"], "district_year_lr_p": a["lr_p_rho0"],
                                       "region_x_year_rho": b["rho"], "region_x_year_lr_p": b["lr_p_rho0"]}
    same = []
    for _, g in df.groupby("year"):
        dmat = cdist(g[["lon", "lat"]].values, g[["lon", "lat"]].values)
        np.fill_diagonal(dmat, np.inf)
        reg = g["region_id"].values
        for i in range(len(g)):
            same.extend(reg[np.argsort(dmat[i])[:5]] == reg[i])
    out["share_of_5nn_in_same_region"] = round(float(np.mean(same)), 3)
    print(f"   -> rho: region+year FE {out['region_year_fe']['rho']} (LR p={out['region_year_fe']['lr_p_rho0']}); "
          f"district+year FE {out['district_year_fe']['rho']} (bias-corr {out['district_year_fe']['rho_bias_corrected']}); "
          f"district + region x year FE {out['district_region_x_year_fe']['rho']} (LR={out['district_region_x_year_fe']['lr_stat_rho0']}, "
          f"p={out['district_region_x_year_fe']['lr_p_rho0']}); same-region neighbours {out['share_of_5nn_in_same_region']:.0%}")
    return out


# ==============================================================================
# STEP 4: FORECASTING AND CROSS-SECTIONAL PREDICTION AGAINST NAIVE BASELINES
# ==============================================================================
def ml_models(seed=SEED):
    return {
        "OLS": make_pipeline(StandardScaler(), LinearRegression()),
        "Ridge": make_pipeline(StandardScaler(), Ridge(alpha=15.0)),
        "Lasso": make_pipeline(StandardScaler(), Lasso(alpha=0.15, random_state=seed)),
        "Random Forest": RandomForestRegressor(n_estimators=300, max_depth=6, min_samples_leaf=5, random_state=seed, n_jobs=-1),
        "CatBoost": CatBoostRegressor(iterations=350, learning_rate=0.035, depth=4, l2_leaf_reg=6.0,
                                      random_seed=seed, verbose=0, allow_writing_files=False),
    }


def metrics(y, p, years):
    y, p = np.asarray(y, float), np.asarray(p, float)
    resid = y - p
    df = pd.DataFrame({"y": y, "r": resid, "yr": years})
    y_w = df["y"] - df.groupby("yr")["y"].transform("mean")
    r_w = df["r"] - df.groupby("yr")["r"].transform("mean")
    return {
        "mae": round(float(np.mean(np.abs(resid))), 3),
        "rmse": round(float(np.sqrt(np.mean(resid ** 2))), 3),
        "r2": round(float(r2_score(y, p)), 3),
        "r2_within_year": round(float(1 - np.sum(r_w ** 2) / np.sum(y_w ** 2)), 3),
    }


def cluster_bootstrap_mae_diff(abs_a, abs_b, clusters, B=4000, seed=SEED):
    """District-cluster bootstrap CI for MAE(a) - MAE(b) and a DM-type cluster-robust t-test."""
    d = pd.DataFrame({"a": abs_a, "b": abs_b, "g": clusters})
    agg = d.groupby("g").agg(sa=("a", "sum"), sb=("b", "sum"), n=("a", "size"))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(agg), size=(B, len(agg)))
    sa, sb, n = agg["sa"].values[idx].sum(1), agg["sb"].values[idx].sum(1), agg["n"].values[idx].sum(1)
    diffs = (sa - sb) / n
    est = float(d["a"].mean() - d["b"].mean())
    loss = d["a"] - d["b"]
    m = smf.ols("loss ~ 1", data=pd.DataFrame({"loss": loss})).fit(cov_type="cluster", cov_kwds={"groups": d["g"]})
    return {"mae_diff": round(est, 3), "ci95": [round(float(np.percentile(diffs, 2.5)), 3), round(float(np.percentile(diffs, 97.5)), 3)],
            "dm_t_cluster": round(float(m.tvalues.iloc[0]), 2), "dm_p_cluster": round(float(m.pvalues.iloc[0]), 4)}


def rolling_forecasts(df, target, feats, lag_col, eval_years, seed=SEED, models=None):
    """Expanding-window one-step-ahead forecasts. Returns dict name -> prediction array (aligned with eval rows)."""
    models = models or list(ml_models().keys())
    rows = df[df["year"].isin(eval_years)].sort_values(["year", "district_id"])
    preds = {m: [] for m in models + ["Persistence", "Persistence + drift", "AR(1)"]}
    for yr in eval_years:
        tr, te = df[df["year"] < yr], rows[rows["year"] == yr]
        preds["Persistence"].extend(te[lag_col].values)
        drift = float((tr[target] - tr[lag_col]).mean())
        preds["Persistence + drift"].extend(te[lag_col].values + drift)
        ar = LinearRegression().fit(tr[[lag_col]], tr[target])
        preds["AR(1)"].extend(ar.predict(te[[lag_col]]))
        for m in models:
            est = ml_models(seed)[m]
            est.fit(tr[feats], tr[target])
            preds[m].extend(est.predict(te[feats]))
    return rows, {k: np.array(v) for k, v in preds.items()}


def region_year_mean_baseline(train, test, target):
    """Mean target of training districts in the same region-year (fallback: training year mean)."""
    ry = train.groupby("region_year")[target].mean()
    yr = train.groupby("year")[target].mean()
    p = test["region_year"].map(ry)
    return p.fillna(test["year"].map(yr)).values


def loo_region_year_mean(train, target):
    g = train.groupby("region_year")[target]
    s, n = g.transform("sum"), g.transform("size")
    loo = (s - train[target]) / (n - 1)
    return loo.fillna(train.groupby("year")[target].transform("mean")).values


def run_prediction(panel):
    print("4. Forecasting and cross-sectional prediction against naive baselines ...")
    feats_req = ["lag1_mean_score", "lag1_spatial_neighbor_score", "lag1_log_participants",
                 "lag1_students_per_school_reg", "lag1_students_per_female_teacher_reg", "lag1_ort_participation_ratio_reg_pct"]
    df = panel.dropna(subset=feats_req + REGION_COVS + ["emis_selective_private_share_pct"]).copy().reset_index(drop=True)
    eval_years = sorted(y for y in df["year"].unique() if y >= 2018)

    district_feats = ["is_urban_municipality", "dist_to_bishkek_km", "log_participants", "emis_selective_private_share_pct"]
    structural_feats = district_feats + REGION_COVS
    ex_ante_raw = ["is_urban_municipality", "dist_to_bishkek_km", "lag1_log_participants",
                   "lag1_students_per_school_reg", "lag1_students_per_female_teacher_reg",
                   "lag1_ort_participation_ratio_reg_pct", "lag1_spatial_neighbor_score", "lag1_mean_score"]
    ex_ante_dev = [c.replace("lag1_spatial_neighbor_score", "lag1_spatial_neighbor_dev").replace("lag1_mean_score", "lag1_score_dev")
                   for c in ex_ante_raw]

    out = {"n_obs": int(len(df)), "eval_years": [int(y) for y in eval_years]}

    # 4a. Rolling one-step-ahead forecasts: raw score and deviation from the national mean
    per_year = {}
    for tgt, feats, lag in [("mean_score", ex_ante_raw, "lag1_mean_score"),
                            ("score_dev_national", ex_ante_dev, "lag1_score_dev")]:
        rows, preds = rolling_forecasts(df, tgt, feats, lag, eval_years)
        y, yrs, g = rows[tgt].values, rows["year"].values, rows["district_id"].values
        res = {name: metrics(y, p, yrs) for name, p in preds.items()}
        abs_err = {name: np.abs(y - p) for name, p in preds.items()}
        tests = {f"{m} vs Persistence": cluster_bootstrap_mae_diff(abs_err[m], abs_err["Persistence"], g)
                 for m in preds if m != "Persistence"}
        tests["CatBoost vs Ridge"] = cluster_bootstrap_mae_diff(abs_err["CatBoost"], abs_err["Ridge"], g)
        tests["CatBoost vs AR(1)"] = cluster_bootstrap_mae_diff(abs_err["CatBoost"], abs_err["AR(1)"], g)
        per_year[tgt] = pd.DataFrame({name: pd.Series(abs_err[name]).groupby(yrs).mean() for name in abs_err})
        out[f"rolling_{tgt}"] = {"n_forecasts": int(len(y)), "metrics": res, "loss_differential_tests": tests,
                                 "mae_by_year": per_year[tgt].round(3).to_dict()}

    # CatBoost seed sensitivity (raw target)
    seed_mae = []
    for s in range(8):
        rows, preds = rolling_forecasts(df, "mean_score", ex_ante_raw, "lag1_mean_score", eval_years, seed=s, models=["CatBoost"])
        seed_mae.append(float(np.mean(np.abs(rows["mean_score"].values - preds["CatBoost"]))))
    out["catboost_seed_mae_range_raw"] = [round(min(seed_mae), 3), round(max(seed_mae), 3)]

    # 4b. Cross-sectional generalization: GroupKFold by district vs leave-one-region-out
    y_all = df["mean_score"].values
    yrs_all = df["year"].values
    gkf = list(GroupKFold(n_splits=5).split(df, y_all, groups=df["district_id"]))
    loro = [(np.where(df["region_id"] != r)[0], np.where(df["region_id"] == r)[0]) for r in sorted(df["region_id"].unique())]
    cross = {}
    oof_shap = {}
    for scheme, folds in [("groupkfold_district", gkf), ("leave_one_region_out", loro)]:
        preds = {k: np.zeros(len(df)) for k in ["CatBoost (7 features)", "CatBoost (4 district-level features)",
                                                   "Region-year mean of other districts", "Region-year mean + urban flag (OLS)",
                                                   "Year mean + urban flag (OLS)"]}
        shap_vals = np.zeros((len(df), len(structural_feats)))
        for tr_i, te_i in folds:
            tr, te = df.iloc[tr_i], df.iloc[te_i]
            cb = ml_models()["CatBoost"].fit(tr[structural_feats], tr["mean_score"])
            preds["CatBoost (7 features)"][te_i] = cb.predict(te[structural_feats])
            shap_vals[te_i] = shap.TreeExplainer(cb).shap_values(te[structural_feats])
            cbd = ml_models()["CatBoost"].fit(tr[district_feats], tr["mean_score"])
            preds["CatBoost (4 district-level features)"][te_i] = cbd.predict(te[district_feats])
            ry_te = region_year_mean_baseline(tr, te, "mean_score")
            preds["Region-year mean of other districts"][te_i] = ry_te
            ols = LinearRegression().fit(np.c_[loo_region_year_mean(tr, "mean_score"), tr["is_urban_municipality"]], tr["mean_score"])
            preds["Region-year mean + urban flag (OLS)"][te_i] = ols.predict(np.c_[ry_te, te["is_urban_municipality"]])
            ym_tr = tr.groupby("year")["mean_score"].transform("mean").values
            ym_te = te["year"].map(tr.groupby("year")["mean_score"].mean()).values
            ols2 = LinearRegression().fit(np.c_[ym_tr, tr["is_urban_municipality"]], tr["mean_score"])
            preds["Year mean + urban flag (OLS)"][te_i] = ols2.predict(np.c_[ym_te, te["is_urban_municipality"]])
        cross[scheme] = {k: metrics(y_all, v, yrs_all) for k, v in preds.items()}
        mean_abs = np.abs(shap_vals).mean(axis=0)
        oof_shap[scheme] = {f: round(float(v), 3) for f, v in sorted(zip(structural_feats, mean_abs), key=lambda t: -t[1])}
    out["cross_sectional"] = cross
    out["oof_treeshap_mean_abs"] = oof_shap
    region_share = {s: round(sum(v for f, v in d.items() if f in REGION_COVS) / sum(d.values()), 3) for s, d in oof_shap.items()}
    out["oof_treeshap_share_region_level_features"] = region_share

    rr, rd = out["rolling_mean_score"]["metrics"], out["rolling_score_dev_national"]["metrics"]
    print(f"   -> Rolling 2018-2025 raw: Persistence MAE={rr['Persistence']['mae']}, AR(1)={rr['AR(1)']['mae']}, "
          f"CatBoost={rr['CatBoost']['mae']}, Ridge={rr['Ridge']['mae']}; CatBoost seeds {out['catboost_seed_mae_range_raw']}")
    print(f"   -> CatBoost - Persistence (raw): {out['rolling_mean_score']['loss_differential_tests']['CatBoost vs Persistence']}")
    print(f"   -> Rolling deviation target: Persistence MAE={rd['Persistence']['mae']}, CatBoost={rd['CatBoost']['mae']}")
    print(f"   -> GroupKFold CatBoost R2={cross['groupkfold_district']['CatBoost (7 features)']['r2']}, "
          f"region-year mean+urban R2={cross['groupkfold_district']['Region-year mean + urban flag (OLS)']['r2']}; "
          f"LORO CatBoost R2={cross['leave_one_region_out']['CatBoost (7 features)']['r2']}")
    return df, out, per_year


# ==============================================================================
# STEP 5: APPENDIX FIGURES
# ==============================================================================
def make_figures(cov, pred, per_year):
    print("5. Generating appendix figures ...")
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.4))
    ax1.bar(cov["year"], cov["participant_coverage_pct"], color="#2b5c8f", edgecolor="black", lw=0.4)
    ax1.axhline(95, color="#b8332a", ls="--", lw=1.2, label="95% target suggested for inferential use")
    ax1.set_ylim(0, 100)
    ax1.set_title("A. Share of national ORT participants in the panel", fontweight="bold")
    ax1.set_xlabel("Year")
    ax1.set_ylabel("Coverage (%)")
    ax1.legend(loc="lower right", fontsize=8)
    ax2.bar(cov["year"], cov["panel_minus_national_mean"], color="#d95f02", edgecolor="black", lw=0.4)
    ax2.axhline(0, color="black", lw=0.8)
    ax2.set_title("B. Panel mean minus national mean score", fontweight="bold")
    ax2.set_xlabel("Year")
    ax2.set_ylabel("Points")
    plt.tight_layout()
    save_both(fig, "figA1_district_panel_coverage.png")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.6), gridspec_kw={"width_ratios": [1.2, 1]})
    styles = {"Persistence": ("black", "-", "o"), "AR(1)": ("#7f7f7f", "--", "s"),
              "Ridge": ("#1b9e77", "-", "^"), "CatBoost": ("#d95f02", "-", "D")}
    for name, (c, ls, mk) in styles.items():
        s = per_year["mean_score"][name]
        ax1.plot(s.index, s.values, color=c, ls=ls, marker=mk, lw=1.8, ms=4, label=name)
    ax1.set_title("A. One-step-ahead MAE by year (raw score)", fontweight="bold")
    ax1.set_xlabel("Forecast year")
    ax1.set_ylabel("MAE (points)")
    ax1.legend(fontsize=8)
    labels, est, lo, hi, cols = [], [], [], [], []
    for tgt, tag, colr in [("mean_score", "raw", "#2b5c8f"), ("score_dev_national", "deviation", "#d95f02")]:
        for m in ["AR(1)", "Ridge", "Random Forest", "CatBoost"]:
            t = pred[f"rolling_{tgt}"]["loss_differential_tests"][f"{m} vs Persistence"]
            labels.append(f"{m} ({tag})")
            est.append(t["mae_diff"])
            lo.append(t["mae_diff"] - t["ci95"][0])
            hi.append(t["ci95"][1] - t["mae_diff"])
            cols.append(colr)
    yy = np.arange(len(labels))
    ax2.errorbar(est, yy, xerr=[lo, hi], fmt="none", ecolor="black", capsize=3, lw=1)
    ax2.scatter(est, yy, c=cols, s=40, zorder=3, edgecolor="black")
    ax2.axvline(0, color="black", ls="--", lw=1)
    ax2.set_yticks(yy)
    ax2.set_yticklabels(labels, fontsize=8)
    ax2.set_xlabel("MAE(model) − MAE(persistence), points (95% district bootstrap CI)")
    ax2.set_title("B. Gain over persistence (> 0: model worse)", fontweight="bold")
    plt.tight_layout()
    save_both(fig, "figA2_forecasts_vs_naive_baselines.png")

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13.5, 4.6))
    names = ["CatBoost (7 features)", "CatBoost (4 district-level features)",
             "Region-year mean + urban flag (OLS)", "Year mean + urban flag (OLS)"]
    x = np.arange(len(names))
    g = [pred["cross_sectional"]["groupkfold_district"][n]["r2"] for n in names]
    l = [pred["cross_sectional"]["leave_one_region_out"][n]["r2"] for n in names]
    ax1.bar(x - 0.18, g, 0.36, color="#2b5c8f", edgecolor="black", label="GroupKFold by district")
    ax1.bar(x + 0.18, l, 0.36, color="#d95f02", edgecolor="black", label="Leave-one-region-out")
    for xi, v in zip(x - 0.18, g):
        ax1.text(xi, v + 0.02 if v >= 0 else v - 0.06, f"{v:.2f}", ha="center", fontsize=8)
    for xi, v in zip(x + 0.18, l):
        ax1.text(xi, v + 0.02 if v >= 0 else v - 0.06, f"{v:.2f}", ha="center", fontsize=8)
    ax1.axhline(0, color="black", lw=0.8)
    ax1.set_ylim(min(0, min(g + l)) - 0.05, 0.8)
    ax1.set_xticks(x)
    ax1.set_xticklabels(["CatBoost\n7 features", "CatBoost\ndistrict-level only", "Region-year mean\n+ urban flag", "Year mean\n+ urban flag"], fontsize=8.5)
    ax1.set_ylabel("Out-of-fold $R^2$")
    ax1.set_title("A. Held-out district vs. held-out region", fontweight="bold")
    ax1.legend(fontsize=8)
    labels_map = {"students_per_school_reg": "Mean school size (region)", "students_per_female_teacher_reg": "Pupils per female teacher (region)",
                  "ort_participation_ratio_reg_pct": "ORT participants / graduates (region)", "is_urban_municipality": "Urban municipality",
                  "dist_to_bishkek_km": "Distance to Bishkek", "log_participants": "ln participants (district)",
                  "emis_selective_private_share_pct": "Gymnasium/lyceum + private share (EMIS 2024)"}
    s = pred["oof_treeshap_mean_abs"]["groupkfold_district"]
    feats = list(s.keys())[::-1]
    ax2.barh([labels_map[f] for f in feats], [s[f] for f in feats],
             color=["#b8332a" if f in REGION_COVS else "#2b5c8f" for f in feats], edgecolor="black", lw=0.5)
    ax2.set_xlabel("Mean |SHAP|, out-of-fold (GroupKFold), points")
    ax2.set_title("B. Attributions: red = region-year features", fontweight="bold")
    plt.tight_layout()
    save_both(fig, "figA3_cross_sectional_validation_and_shap.png")
    print("   -> Appendix figures A1-A3 written")


if __name__ == "__main__":
    panel, cov, info = build_panel()
    regs = run_panel_regressions(panel)
    sar = run_sar(panel)
    df_ml, pred, per_year = run_prediction(panel)
    make_figures(cov, pred, per_year)
    summary = {
        "scope_note": ("Restricted district panel: Bishkek absent, Osh city 4 rows, Talas-oblast districts excluded; "
                       "results are exploratory and describe this sample only."),
        "panel": info,
        "panel_regressions": regs,
        "spatial_lag_models": sar,
        "prediction": pred,
    }
    with open(DATA_DIR / "exploratory_panel_results_summary.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("\nExploratory panel analysis completed.")
