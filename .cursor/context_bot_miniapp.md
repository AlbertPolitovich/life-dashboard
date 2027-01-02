# Telegram Mini App — контекст (актуально)

> **Статус продукта (нояб. 2026):** стабильно в проде, пользуются каждый день. Активной разработки сейчас нет — **не потому что забросили**, а потому что нужды нет. Доработки — **по нужде**, не «добить очередь ради очереди».  
> Дизайн: **`@.cursor/context_visualization_miniapp.md`** · API/БД: **`@.cursor/context_bot_to_sql.md`**  
> **КБЖУ:** **`@.cursor/context_bot_kbju.md`** · **Финансы:** **`@.cursor/context_bot_finance.md`**  
> **Дневник:** **`@.cursor/context_bot_diary.md`** · **Ledger:** **`@.cursor/context_bot_ledger.md`**  
> **VPN:** **`@.cursor/context_bot_freakingWG.md`**  
> **Журнал КБЖУ из 28kcal → LD:** **`@.cursor/context_deploy.md`** (команда «деплой лд»)  
> **Деплой:** **`./deploy/deploy-dual.sh selectel`** (после правок `mini-app/` или `api/`)

---

## Стек · прод

| Слой | Где |
|------|-----|
| UI + API + БД | **только Selectel** `161.104.47.52` → `https://dash.svodbot.ru/mini-app/` |
| Amsterdam `194.135.20.35` | VPN / Xray / WG — **не** API |
| UI | `mini-app/` — `app.js`, `finance.js`, `diary.js`, `ledger.js`, `charts.js`, `styles.css`, `index.html` |
| API | FastAPI `api/server.py` + `*_read.py` / `*_write.py` · порт **8765** · systemd `life-dashboard-api` |
| БД | Postgres `life_dashboard` · контейнер `life_dashboard_pg` · прод-юзер `lifeapp` |
| Локально | `docker compose up -d` (юзер `life`/`life`) → `cd api && ./run.sh` → http://127.0.0.1:8765/mini-app/ |
| Сборка | **нет** `package.json` / npm — статика + Python |
| Env | `api/.env.example` (`DATABASE_URL=…`, `TELEGRAM_BOT_TOKEN=…`) · секреты в `api/.env` (**не читать в чат**) |
| GitHub | https://github.com/AlbertPolitovich/life-dashboard · remote `origin` (SSH) · после коммита — `git push` (не MCP) |

```bash
./deploy/deploy-dual.sh selectel   # код
```

**Локальный запуск (кратко):**

```bash
docker compose up -d
cd api && ./run.sh          # .venv (или ../bot/.venv, если остался локально)
# открыть http://127.0.0.1:8765/mini-app/
```

**Бренд в UI (хедер / title / login / PWA):** **tim710** (не «Life Dashboard»). Репо/GitHub URL без изменений.

**Cache-bust (актуально по `mini-app/index.html`, проверить перед правкой UI):**

`styles.css?v=20270102-reminder-edit` · `app.js?v=20261230-wife-cal-upload` · `wife-calendar.js?v=20261230-wife-cal-upload` · `charts.js?v=20261205-prepare-day-fix` · `manifest.webmanifest?v=20261121-tim710` · `finance.js?v=20270102-reminder-edit` ·
`ledger.js?v=20261228-repair-rename` · `diary.js?v=20261208-month-year`

## Календарь жены · неделя + месяц · дек 2026

- Home `#wifeCalZoneBtn`: полоска Пн–Вс + agenda; тап по заголовку/›/статусу/списку → `#flowWifeCal` (месяц, ‹ ›, тап по названию месяца → выбор года).
- Данные: живой файл `/var/lib/life-dashboard/wife_calendar.json` (или `WIFE_CALENDAR_DIR`), иначе снимок `api/data/wife_calendar.json` → `GET /wife-calendar`. **Без миграций БД.** Деплой эту папку не затирает.
- Обновление: на экране месяца «Загрузить backup» → подтверждение → `POST /wife-calendar/import`. Одна прошлая копия, кнопка «Вернуть прошлый» → `POST /wife-calendar/undo`. Скрипт `scripts/import_wife_calendar.py` пишет в тот же живой файл. Неверный/пустой/слишком большой JSON календарь не меняет.
- События по-прежнему только чтение; не клон Komorebi / без two-way sync. Cache `?v=20261230-wife-cal-upload`.

## Шит Расход/Доход sticky · дек 2026 (не откатывать)

