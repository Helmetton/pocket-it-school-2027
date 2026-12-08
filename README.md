# Pocket IT School 2027

Кейс про перше продовження підписки і надійність даних про витрати.

- [Сторінка з усіма відповідями](https://helmetton.github.io/pocket-it-school-2027/)
- [Інтерактивне демо](https://helmetton.github.io/pocket-it-school-2027/demo/)
- [Заповнена таблиця](https://helmetton.github.io/pocket-it-school-2027/downloads/pocket-submission.xlsx)
- [Звіт](https://helmetton.github.io/pocket-it-school-2027/downloads/pocket-report.pdf)
- [Формули витрат](https://helmetton.github.io/pocket-it-school-2027/downloads/pocket-unit-economics.xlsx)

Вихідні аркуші синтетичного кейсу збережено в таблиці для здачі. У демо Pocket позначає сумнівні записи у списку операцій. Insights використовує ті самі сигнали, пояснює ризик для підсумку та веде до записів. Вибір підказки Lite імітується локально.

## Відтворення

Потрібні Python 3 з бібліотекою openpyxl і Node.js. Команди запускаються з кореня репозиторію.

~~~sh
python analysis/retention_diagnostics.py
python analysis/insight_audit.py
python analysis/experiment_planning.py
python prototype/build_demo.py
node prototype/test_demo.cjs
~~~
