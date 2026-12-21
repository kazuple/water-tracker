// Water Tracker sidebar panel: a plain web component with no build step.
// HA only re-renders it on its own state changes, so typing isn't interrupted
// by the frequent `hass` updates.

const PICKER_MONTHS = 36;

function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === undefined || value === null || value === false) continue;
    if (key.startsWith("on")) el.addEventListener(key.slice(2), value);
    else if (key.startsWith(".")) el[key.slice(1)] = value;
    else el.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child instanceof Node ? child : String(child));
  }
  return el;
}

function previousMonth(key) {
  const [year, month] = key.split("-").map(Number);
  return month === 1
    ? `${year - 1}-12`
    : `${year}-${String(month - 1).padStart(2, "0")}`;
}

class WaterTrackerPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._entries = null;
    this._entryId = null;
    this._data = null;
    this._error = null;
    this._busy = false;
    this._form = { month: "", usage: "", cost: "" };
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) menu.hass = hass;
    if (first) this._loadEntries();
  }

  set narrow(narrow) {
    this._narrow = narrow;
    const menu = this.shadowRoot.querySelector("ha-menu-button");
    if (menu) menu.narrow = narrow;
  }

  async _ws(message) {
    return this._hass.callWS(message);
  }

  async _loadEntries() {
    try {
      this._entries = await this._ws({ type: "water_tracker/entries" });
      if (this._entries.length) {
        await this._selectEntry(this._entries[0].entry_id);
        return;
      }
    } catch (err) {
      this._error = err.message || String(err);
    }
    this._render();
  }

  async _selectEntry(entryId) {
    this._entryId = entryId;
    this._error = null;
    try {
      this._data = await this._ws({ type: "water_tracker/months", entry_id: entryId });
      this._resetForm();
    } catch (err) {
      this._error = err.message || String(err);
    }
    this._render();
  }

  _resetForm(month) {
    const data = this._data;
    const chosen = month || data.missing_months[0] || data.last_finished_month;
    const record = data.months.find((row) => row.month === chosen);
    this._form = {
      month: chosen,
      usage: record ? String(record.usage) : "",
      cost: record && record.cost !== null ? String(record.cost) : "",
    };
  }

  async _save(event) {
    event.preventDefault();
    const { month, usage, cost } = this._form;
    const usageNumber = Number(usage);
    const costNumber = cost.trim() === "" ? null : Number(cost);
    if (usage.trim() === "" || !Number.isInteger(usageNumber) || usageNumber < 0) {
      this._fail("Monthly usage must be a whole number of litres, 0 or more.");
      return;
    }
    if (costNumber !== null && (!Number.isFinite(costNumber) || costNumber < 0)) {
      this._fail("Monthly cost must be 0 or more, or left empty.");
      return;
    }
    await this._mutate({
      type: "water_tracker/set_month",
      entry_id: this._entryId,
      month,
      usage: usageNumber,
      cost: costNumber === null ? null : Math.round(costNumber * 100) / 100,
    });
  }

  async _delete(month) {
    if (!confirm(`Delete the usage recorded for ${this._formatMonth(month)}?`)) return;
    await this._mutate({
      type: "water_tracker/delete_month",
      entry_id: this._entryId,
      month,
    });
  }

  async _mutate(message) {
    this._busy = true;
    this._error = null;
    this._render();
    try {
      this._data = await this._ws(message);
      this._resetForm();
    } catch (err) {
      this._error = err.message || String(err);
    }
    this._busy = false;
    this._render();
  }

  _fail(message) {
    this._error = message;
    this._render();
  }

  _edit(month) {
    this._resetForm(month);
    this._error = null;
    this._render();
    this.shadowRoot.querySelector("#usage")?.focus();
  }

  get _language() {
    return this._hass?.locale?.language || this._hass?.language || navigator.language;
  }

  _formatMonth(key) {
    const [year, month] = key.split("-").map(Number);
    return new Date(year, month - 1, 1).toLocaleDateString(this._language, {
      month: "long",
      year: "numeric",
    });
  }

  _formatUsage(usage) {
    return `${usage.toLocaleString(this._language)} L`;
  }

  _formatCost(cost) {
    if (cost === null || cost === undefined) return "—";
    try {
      return cost.toLocaleString(this._language, {
        style: "currency",
        currency: this._data.currency,
      });
    } catch {
      return cost.toFixed(2);
    }
  }

  _pickerMonths() {
    const recorded = this._data.months.map((row) => row.month);
    const earliest = [...recorded, ...this._data.missing_months].sort()[0];
    const months = [];
    let month = this._data.last_finished_month;
    while (months.length < PICKER_MONTHS || (earliest && month >= earliest)) {
      months.push(month);
      month = previousMonth(month);
    }
    return months;
  }

  _render() {
    const root = this.shadowRoot;
    root.replaceChildren(
      h("style", {}, STYLES),
      h(
        "div",
        { class: "toolbar" },
        h("ha-menu-button", { ".hass": this._hass, ".narrow": this._narrow }),
        h("div", { class: "title" }, "Water Tracker"),
      ),
      h("div", { class: "content" }, this._renderContent()),
    );
  }

  _renderContent() {
    if (this._entries === null) {
      return this._error ? h("div", { class: "error" }, this._error) : null;
    }
    if (!this._entries.length) {
      return h(
        "div",
        { class: "card" },
        "Add a water supply under Settings → Devices & services → Add integration → Water Tracker.",
      );
    }
    if (!this._data) {
      return this._error ? h("div", { class: "error" }, this._error) : null;
    }
    return [
      this._entries.length > 1 ? this._renderEntryPicker() : null,
      this._renderForm(),
      this._renderTable(),
    ];
  }

  _renderEntryPicker() {
    return h(
      "label",
      { class: "entry-picker" },
      "Water supply ",
      h(
        "select",
        { onchange: (ev) => this._selectEntry(ev.target.value) },
        this._entries.map((entry) =>
          h(
            "option",
            { value: entry.entry_id, selected: entry.entry_id === this._entryId },
            entry.title,
          ),
        ),
      ),
    );
  }

  _renderForm() {
    const form = this._form;
    const existing = this._data.months.find((row) => row.month === form.month);
    const currency = this._data.currency;
    return h(
      "form",
      { class: "card", onsubmit: (ev) => this._save(ev) },
      h("h2", {}, "Enter a month"),
      h(
        "div",
        { class: "fields" },
        h(
          "label",
          {},
          "Month",
          h(
            "select",
            {
              onchange: (ev) => {
                this._resetForm(ev.target.value);
                this._render();
              },
            },
            this._pickerMonths().map((month) =>
              h("option", { value: month, selected: month === form.month }, this._formatMonth(month)),
            ),
          ),
        ),
        h(
          "label",
          {},
          "Usage (litres)",
          h("input", {
            id: "usage",
            type: "number",
            min: "0",
            step: "1",
            inputmode: "numeric",
            required: true,
            ".value": form.usage,
            oninput: (ev) => (this._form.usage = ev.target.value),
          }),
        ),
        h(
          "label",
          {},
          `Cost (${currency}, optional)`,
          h("input", {
            type: "number",
            min: "0",
            step: "0.01",
            inputmode: "decimal",
            ".value": form.cost,
            oninput: (ev) => (this._form.cost = ev.target.value),
          }),
        ),
      ),
      existing
        ? h(
            "p",
            { class: "hint" },
            `Saving replaces ${this._formatUsage(existing.usage)}` +
              (existing.cost !== null ? ` and ${this._formatCost(existing.cost)}` : "") +
              ` recorded for ${this._formatMonth(existing.month)}.`,
          )
        : null,
      this._error ? h("div", { class: "error" }, this._error) : null,
      h("button", { type: "submit", disabled: this._busy }, "Save"),
    );
  }

  _renderTable() {
    const rows = [
      ...this._data.months.map((row) => ({ ...row, missing: false })),
      ...this._data.missing_months.map((month) => ({ month, missing: true })),
    ].sort((a, b) => (a.month < b.month ? 1 : -1));

    if (!rows.length) return null;
    return h(
      "div",
      { class: "card" },
      h("h2", {}, "Months"),
      h(
        "table",
        {},
        h(
          "thead",
          {},
          h("tr", {}, h("th", {}, "Month"), h("th", { class: "num" }, "Usage"), h("th", { class: "num" }, "Cost"), h("th")),
        ),
        h(
          "tbody",
          {},
          rows.map((row) =>
            row.missing
              ? h(
                  "tr",
                  { class: "missing" },
                  h("td", {}, this._formatMonth(row.month)),
                  h("td", { class: "num", colspan: "2" }, "Missing"),
                  h(
                    "td",
                    { class: "actions" },
                    h("button", { class: "text", onclick: () => this._edit(row.month), disabled: this._busy }, "Enter"),
                  ),
                )
              : h(
                  "tr",
                  {},
                  h("td", {}, this._formatMonth(row.month)),
                  h("td", { class: "num" }, this._formatUsage(row.usage)),
                  h("td", { class: "num" }, this._formatCost(row.cost)),
                  h(
                    "td",
                    { class: "actions" },
                    h("button", { class: "text", onclick: () => this._edit(row.month), disabled: this._busy }, "Edit"),
                    h("button", { class: "text danger", onclick: () => this._delete(row.month), disabled: this._busy }, "Delete"),
                  ),
                ),
          ),
        ),
      ),
    );
  }
}

