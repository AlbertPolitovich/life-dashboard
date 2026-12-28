# Ledger — контекст

> App: **`@.cursor/context_bot_miniapp.md`** · Финансы: **`@.cursor/context_bot_finance.md`**

**Прод:** https://dash.svodbot.ru/mini-app/ · локально: http://127.0.0.1:8765/mini-app/

**Cache-bust (из `mini-app/index.html`):** `ledger.js?v=20261228-repair-rename` · `styles.css?v=20261228-repair-rename` · `app.js?v=20261209-wife-cal-title`

**Деплой:** `./deploy/deploy-dual.sh selectel` · bump `?v=` в `index.html`

---

## Сапроново · ремонт · одна карточка (дек 2026, не откатывать)

- Вкладка **Ремонт**: полный «Ремонт», «По категориям» (Сантехника / Мебель / Бытовая техника / Ремонт. Общее), полоска «Прочее» (`misc`, бывш. «Разное»), «Всего». «Ремонт. Общее» = пустой `sub_bucket` у `repair`. Inbox: пикер «Категория» на 5 пунктов; повторный POST по той же операции обновляет строку, а не вставляет дубль (`_plan_finance_linked_items` в `ledger_write.py`). Cache: `?v=20261228-repair-rename`.

## Сапроново · кварплата за предыдущий месяц (дек 2026, не откатывать)

- В БД ничего не переносим: `ledger_allocations.tx_date` = дата оплаты. Только график/среднее/медиана «Кварплата» в Ledger (`kvartplataMonthly` / `kvartplataStats`, `kvartplata_monthly_by_service_month` → `attribute_kvartplata_months` в `ledger_read.py`) показывают платёж месяца M **за M−1**.
- Если M−1 уже закрыт более ранним платежом (заплатили наперёд, как 2 платежа в декабре 2026) — платёж идёт в следующий свободный месяц, но не позже месяца оплаты. «за <месяц>» в комментарии (или в заметке операции) — явный месяц, приоритет.
- Не сдвигаем: Финансы (план/факт, Обзор, остаток/carryover — это «таблица», по дате оплаты), «Вложено» на Home Ledger и `buckets`/`monthlyPivot`. UI cache не менялся (только API).

## Сапроново · страховка по годам (дек 2026, не откатывать)

- Столбики «Страховка по годам» стоят в одном ряду: у каждого года зарезервирована строка процента, чтобы −25% не поднимал правый бар. Процент по-прежнему показывается, если сумма отличается от прошлого года.

## Сапроново · ипотека и банковская сверка (декабрь 2026)

- `ledger_mortgage_config.principal_remaining_override` + `principal_remaining_as_of` для Сапроново — остаток **с начисленными процентами** на дату, не только тело. Для ставки используется 6% (не `annual_rate_pct=18,698` из старого сида).
- Проценты по фактическим дням (365/366) между списаниями. **Обычный перевод после снимка банка учитывается в день оплаты** (факт), в размере платежа по графику; до/в день снимка — по дню графика, чтобы снимок не ломался. Досрочка в расчёте — только известная сумма в тело с датой (`extra_payments_json`). Новый снимок не дублирует уже списанные платежи.
- `outstandingBalance` — сумма для «Остаток с процентами»; `principalRemaining` — тело кредита для полоски. «Уплачено всего» — все записи `bucket=mortgage`, в т.ч. взнос, бронь, Домклик и страховка; без ремонта, разного и квартплаты.
- Не запускать `seed_sapronovo_mortgage.py` для корректировки остатка: он перезапишет снимок и пересоздаст график.

## Сделано недавно (октябрь 2026, не откатывать)

### Audi · транспортный налог

- Sub_bucket **`transport_tax`** (consumables) — отдельно от топлива/`misc`.
- Миграция данных **`031_ledger_transport_tax.sql`**: разнос 11.2024 и 12.2025; **не** создавать `finance_transactions` на эти суммы (уже в Финансах внутри «Разное» — лишние ft ломают carryover / `/finance/month`).
- UI: подпись «Транспортный налог», график по годам (`transportTaxYearly`), эвристика inbox/подсказки по тексту «транспортный налог».
- Код: `api/ledger_common.py`, `ledger_read.py`, `mini-app/ledger.js`.

