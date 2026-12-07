"""Reconstruct each insight's window under the date granularity of the case."""

import csv
import json
from collections import Counter
from datetime import datetime, timedelta
from decimal import Decimal

from pocket_data import PROJECT, TRANSACTIONS, group_rows, load_case


EXPORT_DATE = datetime(2026, 9, 20)
TOLERANCE = Decimal("0.01")
ALL_CATEGORIES = "All categories"


def money(value):
    return Decimal(str(value))


def reconstruct(insight, user, events):
    asof = insight["generated_date"]
    start = asof - timedelta(days=int(insight["window_days"]) - 1)
    target = insight["category"]
    transactions = [
        row for row in events
        if row["event_type"] in TRANSACTIONS and start <= row["event_date"] <= asof
    ]
    corrections = group_rows(
        [row for row in events if row["event_type"] == "category_corrected"], "related_id"
    )

    def ledger(cutoff, deduplicate=False, strict_import=False, omit_conflicting_updates=False):
        items = []
        for row in transactions:
            if deduplicate and row["event_type"] == "duplicate_transaction":
                continue
            imported = row["imported_date"]
            if imported is None or imported > cutoff or (strict_import and imported == cutoff):
                continue
            eid = row["event_id"]
            updates = [
                change for change in corrections[eid]
                if change["event_date"] <= cutoff
                and (not omit_conflicting_updates or change["event_date"] >= imported)
                and (not strict_import or max(change["event_date"], imported) < cutoff)
            ]
            # There is no intra-day timestamp. ID breaks a same-day tie only for reproducibility.
            latest = max(updates, key=lambda change: (change["event_date"], change["event_id"]),
                         default=None)
            category = latest["corrected_category"] if latest else row["category"]
            if target in (ALL_CATEGORIES, category):
                items.append((eid, money(row["amount_usd"])))
        return sum((amount for _, amount in items), Decimal("0.00")), [eid for eid, _ in items]

    visible, visible_ids = ledger(asof)
    before_day, before_day_ids = ledger(asof, strict_import=True)
    clean_asof, _ = ledger(asof, deduplicate=True)
    final, final_ids = ledger(EXPORT_DATE, deduplicate=True)
    without_conflicts, _ = ledger(asof, omit_conflicting_updates=True)
    final_without_conflicts, _ = ledger(EXPORT_DATE, deduplicate=True, omit_conflicting_updates=True)
    claimed = money(insight["claimed_amount_usd"])
    relevant = set(visible_ids + final_ids + before_day_ids)
    date_tie = any(row["event_id"] in relevant and row["imported_date"] == asof for row in transactions)
    date_tie |= any(
        key in relevant and any(change["event_date"] == asof for change in updates)
        for key, updates in corrections.items()
    )
    sync_ids = [
        row["event_id"] for row in events
        if row["event_type"] == "sync_failed" and start <= row["event_date"] <= asof
    ]
    late_ids = [
        row["event_id"] for row in transactions
        if row["event_type"] == "transaction" and row["imported_date"] > asof
    ]
    duplicate_ids = [
        row["event_id"] for row in transactions
        if row["event_type"] == "duplicate_transaction" and row["event_id"] in visible_ids
    ]
    return {
        "insight_id": insight["insight_id"], "user_id": insight["user_id"],
        "open_event_id": insight["event_id"], "generated": asof.date().isoformat(),
        "window_start": start.date().isoformat(), "category": target, "insight_type": insight["insight_type"],
        "claimed_usd": claimed, "visible_usd": visible, "prior_day_usd": before_day,
        "clean_known_imports_usd": clean_asof, "clean_export_usd": final,
        "claim_minus_visible_usd": claimed - visible, "claim_minus_clean_export_usd": claimed - final,
        "mismatch_visible": abs(claimed - visible) > TOLERANCE,
        "mismatch_both_day_conventions": (
            abs(claimed - visible) > TOLERANCE and abs(claimed - before_day) > TOLERANCE
        ),
        "mismatch_clean_export": abs(claimed - final) > TOLERANCE,
        "has_same_day_ambiguity": date_tie,
        "visible_changes_without_conflicting_updates": without_conflicts != visible,
        "clean_changes_without_conflicting_updates": final_without_conflicts != final,
        "sync_alert_in_window": bool(sync_ids), "late_import_known_at_export": bool(late_ids),
        "pre_signup_window": start < user["signup_date"],
        "visible_ids": " ".join(visible_ids), "clean_export_ids": " ".join(final_ids),
        "retrospective_visible_duplicate_ids": " ".join(duplicate_ids),
        "late_ids_all_categories": " ".join(late_ids), "sync_alert_ids": " ".join(sync_ids),
        "feedback": insight["user_feedback"],
    }


def summarize(records):
    by_feedback = group_rows(records, "feedback")
    flags = [
        "mismatch_visible", "mismatch_both_day_conventions", "mismatch_clean_export",
        "has_same_day_ambiguity", "sync_alert_in_window", "late_import_known_at_export", "pre_signup_window",
        "visible_changes_without_conflicting_updates", "clean_changes_without_conflicting_updates",
    ]
    return {
        "n_insights": len(records),
        "n_users": len({row["user_id"] for row in records}),
        "flags": {flag: sum(row[flag] for row in records) for flag in flags},
        "users_by_flag": {
            flag: len({row["user_id"] for row in records if row[flag]}) for flag in flags
        },
        "visible_duplicate_insights": sum(bool(row["retrospective_visible_duplicate_ids"]) for row in records),
        "visible_vs_clean_export_differ": sum(row["visible_usd"] != row["clean_export_usd"] for row in records),
        "by_feedback": {
            str(feedback): {"n": len(rows),
                            **{flag: sum(row[flag] for row in rows) for flag in flags}}
            for feedback, rows in by_feedback.items()
        },
        "by_type": {
            typ: {"n": len(rows), **{flag: sum(row[flag] for row in rows) for flag in flags[:3]}}
            for typ, rows in group_rows(records, "insight_type").items()
        },
        "visible_comparison_by_sync_and_late": dict(Counter(
            f"sync={row['sync_alert_in_window']}, late={row['late_import_known_at_export']}, "
            f"mismatch={row['mismatch_visible']}" for row in records
        )),
    }


def main():
    users, events, insights = load_case()
    user_index = {row["user_id"]: row for row in users}
    event_index = {row["event_id"]: row for row in events}
    by_user = group_rows(events, "user_id")
    records = []
    for insight in insights:
        event = event_index[insight["event_id"]]
        assert (
            event["event_type"], event["related_id"], event["user_id"], event["event_date"]
        ) == (
            "ai_insight_open", insight["insight_id"], insight["user_id"], insight["generated_date"]
        )
        user_id = insight["user_id"]
        records.append(reconstruct(insight, user_index[user_id], by_user[user_id]))
    with (PROJECT / "analysis" / "insight_audit.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    (PROJECT / "analysis" / "insight_summary.json").write_text(
        json.dumps(summarize(records), indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
