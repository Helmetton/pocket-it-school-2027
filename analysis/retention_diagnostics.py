"""Compare distinct paid users with and without observed data-quality signals."""

import csv
import json
from collections import Counter
from datetime import timedelta
from itertools import combinations

from pocket_data import PROJECT, TRANSACTIONS, group_rows, load_case


QUALITY = ("sync_failed", "duplicate_transaction", "category_corrected", "import_delay_3d")
EXIT_DATA = {
    "missing_transactions", "wrong_spending_categories", "duplicate_expenses",
    "bank_connection_unreliable", "incorrect_balance", "incorrect_insights",
}
OUTCOMES = ("paid", "cancelled", "failed")
EVENT_FLAGS = (
    *QUALITY, "any_quality", "support_ticket", "Bank synchronization issue",
    "Duplicate charge shown", "Wrong spending category", "Insight shows wrong amount",
)


def flags_for_events(rows, window_start, window_stop, imported_by_id):
    flags = set()
    for row in rows:
        kind = row["event_type"]
        date = row["imported_date"] if kind in TRANSACTIONS else row["event_date"]
        if kind == "category_corrected":
            date = max(date, imported_by_id[row["related_id"]])
        if date is None or not window_start <= date < window_stop:
            continue
        if kind in EVENT_FLAGS:
            flags.add(kind)
        if kind == "support_ticket":
            flags.add(row["note"])
        if kind == "transaction" and date - row["event_date"] >= timedelta(days=3):
            flags.add("import_delay_3d")
    if flags.intersection(QUALITY):
        flags.add("any_quality")
    return flags


def counts(users):
    outcomes = Counter(row["first_renewal"] for row in users)
    return {"n": len(users), **{k: outcomes[k] for k in OUTCOMES},
            "renewal_pct": round(outcomes["paid"] / len(users) * 100, 4) if users else None}


def compare(users, fields):
    result = {}
    for field in fields:
        present = counts([row for row in users if row[field]])
        absent = counts([row for row in users if not row[field]])
        diff = (
            round(present["renewal_pct"] - absent["renewal_pct"], 2)
            if present["n"] and absent["n"] else None
        )
        result[field] = {"yes": present, "no": absent, "difference_pp": diff}
    return result


def make_user_rows(users, events, insights):
    by_user = group_rows(events, "user_id")
    insight_by_user = group_rows(insights, "user_id")
    imported_by_id = {
        event["event_id"]: event["imported_date"] for event in events
        if event["event_type"] in TRANSACTIONS
    }
    results = []
    for user in users:
        if user["initial_payment"] != "paid":
            continue
        pay = user["initial_payment_date"]
        due = user["renewal_date"]
        stop = min(due, user["cancel_date"] or due)
        user_id = user["user_id"]
        early = pay + timedelta(days=7)
        all_paid = flags_for_events(by_user[user_id], pay, due, imported_by_id)
        pre_stop = flags_for_events(by_user[user_id], pay, stop, imported_by_id)
        early_paid = flags_for_events(by_user[user_id], pay, min(stop, early), imported_by_id)
        trial = flags_for_events(by_user[user_id], user["signup_date"], pay, imported_by_id)
        feedback = [row for row in insight_by_user[user_id] if pay <= row["generated_date"] < stop]
        row = {
            "user_id": user_id, "bank_connected": bool(user["bank_connected"]),
            "first_renewal": user["first_renewal"], "cancel_reason": user["cancel_reason"],
            "landmark7_at_risk": stop > early,
            "opened": bool(feedback),
            "thumbs_down": any(i["user_feedback"] == "thumbs_down" for i in feedback),
            "reacted": any(i["user_feedback"] is not None for i in feedback),
        }
        for name, flags in (("paid_window", all_paid), ("pre_stop", pre_stop),
                            ("first7", early_paid), ("trial", trial)):
            row.update({f"{name}_{flag}": flag in flags for flag in EVENT_FLAGS})
        results.append(row)
    assert len(results) == len({row["user_id"] for row in results})
    return results


def summarize(rows):
    out = {"outcomes": counts(rows)}
    segments = {
        "all": rows, "connected": [row for row in rows if row["bank_connected"]],
        "manual": [row for row in rows if not row["bank_connected"]],
    }
    for segment, subset in segments.items():
        windows = {}
        for window in ("paid_window", "pre_stop", "first7", "trial"):
            population = [row for row in subset if row["landmark7_at_risk"]] if window == "first7" else subset
            windows[window] = {
                "population": counts(population),
                "comparisons": compare(population, [f"{window}_{flag}" for flag in EVENT_FLAGS]),
            }
        out[segment] = windows

    cancelled = [row for row in rows if row["first_renewal"] == "cancelled"]
    reasons = Counter(row["cancel_reason"] for row in cancelled)
    out["exit_reasons"] = dict(reasons)
    out["data_related_exit_responses"] = sum(reasons[reason] for reason in EXIT_DATA)
    out["respondents"] = len(cancelled) - reasons["no_answer"]
    out["data_exit_with_quality_pre_stop"] = sum(
        row["cancel_reason"] in EXIT_DATA and row["pre_stop_any_quality"] for row in cancelled
    )
    out["pre_stop_overlap"] = {
        f"{left} + {right}": sum(row[f"pre_stop_{left}"] and row[f"pre_stop_{right}"] for row in rows)
        for left, right in combinations(QUALITY, 2)
    }
    out["pre_stop_quality_count_per_user"] = dict(Counter(
        sum(row[f"pre_stop_{flag}"] for flag in QUALITY) for row in rows
    ))
    out["feedback_among_insight_openers"] = compare([row for row in rows if row["opened"]], ["thumbs_down"])
    out["feedback_among_reacting_openers"] = compare([row for row in rows if row["reacted"]], ["thumbs_down"])
    return out


def main():
    rows = make_user_rows(*load_case())
    with (PROJECT / "analysis" / "retention_diagnostics_users.csv").open(
        "w", encoding="utf-8", newline=""
    ) as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    (PROJECT / "analysis" / "retention_diagnostics.json").write_text(
        json.dumps(summarize(rows), indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