const STYLES = `
  :host {
    display: block;
    min-height: 100vh;
    background: var(--primary-background-color);
    color: var(--primary-text-color);
    font-family: var(--ha-font-family-body, Roboto, sans-serif);
  }
  .toolbar {
    display: flex;
    align-items: center;
    height: var(--header-height, 56px);
    padding: 0 12px;
    background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, var(--text-primary-color, #fff));
    border-bottom: var(--app-header-border-bottom, none);
  }
  .title { margin-left: 12px; font-size: 20px; }
  .content { max-width: 720px; margin: 0 auto; padding: 16px; }
  .card {
    background: var(--card-background-color, #fff);
    border-radius: var(--ha-card-border-radius, 12px);
    border: 1px solid var(--divider-color, #e0e0e0);
    padding: 16px;
    margin-bottom: 16px;
  }
  h2 { margin: 0 0 16px; font-size: 18px; font-weight: 500; }
  .fields { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
  label { display: flex; flex-direction: column; gap: 4px; font-size: 14px; color: var(--secondary-text-color); }
  .entry-picker { margin-bottom: 16px; }
  input, select {
    font: inherit;
    font-size: 16px;
    padding: 8px;
    border-radius: 4px;
    border: 1px solid var(--divider-color, #ccc);
    background: var(--input-fill-color, var(--card-background-color, #fff));
    color: var(--primary-text-color);
  }
  button {
    font: inherit;
    cursor: pointer;
    border: none;
    border-radius: 4px;
    padding: 8px 16px;
    margin-top: 16px;
    background: var(--primary-color);
    color: var(--text-primary-color, #fff);
  }
  button:disabled { opacity: 0.5; cursor: default; }
  button.text { background: none; color: var(--primary-color); padding: 4px 8px; margin: 0; }
  button.text.danger { color: var(--error-color, #db4437); }
  .hint { font-size: 14px; color: var(--secondary-text-color); margin: 12px 0 0; }
  .error { color: var(--error-color, #db4437); margin-top: 12px; }
  table { width: 100%; border-collapse: collapse; }
  th, td { text-align: left; padding: 8px 4px; border-bottom: 1px solid var(--divider-color, #e0e0e0); }
  th { font-weight: 500; color: var(--secondary-text-color); font-size: 14px; }
  .num { text-align: right; }
  .actions { text-align: right; white-space: nowrap; }
  tr.missing td { color: var(--warning-color, #ffa600); }
`;

customElements.define("water-tracker-panel", WaterTrackerPanel);
