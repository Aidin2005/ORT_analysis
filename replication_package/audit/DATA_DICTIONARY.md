# Data dictionary (supplementary CSVs)

All counts are integer counts unless otherwise stated. Empty values in source tables remain empty; they are not converted to zero. Territory names in primary ORT data refer to the nine official area aggregates: seven oblasts, Bishkek city and Osh city. Category "school-location category" is CEATM's own administrative classification.

## Primary files
- `ort_official_national_region_series_2002_2025.csv`: `year`, `ort_participants_n`, `grant_admits_n`, `rural_grant_share_pct_reported`, `mean_ort_score`, `mean_grant_score`, `grant_*` nine territorial admission counts, regional sum and reconciliation fields, source URL and source location.
- `ort_core_annual_series_2002_2025_with_hhi.csv`: core annual file plus `hhi_9_territories`, `effective_number_equal_territories`, `largest_territory_share_pct`; HHI missing in 2002 because no nine-area split was published for that year.
- `ort_official_grant_concentration_2003_2025.csv`: one row/year; `hhi_9_territories = sum_i (grant_i / total_grants)^2`; `effective_number_equal_territories = 1 / HHI`.
- `ort_2025_region_appendix_v.csv`: region, participants, mean score, number above 110, grant and contract admissions, mean scores of admitted groups, shares and descriptive ratios.
- `ort_2025_regional_grant_representation_vs_participant_pool.csv`: nine-region cross-section. `grant_to_participant_share_ratio` = (territory share of all reported grants) / (territory share of all ORT participants). Values above 1 denote a larger share of grants than participants. This is not a within-competition selection rate or individual probability.
- `ort_2025_participant_vs_grant_hhi_comparison.csv`: 2025 HHI calculated separately from participant shares and grant-admission shares across the same nine territories; 2025-only benchmark, not a historical applicant-pool HHI series.
- `ort_2025_locality_reporting_units_56_cross_section.csv`: 56 source-labelled locality reporting units; fields `participants_n`, `mean_ort_score`, `above_110_n`, `grant_admissions_n`, `mean_grant_admitted_score`, `contract_admissions_n`, `mean_contract_admitted_score`, source page, and derived `grants_per_100_participants_descriptive`. Some units combine cities and neighbouring districts.
- `ort_school_category_participation_grants_2022_2025.csv`: `year`, `school_location_category`, participants, grant admissions, participant share, grant share and `representation_index`. RI is a ratio of aggregate shares, not a probability.
- `ort_2025_state_language_level_outcomes.csv`: category counts and mean score of grant admits by reported state-language level; participant level total is 57,305 vs national 57,458.

## Context files
- Poverty rates are percentages of the territorial population below the national poverty threshold in the NSC release vintage used; do not interpret as applicant-level poverty.
- School graduates are reported in thousands, not people; do not use as an exact denominator for ORT participants, which can include non-current graduates and other applicant types.
- General-school student count includes all school grades and is contextual only.
- GRP per capita is in thousand soms at current prices; values are nominal and not deflated.
- Higher-education student totals are by the territory where the institution is located, not by student origin; Osh oblast is blank/not reported in the retrieved table.

## Audit fields
- `flag_passes_exceed_participants`: the source panel reports more candidates above 110 than total participants.
- `flag_grants_exceed_participants`: the source panel reports more grants than participants in a locality-year.
- `flag_raw_source_unexpected`: raw source name contains university or suspicious institution-like shorthand instead of an unambiguous geographic label.
- `flag_region_level_covariates_replicated_across_local_rows`: multiple locality rows in a region-year share the same regional-level covariate values. These are not independent local measurements.


## Additional NSC contextual data added 13 November 2026

