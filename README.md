# ORT analysis: audited data on Kyrgyzstan's National Scholarship Test, 2002–2025

Data and code for the article "Regional Representation and Grant Concentration in Kyrgyzstan's National
Scholarship Test, 2002–2025: An Audited Descriptive Analysis" by Argen Kulzhanov, Aidin Turdukulov,
Remudin Reshid Mekuria and Ahmad Sarosh (Ala-Too International University).

## Contents

| Folder | Content |
|---|---|
| [`replication_package/`](replication_package/) | **Use this.** Tables transcribed from the CEATM reports and reconciled with the national totals, audit files, the corrected district panel, and the Python scripts that reproduce every number, table and figure of the article. See its README for how to run it. |
| [`legacy_pipeline/`](legacy_pipeline/) | The original EduAnalytics-KG extraction pipeline and its outputs, kept for reference. Its district panel contains known errors (see below) and should not be used for analysis. |
| `CITATION.cff` | How to cite this work. |

## Known errors in the original pipeline

The article documents them in Section 3.1. The original pipeline:

- interpolated all 2012 district values from 2011 and 2013 without a warning (the 2012 report uses
  glyph-mapped fonts); the corrected values were read from the page images of the 2012 report;
- shifted a column and took rows from unrelated tables (university names, a fourth-grade assessment in 2014);
- generated regional socio-economic indicators (wages, poverty, pupil–teacher ratio, teacher qualifications) by
  interpolating between assumed values. These are **not official statistics** and are not used in the article.

## How to cite

Kulzhanov, Argen, Aidin Turdukulov, Remudin Reshid Mekuria, and Ahmad Sarosh. 2026. Regional Representation
and Grant Concentration in Kyrgyzstan's National Scholarship Test, 2002–2025: An Audited Descriptive Analysis
[Replication package]. Zenodo. https://doi.org/10.5281/zenodo.25413807

## Sources

Primary ORT data: annual reports of the Center for Educational Assessment and Teaching Methods (CEATM,
https://testing.kg/). National Statistical Committee open data (https://stat.gov.kg/ru/opendata/) are licensed
under CC BY-NC-SA 4.0.
