"use strict";

const cases = JSON.parse(document.getElementById("case-data").textContent);
const picker = document.getElementById("case-id");
const runStatus = document.getElementById("run-status");
const currency = new Intl.NumberFormat("uk-UA", { style: "currency", currency: "USD" });
const dollars = cents => currency.format(cents / 100);
const goals = {
  budgeting: "Бюджет",
  saving: "Заощадження",
  expense_tracking: "Облік витрат",
  subscriptions: "Регулярні платежі",
};
const categories = {
  "All categories": "Усі категорії", Shopping: "Покупки", Bills: "Рахунки",
  Transport: "Транспорт", Dining: "Заклади", Groceries: "Продукти", Entertainment: "Розваги",
};
const modelStates = {
  skipped_quality: "AI не викликався. Дію визначила перевірка даних.",
  simulated: "Імітація Lite вибрала дію з дозволеного списку.",
  quota_template: "Ліміт вичерпано. Використано шаблон.",
  invalid_model_template: "Відповідь моделі відхилено. Використано шаблон.",
};

function make(tag, value) {
  const element = document.createElement(tag);
  element.textContent = value;
  return element;
}

for (const example of cases) {
  const option = make("option", example.label);
  option.value = example.id;
  picker.append(option);
}

let chosen;
let health;

function renderInsight() {
  const decision = runInsight(chosen, undefined, undefined, health);
  const entries = [
    ["Період", health.start + " – " + chosen.asOf],
    ["Категорія", categories[chosen.category] ?? chosen.category],
    ["Мета", goals[chosen.goal] ?? chosen.goal],
  ];
  document.getElementById("input").replaceChildren(
    ...entries.flatMap(([key, value]) => [make("dt", key), make("dd", value)])
  );
  const actions = [
    health.scoped.length + " доступних витрат у вибраній категорії",
    health.alerts.length ? "Є ознака збою синхронізації" : "За цей період сигналів збою немає",
    health.duplicateGroups.length ? "Є схожі записи за сумою, датою й продавцем" : "Підозрілих збігів за сумою, датою й продавцем немає",
  ];
  if (health.ledger.some(row => row.correction)) {
    actions.push("Враховано відомі виправлення категорій.");
  }
  document.getElementById("checks").replaceChildren(...actions.map(value => make("li", value)));
  document.getElementById("assistant-state").textContent = modelStates[decision.modelState];
  document.getElementById("result").dataset.state = decision.status;
  document.getElementById("amount").textContent = decision.amountCents === null ? "Суму приховано" : dollars(decision.amountCents);
  document.getElementById("message").textContent = decision.message;
  document.getElementById("action").textContent = decision.action;
  document.getElementById("disclosure").textContent = "Демо відтворює дані кейсу. Поточний стан банку тут не перевіряється.";
  const openRecords = document.getElementById("open-records");
  openRecords.hidden = decision.status === "ready";
  openRecords.textContent = health.reasons[0] === "possible_duplicate"
    ? "Відкрити позначені операції"
    : "Перейти до операцій";
  document.getElementById("case-evidence").textContent =
    "Історична сума " + dollars(chosen.historicalClaimCents) +
    ". Приклад із набору даних: " + chosen.id + " · " + chosen.user + ".";
}

function renderLedger() {
  const syncGap = health.reasons.includes("sync_gap");
  const syncUnknown = health.reasons.includes("sync_unknown");
  const suspectIds = new Set(health.transactionDuplicateGroups.flat());
  const status = document.getElementById("ledger-status");
  status.textContent = syncGap || syncUnknown
    ? "Деякі операції можуть бути відсутні. Якщо з’єднання потребує підтвердження, відновіть його в налаштуваннях Pocket. Якщо банк підключений, дочекайтеся завершення імпорту."
    : "Операції, доступні на дату прикладу.";
  const warning = document.getElementById("ledger-warning");
  warning.hidden = suspectIds.size === 0;
  warning.textContent = "Звірте позначені операції з банківською випискою. Схожі записи можуть бути двома окремими покупками.";
  const ledger = health.ledger.map(row => {
    const tr = document.createElement("tr");
    const suspect = suspectIds.has(row.id);
    tr.classList.toggle("flagged", suspect);
    const fields = [row.merchant || "Операція", row.posted,
      categories[row.effectiveCategory] ?? row.effectiveCategory,
      dollars(row.cents), suspect ? "Можливий дубль" : row.correction ? "Категорію уточнено" : "—"];
    const labels = ["Операція", "Дата", "Категорія", "Сума", "Примітка"];
    const cells = fields.map((value, index) => {
      const cell = make("td", value);
      cell.dataset.label = labels[index];
      return cell;
    });
    cells[3].className = "numeric";
    if (suspect) cells[4].className = "warning";
    tr.append(...cells);
    return tr;
  });
  document.getElementById("ledger").replaceChildren(...ledger);
}

function showView(insights) {
  document.getElementById("ledger-view").hidden = insights;
  document.getElementById("insight-view").hidden = !insights;
  document.getElementById("show-ledger").setAttribute("aria-pressed", !insights);
  document.getElementById("run").setAttribute("aria-pressed", insights);
  if (insights) renderInsight();
}

function loadCase() {
  chosen = cases.find(example => example.id === picker.value);
  health = inspectSnapshot(chosen);
  renderLedger();
  showView(false);
}

document.getElementById("run").addEventListener("click", () => showView(true));
document.getElementById("show-ledger").addEventListener("click", () => showView(false));
document.getElementById("open-records").addEventListener("click", () => {
  showView(false);
  document.getElementById("ledger-title").focus();
});
picker.addEventListener("change", () => {
  loadCase();
  runStatus.textContent = "Вибрано приклад «" + chosen.label + "».";
});
loadCase();
document.getElementById("static-results").hidden = true;
document.getElementById("interactive").hidden = false;
