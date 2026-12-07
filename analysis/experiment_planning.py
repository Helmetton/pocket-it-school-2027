"""Candidate projection for a paid bank-connected, user-level Pocket test."""

import json
from collections import Counter
from math import ceil, sqrt
from statistics import NormalDist

from pocket_data import PROJECT, load_case


def per_arm_size(baseline, lift, power=0.8, alpha=0.05):
    treatment = baseline + lift
    midpoint = (baseline + treatment) / 2
    normal = NormalDist()
    first = normal.inv_cdf(1 - alpha / 2) * sqrt(2 * midpoint * (1 - midpoint))
    second = normal.inv_cdf(power) * sqrt(
        baseline * (1 - baseline) + treatment * (1 - treatment)
    )
    return ceil(((first + second) / lift) ** 2)


def main():
    users, events, _ = load_case()
    paid = [user for user in users if user["initial_payment"] == "paid"]
    bank = [user for user in paid if user["bank_connected"] == 1]
    bank_ids = {user["user_id"] for user in bank}
    opens = Counter(
        event["user_id"] for event in events
        if event["user_id"] in bank_ids and event["event_type"] == "ai_insight_open"
    )
    renewal = sum(user["first_renewal"] == "paid" for user in bank)
    baseline = renewal / len(bank)
    result = {
        "paid": len(paid), "bank_paid": len(bank), "bank_paid_renewed": renewal,
        "observed_bank_baseline": baseline, "bank_paid_openers": len(opens),
        "bank_paid_total_opens": sum(opens.values()),
        "bank_paid_opens_after_two_per_person_cap": sum(min(n, 2) for n in opens.values()),
        "two_sided_alpha": 0.05, "equal_allocation": True, "power": 0.8,
        "total_n_by_mde_pp": {
            lift_pp: 2 * per_arm_size(baseline, lift_pp / 100) for lift_pp in (2, 3, 4, 5, 6, 8)
        },
    }
    (PROJECT / "analysis" / "experiment_planning.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
