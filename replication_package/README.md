# Replication package: Regional Representation and Grant Concentration in Kyrgyzstan's National Scholarship Test, 2002–2025

Data and code for the article "Regional Representation and Grant Concentration in Kyrgyzstan's National
Scholarship Test, 2002–2025: An Audited Descriptive Analysis" by Argen Kulzhanov, Aidin Turdukulov,
Remudin Reshid Mekuria and Ahmad Sarosh (Ala-Too International University). Every number, table and figure in
the article and its Supplementary Material S1 is produced by the scripts below from the files in `data/` and
`audit/`.

## Important: use this package, not the original pipeline output

The original EduAnalytics-KG extraction pipeline in this repository produced a district panel with known
errors: it interpolated all 2012 district values from 2011 and 2013 without a warning, shifted a column,
picked up rows from unrelated tables, and generated regional socio-economic indicators (wages, poverty,
pupil–teacher ratio, teacher qualifications) by interpolating between assumed values. Those indicators are
**not official statistics**. Do not use the original panel (`audit/source_pipeline_panel_2006_2025_original.csv`)
for analysis. The corrected and verified data are in `data/`; see "Data sources" below.

## How to cite

Kulzhanov, Argen, Aidin Turdukulov, Remudin Reshid Mekuria, and Ahmad Sarosh. 2026. Regional Representation
and Grant Concentration in Kyrgyzstan's National Scholarship Test, 2002–2025: An Audited Descriptive Analysis
[Replication package]. Zenodo. https://doi.org/10.5281/zenodo.25413807

## Contents

| Folder | Content |
|---|---|
| `data/` | Tables transcribed from the annual reports of the Center for Educational Assessment and Teaching Methods (CEATM, testing.kg), National Statistical Committee (NSC) series, and derived results |
| `audit/` | Reconciliation checks, the district panel with quality flags, panel coverage by year, data dictionary |
| `scripts/` | Analysis scripts (run order below) |
| `figures/` | All figures (300 dpi) |
| `verification/` | Checks of the data against the primary reports (see below) |
| `SOURCE_MANIFEST.csv` | Source of every data file |

## How to run

Python 3.11 or later.

```bash
pip install -r requirements.txt
python scripts/build_2025_regional_benchmarks.py
python scripts/run_descriptive_analysis.py        # RQ1-RQ2: series, HHI, representation, 2025 localities (~20 s)
python scripts/make_figure_4_2.py                  # Moran's I with Bishkek as 4 districts / one unit / excluded
python scripts/run_exploratory_panel_analysis.py   # RQ3: district panel models (~30 s)
python scripts/robustness_checks_review2.py        # Theil-Sen slopes, 10 km coordinate check, map polygons
python scripts/validate_package.py                 # consistency checks
```

All random procedures use fixed seeds.

## Data sources

- **Main analysis (RQ1–RQ2).** National series 2002–2025, grants by nine territories 2003–2025, school-location
  categories 2021–2025 and the 2025 locality appendix (Appendix V), transcribed from the CEATM reports.
  All territorial and category tables reconcile with the national totals (`scripts/validate_package.py`).
- **District panel (RQ3, exploratory).** 889 district-years produced by the open-source EduAnalytics-KG pipeline
  (https://github.com/Aidin2005/ORT_analysis), which extracts the district tables of the CEATM reports for
  2006–2025 with pdfplumber. Original file: `audit/source_pipeline_panel_2006_2025_original.csv`. Known issues
  of that extraction and how they are handled here:
  - the pipeline interpolated the 2012 values from 2011 and 2013; they are replaced with the values of the
    2012 report (pp. 48–50), read from the page images (`verification/ort_2012_recovered/`);
  - in 2006–2013 the grant column of about half of the rows holds the grant recipients' mean score, so district
    grant counts are not used; three Talas-oblast units are excluded for the same reason;
  - the pipeline's regional socio-economic indicators (wages, poverty, pupil–teacher ratio, teacher
    qualifications) are not official statistics and are not used.
  The analysis panel (`data/ort_audited_clean_district_panel_2006_2025.csv`) has 759 district-years for 43
  districts in 8 regions, without Bishkek, covering 56–69% of national test takers.
- **Regional covariates.** NSC education series by territory (`data/natstatcom_regional_education_panel_2006_2025.csv`)
  and the 2024 school registry (EMIS, data.gov.kg).

## Verification against the primary reports

- `verification/verify_panel_against_reports.py` compares the participant count and mean score of every
  panel row with the CEATM report of that year (result: `panel_verification_against_reports.csv`). All rows of 2006–2011 and 2013–2025 agree; in 2007 names and numbers sit on separate lines, so 21 rows are confirmed by their number sequences. The 2012 text layer is unreadable, and the 2012 rows were taken from the page images (below).
- `verification/ort_2012_recovered/` holds the 2012 district table; districts add up to the regional totals,
  and the regional totals to the national 2012 figures (55,546 participants, 4,593 grants).
- `verification/robustness_checks.py` recomputes the robustness checks reported in the article
  (Moran's I by treatment of Bishkek, HHI by sub-period, 2025 ratios relative to candidates above 110 points).

## Main results

- Participants 35,247 (2003) → 57,458 (2025); grants 4,626 → 7,103, almost entirely through a 61% jump in 2024
  that followed the rise in approved state grants from 6,000 to 10,000.
- Grant concentration (HHI) 0.1244 → 0.1362; no trend in 2012–2022, about 64% of the rise after 2022.
  Osh oblast and Bishkek gained shares, Chuy oblast fell from 13.9% to 7.6%.
- 2025: rural (1.14) and high-altitude (1.50) schools had a larger share of grants than of test takers,
  Bishkek schools a smaller one (0.65). Chuy oblast: lowest grant ratio, 0.65 relative to candidates above
  110 points, lowest admission rate (43.7% vs 51.1% nationally).
- 2025 locality scores show no robust spatial clustering: Moran's I = 0.20 with Bishkek as four districts,
  −0.01 (p = 0.93) with Bishkek as one unit.
- District panel: regional covariates are not significant under region-level inference; spatial dependence
  reflects regional shocks; no machine-learning forecast beats persistence on raw scores.

## Licence and sources

Primary ORT data: CEATM annual reports (https://testing.kg/). NSC open data (https://stat.gov.kg/ru/opendata/)
are licensed CC BY-NC-SA 4.0; derivatives must keep attribution and non-commercial terms.