- `#financeTxnSheet`: сумма и дата закреплены сверху, кнопки «Сохр. + ещё» / «Сохранить» — снизу (над клавиатурой через `--finance-kb-inset` + `visualViewport`), скролл только средней зоны категорий. Поле «Заметка» убрано из UI и payload. Cache: `?v=20261209-txn-sheet-sticky`.

## Шит ввода · вариант 2 · 2026-12-30

- Одна шторка расхода/дохода: сумма в фокусе, системная decimal-клавиатура iPhone (без своей клавиатуры).
- Дата: чипы «Сегодня» / «Вчера» / «Другая». «Другая» открывает компактный календарь месяца в шторке; повторный тап закрывает календарь и оставляет текущую дату. После выбора чип показывает дату вида «28 дек».
- Категории: частые сверху, остальные в том же скролле, без кнопки «Ещё», подсказка «↓ ещё категории ниже».
- Кнопки «Сохр. + ещё» / «Сохранить», поведение сохранения прежнее, повторный тап не плодит дубль.
- Cache: `finance.js` / `styles.css` `?v=20261230-finance-sheet`.

## Смена месяца/года · дек 2026 (не откатывать)

- Sport-цели на любой год ≥2026; `/month` и `/week` upsert целей и для уже созданного месяца (докладка sport в 2027-01).
- Finance YTD: `through_month==0` → пустая сводка; avg/медиана/графики — окно через границу года.
- Финансы · чипы месяца: всегда prev | текущий | next с русской подписью, в т.ч. Декабрь 2026 → Январь 2027 (не пустая пилюля). Cache: `finance.js?v=20261221-month-nav-jan`.
- Январь 2027: `/finance/month` не пишет автоостаток (схема не принимает минус и `carryover_auto`); остаток считается с закрытия 2026.
- `today_msk()` вместо `date.today()` в finance/diary/ledger/nutrition.
- Ledger YoY скрыт до апреля текущего года; export «Год» принимает `year`.
- Дневник 1-го числа: статус смотрит ещё и вчера (прошлый месяц).

## Напоминания · правка · янв 2027

- На вкладке План у строки напоминания карандаш (тот же SVG, что у названия блюда) рядом с крестиком удаления.
- Карандаш открывает ту же форму с текущими датой, названием, суммой и «Повторять ежемесячно». Сохранить — `PATCH /finance/reminders/{id}`. Отмена ничего не меняет. Крестик по-прежнему удаляет.
- Схему БД не меняли. Cache: `finance.js` / `styles.css` `?v=20270102-reminder-edit`.

## Напоминания · повтор ежемесячно · янв 2027

- Форма создания: чекбокс «Повторять ежемесячно», по умолчанию **выкл**.
- Колонка `finance_reminders.repeat_monthly` (`032`, DEFAULT **true**): старые напоминания продолжают повторяться.
- Новые сохранения пишут `false`, если чекбокс не отмечен. Разовое показывается в свою дату и на следующий месяц не возвращается.
- Миграцию на прод не применять без явной просьбы. Cache: `finance.js` / `styles.css` `?v=20270102-reminder-repeat`.

## Напоминания Финансы/Обзор · дек 2026

- Крестик dismiss (`.finance-mvp-reminder__dismiss`): без серой капсулы (`background: transparent`, `appearance: none`), вертикально по центру строки с текстом. Cache: `?v=20261207-reminder-dismiss`.

**Эталон UI финансов:** то, что на проде / в `mini-app/finance.js` (+ `charts.js`). Отдельного canvas-мокапа **нет** (был набросок дизайна, файла нет) — не искать `finance-mockup.canvas.tsx`.

---

## Скролл и плавность Mini App · декабрь 2026 (не откатывать)

