# Verification files

- `verify_panel_against_reports.py` – checks every district-panel row against the CEATM report of its year
  (text from `pdftotext -layout`; for 2007, 2009 and 2010 the Cyrillic is glyph-shifted and must be decoded first).
  Output: `panel_verification_against_reports.csv`.
- `ort_2012_recovered/ort_2012_districts_transcribed_from_report.csv` – 2012 district table (CEATM 2012 report,
  pp. 48–50) read from the page images; `ort_2012_real_vs_interpolated.csv` compares it with the
  interpolated values of the source pipeline.
- `robustness_checks.py` – recomputes the robustness checks; output `robustness_checks_output.txt`.
