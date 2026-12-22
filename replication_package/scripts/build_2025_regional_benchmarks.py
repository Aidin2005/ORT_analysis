"""Rebuild 2025 regional participant-vs-grant concentration supplements.

Inputs are the transcribed CEATM 2025 regional appendix. Outputs are descriptive
comparisons and must not be interpreted as individual grant probabilities.
"""
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
SOURCE = DATA / "ort_2025_region_appendix_v.csv"
OUT_REGION = DATA / "ort_2025_regional_grant_representation_vs_participant_pool.csv"
OUT_HHI = DATA / "ort_2025_participant_vs_grant_hhi_comparison.csv"

region = pd.read_csv(SOURCE)
if len(region) != 9 or region["territory_en"].nunique() != 9:
    raise ValueError("Expected exactly nine unique CEATM oblast/city aggregates")
participants = int(region["ort_participants_n"].sum())
grants = int(region["grant_admits_n"].sum())
if participants != 57458 or grants != 7103:
    raise ValueError(f"2025 regional totals do not match CEATM national totals: {participants=}, {grants=}")

region["participant_share"] = region["ort_participants_n"] / participants
region["grant_share"] = region["grant_admits_n"] / grants
region["grant_to_participant_share_ratio"] = region["grant_share"] / region["participant_share"]
region["grant_admits_per_100_participants"] = 100 * region["grant_admits_n"] / region["ort_participants_n"]
region["national_grants_per_100_participants"] = 100 * grants / participants
region["relative_to_national_grant_rate"] = (
    region["grant_admits_per_100_participants"] / region["national_grants_per_100_participants"]
)
region["interpretation_note"] = (
    "Descriptive ratio against all ORT participants; not an individual probability "
    "or eligible-applicant selection rate."
)

cols = [
    "territory_en", "territory_ru", "ort_participants_n", "grant_admits_n",
    "participant_share", "grant_share", "grant_to_participant_share_ratio",
    "grant_admits_per_100_participants", "national_grants_per_100_participants",
    "relative_to_national_grant_rate", "source_url", "source_location", "interpretation_note"
]
region[cols].to_csv(OUT_REGION, index=False, float_format="%.8f")

participant_hhi = float(np.square(region["participant_share"]).sum())
grant_hhi = float(np.square(region["grant_share"]).sum())
summary = pd.DataFrame([{
    "year": 2025, "territories_n": 9,
    "participant_hhi": participant_hhi, "grant_hhi": grant_hhi,
    "participant_effective_territories": 1 / participant_hhi,
    "grant_effective_territories": 1 / grant_hhi,
    "grant_hhi_minus_participant_hhi": grant_hhi - participant_hhi,
    "interpretation": (
        "In 2025, reported grant admissions were less concentrated across the nine territories "
        "than the ORT participant pool; descriptive only, not adjusted for eligibility, "
        "admission coupons, programme choice, or institutional capacity."
    )
}])
summary.to_csv(OUT_HHI, index=False, float_format="%.8f")
print(f"Wrote {OUT_REGION.name} and {OUT_HHI.name}")
print(f"participant HHI={participant_hhi:.4f}; grant HHI={grant_hhi:.4f}")
