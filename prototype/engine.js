"use strict";

const ACTIONS = {
  review_records: "Перегляньте операції, що увійшли до підсумку.",
  review_budget: "Перегляньте ліміт бюджету для цієї категорії.",
  review_goal: "Звірте витрати зі своєю ціллю заощаджень.",
  review_recurring: "Перегляньте перелік регулярних платежів.",
};

const BLOCKED_COPY = {
  sync_gap: ["Деякі операції з банку могли ще не надійти.", "Перегляньте статус оновлення в списку операцій."],
  sync_unknown: ["Статус оновлення невідомий.", "Відкрийте налаштування підключення банку."],
  possible_duplicate: ["Дві або більше операцій схожі між собою.", "Відкрийте позначені операції та звірте їх із банківською випискою."],
  partial_history: ["Pocket має історію лише за частину цього періоду.", "Дочекайтеся повнішої історії або перегляньте записи окремо."],
  no_records: ["Для цього підсумку бракує доступних записів.", "Перегляньте операції або змініть категорію."],
};

const ALL_CATEGORIES = "All categories";
const REASON_PRIORITY = ["sync_gap", "sync_unknown", "possible_duplicate", "partial_history", "no_records"];
const GOAL_ACTION = {
  budgeting: "review_budget",
  saving: "review_goal",
  subscriptions: "review_recurring",
  expense_tracking: "review_records",
};

function daysBefore(isoDay, count) {
  const date = new Date(isoDay + "T00:00:00Z");
  date.setUTCDate(date.getUTCDate() - count);
  return date.toISOString().slice(0, 10);
}

function simulateModel(input) {
  // Deterministic stand-in for bounded model selection. No financial figures enter the interface.
  return { action_id: GOAL_ACTION[input.goal] || "review_records" };
}

function inspectSnapshot(snapshot) {
  const start = daysBefore(snapshot.asOf, 13);
  const available = snapshot.transactions.filter(
    row => start <= row.posted && row.posted <= snapshot.asOf && row.imported <= snapshot.asOf
  );
  const ids = new Set(available.map(row => row.id));
  const changes = snapshot.corrections.filter(
    row => row.available <= snapshot.asOf && ids.has(row.target)
  ).sort((a, b) => a.available.localeCompare(b.available) || a.id.localeCompare(b.id));
  const latest = new Map(changes.map(change => [change.target, change]));
  const ledger = available.map(row => ({
    ...row,
    effectiveCategory: latest.get(row.id)?.category ?? row.category,
    correction: latest.get(row.id)?.id,
  }));
  const scoped = ledger.filter(
    row => snapshot.category === ALL_CATEGORIES || row.effectiveCategory === snapshot.category
  );
  const fingerprints = new Map();
  for (const row of ledger) {
    if (!row.merchant) continue;
    const key = JSON.stringify([row.posted, row.cents, row.merchant.trim().toLocaleLowerCase("en")]);
    if (!fingerprints.has(key)) fingerprints.set(key, []);
    fingerprints.get(key).push(row);
  }
  const scopedIds = new Set(scoped.map(row => row.id));
  const transactionDuplicateGroups = [...fingerprints.values()]
    .filter(rows => rows.length > 1)
    .map(rows => rows.map(row => row.id));
  const duplicateGroups = transactionDuplicateGroups.filter(ids => ids.some(id => scopedIds.has(id)));
  const alerts = snapshot.syncAlerts.filter(row => start <= row.date && row.date <= snapshot.asOf);
  const flags = new Set();
  if (snapshot.syncStatus === "stale" || (snapshot.syncStatus === "case_replay" && alerts.length)) flags.add("sync_gap");
  if (!["current", "stale", "case_replay"].includes(snapshot.syncStatus)) flags.add("sync_unknown");
  if (duplicateGroups.length) flags.add("possible_duplicate");
  if (snapshot.signup > start) flags.add("partial_history");
  if (!scoped.length) flags.add("no_records");

  const reasons = REASON_PRIORITY.filter(reason => flags.has(reason));
  return {
    start, ledger, scoped, transactionDuplicateGroups, duplicateGroups, alerts, reasons,
    recordedCents: scoped.reduce((sum, row) => sum + row.cents, 0),
  };
}

function runInsight(snapshot, model = simulateModel, remainingCalls = 2, health = inspectSnapshot(snapshot)) {
  if (health.reasons.length) {
    const [message, action] = BLOCKED_COPY[health.reasons[0]];
    return {
      health, status: "blocked", amountCents: null, modelInput: null, aiAttempted: false,
      modelState: "skipped_quality", message, action,
    };
  }

  const allowed = [...new Set(["review_records", GOAL_ACTION[snapshot.goal] || "review_records"])];
  const modelInput = { goal: snapshot.goal, category: snapshot.category, allowed_action_ids: allowed };
  let actionId = "review_records";
  let modelState = "quota_template";
  if (remainingCalls > 0) {
    try {
      const candidate = model(modelInput);
      if (!candidate || Object.keys(candidate).join(",") !== "action_id" || !allowed.includes(candidate.action_id)) {
        throw new Error("Invalid model response");
      }
      actionId = candidate.action_id;
      modelState = "simulated";
    } catch {
      modelState = "invalid_model_template";
    }
  }
  return {
    health, status: "ready", amountCents: health.recordedCents,
    modelInput: remainingCalls > 0 ? modelInput : null, aiAttempted: remainingCalls > 0,
    modelState, message: "Сума за доступними записами Pocket", action: ACTIONS[actionId],
  };
}

if (typeof module !== "undefined") module.exports = { ACTIONS, BLOCKED_COPY, inspectSnapshot, runInsight };
