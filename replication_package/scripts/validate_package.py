from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data"
A = ROOT / "audit"

def check(condition, message):
    if not condition:
        raise AssertionError(message)

hist = pd.read_csv(D / "ort_official_national_region_series_2002_2025.csv")
hhi = pd.read_csv(D / "ort_official_grant_concentration_2003_2025.csv")
cats = pd.read_csv(D / "ort_school_category_participation_grants_2022_2025.csv")
local = pd.read_csv(D / "ort_2025_locality_reporting_units_56_cross_section.csv")
region = pd.read_csv(D / "ort_2025_region_appendix_v.csv")
lang = pd.read_csv(D / "ort_2025_state_language_level_outcomes.csv")
pop = pd.read_csv(D / "ort_nsc_population_by_territory.csv")
employment = pd.read_csv(D / "ort_nsc_employment_by_territory.csv")
capacity = pd.read_csv(D / "ort_nsc_school_capacity_by_territory.csv")
natural = pd.read_csv(D / "ort_nsc_natural_increase_by_territory.csv")
pop_benchmark = pd.read_csv(D / "ort_2025_region_population_benchmark_exploratory.csv")
regional_rep = pd.read_csv(D / "ort_2025_regional_grant_representation_vs_participant_pool.csv")
hhi_compare = pd.read_csv(D / "ort_2025_participant_vs_grant_hhi_comparison.csv")
audit = json.loads((A / "data_validation_summary.json").read_text(encoding="utf-8"))

# HHI independently recomputed from the nine territorial counts.
area_cols = [
    "grant_batken", "grant_bishkek", "grant_osh_city", "grant_jalalabad",
    "grant_issyk_kul", "grant_naryn", "grant_osh_oblast", "grant_talas", "grant_chuy"
]
merged = hist[hist.year >= 2003].merge(hhi, on="year", suffixes=("_hist", "_hhi"))
for _, row in merged.iterrows():
    vals = row[area_cols].astype(float).to_numpy()
    computed = np.sum((vals / vals.sum()) ** 2)
    check(np.isclose(computed, row["hhi_9_territories"]), f"HHI mismatch in {row.year}")
    check(int(vals.sum()) == int(row["grant_admits_n"]), f"Regional grants do not reconcile in {row.year}")

# Every category table year must sum to the corresponding national totals.
for year, group in cats.groupby("year"):
    h = hist.loc[hist.year.eq(year)].iloc[0]
    check(int(group.ort_participants_n.sum()) == int(h.ort_participants_n), f"Category participants mismatch {year}")
    check(int(group.grant_admissions_n.sum()) == int(h.grant_admits_n), f"Category grant mismatch {year}")

# Locality cross-section must sum to 2025 region/national totals.
check(len(local) == 56, "Expected 56 locality reporting units")
check(int(local.participants_n.sum()) == 57458, "Locality participant total mismatch")
check(int(local.above_110_n.sum()) == 38623, "Locality >110 total mismatch")
check(int(local.grant_admissions_n.sum()) == 7103, "Locality grant total mismatch")
check(int(local.contract_admissions_n.sum()) == 22276, "Locality contract total mismatch")

# Regional roll-up from locality detail must match CEATM regional summary.
loc_roll = local.groupby("territory")[["participants_n", "above_110_n", "grant_admissions_n", "contract_admissions_n"]].sum()
reg_lookup = {
    "Batken oblast":"Batken oblast", "Bishkek city":"Bishkek city", "Osh city":"Osh city",
    "Jalal-Abad oblast":"Jalal-Abad oblast", "Issyk-Kul oblast":"Issyk-Kul oblast",
    "Naryn oblast":"Naryn oblast", "Osh oblast":"Osh oblast", "Talas oblast":"Talas oblast",
    "Chuy oblast":"Chuy oblast"
}
for _, r in region.iterrows():
    t = r.territory_en
    roll = loc_roll.loc[t]
    check(int(roll.participants_n) == int(r.ort_participants_n), f"Locality/region participants mismatch: {t}")
    check(int(roll.grant_admissions_n) == int(r.grant_admits_n), f"Locality/region grants mismatch: {t}")
    check(int(roll.above_110_n) == int(r.above_110_n), f"Locality/region >110 mismatch: {t}")
    check(int(roll.contract_admissions_n) == int(r.contract_admits_n), f"Locality/region contract mismatch: {t}")

