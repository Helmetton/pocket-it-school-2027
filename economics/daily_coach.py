"""Reconcile Task 2 benchmark economics independently of the feature design."""

from decimal import Decimal as D


def main():
    net = D("9.99") * (1 - D("0.15"))
    users = 5223
    current = D("0.06")
    other = D("0.90")
    cap = net * D("0.10")
    historical_renewal = D(252) / 355
    for name, input_rate, output_rate in (
        ("Lite", D("0.35"), D("1.50")), ("Pro", D("3.00"), D("15.00")),
    ):
        call = (12000 * input_rate + 600 * output_rate) / 1_000_000
        incremental = call * 30
        total = incremental + current
        # Recover one month of cost for the starting cohort from four additional
        # paid months per marginal renewer, including all ongoing variable costs.
        lift_pp = incremental / (4 * (net - other - total)) * 100
        # Sensitivity where marginal retained months incur only baseline costs.
        lift_first_month_only_pp = incremental / (4 * (net - other - current)) * 100
        # A cohort-wide continuation policy pays for baseline renewers too.
        lift_cohort_continuation_pp = lift_pp * (1 + 4 * historical_renewal)
        for label, value in {
            "net_revenue_per_payment": net, "allowed_ai_cost_per_paid_month": cap,
            "allowed_ai_monthly_total": users * cap, "per_call_usd": call,
            "incremental_per_paid_month": incremental, "total_ai_per_paid_month": total,
            "incremental_monthly_total": incremental * users, "total_ai_monthly_total": total * users,
            "percent_of_net_revenue": total / net * 100, "percent_of_allowed_budget": total / cap * 100,
            "budget_compliant": total <= cap, "break_even_pp_with_continuation": lift_pp,
            "break_even_pp_first_month_only": lift_first_month_only_pp,
            "break_even_pp_cohort_continuation": lift_cohort_continuation_pp,
        }.items():
            print(name, label, value)


if __name__ == "__main__":
    main()
