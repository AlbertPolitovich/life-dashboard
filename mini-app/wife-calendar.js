/**
 * Календарь жены — недельный виджет на Home + месяц (flow-screen).
 * Данные: GET /wife-calendar (живой файл, иначе снимок в репо; без БД).
 * Обновление: загрузка backup JSON на экране месяца.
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
    eventCount: 0,
    dateFrom: "",
    dateTo: "",
    canUndo: false,
    importedAt: "",
    showRange: false,
    pendingFile: null,
    pendingCount: 0,
    uploadBusy: false,
  };

  let setElHidden = (el, hidden) => {
    if (el) el.hidden = hidden;
  };
  let setScreen = () => {};
  let apiGet = async () => ({ ok: false });
  let apiFetch = async () => ({ ok: false });
  let apiUrl = (path) => path;
  let apiReadJson = async () => ({ ok: false });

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
    monthAgendaTitle,
    uploadMeta,
    uploadStatus,
    uploadBtn,
    undoBtn,
    uploadInput,
    confirmBox,
    confirmText,
    confirmCancel,
    confirmOk;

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
    uploadMeta = document.getElementById("wifeCalUploadMeta");
    uploadStatus = document.getElementById("wifeCalUploadStatus");
    uploadBtn = document.getElementById("wifeCalUploadBtn");
    undoBtn = document.getElementById("wifeCalUndoBtn");
    uploadInput = document.getElementById("wifeCalUploadInput");
    confirmBox = document.getElementById("wifeCalConfirm");
    confirmText = document.getElementById("wifeCalConfirmText");
    confirmCancel = document.getElementById("wifeCalConfirmCancel");
    confirmOk = document.getElementById("wifeCalConfirmOk");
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
    if (uploadBtn) {
      uploadBtn.addEventListener("click", () => {
        if (state.uploadBusy) return;
        if (uploadInput) uploadInput.click();
      });
    }
    if (uploadInput) {
      uploadInput.addEventListener("change", () => {
        const file = uploadInput.files && uploadInput.files[0];
        uploadInput.value = "";
        if (file) onBackupPicked(file);
      });
    }
    if (undoBtn) {
      undoBtn.addEventListener("click", () => undoPrevious());
    }
    if (confirmCancel) {
      confirmCancel.addEventListener("click", () => closeConfirm());
    }
    if (confirmOk) {
      confirmOk.addEventListener("click", () => confirmReplace());
    }
    if (confirmBox) {
      confirmBox.addEventListener("click", (e) => {
        if (e.target === confirmBox) closeConfirm();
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
        state.eventCount = Number(data.eventCount) || state.events.length;
        state.dateFrom = data.dateFrom || "";
        state.dateTo = data.dateTo || "";
        state.canUndo = Boolean(data.canUndo);
        state.importedAt = data.importedAt || "";
      }
      state.loaded = true;
    } catch (err) {
      state.loadError = String(err?.message || err);
      state.events = [];
      state.byDate = new Map();
      state.eventCount = 0;
      state.dateFrom = "";
      state.dateTo = "";
      state.canUndo = false;
      state.importedAt = "";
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

  function dayMarksHtml(iso) {
    const list = eventsFor(iso);
    if (!list.length) {
      return `<span class="wife-cal__marks wife-cal__marks--empty"></span>`;
    }
    // One red mark for any events (no per-event colors on the grid/strip)
    return (
      `<span class="wife-cal__marks" aria-hidden="true">` +
      `<span class="wife-cal__mark"></span>` +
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
          `${dayMarksHtml(iso)}</button>`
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
          `${dayMarksHtml(iso)}</span></button>`;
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

  function formatDayMonthYear(iso) {
    if (!iso) return "";
    const d = parseIso(iso);
    return `${d.getDate()} ${MONTH_NAMES_GEN[d.getMonth()]} ${d.getFullYear()}`;
  }

  function eventsWord(n) {
    const n10 = n % 10;
    const n100 = n % 100;
    if (n10 === 1 && n100 !== 11) return "событие";
    if (n10 >= 2 && n10 <= 4 && (n100 < 12 || n100 > 14)) return "события";
    return "событий";
  }

  function setUploadStatus(text, isError) {
    if (!uploadStatus) return;
    if (!text) {
      uploadStatus.hidden = true;
      uploadStatus.textContent = "";
      uploadStatus.classList.remove("is-error");
      return;
    }
    uploadStatus.hidden = false;
    uploadStatus.textContent = text;
    uploadStatus.classList.toggle("is-error", Boolean(isError));
  }

  function formatImportedDay(iso) {
    if (!iso) return "";
    const m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})/);
    if (!m) return "";
    return `${m[3]}.${m[2]}`;
  }

  function renderUploadPanel() {
    if (uploadMeta) {
      if (state.loadError) {
        uploadMeta.textContent = state.loadError;
      } else {
        const n = state.eventCount || 0;
        let line = `${n} ${eventsWord(n)}`;
        if (state.showRange && state.dateFrom && state.dateTo) {
          line += ` · ${formatDayMonthYear(state.dateFrom)} — ${formatDayMonthYear(state.dateTo)}`;
        } else {
          const day = formatImportedDay(state.importedAt);
          if (day) line += ` · загружен ${day}`;
        }
        uploadMeta.textContent = line;
      }
    }
    if (undoBtn) undoBtn.hidden = !state.canUndo;
    if (uploadBtn) uploadBtn.disabled = state.uploadBusy;
    if (undoBtn) undoBtn.disabled = state.uploadBusy;
  }

  function closeConfirm() {
    state.pendingFile = null;
    state.pendingCount = 0;
    if (confirmBox) confirmBox.hidden = true;
  }

  async function onBackupPicked(file) {
    setUploadStatus("", false);
    if (file.size > 5 * 1024 * 1024) {
      setUploadStatus("Файл слишком большой", true);
      return;
    }
    let parsed;
    try {
      parsed = JSON.parse(await file.text());
    } catch (_err) {
      setUploadStatus("Это не JSON", true);
      return;
    }
    if (!parsed || !Array.isArray(parsed.events)) {
      setUploadStatus("В файле нет списка событий", true);
      return;
    }
    if (!parsed.events.length) {
      setUploadStatus("В файле нет событий", true);
      return;
    }
    state.pendingFile = file;
    state.pendingCount = parsed.events.length;
    const now = state.eventCount || 0;
    if (confirmText) {
      confirmText.textContent = `Заменить календарь? Сейчас ${now} событий. В файле будет ${state.pendingCount}`;
    }
    if (confirmBox) confirmBox.hidden = false;
  }

  async function postCalendar(path, body) {
    const res = await apiFetch(apiUrl(path), {
      method: "POST",
      body,
    });
    const data = await apiReadJson(res);
    if (!res.ok || !data?.ok) {
      throw new Error(data?.error || "Ошибка запроса");
    }
    return data;
  }

  async function applyCalendarPayload(data, okText) {
    state.loadError = "";
    state.events = Array.isArray(data.events) ? data.events : [];
    state.byDate = indexEvents(state.events);
    state.eventCount = Number(data.eventCount) || state.events.length;
    state.dateFrom = data.dateFrom || "";
    state.dateTo = data.dateTo || "";
    state.canUndo = Boolean(data.canUndo);
    state.importedAt = data.importedAt || "";
    state.showRange = true;
    state.loaded = true;
    renderHomeWidget();
    renderMonthScreen();
    setUploadStatus(okText, false);
  }

  async function confirmReplace() {
    const file = state.pendingFile;
    closeConfirm();
    if (!file || state.uploadBusy) return;
    state.uploadBusy = true;
    renderUploadPanel();
    setUploadStatus("Загружаю…", false);
    try {
      const fd = new FormData();
      fd.append("file", file, file.name || "backup.json");
      const data = await postCalendar("/wife-calendar/import", fd);
      await applyCalendarPayload(data, "");
    } catch (err) {
      setUploadStatus(String(err?.message || err), true);
    } finally {
      state.uploadBusy = false;
      renderUploadPanel();
    }
  }

  async function undoPrevious() {
    if (state.uploadBusy || !state.canUndo) return;
    state.uploadBusy = true;
    renderUploadPanel();
    setUploadStatus("Возвращаю прошлый…", false);
    try {
      const data = await postCalendar("/wife-calendar/undo");
      await applyCalendarPayload(data, "");
    } catch (err) {
      setUploadStatus(String(err?.message || err), true);
    } finally {
      state.uploadBusy = false;
      renderUploadPanel();
    }
  }

  function renderMonthScreen() {
    renderYearPicker();
    renderMonthGrid();
    renderMonthAgenda();
    renderUploadPanel();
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
      closeConfirm();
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
    apiFetch = deps.apiFetch || apiFetch;
    apiUrl = deps.apiUrl || apiUrl;
    apiReadJson = deps.apiReadJson || apiReadJson;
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
