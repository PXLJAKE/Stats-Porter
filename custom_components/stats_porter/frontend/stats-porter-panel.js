/*
 * Stats Porter page.
 *
 * Plain web component without a build step: small, fast and easy to audit.
 * The export, import and fix tabs follow in the next versions.
 */

const TEXT = {
  de: {
    title: "Stats Porter",
    soon: "Hier kommen bald die Reiter Exportieren, Importieren und Korrigieren.",
  },
  en: {
    title: "Stats Porter",
    soon: "The Export, Import and Fix tabs are coming soon.",
  },
};

class StatsPorterPanel extends HTMLElement {
  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) this._render();
  }

  set narrow(value) {
    this._narrow = value;
  }

  set panel(value) {
    this._panel = value;
  }

  _t(key) {
    const lang = (this._hass?.locale?.language || this._hass?.language || "en").split("-")[0];
    return (TEXT[lang] || TEXT.en)[key];
  }

  _render() {
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    this.shadowRoot.innerHTML = `
      <style>
        :host { display: block; padding: 16px; color: var(--primary-text-color);
          background: var(--primary-background-color); min-height: 100%; box-sizing: border-box;
          font-family: var(--ha-font-family-body, Roboto, sans-serif); }
        h1 { font-size: 1.5rem; font-weight: 500; margin: 0 0 12px; }
        p { color: var(--secondary-text-color); }
      </style>
      <h1>${this._t("title")}</h1>
      <p>${this._t("soon")}</p>`;
  }
}

if (!customElements.get("stats-porter-panel")) {
  customElements.define("stats-porter-panel", StatsPorterPanel);
}