- `LifePageScrollLock` не переводит `body` в `position: fixed` / `overflow: hidden` (нет reflow, прыжка скролла и сдвига sticky-шапки при свайпах).
- Свайпы (`ledger.js`, `finance.js`, KPI/strip/edge-back в `app.js`): `pointermove`/`pointerup` вешаются только на время жеста (0 постоянных non-passive слушателей на `document`), ранний выход при вертикальном скролле (`|dy| >= 8`), захват горизонтали только при `|dx| >= 18 && |dx| > |dy| * 1.5`.
- Scroll-spy в Финансах и Ledger: ранний выход до `rAF`, кэш DOM-элементов, убрано переключение неиспользуемого `.is-active` на секциях-панелях, мгновенная разблокировка при ручном `touchstart`/`wheel`, убран лишний двойной прыжок на «Историю» и 3 дублирующих запроса текущего года в Audi.
- `styles.css`: удалено ~3 700 строк мёртвых дублей (~31%), добавлены `overflow-anchor: none` на `.ledger-sections`, `overscroll-behavior: contain` и `dvh`-фолбеки для скроллируемых шитов.
- `charts.js`: `renderProductMacroDonut` уничтожает предыдущий инстанс Chart.js и рисует без анимации. Cache: `?v=20261203-scroll-perf`.
- **Колесо даты в Финансах (не откатывать):** в `styles.css` восстановлены базовые стили `.wheel-picker` / `.wheel-col` / `.wheel-item` / `.wheel-spacer` (случайно удалённые в cleanup PR #4 — используются в `#financeTxnSheet`, `#financeExportSheet` и `#financeReminderForm`). В `finance.js` при открытии колеса даты снимается фокус с `#financeSheetAmount`, отключён перехват `pointerdown`/`touchstart`/`blur` по колесу, а `body.finance-sheet-open` синхронизируется единым `syncFinanceSheetBodyLock()`.

## Заполнение продуктивности · декабрь 2026 (не откатывать)

- **`PrepareDayResult` в `api/postgres_store.py`:** поля `date_iso` / `month` / `row_1based` (как в старом `data_store`). После cleanup PR #4 подставили Sheets-форму (`month_title`/`day`/`row`) — `prepareDay` создавал день в БД и падал на return (`TypeError` → `table_not_configured`), поэтому **первый save нового дня** не писал routine/sport; после перезахода `row1Based` уже был с `/day` и повторный save работал.
- В `ensureDayRow` (`app.js`): если `prepareDay` ошибся, fallback на `GET /day` за `row1Based`. Cache: `?v=20261205-prepare-day-fix`.

## Ledger · Сапроново · декабрь 2026

- **Ипотека — типы платежей (`sub_bucket` / `mortgageKind`, не откатывать):** `api/ledger_write.py` сохраняет `mortgageKind` (`insurance`, `payment`, `down_payment`, `booking`, `domclick`) в `ledger_allocations.sub_bucket` и подставляет дефолтный `label` при пустом комментарии. `api/ledger_read.py` (`_mortgage_allocations`, `build_mortgage_progress`, `build_mortgage_schedule`) классифицирует страховку и другие типы сначала по `sub_bucket`, а затем по `label` (legacy), поэтому страховка без слова «страх» в комментарии попадает в «Страховка по годам».
- «Страховка по годам»: столбики в одном ряду (общая база), даже если у года есть строка процента вроде −25%. На проде с 2026-12-26 вместе с карточкой ремонта.
- Вкладка **Ремонт**: одна карточка — полный «Ремонт», блок «По категориям» (Сантехника / Мебель / Бытовая техника / **Ремонт. Общее**), затем полоска **«Прочее»** (bucket `misc`, бывш. «Разное»; та же шкала = «Ремонт») и «Всего». Суммы категорий не дублируются и не вычитаются из «Ремонт». Пустой `sub_bucket` у `repair` = «Ремонт. Общее»; у `misc` sub_bucket всегда пустой (API чистит). Inbox: один пикер «Категория» из 5 пунктов (выбор «Прочее» переключает раздел на `misc`). POST `/ledger/allocations` с `financeTransactionId`: если остатка операции не хватает — обновляет существующую строку той же суммы (повтор/смена категории не плодят дубли), `FOR UPDATE` на операции. Cache: `ledger.js` / `styles.css` `?v=20261228-repair-rename` Задеплоено на Selectel 2026-12-28 (PR #16), вместе с кварплатой «за предыдущий месяц» и календарём жены (638 событий).
- **Кварплата в Ledger — за предыдущий месяц (не откатывать):** график/среднее/медиана показывают платёж месяца M за M−1; заплачено наперёд (2 платежа в месяце) → следующий свободный месяц; «за <месяц>» в комментарии — явно. БД не меняется; Финансы и «Вложено» — по дате оплаты. Только API (`ledger_read.py`), cache не трогали. Подробно — `context_bot_ledger.md`.
- В «Обзоре» и «Ипотеке» остаток с процентами показан до копейки. Полоска показывает долю погашенного тела, поэтому начисление процентов её не меняет.
- Снимок банка не сбрасывается после новых платежей. **Списание по факту перевода** (дата+сумма платежа после снимка), не ждать 15-е графика; платежи до/в день снимка по-прежнему по дню графика. Сверх платежа не считается досрочкой без подтверждения. Подробности — `context_bot_ledger.md`.
- Не заменять расчёт старой моделью из графика и не перезапускать ипотечный сид: он перезапишет банковский снимок. Вкладка без графика и списка фактических платежей.

### Ипотека · списание по факту · дек 2026 (не откатывать)

- `api/ledger_mortgage.py`: после банковского снимка обычный платёж (`sub_bucket=payment`) уменьшает «Остаток с процентами» / тело в **день перевода**, а не 15-го. Страховка и прочие ancillary по-прежнему отдельно. UI cache не трогали (только API).

## Сделано недавно (нояб. 2026, не откатывать)

### Design refresh · Home (косметика)

- Шапка графит `#111317` + мини-герб слева от **tim710** на Home; `theme-color` / status-bar под бесшовный верх Safari/PWA.
- Фон `#F2F4F7`, карточки `#fff`, треки прогресса `#E5E9F0`; подписи 10–11px, tabular nums.
- На Home одна синяя «Заполнить»; «Заполнить дневник» / «Распределить» — вторичные.
- «Не заполнен» в дневнике — нейтральный hint (не красный).
- **Цвета КБЖУ bars** (после откатa спокойной палитры): Белок `#40d17c`, Углев `#26c9dd`, Жиры `#ed3b00`, Ккал `var(--hint)` — как до `260769a`; графит/фон/карточки не трогали.
- **Не** делали: герб на login Safari, сводку ккал в шапке КБЖУ на Home.
- Палитра поверхностей зафиксирована (TG dark theme не перекрашивает фон/шапку).
- Cache: `styles.css` / `app.js` / `charts.js` `?v=20261125-kbju-colors`.

### Бренд UI · tim710

- Хедер home, `<title>`, экран логина, `apple-mobile-web-app-title`, `manifest` name/short_name → **tim710**.
- Имя репо / GitHub URL не трогали.

### Safari / PWA · вход без Telegram

- Вторая дверь: `LD_ACCESS_TOKEN` → POST `/auth/login` или GET `/auth/login?k=` → cookie `ld_session` (год, HttpOnly).
- TG-вход не трогали. Симметрия: один API/БД; без service worker кэша данных.
- UI: экран `#webLoginGate` если нет TG и нет сессии. Manifest + `mini-app/icons/*`.
- Скрипт `telegram.org` **только** в TG; Safari без него. `/` → редирект на `/mini-app/` (не stealth 404). Данные API по-прежнему 404 без TG/cookie.

---

## Сделано недавно (август 2026, не откатывать)

### Fill · «Другой день» сразу вчера

Кнопка **Другой день** (хедер + бейдж у «Итог вчера») открывает историю на **вчера**, не на сегодня. Сегодняшний спорт и так на «Заполнить». Подпись полоски: **Вчера** (не weekday). Стрелки ‹ › дальше по календарю, сегодня доступен вручную. `openHistoryFill(yesterdayIso())`. Cache `app.js?v=20260817-fill-hist-yesterday` (в `index.html` сейчас более новый `app.js?v=20260926-odometer-url`).

### Дневник · home: Заполнен / дыра в месяце

Статус **Заполнен** / **Не заполнен** — не «Вчера заполнено». CTA открывает первый незаполненный день текущего месяца (1-е…вчера); если дыр нет — вчера. Cache `diary.js?v=20260817-diary-month-gap`.

---

## Сделано недавно (июль 2026, не откатывать)

### Приватность · две двери, одна БД

- API: middleware `TelegramGateMiddleware` — **TG initData** (username `tim710` / `ALLOWED_TELEGRAM_ID`) **или** cookie `ld_session` после ключа `LD_ACCESS_TOKEN`.
- Без auth → **404** на API (`/month`, `/health`, …). Эндпоинты `/auth/login|logout|status` открыты.
- `/mini-app/` статика **открыта** (TG WebView + Safari / PWA); данные закрыты API.
- Клиент TG: `X-Telegram-Init-Data` + `tgWebAppData` — как раньше.
- Safari / «На экран Домой»: один раз ключ (поле или `?k=` / `/auth/login?k=`) → HttpOnly cookie на год. PWA: `manifest.webmanifest` + иконки; **без** SW-кэша API/HTML.
- Env: `ALLOWED_TELEGRAM_USERNAME=tim710`, опц. `ALLOWED_TELEGRAM_ID`, **`LD_ACCESS_TOKEN`** (секрет только в `api/.env`, см. `api/.env.example`).
- SQL-бот: middleware только `@tim710` (без cookie-пути — ок).

### КБЖУ · день «Сегодня» + матрица v2

- `#nutritionDayStrip`: сегодня → **Сегодня**; иначе `Пн, 22 июня` (`formatNutritionDayLabel`).
- `nutrition_targets` · миграции **013** + **014** + **025**:
  - `rest` / `workout` / `cycling` / **`cycling_long`** / `running` / **`cheatmeal`** (ручной)
  - вело ≥90 мин (col 20) → `cycling_long`
  - читмил: кнопка в дневнике, флаг на день в `nutrition_day_flags`
  - v2: жиры 60–70 у вело/бега; углеводы 250–320 / 310–380 / 190–230
- Полоски UI = середина диапазона. Детали: **`context_bot_kbju.md`**.

### Финансы · план = выбранный месяц навигации

- Форма План: `planMonthKey() = fin.monthKey || currentMonthKey()` — **тот же месяц**, что Категории/факт (не `M+1`).
- Баннер «веди план на …» открывает **следующий** месяц на вкладке План.
- Сохранение только в целевой месяц; прошлые месяцы не перезаписывать без запроса.
- Напоминания: сохранять `due_date` (не только `day_of_month`) — иначе 11.09 → 11.08. См. **`context_bot_finance.md`**.

### Ledger · «Распределить» → Inbox

- `#ledgerAllocateBtn` / inbox-строка → `openInbox("inbox")`.
- Фикс гонки: `pendingDetailTab` + scroll-spy не сбрасывает вкладку до `refreshDetail`. См. **`context_bot_ledger.md`**.

### Ранее (не откатывать)

- Неделя продуктивности на границе месяца: факт по датам пн–вс, не `month_id`.
- Дневник: `monthCaches` Map для точек home.
- Ledger inbox dismiss · графики до текущего месяца · `onFinanceChange`.
- `month_ensure.py` · fullscreen TG · silentRefresh.

---

## Сделано после августа 2026 (код есть)

### КБЖУ · сентябрь (детали в `context_bot_kbju.md` + `context_deploy.md`)

- Cook factors по имени: `api/cook_factor_rules.py` + зеркало в `app.js` (`COOK_FACTOR_RULES`).
- Каталог сетей: magnit · vkusnoitochka · shvili · **lenta** · **lavka** (миграции `026`–`030`).
- `suggestedServingGrams`, «Недавние» из prefs, экспорт CSV с типом активности (+ читмил).

### Ledger · октябрь · транспортный налог

- Миграция **`031_ledger_transport_tax.sql`**: sub_bucket `transport_tax` у Audi (не создавать лишние `finance_transactions` — ломает carryover).
- UI: `ledger.js?v=20261012-tax-years-only`, `styles.css?v=20261012-transport-tax`.
- PATCH одометра: `PATCH /ledger/car/tech/odometer` (`app.js?v=20260926-odometer-url`).

### Финансы · импорты выписок (операционка)

- Процесс «К3» / выписки → матрица в чате → INSERT на Selectel (не через HTTP без TG). См. **`context_bot_finance.md`**.

---

## Home · навигация

```
KPI 2×2 → Заполнить → КБЖУ → Финансы → Дневник → Ledger
```

---

## Модули · статус (сводка)

| Модуль | Статус | Где правда |
|--------|--------|------------|
| Home / Fill / KPI / спорт | ✅ стабильно в проде | этот файл + viz miniapp |
| КБЖУ | ✅ стабильно в проде | `context_bot_kbju.md` |
| Финансы | ✅; PATCH txn в UI нет; Обзор/sheet — полировка по нужде | `context_bot_finance.md` |
| Дневник | ✅; экспорт → Obsidian — **вручную агентом по запросу** | `context_bot_diary.md` |
| Ledger | ✅; сверка ипотеки / Audi split — по нужде | `context_bot_ledger.md` |
| VPN | ✅ Xray + RU gateway; dual-API NL снят | `context_bot_freakingWG.md` |
| Чистка мёртвого кода (дек. 2026) | ✅ cache-bust `?v=20261203-cleanup`; удалены `bot/`, `!bot_SQL/`, legacy HTML/Apps Script/промпты, мёртвые JS/CSS/4 ручки API; общие модули перенесены в `api/` и `deploy/ssh-common.sh`; Overview Кварплаты (график/среднее/медиана) и запись сохранены | — |

---

## API (сводка)

| Область | Эндпоинты |
|---------|-----------|
| Routine / sport | `GET /month`, `/week`, `/day` · `POST /write` |
| КБЖУ | `/nutrition/*` · `/catalog/*` · `PUT …/cheatmeal` · `GET …/export.csv` |
| Финансы | `/finance/*` (в т.ч. `PATCH /finance/transactions/{id}` — **API есть, UI нет**) |
| Дневник | `/diary/*` · `GET /diary/suggest-tokens` |
| Ledger | `/ledger/*` incl. `POST /ledger/inbox/dismiss` · `PATCH /ledger/car/tech/odometer` |

Миграции: `db/migrations/001`…`032` (нет `021`–`023` в репо — норма). Базовая схема: `db/schema.sql`.

---

## Ключевые запреты

- Amsterdam / WG / dual deploy API «на всякий» — **не трогать**.
- `fitbite28` / порт `8766` / Pro-воронка 28kcal — **не тащить в LD**.
- Цифры КБЖУ-таргетов — только по явной просьбе.
- TRUNCATE/CASCADE `food`↔`products` — запрещено.
- Git push на remote и миграции БД — только по явной просьбе.
- Секреты (`.env`, токены) в чат не выводить — только путь к файлу.
- Не поднимать legacy Sheets-бот / корневой `index.html` в ежедневных задачах Mini App.

---

## Очередь (по нужде, не «добить ради галочки»)

1. **PATCH транзакций в UI** (финансы) — API уже есть; в sheet сейчас create/delete.  
2. **Полировка финансов:** Обзор / bottom sheet — эталон = **прод-код**, не canvas.  
3. **Action-кнопки хедера в fullscreen TG.**  
4. **Ledger:** сверка ипотеки с банком · UI при платеже > +20% · Audi split / loan UI.

**Позже / по запросу:** экспорт дневника mini-app → Obsidian (**вручную через агента**; уже делали успешно) · `ALLOWED_TELEGRAM_ID` вместо username · коммерческий КБЖУ · VLESS Reality на Selectel · xHTTP inbound Amsterdam.

---

## Карта ссылок (файлы контекста)

| Файл | Зачем |
|------|--------|
| `.cursor/context_bot_miniapp.md` | Главный вход Mini App |
| `.cursor/context_visualization_miniapp.md` | UX/токены home·fill·KPI |
| `.cursor/context_visualization_finance.md` | UX финансов (эталон = прод) |
| `.cursor/context_visualization_diary.md` | UX дневника |
| `.cursor/context_bot_to_sql.md` | Postgres / API / SQL-бот |
| `.cursor/context_bot_kbju.md` | КБЖУ LD |
| `.cursor/context_bot_finance.md` | Финансы + импорт выписок |
| `.cursor/context_bot_diary.md` | Дневник поведение/API |
| `.cursor/context_bot_ledger.md` | Ledger / Inbox / объекты |
| `.cursor/context_bot_freakingWG.md` | VPN актуальный |
| `.cursor/context_miniapp_phone_vpn.md` | Исторический лог VPN-инцидентов |
| `.cursor/context_deploy.md` | Журнал переноса КБЖУ 28kcal→LD |
| `.cursor/context_bot_28kcal.md` | Эталон 28kcal (не путать с LD) |
| `.cursor/context_bot_appscript.md` | **Legacy** Sheets-бот |
| `.cursor/context_html_appscript.md` | **Legacy** дашборд Sheets |
| `.cursor/rules/life-dashboard.mdc` | alwaysApply: сверяйся с miniapp |
| `.cursor/rules/deploy-selectel.mdc` | Команда «деплой» |
| `.cursor/rules/deploy-ld-kbju.mdc` | Команда «деплой лд» |
| `.cursor/README.md` | Какой context цеплять в чат |
| `api/README.md` | Запуск API |

---

## Новый чат

```
@.cursor/context_bot_miniapp.md
@.cursor/context_bot_finance.md
@.cursor/context_bot_ledger.md
@.cursor/context_bot_kbju.md
@.cursor/context_bot_freakingWG.md
```

При КБЖУ-переносе из 28kcal дополнительно: `@.cursor/context_deploy.md`.
