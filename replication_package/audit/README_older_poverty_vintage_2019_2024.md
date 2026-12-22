# Official regional poverty data, Kyrgyz Republic, 2019–2024

This file is a separate, source-traceable supplement to the EduAnalytics-KG project.
It contains the National Statistical Committee's published poverty rates by territory.

## Scope
- 10 geographic aggregates: national total, 7 oblasts, Bishkek, and Osh city.
- 6 years (2019–2024), 60 observations.
- Unit: percent of population below the official poverty threshold.
- Source URLs are retained row-by-row.

## Sources
1. National Statistical Committee, Open Data: "Уровень бедности (в процентах)",
   https://www.stat.gov.kg/ru/opendata/category/120/
   Values for 2019–2023.
2. National Statistical Committee, 2024 poverty release,
   https://stat.gov.kg/ru/news/v-2024-godu-v-kyrgyzskoj-respublike-otmecheno-snizhenie-urovenya-bednosti/
   Values for 2020–2024. The overlapping 2020–2023 values match the open-data table.

## Important limitations
- These are oblast/city aggregates, not district-level values. Do not replicate them across districts and then treat the repeated rows as independent observations.
- Use them in a region-year panel, or merge to district-year data only with region-level clustering / multilevel treatment and clear disclosure.
- Territory definitions should be harmonized with the year-specific administrative geography. The source notes that the Osh oblast series before 2013 included Osh city; this file starts in 2019, after the split.
- This supplement does not validate the synthetic historical poverty values currently generated in `build_socioeconomic_matrix.py`. Replace those values only after confirming consistent definitions and source series for all years.
- These data are observational and do not establish causal effects of poverty on ORT scores.
