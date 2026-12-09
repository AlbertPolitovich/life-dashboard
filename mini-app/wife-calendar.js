/**
 * Календарь жены — недельный виджет на Home (как другие LD-блоки).
 * Данные: GET /wife-calendar (JSON-файл, без БД). Только чтение. v1: неделя, не месяц.
 */
(function () {
  "use strict";

  const WEEKDAYS = ["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"];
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

  const state = {
    weekStartIso: "",
    selectedDateIso: "",
    events: [],
    byDate: new Map(),
    loaded: false,
    loadError: "",
  };

  let setElHidden = (el, hidden) => {
    if (el) el.hidden = hidden;
  };
  let apiGet = async () => ({ ok: false });

  let zoneBtn, weekLabel, weekPrev, weekNext, weekStrip, agendaEl, statusEl;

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

  /** Monday of the week containing iso (local). */
  function mondayOf(iso) {
    const d = parseIso(iso);
    const dow = (d.getDay() + 6) % 7; // Mon=0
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
    weekLabel = document.getElementById("wifeCalWeekLabel");
    weekPrev = document.getElementById("wifeCalWeekPrev");
    weekNext = document.getElementById("wifeCalWeekNext");
    weekStrip = document.getElementById("wifeCalWeekStrip");
    agendaEl = document.getElementById("wifeCalAgenda");
    statusEl = document.getElementById("wifeCalStatus");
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
  }

  function shiftWeek(delta) {
    const start = state.weekStartIso || mondayOf(todayIso());
    state.weekStartIso = addDays(start, delta * 7);
    const days = weekDays(state.weekStartIso);
    if (!days.includes(state.selectedDateIso)) {
      const today = todayIso();
      state.selectedDateIso = days.includes(today) ? today : days[0];
    }
    render();
  }

  function indexEvents(events) {
    const byDate = new Map();
    for (const ev of events) {
      const start = ev.date;
      const end = ev.endDate || ev.date;
      if (!start) continue;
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
    const sameMonth = a.getMonth() === b.getMonth();
    if (sameMonth) {
      return `${a.getDate()}–${b.getDate()} ${MONTH_SHORT[a.getMonth()]}`;
    }
    return `${a.getDate()} ${MONTH_SHORT[a.getMonth()]} – ${b.getDate()} ${MONTH_SHORT[b.getMonth()]}`;
  }

  function dayMarksHtml(iso) {
    const list = eventsFor(iso);
    if (!list.length) return `<span class="wife-cal__marks wife-cal__marks--empty"></span>`;
    const colors = [];
    for (const ev of list) {
      const c = ev.color || "#3685bf";
      if (!colors.includes(c)) colors.push(c);
      if (colors.length >= 3) break;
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
      btn.addEventListener("click", () => {
        state.selectedDateIso = btn.dataset.date;
        render();
      });
    });
  }

  function renderAgenda() {
    if (!agendaEl) return;
    if (state.loadError) {
      agendaEl.innerHTML = `<p class="wife-cal__empty">${escapeHtml(state.loadError)}</p>`;
      return;
    }
    const iso = state.selectedDateIso || todayIso();
    const list = eventsFor(iso);
    if (!list.length) {
      agendaEl.innerHTML = `<p class="wife-cal__empty">Нет событий</p>`;
      return;
    }
    agendaEl.innerHTML = list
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

  function renderStatus() {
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

  function render() {
    if (weekLabel) weekLabel.textContent = weekRangeLabel(state.weekStartIso);
    renderStatus();
    renderStrip();
    renderAgenda();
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
    // Keep selection in current week after reload
    const days = weekDays(state.weekStartIso);
    if (!days.includes(state.selectedDateIso)) {
      state.selectedDateIso = days.includes(today) ? today : days[0];
    }
    render();
  }

  function init(deps) {
    setElHidden = deps.setElHidden || setElHidden;
    apiGet = deps.apiGet || apiGet;
    const today = todayIso();
    state.weekStartIso = mondayOf(today);
    state.selectedDateIso = today;
    bindEls();
    bindEvents();
  }

  window.LifeWifeCalendar = {
    init,
    renderHome,
  };
})();