- `ort_nsc_population_by_territory.csv`: `year`, `territory`, `indicator`, `value`, `unit`, `source_url`, `source_note`. `value` is resident population at the beginning of year in thousand people (2022–2026). It covers all ages and must not be treated as ORT-eligible population.
- `ort_nsc_employment_by_territory.csv`: same long format; employed population in thousand people (2020–2024). Values displayed by the NSC to one decimal place; sums of region-level rows differ by 0.1–0.2 thousand from some separately published national totals.
- `ort_nsc_school_capacity_by_territory.csv`: same long format; newly commissioned general-school capacity in thousand student places (2021–2025). Missing em dashes remain null, not zero; these are new places, not total school stock.
- `ort_nsc_natural_increase_by_territory.csv`: same long format; natural population increase in persons (2021–2025). Regional totals reconcile to the national value in each year.
- `ort_2025_region_population_benchmark_exploratory.csv`: join of 2025 CEATM regional ORT counts with NSC population at 1 January 2025. Includes participants per 1,000 all-age residents, grants per 10,000 all-age residents, population share and grant-share/population-share ratio. These are exploratory descriptive comparisons only, not individual probabilities, applicant rates or age-standardised equity measures.

All NSC open data pages specify CC BY-NC-SA 4.0. Preserve attribution and review licence compatibility before depositing or commercially redistributing derivatives.


## Main-analysis denominator safeguard
The all-age population benchmark is not used in the main results. Age-specific eligible-applicant counts, admission-coupon submissions and programme-level application denominators are not available in the assembled aggregate sources.

## Additional files (30 November 2026)

- `descriptive_results_summary.json`: all main-text statistics (HHI trend test, decomposition, 2025 participant HHI, rural-share break, Moran's I and LISA counts).
- `ort_grant_share_by_territory_2003_2025.csv`: long format, `year`, `territory`, `grant_share`, `grant_share_pct`.
- `ort_hhi_change_decomposition_2003_2025.csv`: `grant_share_2003_pct`, `grant_share_2025_pct`, `share_change_pp`, `hhi_contribution_change` (= s²₂₀₂₅ − s²₂₀₀₃; sums to the total HHI change), `share_of_total_hhi_change_pct`.
- `ort_rural_grant_share_series_with_break_2002_2025.csv`: reported rural share, category-table rural share, and `comparable_rural_incl_high_altitude_pct` (reported share to 2021; rural + high-altitude categories from 2022).
- `ort_2025_locality_56_spatial_lisa.csv`: 56 units with approximate administrative-centre coordinates (`lon`, `lat`), `z_score`, `spatial_lag_z`, `local_moran_i`, `local_perm_pvalue`, `local_fdr_qvalue`, `lisa_quadrant_exploratory` (High-High, High-Low, Low-High, Low-Low).
- `exploratory_panel_results_summary.json`: all Appendix A results (panel description, regressions with district, region-year and wild-cluster-bootstrap inference, SAR estimates with LR tests and bootstrap bias correction, forecasts against baselines, cross-sectional validation, SHAP).
- `../audit/district_panel_coverage_by_year.csv`: per year, panel units, participants, participant-weighted mean, national totals, `participant_coverage_pct`, `panel_minus_national_mean`.

### Restricted district panel (`ort_audited_clean_district_panel_2006_2025.csv`) — revised columns
- Scope: 758 rows, 43 districts, 8 regions (no Bishkek), 2006–2025 without 2014; for Appendix A only.
- `is_urban_municipality`: 1 if the district label begins with "г.".
- `ort_participation_ratio_reg_pct`: 100 × regional ORT participants / regional 11th-grade graduates; not top-coded, can exceed 100 because repeat takers are counted.
- `emis_selective_private_share_pct`: `spec_share_pct` + `priv_share_pct` from the 2024 EMIS snapshot (constant over years); `emis_share_imputed` = 1 where the district share was filled with the regional mean.
- `mountainous_region_flag`: retained from the legacy file for audit only; equals 1 for every oblast except Chuy and Osh city and is not used in any model.
- `chuy_2024_2025_nsc_break`: 1 for Chuy oblast rows in 2024–2025 (NSC school-count discontinuity).
- `score_dev_national`: district mean score minus national mean score of the same year; `lag1_*` columns are set only when the previous observation is exactly one calendar year earlier.
- `lon`, `lat`: area-weighted polygon centroids (districts) or city centres (municipalities); `harmonization_note` documents the 2025 Jalal-Abad/Manas row.
