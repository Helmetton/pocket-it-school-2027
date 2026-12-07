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
  const option = make("option", example.id + " — " + example.label);
  option.value = example.id;
  picker.append(option);
}

function render() {
  const chosen = cases.find(example => example.id === picker.value);
  const decision = runInsight(chosen);
  const { health } = decision;
  const entries = [
    ["Користувач та інсайт", chosen.user + " · " + chosen.id],
    ["Період", health.start + " – " + chosen.asOf],
    ["Категорія", categories[chosen.category] ?? chosen.category],
    ["Мета", goals[chosen.goal] ?? chosen.goal],
  ];
  document.getElementById("input").replaceChildren(
    ...entries.flatMap(([key, value]) => [make("dt", key), make("dd", value)])
  );
  const actions = [
    health.scoped.length + " доступних витрат у вибраній категорії",
    health.alerts.length ? "Сигнали банку: " + health.alerts.map(alert => alert.id).join(", ") : "У записах вікна немає сигналу збою",
    health.duplicateGroups.length ? "Підозра на дубль: " + health.duplicateGroups.map(pair => pair.join(" / ")).join(", ") : "Підозрілих збігів у сумі, даті й продавці немає",
  ];
  if (health.ledger.some(row => row.correction)) {
    actions.push("Застосовано доступні корекції: " + health.ledger.filter(row => row.correction).map(row => row.correction).join(", "));
  }
  document.getElementById("checks").replaceChildren(...actions.map(value => make("li", value)));
  document.getElementById("assistant-state").textContent = modelStates[decision.modelState];
  document.getElementById("result").dataset.state = decision.status;
  document.getElementById("amount").textContent = decision.amountCents === null ? "Суму приховано" : dollars(decision.amountCents);
  document.getElementById("message").textContent = decision.message;
  document.getElementById("action").textContent = decision.action;
  document.getElementById("disclosure").textContent = decision.status === "ready"
    ? "Це доступні записи. Кейс не містить поточного статусу синхронізації."
    : "Після перевірки даних можна повторно відкрити інсайт.";
  document.getElementById("case-evidence").textContent =
    "Історична сума " + dollars(chosen.historicalClaimCents) +
    ". Цю суму показано лише для звірки, після виконання перевірок.";
  const ledger = health.ledger.map(row => {
    const tr = document.createElement("tr");
    const fields = [row.id, row.posted, row.imported,
      (categories[row.effectiveCategory] ?? row.effectiveCategory) + (row.correction ? " · " + row.correction : ""),
      dollars(row.cents)];
    const labels = ["Подія", "Операція", "Імпорт", "Категорія", "Сума"];
    const cells = fields.map((value, index) => {
      const cell = make("td", value);
      cell.dataset.label = labels[index];
      return cell;
    });
    cells.at(-1).className = "numeric";
    tr.append(...cells);
    return tr;
  });
  document.getElementById("ledger").replaceChildren(...ledger);
}

document.getElementById("run").addEventListener("click", () => {
  render();
  runStatus.textContent = "Перевірку запису " + picker.value + " виконано.";
});
picker.addEventListener("change", () => {
  runStatus.textContent = "Вибрано " + picker.value + ". Натисніть «Перевірити інсайт».";
});
render();
runStatus.textContent = "Виберіть запис і натисніть «Перевірити інсайт».";
document.getElementById("static-results").hidden = true;
document.getElementById("interactive").hidden = false;
