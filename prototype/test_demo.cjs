const assert = require("node:assert/strict");
const fs = require("node:fs");
const { ACTIONS, runInsight } = require("./engine.js");
const cases = Object.fromEntries(require("./demo_cases.json").map(example => [example.id, example]));

const checks = [
  { id: "I0002", expected: { amount: 7155, reasons: [], ai: true },
    inputs: "E00027, E00028, E00029; усі категорії; мета saving" },
  { id: "I0005", expected: { amount: null, reasons: ["sync_gap"], ai: false },
    inputs: "E00075, E00076; сигнали E00077, E00081; пізні E00078, E00079 та дубль E00080 відсутні у snapshot" },
  { id: "I0013", expected: { amount: null, reasons: ["possible_duplicate"], ai: false },
    inputs: "E00148 та E00150: збіг магазину, суми й дати" },
  { id: "I0077", expected: { amount: 11361, reasons: [], ai: true },
    inputs: "E01072 змінює E01067 на Shopping, разом з E01069" },
  { id: "I0004", expected: { amount: 3190, reasons: [], ai: true },
    inputs: "Bills, лише E00051; історичне твердження $41,47" },
];

const result = [];
for (const { id, expected, inputs } of checks) {
  const decision = runInsight(cases[id]);
  const actual = { amount: decision.amountCents, reasons: decision.health.reasons, ai: decision.aiAttempted };
  assert.deepEqual(actual, expected, id);
  result.push({ id, inputs, expected, actual, result: "pass" });
}
assert.deepEqual(runInsight(cases.I0013).health.duplicateGroups, [["E00148", "E00150"]]);
const differentCategory = { ...cases.I0013, category: "Other category" };
const differentCategoryHealth = runInsight(differentCategory).health;
assert.deepEqual(differentCategoryHealth.transactionDuplicateGroups, [["E00148", "E00150"]]);
assert.deepEqual(differentCategoryHealth.duplicateGroups, []);
const sharedHealth = runInsight(cases.I0013).health;
assert.equal(runInsight(cases.I0013, () => assert.fail("Duplicate is blocked before Lite"), 2, sharedHealth).health, sharedHealth);
assert.deepEqual(runInsight(cases.I0005).health.ledger.map(row => row.id), ["E00075", "E00076"]);
assert.equal(runInsight(cases.I0077).health.ledger.find(row => row.id === "E01067").correction, "E01072");
assert.equal(cases.I0004.historicalClaimCents - runInsight(cases.I0004).amountCents, 957);
assert.deepEqual(Object.keys(runInsight(cases.I0002).modelInput).sort(), ["allowed_action_ids", "category", "goal"]);

for (const [label, snapshot, model, quota, state, amount] of [
  ["unsupported response", cases.I0002, () => ({ action_id: "wire_money" }), 1, "invalid_model_template", 7155],
  ["unexpected field", cases.I0002, () => ({ action_id: "review_goal", amount: 7000 }), 1, "invalid_model_template", 7155],
  ["transport failure", cases.I0002, () => { throw new Error("Simulated timeout"); }, 1, "invalid_model_template", 7155],
  ["quota", cases.I0002, undefined, 0, "quota_template", 7155],
  ["missing production sync status", { ...cases.I0002, syncStatus: "unknown" },
    () => assert.fail("Blocked data must never reach the model"), 1, "skipped_quality", null],
]) {
  const decision = runInsight(snapshot, model, quota);
  assert.equal(decision.modelState, state);
  assert.equal(decision.amountCents, amount);
  if (state.endsWith("template")) assert.equal(decision.action, ACTIONS.review_records);
  result.push({ id: "I0002", inputs: label, expected: { state, amount },
    actual: { state: decision.modelState, amount: decision.amountCents }, result: "pass" });
}

const output = process.argv[2];
if (output) fs.writeFileSync(output, JSON.stringify(result, null, 2) + "\n");
console.log(result.length + " tests passed.");
