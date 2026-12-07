"""Extract date-available synthetic records and build a self-contained prototype."""

import argparse
import json
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "analysis"))
from pocket_data import TRANSACTIONS, group_rows, load_case  # noqa: E402


CASES = {
    "I0002": "Звичайний підсумок",
    "I0005": "Збій і запізнілий імпорт",
    "I0013": "Кандидат у дублікати",
    "I0077": "Виправлена категорія",
    "I0004": "Сума в попередньому інсайті не збігається",
}


def day(value):
    return value.date().isoformat()


def extract(insight, user, events, label=None):
    end = insight["generated_date"]
    start = end - timedelta(days=13)
    posted = {}
    transactions = []
    for event in events:
        if (event["event_type"] in TRANSACTIONS
                and start <= event["event_date"] <= end and event["imported_date"] <= end):
            eid = event["event_id"]
            posted[eid] = event["imported_date"]
            # Retrospectively tagged duplicates enter as ordinary visible ledger rows.
            transactions.append({
                "id": eid, "posted": day(event["event_date"]), "imported": day(event["imported_date"]),
                "merchant": event["merchant"], "category": event["category"],
                "cents": int(Decimal(str(event["amount_usd"])) * 100),
            })
    corrections = [
        {
            "id": row["event_id"], "target": row["related_id"],
            "available": day(max(posted[row["related_id"]], row["event_date"])),
            "category": row["corrected_category"],
        }
        for row in events if row["event_type"] == "category_corrected"
        and row["related_id"] in posted and row["event_date"] <= end
    ]
    sync = [
        {"id": row["event_id"], "date": day(row["event_date"])}
        for row in events if row["event_type"] == "sync_failed" and start <= row["event_date"] <= end
    ]
    return {
        "id": insight["insight_id"], "label": label, "user": user["user_id"],
        "asOf": day(end), "signup": day(user["signup_date"]), "goal": user["onboarding_goal"],
        "category": insight["category"], "syncStatus": "case_replay",
        "transactions": transactions, "corrections": corrections, "syncAlerts": sync,
        "historicalClaimCents": int(Decimal(str(insight["claimed_amount_usd"])) * 100),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--coverage-input", type=Path)
    args = parser.parse_args()
    users, events, insights = load_case()
    user_by_id = {user["user_id"]: user for user in users}
    events_by_user = group_rows(events, "user_id")
    insights_by_id = {row["insight_id"]: row for row in insights}

    def snapshot(row, label=None):
        uid = row["user_id"]
        return extract(row, user_by_id[uid], events_by_user[uid], label)

    examples = [snapshot(insights_by_id[key], title) for key, title in CASES.items()]
    output = HERE / "demo.html"
    template = (HERE / "demo_template.html").read_text(encoding="utf-8")
    render = template.replace("{{ENGINE}}", (HERE / "engine.js").read_text(encoding="utf-8"))
    render = render.replace("{{UI}}", (HERE / "ui.js").read_text(encoding="utf-8"))
    render = render.replace("{{CASES}}", json.dumps(examples, ensure_ascii=False).replace("<", "\\u003c"))
    output.write_text(render, encoding="utf-8")
    (HERE / "demo_cases.json").write_text(json.dumps(examples, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    if args.coverage_input:
        grouped = group_rows(
            [row for row in insights if user_by_id[row["user_id"]]["bank_connected"]], "user_id"
        )
        opportunities = [
            snapshot(row) for rows in grouped.values()
            for row in sorted(rows, key=lambda value: (value["generated_date"], value["insight_id"]))[:2]
        ]
        args.coverage_input.write_text(json.dumps(opportunities, ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
