"""Offline synthetic acceptance of the portable contract and scoring arithmetic."""
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
import json
import os
import sys

root = Path(__file__).resolve().parents[1]
os.environ["CAREER_RADAR_PROFILE_ID"] = "synthetic-demo"
sys.path.insert(0, str(root))
from career_radar.ats import estimate
from career_radar.radar_data import MATCH, OP, days_left, identity, plan


def require(test, message):
    if not test:
        raise SystemExit(message)


with (root / "examples/profile.synthetic.json").open(encoding="utf-8") as f:
    profile = json.load(f)
require(profile["fictional"] is True, "Non-synthetic fixture")
require(estimate("eligible", [("must", True), ("must", False), ("must", False), ("nice", False), ("nice", False)]) == 27, "C ATS")
require(estimate("eligible", [("must", True), ("must", True), ("nice", True), ("nice", False), ("gate", True)]) == 88, "D ATS")
require(estimate("unverified", [("must", True)]) is None, "Eligibility gate")
fit = sum(Decimal(w) * Decimal(x) for w, x in zip([35,25,20,10,10], [".75","1","1","1","1"]))
require(fit == Decimal("91.25") and fit.quantize(Decimal(1), rounding=ROUND_HALF_UP) == 91, "Job Fit arithmetic")
require(days_left("2027-01-02", datetime(2027, 1, 1, 22, tzinfo=timezone.utc)) == 0, "Istanbul date difference")
url = "https://example.invalid/job/123"
require(identity("Example", url).id == identity("example", url + "?utm_source=example").id, "Identity")
job = {"title":"Synthetic Database Graduate", "employer":"Example", "category":"job", "status":"open", "dedupe":"new", "canonical_url":url, "eligibility":"unverified"}
first = plan("job-listing-research", [job,job], {}, [])
require(len(first["Opportunities"]) == len(first["Matches"]) == 1, "In-batch dedupe")
snapshot = {"Opportunities":[list(OP)]+first["Opportunities"], "Matches":[list(MATCH)]+first["Matches"]}
second = plan("job-listing-research", [job], snapshot, [])
require(not (second["Opportunities"] or second["Matches"]), "Replay dedupe")
print("Offline synthetic verification passed (no external calls).")
