"""Model the extra contribution of Daily AI Coach over the case's first-renewal horizon."""

import argparse
import json
from decimal import Decimal


MARGIN = Decimal("8.4915") - Decimal("0.90") - Decimal("0.06")
BASELINE = Decimal(252) / Decimal(355)
LIFETIME = Decimal(4)
COACH_MODELS = {
    "Lite": (Decimal("0.35"), Decimal("1.50")),
    "Pro": (Decimal("3.00"), Decimal("15.00")),
}


def make_scenarios(new_payers, fixed_usd, ops_per_paid_month):
    if new_payers <= 0 or fixed_usd < 0 or ops_per_paid_month < 0:
        raise ValueError("Use a positive cohort size and nonnegative costs")
    lift_scenarios = {f"+{lift} pp": Decimal(lift) / 100 for lift in (0, 2, 3, 5, 10)}
    for share in (25, 50, 100):
        lift_scenarios[f"retain {share}% of low-value/use exits"] = Decimal(19 * share) / 35500
    results = {}
    for name, (input_price, output_price) in COACH_MODELS.items():
        per_call = (12000 * input_price + 600 * output_price) / 1_000_000
        token_cost = 30 * per_call
        incremental_cost = token_cost + ops_per_paid_month
        max_calls = (Decimal("8.4915") * Decimal("0.10") - Decimal("0.06")) / per_call
        margin_per_extra_renewal = LIFETIME * (MARGIN - incremental_cost)
        threshold = (
            (incremental_cost * (1 + LIFETIME * BASELINE) + fixed_usd / new_payers)
            / margin_per_extra_renewal if margin_per_extra_renewal > 0 else None
        )
        cases = {}
        for label, lift in lift_scenarios.items():
            extra_renewals = new_payers * lift
            extra_contribution_before_costs = LIFETIME * MARGIN * extra_renewals
            coach_costs = new_payers * incremental_cost * (1 + LIFETIME * (BASELINE + lift))
            cases[label] = {
                "lift_pp": lift * 100,
                "extra_renewals": extra_renewals,
                "net_delta_usd": extra_contribution_before_costs - coach_costs - fixed_usd,
            }
        results[name] = {
            "per_call_usd": per_call,
            "new_ai_monthly_total_on_5223": token_cost * 5223,
            "total_ai_monthly_total_on_5223": (token_cost + Decimal("0.06")) * 5223,
            "percent_of_ai_cap": (token_cost + Decimal("0.06")) / Decimal("0.84915") * 100,
            "ai_only_calls_per_paid_month_at_cap": max_calls,
            "ai_only_max_daily_coverage_pct_at_cap": min(Decimal(100), 100 * max_calls / 30),
            "break_even_pp": threshold * 100 if threshold is not None else None,
            "cases": cases,
        }
    return {
        "baseline_renewal": BASELINE,
        "initial_cohort_new_payers": new_payers,
        "fixed_cost_usd": fixed_usd,
        "ops_per_paid_month_usd": ops_per_paid_month,
        "models": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new-payers", type=int, default=1000)
    parser.add_argument("--fixed-usd", type=Decimal, default=Decimal("0"))
    parser.add_argument("--ops-per-paid-month", type=Decimal, default=Decimal("0"))
    args = parser.parse_args()
    results = make_scenarios(args.new_payers, args.fixed_usd, args.ops_per_paid_month)
    print(json.dumps(results, default=lambda value: str(round(value, 8)), indent=2))


if __name__ == "__main__":
    main()
