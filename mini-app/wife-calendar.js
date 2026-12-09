/**
 * Календарь жены — недельный виджет на Home + месяц (flow-screen).
 * Данные: GET /wife-calendar (JSON-файл, без БД). Только чтение.
 */
(function () {
  "use strict";

  const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
  const MONTH_NAMES = [
    "Январь",
    "Февраль",
    "Март",
    "Апрель",
    "Май",
    "Июнь",
    "Июль",
    "Август",
    "Сентябрь",
    "Октябрь",
    "Ноябрь",
    "Декабрь",
  ];
  const MONTH_SHORT = [
    "янв",
    "фев",
    "мар",
    "апр",
    "мая",
    "июн",
    "июл",
    "авг",
    "сен",
    "окт",
    "ноя",
    "дек",
  ];
  const MONTH_NAMES_GEN = [
    "января",
    "февраля",
    "марта",
    "апреля",
    "мая",
    "июня",
    "июля",
    "августа",
    "сентября",
    "октября",
    "ноября",
    "декабря",
  ];

  const state = {
    weekStartIso: "",
    selectedDateIso: "",
    calYear: 0,
    calMonth: 0, // 0-11
    yearPickerOpen: false,
    events: [],
    byDate: new Map(),
    yearMin: 2024,
    yearMax: 2027,
    loaded: false,
    loadError: "",
  };

  let setElHidden = (el, hidden) => {
    if (el) el.hidden = hidden;
  };
  let setScreen = () => {};
  let apiGet = async () => ({ ok: false });

  let zoneBtn,
    zoneOpenBtn,
    weekLabel,
    weekPrev,
    weekNext,
    weekStrip,
    agendaEl,
    statusEl,
    flowWifeCal,
    monthPrev,
    monthNext,
    monthTitleBtn,
    monthTitleText,
    yearPicker,
    monthWrap,
    monthAgenda,
    monthAgendaTitle;

  function todayIso() {
    const d = new Date();
    return isoFromParts(d.getFullYear(), d.getMonth() + 1, d.getDate());
  }

  function isoFromParts(y, m, day) {
    return `${y}-${String(m).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
  }

  function isoFromDate(d) {
    return isoFromParts(d.getFullYear(), d.getMonth() + 1, d.getDate());
  }

  function parseIso(iso) {
    const [y, m, d] = iso.split("-").map(Number);
    return new Date(y, m - 1, d);
  }

  function mondayOf(iso) {
    const d = parseIso(iso);
    const dow = (d.getDay() + 6) % 7;
    d.setDate(d.getDate() - dow);
    return isoFromDate(d);
  }

  function addDays(iso, n) {
    const d = parseIso(iso);
    d.setDate(d.getDate() + n);
    return isoFromDate(d);
  }

  function weekDays(weekStartIso) {
    return Array.from({ length: 7 }, (_, i) => addDays(weekStartIso, i));
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function bindEls() {
    zoneBtn = document.getElementById("wifeCalZoneBtn");
    zoneOpenBtn = document.getElementById("wifeCalZoneOpenBtn");
    weekLabel = document.getElementById("wifeCalWeekLabel");
    weekPrev = document.getElementById("wifeCalWeekPrev");
    weekNext = document.getElementById("wifeCalWeekNext");
    weekStrip = document.getElementById("wifeCalWeekStrip");
    agendaEl = document.getElementById("wifeCalAgenda");
    statusEl = document.getElementById("wifeCalStatus");
    flowWifeCal = document.getElementById("flowWifeCal");
    monthPrev = document.getElementById("wifeCalMonthPrev");
    monthNext = document.getElementById("wifeCalMonthNext");
    monthTitleBtn = document.getElementById("wifeCalMonthTitleBtn");
    monthTitleText = document.getElementById("wifeCalMonthTitle");
    yearPicker = document.getElementById("wifeCalYearPicker");
    monthWrap = document.getElementById("wifeCalMonthWrap");
    monthAgenda = document.getElementById("wifeCalMonthAgenda");
    monthAgendaTitle = document.getElementById("wifeCalMonthAgendaTitle");
  }

  function bindEvents() {
    if (weekPrev) {
      weekPrev.addEventListener("click", (e) => {
        e.stopPropagation();
        shiftWeek(-1);
      });
    }
    if (weekNext) {
      weekNext.addEventListener("click", (e) => {
        e.stopPropagation();
        shiftWeek(1);
      });
    }
    if (zoneOpenBtn) {
      zoneOpenBtn.addEventListener("click", (e) => {
        e.stopPropagation();
        openMonthFromHome();
      });
    }
    if (statusEl) {
      statusEl.addEventListener("click", () => openMonthFromHome());
    }
    if (agendaEl) {
      agendaEl.addEventListener("click", () => openMonthFromHome());
    }
    if (monthPrev) {
      monthPrev.addEventListener("click", () => {
        shiftMonth(-1);
        renderMonthScreen();
      });
    }
    if (monthNext) {
      monthNext.addEventListener("click", () => {
        shiftMonth(1);
        renderMonthScreen();
      });
    }
    if (monthTitleBtn) {
      monthTitleBtn.addEventListener("click", () => {
        state.yearPickerOpen = !state.yearPickerOpen;
        renderYearPicker();
      });
    }
  }

  function shiftWeek(delta) {
    const start = state.weekStartIso || mondayOf(todayIso());
    state.weekStartIso = addDays(start, delta * 7);
    const days = weekDays(state.weekStartIso);
    if (!days.includes(state.selectedDateIso)) {
      const today = todayIso();
      state.selectedDateIso = days.includes(today) ? today : days[0];
    }
    renderHomeWidget();
  }

  function shiftMonth(delta) {
    let m = state.calMonth + delta;
    let y = state.calYear;
    if (m < 0) {
      m = 11;
      y -= 1;
    } else if (m > 11) {
      m = 0;
      y += 1;
    }
    state.calMonth = m;
    state.calYear = y;
    state.yearPickerOpen = false;
  }

  function indexEvents(events) {
    const byDate = new Map();
    let yMin = Infinity;
    let yMax = -Infinity;
    for (const ev of events) {
      const start = ev.date;
      const end = ev.endDate || ev.date;
      if (!start) continue;
      const sy = Number(start.slice(0, 4));
      if (Number.isFinite(sy)) {
        if (sy < yMin) yMin = sy;
        if (sy > yMax) yMax = sy;
      }
      let cur = parseIso(start);
      const last = parseIso(end);
      let guard = 0;
      while (cur <= last && guard < 62) {
        const iso = isoFromDate(cur);
        if (!byDate.has(iso)) byDate.set(iso, []);
        byDate.get(iso).push(ev);
        cur.setDate(cur.getDate() + 1);
        guard += 1;
      }
    }
    for (const list of byDate.values()) {
      list.sort((a, b) => {
        if (a.allDay !== b.allDay) return a.allDay ? -1 : 1;
        return String(a.startHm || "").localeCompare(String(b.startHm || ""));
      });
    }
    const nowY = new Date().getFullYear();
    if (!Number.isFinite(yMin)) yMin = nowY;
    if (!Number.isFinite(yMax)) yMax = nowY;
    state.yearMin = Math.min(yMin, nowY);
    state.yearMax = Math.max(yMax, nowY);
    return byDate;
  }

  async function ensureLoaded(force) {
    if (state.loaded && !force) return;
    try {
      const data = await apiGet("/wife-calendar");
      if (!data?.ok) {
        state.loadError = data?.error || "Не удалось загрузить";
        state.events = [];
        state.byDate = new Map();
      } else {
        state.loadError = "";
        state.events = Array.isArray(data.events) ? data.events : [];
        state.byDate = indexEvents(state.events);
      }
      state.loaded = true;
    } catch (err) {
      state.loadError = String(err?.message || err);
      state.events = [];
      state.byDate = new Map();
      state.loaded = true;
    }
  }

  function eventsFor(iso) {
    return state.byDate.get(iso) || [];
  }

  function weekRangeLabel(weekStartIso) {
    const a = parseIso(weekStartIso);
    const b = parseIso(addDays(weekStartIso, 6));
    if (a.getMonth() === b.getMonth()) {
      return `${a.getDate()}–${b.getDate()} ${MONTH_SHORT[a.getMonth()]}`;
    }
    return `${a.getDate()} ${MONTH_SHORT[a.getMonth()]} – ${b.getDate()} ${MONTH_SHORT[b.getMonth()]}`;
  }

  function dayMarksHtml(iso, compact) {
    const list = eventsFor(iso);
    const emptyCls = compact
      ? "wife-cal__marks wife-cal__marks--empty"
      : "wife-cal__marks wife-cal__marks--empty";
    if (!list.length) return `<span class="${emptyCls}"></span>`;
    const colors = [];
    const max = compact ? 3 : 4;
    for (const ev of list) {
      const c = ev.color || "#3685bf";
      if (!colors.includes(c)) colors.push(c);
      if (colors.length >= max) break;
    }
    return (
      `<span class="wife-cal__marks" aria-hidden="true">` +
      colors
        .map((c) => `<span class="wife-cal__mark" style="background:${c}"></span>`)
        .join("") +
      `</span>`
    );
  }

  function timeLabel(ev) {
    if (ev.allDay) return "весь день";
    if (ev.startHm && ev.endHm && ev.startHm !== ev.endHm) {
      return `${ev.startHm}–${ev.endHm}`;
    }
    return ev.startHm || "";
  }

  function renderEventList(container, iso) {
    if (!container) return;
    if (state.loadError) {
      container.innerHTML = `<p class="wife-cal__empty">${escapeHtml(state.loadError)}</p>`;
      return;
    }
    const list = eventsFor(iso);
    if (!list.length) {
      container.innerHTML = `<p class="wife-cal__empty">Нет событий</p>`;
      return;
    }
    container.innerHTML = list
      .map((ev) => {
        const color = ev.color || "#3685bf";
        const time = timeLabel(ev);
        return (
          `<article class="wife-cal__event">` +
          `<span class="wife-cal__event-bar" style="background:${color}" aria-hidden="true"></span>` +
          `<div class="wife-cal__event-body">` +
          `<p class="wife-cal__event-title">${escapeHtml(ev.title)}</p>` +
          (time ? `<p class="wife-cal__event-time">${escapeHtml(time)}</p>` : "") +
          `</div></article>`
        );
      })
      .join("");
  }

  function renderStrip() {
    if (!weekStrip) return;
    const today = todayIso();
    const selected = state.selectedDateIso || today;
    const days = weekDays(state.weekStartIso);

    weekStrip.innerHTML = days
      .map((iso, i) => {
        const d = parseIso(iso);
        const count = eventsFor(iso).length;
        let cls = "wife-cal__day";
        if (iso === selected) cls += " is-selected";
        if (iso === today) cls += " is-today";
        if (count) cls += " has-events";
        return (
          `<button type="button" class="${cls}" data-date="${iso}"` +
          ` aria-label="${WEEKDAYS[i]} ${d.getDate()}${count ? `, событий: ${count}` : ""}">` +
          `<span class="wife-cal__dow">${WEEKDAYS[i]}</span>` +
          `<span class="wife-cal__num">${d.getDate()}</span>` +
          `${dayMarksHtml(iso, true)}</button>`
        );
      })
      .join("");

    weekStrip.querySelectorAll(".wife-cal__day[data-date]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        state.selectedDateIso = btn.dataset.date;
        renderHomeWidget();
      });
    });
  }

  function renderHomeStatus() {
    if (!statusEl) return;
    const days = weekDays(state.weekStartIso);
    let n = 0;
    for (const iso of days) n += eventsFor(iso).length;
    if (state.loadError) {
      statusEl.textContent = "Не загрузился";
      return;
    }
    statusEl.textContent = n ? `${n} на этой неделе` : "На этой неделе пусто";
  }

  function renderHomeWidget() {
    if (weekLabel) weekLabel.textContent = weekRangeLabel(state.weekStartIso);
    renderHomeStatus();
    renderStrip();
    renderEventList(agendaEl, state.selectedDateIso || todayIso());
  }

  function buildWeeks(year, month) {
    const first = new Date(year, month, 1);
    const start = new Date(first);
    const dow = (first.getDay() + 6) % 7;
    start.setDate(first.getDate() - dow);
    const weeks = [];
    const cursor = new Date(start);
    for (let w = 0; w < 6; w++) {
      const days = [];
      for (let i = 0; i < 7; i++) {
        days.push(new Date(cursor));
        cursor.setDate(cursor.getDate() + 1);
      }
      weeks.push(days);
      if (cursor.getMonth() !== month && w >= 3) break;
    }
    return weeks;
  }

  function renderYearPicker() {
    if (!yearPicker) return;
    if (!state.yearPickerOpen) {
      yearPicker.hidden = true;
      yearPicker.innerHTML = "";
      return;
    }
    yearPicker.hidden = false;
    const years = [];
    for (let y = state.yearMin; y <= state.yearMax; y++) years.push(y);
    yearPicker.innerHTML = years
      .map((y) => {
        const cls =
          y === state.calYear
            ? "wife-cal-month__year-btn is-active"
            : "wife-cal-month__year-btn";
        return `<button type="button" class="${cls}" data-year="${y}">${y}</button>`;
      })
      .join("");
    yearPicker.querySelectorAll("[data-year]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const y = Number(btn.dataset.year);
        if (!Number.isFinite(y)) return;
        state.calYear = y;
        state.yearPickerOpen = false;
        // Keep day-of-month if possible when jumping year
        const sel = parseIso(state.selectedDateIso || todayIso());
        const dim = new Date(y, state.calMonth + 1, 0).getDate();
        const day = Math.min(sel.getDate(), dim);
        state.selectedDateIso = isoFromParts(y, state.calMonth + 1, day);
        renderMonthScreen();
      });
    });
  }

  function renderMonthGrid() {
    if (!monthWrap) return;
    const year = state.calYear;
    const month = state.calMonth;
    const today = todayIso();
    const selected = state.selectedDateIso || today;

    if (monthTitleText) {
      monthTitleText.textContent = `${MONTH_NAMES[month]} ${year}`;
    }

    const head = WEEKDAYS.map(
      (wd) => `<span class="wife-cal-month__weekday">${wd}</span>`
    ).join("");

    let rows = "";
    buildWeeks(year, month).forEach((days) => {
      let cells = "";
      days.forEach((d) => {
        const iso = isoFromDate(d);
        const inMonth = d.getMonth() === month;
        const count = eventsFor(iso).length;
        let cls = "wife-cal-month__cell";
        if (!inMonth) cls += " is-outside";
        if (iso === selected) cls += " is-selected";
        else if (iso === today) cls += " is-today";
        if (count) cls += " has-events";
        cells +=
          `<button type="button" class="${cls}" data-date="${iso}"` +
          ` aria-label="${d.getDate()}${count ? `, событий: ${count}` : ""}">` +
          `<span class="wife-cal-month__day-wrap">` +
          `<span class="wife-cal-month__num">${d.getDate()}</span>` +
          `${dayMarksHtml(iso, false)}</span></button>`;
      });
      rows += `<div class="wife-cal-month__week">${cells}</div>`;
    });

    monthWrap.innerHTML =
      `<div class="wife-cal-month__table">` +
      `<div class="wife-cal-month__weekdays">${head}</div>` +
      rows +
      `</div>`;

    monthWrap.querySelectorAll(".wife-cal-month__cell[data-date]").forEach((cell) => {
      cell.addEventListener("click", () => {
        const iso = cell.dataset.date;
        if (!iso) return;
        state.selectedDateIso = iso;
        const d = parseIso(iso);
        state.calYear = d.getFullYear();
        state.calMonth = d.getMonth();
        state.weekStartIso = mondayOf(iso);
        renderMonthScreen();
      });
    });
  }

  function renderMonthAgenda() {
    const iso = state.selectedDateIso || todayIso();
    const d = parseIso(iso);
    const today = todayIso();
    let title;
    if (iso === today) title = `Сегодня · ${d.getDate()} ${MONTH_NAMES_GEN[d.getMonth()]}`;
    else title = `${d.getDate()} ${MONTH_NAMES_GEN[d.getMonth()]}`;
    if (monthAgendaTitle) monthAgendaTitle.textContent = title;
    renderEventList(monthAgenda, iso);
  }

  function renderMonthScreen() {
    renderYearPicker();
    renderMonthGrid();
    renderMonthAgenda();
  }

  async function openMonthFromHome() {
    const iso = state.selectedDateIso || todayIso();
    const d = parseIso(iso);
    state.calYear = d.getFullYear();
    state.calMonth = d.getMonth();
    state.yearPickerOpen = false;
    setScreen("wifeCalendar");
    await ensureLoaded(false);
    renderMonthScreen();
  }

  async function renderHome(opts = {}) {
    if (!zoneBtn) return;
    setElHidden(zoneBtn, false);
    const today = todayIso();
    if (!state.weekStartIso || opts.fresh) {
      state.weekStartIso = mondayOf(today);
      state.selectedDateIso = today;
    }
    await ensureLoaded(Boolean(opts.fresh));
    const days = weekDays(state.weekStartIso);
    if (!days.includes(state.selectedDateIso)) {
      state.selectedDateIso = days.includes(today) ? today : days[0];
    }
    renderHomeWidget();
  }

  function onScreenChange(screen) {
    const isMonth = screen === "wifeCalendar";
    setElHidden(flowWifeCal, !isMonth);
    if (isMonth) {
      ensureLoaded(false).then(() => renderMonthScreen());
    } else {
      state.yearPickerOpen = false;
      if (yearPicker) {
        yearPicker.hidden = true;
        yearPicker.innerHTML = "";
      }
    }
  }

  function navigateBack() {
    if (isActiveScreen("wifeCalendar")) {
      // Sync week widget to selected day
      if (state.selectedDateIso) {
        state.weekStartIso = mondayOf(state.selectedDateIso);
      }
      setScreen("home");
      renderHomeWidget();
      return true;
    }
    return false;
  }

  function isActiveScreen(screen) {
    if (screen === "wifeCalendar") return flowWifeCal && !flowWifeCal.hidden;
    return false;
  }

  function isWifeCalScreen(screen) {
    return screen === "wifeCalendar";
  }

  function init(deps) {
    setElHidden = deps.setElHidden || setElHidden;
    setScreen = deps.setScreen || setScreen;
    apiGet = deps.apiGet || apiGet;
    const today = todayIso();
    const d = parseIso(today);
    state.weekStartIso = mondayOf(today);
    state.selectedDateIso = today;
    state.calYear = d.getFullYear();
    state.calMonth = d.getMonth();
    bindEls();
    bindEvents();
  }

  window.LifeWifeCalendar = {
    init,
    renderHome,
    onScreenChange,
    navigateBack,
    isWifeCalScreen,
    openMonthFromHome,
  };
})();
