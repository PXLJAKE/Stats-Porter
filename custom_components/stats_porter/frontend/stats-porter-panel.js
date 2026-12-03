/*
 * Stats Porter page.
 *
 * Plain web component without a build step: small, fast and easy to audit.
 * It only talks to Home Assistant through the stats_porter/* commands.
 */

const TEXT = {
  de: {
    title: "Stats Porter",
    tabExport: "Exportieren",
    tabImport: "Importieren",
    tabFix: "Korrigieren",
    soonImport: "Importieren mit Vorschau und Prüfung kommt in der nächsten Version.",
    soonFix: "Korrigieren (Wert ersetzen, Lücke füllen, Zeitraum löschen) kommt in einer der nächsten Versionen.",
    whatTitle: "Was wird hier exportiert?",
    whatBody:
      "Home Assistant speichert für Sensoren mit Messwerten (z. B. Temperatur, Leistung, Zählerstände) dauerhaft einen Wert pro Stunde: die Langzeitstatistik. Daraus entstehen das Energie-Dashboard und die Statistik-Diagramme. Sie wird nie automatisch gelöscht. Hier holst du diese Werte als Datei heraus, z. B. für Excel oder als Sicherung.",
    step1: "1. Was?",
    step2: "2. Welcher Zeitraum?",
    step3: "3. Wie soll die Datei aussehen?",
    search: "Suchen …",
    allAreas: "Alle Bereiche",
    noArea: "Ohne Bereich",
    allKinds: "Alle Arten",
    meters: "Zähler (Verbrauch)",
    measurements: "Messwerte (Durchschnitt)",
    selectVisible: "Alle sichtbaren auswählen",
    clear: "Auswahl leeren",
    selected: "ausgewählt",
    none: "Keine Statistiken gefunden.",
    loading: "Lade …",
    meterHint: "Zähler",
    range: "Zeitraum",
    presets: {
      today: "Heute",
      yesterday: "Gestern",
      last_7_days: "Letzte 7 Tage",
      this_month: "Dieser Monat",
      last_month: "Letzter Monat",
      this_year: "Dieses Jahr",
      last_year: "Letztes Jahr",
      custom: "Eigener Zeitraum",
    },
    from: "Von",
    to: "Bis (nicht mehr enthalten)",
    period: "Auflösung",
    periods: { "5minute": "5 Minuten", hour: "Stunde", day: "Tag", week: "Woche", month: "Monat" },
    periodHint:
      "Ein Wert pro gewähltem Zeitabschnitt. 5-Minuten-Werte hebt Home Assistant nur 10 Tage lang auf, alles andere für immer.",
    layout: "Aufbau",
    layoutWide: "Eine Spalte pro Sensor",
    layoutWideHint:
      "Am einfachsten für Excel-Diagramme. Bei Zählern steht dort der Verbrauch im Zeitabschnitt, bei Messwerten der Durchschnitt.",
    layoutLong: "Eine Zeile pro Wert",
    layoutLongHint:
      "Enthält alles (Durchschnitt, Minimum, Maximum, Zählerstand, Summe) mit genauer Zeitzone. Dieses Format kann Stats Porter später wieder importieren.",
    format: "Dateityp",
    csvStyle: "CSV für",
    csvDe: "deutsches Excel (; und Komma)",
    csvEn: "englisches Excel (, und Punkt)",
    preview: "Vorschau",
    download: "Herunterladen",
    rows: "Zeilen",
    previewOf: "Vorschau der ersten Zeilen von",
    pickFirst: "Wähle mindestens eine Statistik aus.",
    rangeWrong: "Der Start muss vor dem Ende liegen.",
    tooLarge: (rows) =>
      `Das wären ${rows} Zeilen, zu viel für kleine Geräte wie einen Raspberry Pi. Wähle eine gröbere Auflösung (z. B. Tag statt Stunde) oder einen kürzeren Zeitraum.`,
    empty: "In diesem Zeitraum gibt es keine Werte für die Auswahl.",
    error: "Das hat nicht geklappt:",
    started: "Download gestartet.",
    actionHint:
      "Tipp: Mit der Aktion „Stats Porter: Statistiken exportieren“ kann eine Automation das jeden Monat automatisch machen. Die Datei landet dann im Ordner stats_porter in deinem Konfigurationsordner.",
  },
  en: {
    title: "Stats Porter",
    tabExport: "Export",
    tabImport: "Import",
    tabFix: "Fix",
    soonImport: "Import with preview and checks is coming in the next version.",
    soonFix: "Fixing values (replace a value, fill a gap, delete a time range) is coming in one of the next versions.",
    whatTitle: "What is exported here?",
    whatBody:
      "For sensors with measurements (e.g. temperature, power, meter readings) Home Assistant permanently keeps one value per hour: the long-term statistics. The energy dashboard and statistics graphs are built from them. They are never deleted automatically. Here you get these values as a file, e.g. for Excel or as a backup.",
    step1: "1. What?",
    step2: "2. Which time range?",
    step3: "3. What should the file look like?",
    search: "Search …",
    allAreas: "All areas",
    noArea: "No area",
    allKinds: "All kinds",
    meters: "Meters (consumption)",
    measurements: "Measurements (average)",
    selectVisible: "Select all shown",
    clear: "Clear selection",
    selected: "selected",
    none: "No statistics found.",
    loading: "Loading …",
    meterHint: "meter",
    range: "Time range",
    presets: {
      today: "Today",
      yesterday: "Yesterday",
      last_7_days: "Last 7 days",
      this_month: "This month",
      last_month: "Last month",
      this_year: "This year",
      last_year: "Last year",
      custom: "Custom range",
    },
    from: "From",
    to: "To (not included)",
    period: "Resolution",
    periods: { "5minute": "5 minutes", hour: "Hour", day: "Day", week: "Week", month: "Month" },
    periodHint:
      "One value per chosen period. Home Assistant keeps 5-minute values for 10 days only, everything else forever.",
    layout: "Layout",
    layoutWide: "One column per sensor",
    layoutWideHint:
      "Easiest for Excel charts. Meters show the consumption in the period, measurements the average.",
    layoutLong: "One row per value",
    layoutLongHint:
      "Contains everything (mean, minimum, maximum, meter reading, sum) with the exact time zone. Stats Porter can import this format again later.",
    format: "File type",
    csvStyle: "CSV for",
    csvDe: "German Excel (; and comma)",
    csvEn: "English Excel (, and dot)",
    preview: "Preview",
    download: "Download",
    rows: "rows",
    previewOf: "Preview of the first rows of",
    pickFirst: "Choose at least one statistic.",
    rangeWrong: "The start has to be before the end.",
    tooLarge: (rows) =>
      `That would be ${rows} rows, too much for small devices like a Raspberry Pi. Choose a coarser resolution (e.g. day instead of hour) or a shorter time range.`,
    empty: "There are no values for the selection in this time range.",
    error: "That did not work:",
    started: "Download started.",
    actionHint:
      "Tip: with the action “Stats Porter: Export statistics” an automation can do this every month. The file is then saved in the folder stats_porter in your config folder.",
  },
};