check(int(lang.participants_n.sum()) == 57305, "Language-level participant subtotal mismatch")
check(int(lang.grant_admissions_n.sum()) == 7103, "Language-level grant total mismatch")

# 2025 regional representation metrics: independently recompute from source-region table.
check(len(regional_rep) == 9, "Expected one regional representation row for each of nine territories")
rep_merge = region.merge(regional_rep, on="territory_en", suffixes=("_src", "_rep"))
check(len(rep_merge) == 9, "Regional representation table does not match the nine-region source table")
for _, r in rep_merge.iterrows():
    ps = r.ort_participants_n_src / region.ort_participants_n.sum()
    gs = r.grant_admits_n_src / region.grant_admits_n.sum()
    expected_ratio = gs / ps
    check(np.isclose(expected_ratio, r.grant_to_participant_share_ratio), f"Regional representation ratio mismatch: {r.territory_en}")
    check(np.isclose(ps, r.participant_share), f"Participant share mismatch: {r.territory_en}")
    check(np.isclose(gs, r.grant_share), f"Grant share mismatch: {r.territory_en}")
pshares = region.ort_participants_n / region.ort_participants_n.sum()
gshares = region.grant_admits_n / region.grant_admits_n.sum()
computed_hp = float(np.sum(pshares**2))
computed_hg = float(np.sum(gshares**2))
check(len(hhi_compare) == 1 and int(hhi_compare.iloc[0].year) == 2025, "Expected one 2025 HHI comparison row")
check(np.isclose(computed_hp, hhi_compare.iloc[0].participant_hhi), "2025 participant HHI mismatch")
check(np.isclose(computed_hg, hhi_compare.iloc[0].grant_hhi), "2025 grant HHI mismatch")

# Newly added NSC context datasets: retain different units/periods and check basic completeness.
check(len(pop) == 45 and set(pop.year.unique()) == {2022, 2023, 2024, 2025, 2026}, "Population series dimensions mismatch")
check(len(employment) == 45 and set(employment.year.unique()) == {2020, 2021, 2022, 2023, 2024}, "Employment series dimensions mismatch")
check(len(capacity) == 45 and set(capacity.year.unique()) == {2021, 2022, 2023, 2024, 2025}, "School-capacity series dimensions mismatch")
check(len(natural) == 45 and set(natural.year.unique()) == {2021, 2022, 2023, 2024, 2025}, "Natural-increase series dimensions mismatch")
check(len(pop_benchmark) == 9 and pop_benchmark.resident_population_2025_thousands.notna().all(), "Population benchmark does not match all nine ORT territories")
# The natural-increase totals reconcile exactly to the NSC national rows shown in the same source.
expected_ni = {2021:111289, 2022:118824, 2023:114477, 2024:108709, 2025:107076}
for year, expected in expected_ni.items():
    actual = int(natural.loc[natural.year.eq(year), "value"].sum())
    check(actual == expected, f"Natural population increase territorial sum mismatch: {year}")
# Employment values are rounded to one decimal thousand; tolerate only the disclosed small rounding gap.
expected_employment = {2020:2445.2, 2021:2537.9, 2022:2581.1, 2023:2656.2, 2024:2756.0}
for year, expected in expected_employment.items():
    actual = float(employment.loc[employment.year.eq(year), "value"].sum())
    check(abs(actual - expected) <= 0.2, f"Employment territorial sum exceeds rounding tolerance: {year}")

# Descriptive results (main text): HHI trend, decomposition and rural-share break
desc = json.loads((D / "descriptive_results_summary.json").read_text(encoding="utf-8"))
decomp = pd.read_csv(D / "ort_hhi_change_decomposition_2003_2025.csv")
check(np.isclose(decomp.hhi_contribution_change.sum(), desc["hhi_change_2003_2025"], atol=1e-4), "HHI decomposition does not sum to total change")
check(desc["hhi_kendall_p_2003_2025"] < 0.001, "HHI trend test result changed")
rural = pd.read_csv(D / "ort_rural_grant_share_series_with_break_2002_2025.csv")
check(abs(rural.loc[rural.year.eq(2022), "comparable_rural_incl_high_altitude_pct"].iloc[0] - 67.1) < 0.1, "Comparable 2022 rural+high-altitude share mismatch")