### Техника · одометр

- `PATCH /ledger/car/tech/odometer?assetId=` · UI «Сейчас на спидометре» · через `apiPatchJson` из `app.js`.

---

## Сделано недавно (июль 2026, не откатывать)

### Home · «Распределить» → Inbox

- Кнопка **`#ledgerAllocateBtn`** и строка **`#ledgerInboxRow`** → `openInbox("inbox")`.
- **Симптом:** вело в **Обзор · Сапроново**, не в Inbox.
- **Причина:** `onScreenChange` → `updateLedgerTabFromScroll()` при scroll=0 сбрасывал вкладку до загрузки.
- **Фикс:** `pendingDetailTab` — целевая вкладка до `refreshDetail()`; scroll-spy не трогает вкладку, пока pending; после загрузки — `scrollToLedgerSection("inbox")`.

### Inbox · скрыть трату

- Крестик **×** у строки inbox → `POST /ledger/inbox/dismiss` `{ financeTransactionId }`.
- Таблица **`ledger_inbox_dismissed`** (миграция **007**); транзакция в Финансах остаётся.
- После dismiss: `renderInboxList` + `loadHome({ fresh })`.

### Графики · ось до текущего месяца

- Помесячные бары (ремонт, кварплата, авто): **`padMonthlyThroughCurrent`** — янв…текущий месяц, нули если нет трат.
- Подсветка текущего месяца: **`ledgerMonthChartOpts`** → `highlightMonth` в `renderFinanceMonthlyBars`.
- **Важно:** график = только **распределённые** `ledger_allocations`; новая трата из Финансов сначала в **Inbox**.

### Финансы → Ledger

- **`LifeLedger.onFinanceChange()`** — после сохранения/удаления txn в `finance.js`: `loadHome` + `refreshDetail` если открыт ledger.
- Inbox-slug: **`ipoteka` · `dom_remont` · `kvartplata` · `avto`** — **`technika` не в inbox** (не ledger).

### Home · период баланса

- Сегмент **`год / мес`** · `balanceMode` → `localStorage`.
- KPI 2 плитки по центру; отступы как у финансов.

---

## Inbox · finance → ledger

| slug | asset | bucket |
|------|-------|--------|
| ipoteka | sapronovo | mortgage (+ тип) |
| dom_remont | sapronovo | repair |
| kvartplata | sapronovo | kvartplata |
| avto | audi | consumables / service |

- Inbox: `manual`, без полного распределения, не в `ledger_inbox_dismissed`.
- Удаление txn в Финансах → CASCADE allocations (**012**).

---

## Данные · объекты

| Объект | buckets |
|--------|---------|
| Сапроново | mortgage · repair · misc · kvartplata |
| Audi | service · consumables (`fuel` · `misc` · **`transport_tax`** · …) · loan |

Правда: `ledger_allocations` (`ledger_import` + `finance_link` + `manual`).

---

## API · UI

| GET | `/ledger/inbox` · `/allocations` · `/apartment/summary` · `/car/tech` · … |
| POST | `/ledger/allocations` · **`/ledger/inbox/dismiss`** |
| PATCH | `/ledger/allocations/{id}` · **`/ledger/car/tech/odometer`** |

Код: `api/ledger_*.py` · `ledger.js`

**detailLedger:** сквозной скролл; авторефresh **выкл**.

---

## Ранее (не откатывать)

Ипотека −20% / досрочка · страховка в inbox · кварплата 2026 manual VPS · ипотека UI без «Сверено с банком».

---

## Очередь (по нужде)

- UI при платеже > +20%
- Audi: split allocation · loan UI

---

## Новый чат

```
@.cursor/context_bot_ledger.md
@.cursor/context_bot_finance.md
@.cursor/context_bot_miniapp.md
```