const STORAGE_KEY = "stats-porter-export";
const PRESETS = ["today", "yesterday", "last_7_days", "this_month", "last_month", "this_year", "last_year", "custom"];
const PERIODS = ["5minute", "hour", "day", "week", "month"];

function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

function load() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
  } catch (_err) {
    return {};
  }
}

function save(state) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch (_err) {
    /* private window: remembering the choice is just a convenience */
  }
}

function localInput(date) {
  const pad = (n) => String(n).padStart(2, "0");
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:00`;
}

class StatsPorterPanel extends HTMLElement {
  constructor() {
    super();
    const stored = load();
    const today = new Date();
    today.setHours(0, 0, 0, 0);
    const weekAgo = new Date(today.getTime() - 7 * 86400000);
    this._state = {
      tab: "export",
      search: "",
      area: "",
      kind: "",
      selected: new Set(stored.selected || []),
      preset: stored.preset || "last_month",
      start: stored.start || localInput(weekAgo),
      end: stored.end || localInput(today),
      period: stored.period || "hour",
      layout: stored.layout || "wide",
      format: stored.format || "csv",
      csvStyle: stored.csvStyle || null,
    };
    this._statistics = null;
    this._preview = null;
    this._message = null;
    this._busy = false;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      if (!this._state.csvStyle) this._state.csvStyle = this._lang() === "de" ? "de" : "en";
      this._render();
      this._loadStatistics();
    }
  }

  set narrow(value) {
    this._narrow = value;
  }

  set panel(value) {
    this._panel = value;
  }

  _lang() {
    return (this._hass?.locale?.language || this._hass?.language || "en").split("-")[0];
  }

  _t(key) {
    return (TEXT[this._lang()] || TEXT.en)[key] ?? TEXT.en[key];
  }

  _persist() {
    const s = this._state;
    save({
      selected: [...s.selected],
      preset: s.preset,
      start: s.start,
      end: s.end,
      period: s.period,
      layout: s.layout,
      format: s.format,
      csvStyle: s.csvStyle,
    });
  }

  async _loadStatistics() {
    try {
      this._statistics = await this._hass.callWS({ type: "stats_porter/statistics" });
      const known = new Set(this._statistics.map((s) => s.statistic_id));
      this._state.selected = new Set([...this._state.selected].filter((id) => known.has(id)));
    } catch (err) {
      this._statistics = [];
      this._message = { kind: "error", text: `${this._t("error")} ${err.message || err}` };
    }
    this._render();
  }

  _areaOf(statisticId) {
    const entity = this._hass.entities?.[statisticId];
    if (!entity) return "";
    if (entity.area_id) return entity.area_id;
    return this._hass.devices?.[entity.device_id]?.area_id || "";
  }

  _visible() {
    const s = this._state;
    const query = s.search.trim().toLowerCase();
    return (this._statistics || []).filter((stat) => {
      if (s.kind === "sum" && !stat.has_sum) return false;
      if (s.kind === "mean" && stat.has_sum) return false;
      if (s.area) {
        const area = this._areaOf(stat.statistic_id);
        if (s.area === "-" ? area : area !== s.area) return false;
      }
      if (!query) return true;
      return `${stat.name || ""} ${stat.statistic_id}`.toLowerCase().includes(query);
    });
  }

  _request() {
    const s = this._state;
    const csv = s.csvStyle === "de" ? { delimiter: ";", decimal: "," } : { delimiter: ",", decimal: "." };
    const req = {
      statistic_ids: [...s.selected],
      period: s.period,
      layout: s.layout,
      format: s.format,
      ...csv,
    };
    if (s.preset === "custom") {
      req.start = s.start;
      req.end = s.end;
    } else {
      req.preset = s.preset;
    }
    return req;
  }

  _check() {
    if (!this._state.selected.size) return this._t("pickFirst");
    if (this._state.preset === "custom" && !(this._state.start && this._state.end && this._state.start < this._state.end)) {
      return this._t("rangeWrong");
    }
    return null;
  }

  _errorText(err) {
    if (err?.code === "too_large") return this._t("tooLarge")(Number(err.message).toLocaleString(this._lang()));
    if (err?.code === "invalid_range") return this._t("rangeWrong");
    return `${this._t("error")} ${err?.message || err}`;
  }

  async _run(kind) {
    const problem = this._check();
    if (problem) {
      this._message = { kind: "error", text: problem };
      this._render();
      return;
    }
    this._busy = true;
    this._message = null;
    this._render();
    try {
      if (kind === "preview") {
        this._preview = await this._hass.callWS({ type: "stats_porter/preview", ...this._request() });
        if (!this._preview.total) this._message = { kind: "info", text: this._t("empty") };
      } else {
        const { url } = await this._hass.callWS({ type: "stats_porter/download_url", ...this._request() });
        const link = document.createElement("a");
        link.href = url;
        link.download = "";
        link.rel = "noopener";
        document.body.appendChild(link);
        link.click();
        link.remove();
        this._message = { kind: "success", text: this._t("started") };
      }
    } catch (err) {
      this._message = { kind: "error", text: this._errorText(err) };
    }
    this._busy = false;
    this._render();
  }

  _formatCell(cell) {
    if (cell === null || cell === undefined) return "";
    if (typeof cell === "number") return cell.toLocaleString(this._lang(), { maximumFractionDigits: 3 });
    const time = /^(\d{4})-(\d\d)-(\d\d)T(\d\d:\d\d)/.exec(cell);
    if (time) {
      // Shown as written in the file (Home Assistant time zone), not converted
      // to the time zone of this browser.
      const [, y, m, d, hm] = time;
      return this._lang() === "de" ? `${d}.${m}.${y} ${hm}` : `${y}-${m}-${d} ${hm}`;
    }
    return cell;
  }

  _renderList() {
    if (this._statistics === null) return `<p class="muted">${this._t("loading")}</p>`;
    const visible = this._visible();
    if (!visible.length) return `<p class="muted">${this._t("none")}</p>`;
    return `<ul class="list">${visible
      .map(
        (stat) => `
        <li><label>
          <input type="checkbox" data-id="${esc(stat.statistic_id)}" ${this._state.selected.has(stat.statistic_id) ? "checked" : ""}>
          <span class="name">${esc(stat.name || stat.statistic_id)}</span>
          <span class="meta">${esc(stat.statistic_id)}${stat.unit ? ` · ${esc(stat.unit)}` : ""}${stat.has_sum ? ` · ${this._t("meterHint")}` : ""}</span>
        </label></li>`
      )
      .join("")}</ul>`;
  }

  _renderAreas() {
    const areas = Object.values(this._hass.areas || {}).sort((a, b) => a.name.localeCompare(b.name));
    return `<select id="area" aria-label="${this._t("allAreas")}">
      <option value="">${this._t("allAreas")}</option>
      ${areas.map((a) => `<option value="${esc(a.area_id)}" ${this._state.area === a.area_id ? "selected" : ""}>${esc(a.name)}</option>`).join("")}
      <option value="-" ${this._state.area === "-" ? "selected" : ""}>${this._t("noArea")}</option>
    </select>`;
  }

  _renderPreview() {
    const p = this._preview;
    if (!p || !p.total) return "";
    return `<section class="card">
      <p class="muted">${this._t("previewOf")} ${p.total.toLocaleString(this._lang())} ${this._t("rows")}</p>
      <div class="table"><table>
        <thead><tr>${p.headers.map((h) => `<th>${esc(h)}</th>`).join("")}</tr></thead>
        <tbody>${p.rows.map((row) => `<tr>${row.map((c) => `<td>${esc(this._formatCell(c))}</td>`).join("")}</tr>`).join("")}</tbody>
      </table></div>
    </section>`;
  }

  _renderExport() {
    const s = this._state;
    const t = (k) => this._t(k);
    return `
      <details class="card what">
        <summary>${t("whatTitle")}</summary>
        <p>${t("whatBody")}</p>
      </details>

      <section class="card">
        <h2>${t("step1")}</h2>
        <div class="filters">
          <input id="search" type="search" placeholder="${t("search")}" value="${esc(s.search)}">
          ${this._renderAreas()}
          <select id="kind">
            <option value="">${t("allKinds")}</option>
            <option value="sum" ${s.kind === "sum" ? "selected" : ""}>${t("meters")}</option>
            <option value="mean" ${s.kind === "mean" ? "selected" : ""}>${t("measurements")}</option>
          </select>
        </div>
        <div class="row">
          <button class="text" id="all">${t("selectVisible")}</button>
          <button class="text" id="none">${t("clear")}</button>
          <span class="count">${s.selected.size} ${t("selected")}</span>
        </div>
        <div id="list">${this._renderList()}</div>
      </section>

      <section class="card">
        <h2>${t("step2")}</h2>
        <div class="grid">
          <label>${t("range")}
            <select id="preset">${PRESETS.map((p) => `<option value="${p}" ${s.preset === p ? "selected" : ""}>${this._t("presets")[p]}</option>`).join("")}</select>
          </label>
          <label>${t("period")}
            <select id="period">${PERIODS.map((p) => `<option value="${p}" ${s.period === p ? "selected" : ""}>${this._t("periods")[p]}</option>`).join("")}</select>
          </label>
          ${
            s.preset === "custom"
              ? `<label>${t("from")}<input id="start" type="datetime-local" step="3600" value="${esc(s.start)}"></label>
                 <label>${t("to")}<input id="end" type="datetime-local" step="3600" value="${esc(s.end)}"></label>`
              : ""
          }
        </div>
        <p class="hint">${t("periodHint")}</p>
      </section>

      <section class="card">
        <h2>${t("step3")}</h2>
        <div class="choices">
          <label class="choice"><input type="radio" name="layout" value="wide" ${s.layout === "wide" ? "checked" : ""}>
            <span><strong>${t("layoutWide")}</strong><small>${t("layoutWideHint")}</small></span></label>
          <label class="choice"><input type="radio" name="layout" value="long" ${s.layout === "long" ? "checked" : ""}>
            <span><strong>${t("layoutLong")}</strong><small>${t("layoutLongHint")}</small></span></label>
        </div>
        <div class="grid">
          <label>${t("format")}
            <select id="format">
              <option value="csv" ${s.format === "csv" ? "selected" : ""}>CSV</option>
              <option value="xlsx" ${s.format === "xlsx" ? "selected" : ""}>Excel (XLSX)</option>
            </select>
          </label>
          ${
            s.format === "csv"
              ? `<label>${t("csvStyle")}
                  <select id="csvStyle">
                    <option value="de" ${s.csvStyle === "de" ? "selected" : ""}>${t("csvDe")}</option>
                    <option value="en" ${s.csvStyle === "en" ? "selected" : ""}>${t("csvEn")}</option>
                  </select></label>`
              : ""
          }
        </div>
      </section>

      ${this._message ? `<p class="message ${this._message.kind}" role="status">${esc(this._message.text)}</p>` : ""}

      <div class="actions">
        <button class="secondary" id="preview" ${this._busy ? "disabled" : ""}>${t("preview")}</button>
        <button class="primary" id="download" ${this._busy ? "disabled" : ""}>${t("download")}</button>
      </div>

      ${this._renderPreview()}

      <p class="hint">${t("actionHint")}</p>`;
  }

  _render() {
    if (!this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const s = this._state;
    const focused = this.shadowRoot.activeElement?.id;
    const tab = (id, label) =>
      `<button role="tab" class="tab ${s.tab === id ? "active" : ""}" data-tab="${id}" aria-selected="${s.tab === id}">${label}</button>`;
    let body;
    if (s.tab === "export") body = this._renderExport();
    else body = `<section class="card"><p class="muted">${this._t(s.tab === "import" ? "soonImport" : "soonFix")}</p></section>`;

    this.shadowRoot.innerHTML = `
      <style>${STYLE}</style>
      <header>
        ${this._narrow ? `<ha-menu-button></ha-menu-button>` : ""}
        <h1>${this._t("title")}</h1>
      </header>
      <nav role="tablist">${tab("export", this._t("tabExport"))}${tab("import", this._t("tabImport"))}${tab("fix", this._t("tabFix"))}</nav>
      <main>${body}</main>`;

    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) {
      menu.hass = this._hass;
      menu.narrow = this._narrow;
    }
    this._bind();
    if (focused) {
      const el = this.shadowRoot.getElementById(focused);
      if (el) {
        el.focus();
        if (el.id === "search") el.setSelectionRange(el.value.length, el.value.length);
      }
    }
  }

  _bind() {
    const root = this.shadowRoot;
    const on = (id, event, fn) => root.getElementById(id)?.addEventListener(event, fn);
    root.querySelectorAll("[data-tab]").forEach((el) =>
      el.addEventListener("click", () => {
        this._state.tab = el.dataset.tab;
        this._render();
      })
    );
    on("search", "input", (e) => {
      this._state.search = e.target.value;
      root.getElementById("list").innerHTML = this._renderList();
      this._bindList();
    });
    on("area", "change", (e) => {
      this._state.area = e.target.value;
      this._render();
    });
    on("kind", "change", (e) => {
      this._state.kind = e.target.value;
      this._render();
    });
    on("all", "click", () => {
      this._visible().forEach((stat) => this._state.selected.add(stat.statistic_id));
      this._changed();
    });
    on("none", "click", () => {
      this._state.selected.clear();
      this._changed();
    });
    for (const id of ["preset", "period", "format", "csvStyle", "start", "end"]) {
      on(id, "change", (e) => {
        this._state[id] = e.target.value;
        this._changed();
      });
    }
    root.querySelectorAll('input[name="layout"]').forEach((el) =>
      el.addEventListener("change", () => {
        this._state.layout = el.value;
        this._changed();
      })
    );
    on("preview", "click", () => this._run("preview"));
    on("download", "click", () => this._run("download"));
    this._bindList();
  }

  _bindList() {
    this.shadowRoot.querySelectorAll("#list input[type=checkbox]").forEach((el) =>
      el.addEventListener("change", () => {
        if (el.checked) this._state.selected.add(el.dataset.id);
        else this._state.selected.delete(el.dataset.id);
        this._persist();
        const count = this.shadowRoot.querySelector(".count");
        if (count) count.textContent = `${this._state.selected.size} ${this._t("selected")}`;
        this._preview = null;
      })
    );
  }

  _changed() {
    this._preview = null;
    this._message = null;
    this._persist();
    this._render();
  }
}

const STYLE = `
  :host { display: block; min-height: 100%; box-sizing: border-box;
    background: var(--primary-background-color); color: var(--primary-text-color);
    font-family: var(--ha-font-family-body, Roboto, sans-serif); }
  header { display: flex; align-items: center; gap: 8px; height: 56px; padding: 0 16px;
    background: var(--app-header-background-color, var(--primary-background-color));
    color: var(--app-header-text-color, var(--primary-text-color));
    border-bottom: 1px solid var(--divider-color); }
  h1 { font-size: 20px; font-weight: 400; margin: 0; }
  nav { display: flex; gap: 4px; padding: 8px 16px 0; max-width: 960px; margin: 0 auto; }
  .tab { border: none; background: none; color: var(--secondary-text-color); font: inherit;
    padding: 10px 14px; border-bottom: 2px solid transparent; cursor: pointer; }
  .tab.active { color: var(--primary-color); border-bottom-color: var(--primary-color); font-weight: 500; }
  main { max-width: 960px; margin: 0 auto; padding: 8px 16px 32px; }
  .card { background: var(--card-background-color); border-radius: var(--ha-card-border-radius, 12px);
    border: 1px solid var(--divider-color); padding: 16px; margin: 12px 0; }
  h2 { font-size: 16px; font-weight: 500; margin: 0 0 12px; }
  .muted, .hint, small, .meta { color: var(--secondary-text-color); }
  .hint { font-size: 13px; margin: 8px 0 0; }
  .what summary { cursor: pointer; font-weight: 500; }
  .what p { margin: 8px 0 0; line-height: 1.5; }
  input, select { font: inherit; color: var(--primary-text-color); background: var(--secondary-background-color, transparent);
    border: 1px solid var(--divider-color); border-radius: 8px; padding: 8px 10px; min-height: 40px; box-sizing: border-box; }
  input:focus, select:focus { outline: 2px solid var(--primary-color); outline-offset: -1px; }
  input[type=checkbox], input[type=radio] { min-height: 0; width: 18px; height: 18px; margin: 2px 0 0; accent-color: var(--primary-color); }
  .filters { display: grid; grid-template-columns: 2fr 1fr 1fr; gap: 8px; }
  .row { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin: 8px 0; }
  .count { margin-left: auto; color: var(--secondary-text-color); font-size: 14px; }
  .list { list-style: none; margin: 0; padding: 0; max-height: 340px; overflow: auto;
    border: 1px solid var(--divider-color); border-radius: 8px; }
  .list li + li { border-top: 1px solid var(--divider-color); }
  .list label { display: grid; grid-template-columns: 24px 1fr; column-gap: 8px; padding: 8px 10px; cursor: pointer; }
  .list .name { grid-column: 2; }
  .list .meta { grid-column: 2; font-size: 12px; word-break: break-all; }
  .grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .grid label { display: flex; flex-direction: column; gap: 4px; font-size: 14px; }
  .choices { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
  .choice { display: flex; gap: 10px; border: 1px solid var(--divider-color); border-radius: 8px; padding: 10px; cursor: pointer; }
  .choice:has(input:checked) { border-color: var(--primary-color); }
  .choice span { display: flex; flex-direction: column; gap: 4px; }
  .choice small { font-size: 12px; line-height: 1.4; }
  button { font: inherit; cursor: pointer; border-radius: 8px; }
  button.text { border: none; background: none; color: var(--primary-color); padding: 6px 4px; }
  .actions { display: flex; gap: 8px; justify-content: flex-end; margin: 12px 0; }
  .primary, .secondary { padding: 10px 18px; min-height: 40px; }
  .primary { background: var(--primary-color); color: var(--text-primary-color, #fff); border: none; }
  .secondary { background: none; color: var(--primary-color); border: 1px solid var(--primary-color); }
  button:disabled { opacity: 0.5; cursor: default; }
  .message { padding: 10px 12px; border-radius: 8px; margin: 12px 0; line-height: 1.4; }
  .message.error { background: rgba(219, 68, 55, 0.12); color: var(--error-color, #db4437); }
  .message.success { background: rgba(67, 160, 71, 0.12); color: var(--success-color, #43a047); }
  .message.info { background: rgba(3, 155, 229, 0.12); color: var(--info-color, #039be5); }
  .table { overflow: auto; }
  table { border-collapse: collapse; font-size: 13px; width: 100%; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--divider-color); white-space: nowrap; }
  th { color: var(--secondary-text-color); font-weight: 500; }
  @media (max-width: 600px) {
    .filters, .grid, .choices { grid-template-columns: 1fr; }
    .actions { flex-direction: column-reverse; }
    .actions button { width: 100%; }
  }
`;

if (!customElements.get("stats-porter-panel")) {
  customElements.define("stats-porter-panel", StatsPorterPanel);
}