# Restricted district panel (Appendix A): 759 rows, 673 exact one-year lags, no Bishkek
clean_panel = pd.read_csv(D / "ort_audited_clean_district_panel_2006_2025.csv")
check(len(clean_panel) == 759, f"Expected 759 district-year rows, got {len(clean_panel)}")
check(2014 not in set(clean_panel.year.unique()), "Mislabelled 2014 year must be excluded from the panel")
check("kg_bishkek" not in set(clean_panel.region_id), "Panel scope changed: Bishkek rows present")
check(clean_panel.loc[clean_panel.district_name.eq("Нарынский район"), "is_urban_municipality"].eq(0).all(), "Naryn district must not be coded urban")
check("mountainous_region_flag" in clean_panel.columns, "Raw regional flag column expected for audit trail")
clean_sorted = clean_panel.sort_values(["district_id", "year"]).reset_index(drop=True)
prev_yr = clean_sorted.groupby("district_id")["year"].shift(1)
consec_mask = clean_sorted["lag1_mean_score"].notna()
check(int(consec_mask.sum()) == 673, f"Expected 673 consecutive 1-year lag rows, got {int(consec_mask.sum())}")
check(((clean_sorted.loc[consec_mask, "year"] - prev_yr.loc[consec_mask]) == 1).all(), "Non-consecutive multi-year gap found in lag1_mean_score")
coverage = pd.read_csv(A / "district_panel_coverage_by_year.csv")
check(coverage.participant_coverage_pct.max() < 70, "Panel coverage disclosure inconsistent")

# 2025 56-unit LISA table
lisa56 = pd.read_csv(D / "ort_2025_locality_56_spatial_lisa.csv")
check(len(lisa56) == 56, "Expected 56 rows in ort_2025_locality_56_spatial_lisa.csv")
coord_pairs = list(zip(lisa56["lon"].round(4), lisa56["lat"].round(4)))
check(len(set(coord_pairs)) == 56, f"Expected 56 distinct locality coordinates, got {len(set(coord_pairs))}")
check({"local_moran_i", "local_perm_pvalue", "local_fdr_qvalue", "lisa_quadrant_exploratory"}.issubset(lisa56.columns), "Missing LISA columns")
check(int((lisa56.local_fdr_qvalue < 0.05).sum()) == desc["n_local_fdr_q_lt_005"], "LISA FDR count mismatch")

# Exploratory panel results JSON
ex = json.loads((D / "exploratory_panel_results_summary.json").read_text(encoding="utf-8"))
check(ex["panel"]["n_obs"] == 759 and ex["panel"]["n_regions"] == 8, "Exploratory JSON panel dimensions mismatch")
check(ex["panel"]["n_region_year_cells"] == ex["panel_regressions"]["n_region_year_clusters"], "Region-year cluster count mismatch")
for name in ["Persistence", "AR(1)", "CatBoost", "Ridge"]:
    check(name in ex["prediction"]["rolling_mean_score"]["metrics"], f"Missing forecast benchmark: {name}")
check("lr_p_rho0" in ex["spatial_lag_models"]["district_region_x_year_fe"], "Missing SAR region x year LR test")

print("All validation checks passed.")
print(f"National series: {len(hist)} years; HHI series: {len(hhi)} years.")
print(f"Categories: {len(cats)} category-year rows, 2022-2025.")
print(f"Locality appendix: {len(local)} units, totals reconcile to national and regional 2025 data; 56 distinct approximate coordinates.")
print(f"Restricted district panel (Appendix A): N={len(clean_panel)} full rows across {clean_panel.district_id.nunique()} districts; N={int(consec_mask.sum())} exact 1-year lags; Bishkek absent.")
print(f"Additional NSC context: population={len(pop)}, employment={len(employment)}, school places={len(capacity)}, natural increase={len(natural)} rows.")
print(f"2025 regional representation: {len(regional_rep)} territories; participant HHI={computed_hp:.4f}; grant HHI={computed_hg:.4f}.")
print("Note: this script validates transcribed and derived tables; it does not independently validate underlying university submissions.")
