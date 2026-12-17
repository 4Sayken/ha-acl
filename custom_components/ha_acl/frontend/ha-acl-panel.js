// HA-ACL admin page. Plain web component, no build step.

const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]
  );

const DEFAULT_ID = "__default__";

class HaAclPanel extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._data = null;
    this._error = null;
    this._tab = "users";
    this._selected = { users: null, groups: DEFAULT_ID };
    this._busy = false;
    this._loaded = false;
  }

  set hass(hass) {
    const first = !this._hass;
    this._hass = hass;
    if (first) {
      this._load();
    }
    this._syncMenuButton();
  }

  get hass() {
    return this._hass;
  }

  set narrow(narrow) {
    this._narrow = narrow;
    this.toggleAttribute("narrow", !!narrow);
    this._syncMenuButton();
  }

  set panel(panel) {
    this._panel = panel;
  }

  connectedCallback() {
    if (!this._loaded) {
      this._render();
    }
  }

  async _load() {
    try {
      this._data = await this._hass.callWS({ type: "ha_acl/get" });
      this._error = null;
    } catch (err) {
      this._error = err?.message || String(err);
    }
    this._loaded = true;
    this._render();
  }

  async _call(message) {
    if (this._busy) return null;
    this._busy = true;
    this.shadowRoot.host.toggleAttribute("busy", true);
    try {
      const result = await this._hass.callWS(message);
      this._data = result;
      this._error = null;
      return result;
    } catch (err) {
      this._error = err?.message || String(err);
      return null;
    } finally {
      this._busy = false;
      this.shadowRoot.host.toggleAttribute("busy", false);
      this._render();
    }
  }

  _syncMenuButton() {
    const button = this.shadowRoot.querySelector("ha-menu-button");
    if (button) {
      button.hass = this._hass;
      button.narrow = this._narrow;
    }
  }

  // ---- rendering ------------------------------------------------------

  _render() {
    const root = this.shadowRoot;
    const scroller = root.querySelector(".detail");
    const scrollTop = scroller ? scroller.scrollTop : 0;
    root.innerHTML = `<style>${STYLE}</style>
      <div class="toolbar">
        ${customElements.get("ha-menu-button") ? "<ha-menu-button></ha-menu-button>" : ""}
        <div class="title">HA-ACL</div>
      </div>
      ${this._body()}`;
    this._syncMenuButton();
    const detail = root.querySelector(".detail");
    if (detail) detail.scrollTop = scrollTop;
    this._bind();
  }

  _body() {
    if (!this._loaded) {
      return `<div class="message">Loading…</div>`;
    }
    if (!this._data) {
      return `<div class="message error">Couldn't load HA-ACL: ${esc(this._error)}</div>`;
    }
    const data = this._data;
    const enforced = data.enforced || [];
    const warn =
      enforced.length < 2
        ? `<div class="banner warn">HA-ACL couldn't hook into part of Home Assistant
            (${esc(["get_panels", "lovelace/config"].filter((c) => !enforced.includes(c)).join(", "))}),
            so some blocking isn't working. Check the Home Assistant log for details.</div>`
        : "";
    const error = this._error ? `<div class="banner error">${esc(this._error)}</div>` : "";
    return `
      ${warn}${error}
      <div class="tabs">
        <button class="tab ${this._tab === "users" ? "active" : ""}" data-tab="users">Users</button>
        <button class="tab ${this._tab === "groups" ? "active" : ""}" data-tab="groups">Groups</button>
      </div>
      <div class="layout">
        <div class="list">${this._tab === "users" ? this._userList() : this._groupList()}</div>
        <div class="detail">${this._tab === "users" ? this._userDetail() : this._groupDetail()}</div>
      </div>`;
  }

  _userList() {
    const users = this._data.users;
    if (!users.length) return `<div class="empty">No users.</div>`;
    if (!this._selected.users || !users.find((u) => u.id === this._selected.users)) {
      this._selected.users = (users.find((u) => !u.is_admin) || users[0]).id;
    }
    return users
      .map((u) => {
        const groups = this._groupNames(u.groups);
        const sub = u.is_admin ? "Admin · sees everything" : groups || "No group · uses Default";
        return `<button class="row ${u.id === this._selected.users ? "selected" : ""}" data-select="${esc(u.id)}">
          <div class="name">${esc(u.name)}</div><div class="sub">${esc(sub)}</div></button>`;
      })
      .join("");
  }

  _groupList() {
    const groups = this._data.groups;
    if (
      this._selected.groups !== DEFAULT_ID &&
      !groups.find((g) => g.id === this._selected.groups)
    ) {
      this._selected.groups = DEFAULT_ID;
    }
    const rows = [
      `<button class="row ${this._selected.groups === DEFAULT_ID ? "selected" : ""}" data-select="${DEFAULT_ID}">
        <div class="name">Default</div><div class="sub">Users not in any group</div></button>`,
      ...groups.map(
        (g) => `<button class="row ${g.id === this._selected.groups ? "selected" : ""}" data-select="${esc(g.id)}">
          <div class="name">${esc(g.name)}</div>
          <div class="sub">${g.members.length} member${g.members.length === 1 ? "" : "s"}</div></button>`
      ),
    ];
    rows.push(`<div class="new-group">
      <input id="new-group-name" maxlength="60" placeholder="New group name" />
      <button class="primary" data-action="create-group">Add group</button></div>`);
    return rows.join("");
  }

  _groupNames(ids) {
    return ids
      .map((id) => this._data.groups.find((g) => g.id === id)?.name)
      .filter(Boolean)
      .join(", ");
  }

  _itemRow(item, on, { disabled = false, tag = "", reset = false } = {}) {
    const hidden = item.in_sidebar ? "" : `<span class="hint">not in sidebar</span>`;
    return `<div class="item">
      <ha-icon icon="${esc(item.icon || "mdi:view-dashboard")}"></ha-icon>
      <div class="item-text">
        <div class="name">${esc(this._title(item))}</div>
        <div class="sub">/${esc(item.key)} ${hidden}</div>
        ${tag ? `<div class="override"><span class="tag">${esc(tag)}</span>
          ${reset ? `<button class="link" data-reset="${esc(item.key)}" title="Go back to what the user's groups give">Use group setting</button>` : ""}</div>` : ""}
      </div>
      <label class="switch ${disabled ? "disabled" : ""}">
        <input type="checkbox" data-item="${esc(item.key)}" ${on ? "checked" : ""} ${disabled ? "disabled" : ""}
          aria-label="${esc(this._title(item))}" />
        <span class="slider"></span>
      </label>
    </div>`;
  }

  _title(item) {
    // Built-in pages (Energy, History...) send a translation key as their title.
    const translated = this._hass?.localize?.(`panel.${item.title}`);
    return translated || item.title;
  }

  _items(render) {
    const items = [...this._data.items].sort((a, b) =>
      this._title(a).localeCompare(this._title(b), undefined, { sensitivity: "base" })
    );
    if (!items.length) return `<div class="empty">No dashboards or pages found.</div>`;
    return `<div class="items">${items.map(render).join("")}</div>`;
  }

  _userDetail() {
    const user = this._data.users.find((u) => u.id === this._selected.users);
    if (!user) return "";
    if (user.is_admin) {
      return `<h2>${esc(user.name)}</h2>
        <p class="explain">${esc(user.name)} is an administrator, so they always see everything.
        To limit them, turn off <b>Administrator</b> for them in Settings → People.</p>
        ${this._items((item) => this._itemRow(item, true, { disabled: true }))}`;
    }
    const groups = this._groupNames(user.groups);
    const explain = groups
      ? `In ${esc(groups)}. Switches follow ${user.groups.length > 1 ? "those groups (on if any group has it on)" : "that group"}. Change a switch to override it for ${esc(user.name)} only.`
      : `Not in any group, so switches follow the <b>Default</b> (Groups tab). Change a switch to override it for ${esc(user.name)} only.`;
    return `<h2>${esc(user.name)}</h2>
      <p class="explain">${explain}</p>
      ${this._items((item) => {
        const override = Object.prototype.hasOwnProperty.call(user.overrides, item.key);
        const on = override ? user.overrides[item.key] : user.inherited[item.key];
        return this._itemRow(item, on, {
          tag: override ? "override" : "",
          reset: override,
        });
      })}`;
  }

  _groupDetail() {
    const id = this._selected.groups;
    if (id === DEFAULT_ID) {
      return `<h2>Default</h2>
        <p class="explain">Used for users who aren't in any group, and the starting point for every group.
        New dashboards and pages added later start <b>off</b> here.</p>
        ${this._items((item) => this._itemRow(item, this._data.default[item.key]))}`;
    }
    const group = this._data.groups.find((g) => g.id === id);
    if (!group) return "";
    const people = this._data.users.filter((u) => !u.is_admin);
    const members = people.length
      ? people
          .map(
            (u) => `<label class="member"><input type="checkbox" data-member="${esc(u.id)}"
              ${group.members.includes(u.id) ? "checked" : ""}/> ${esc(u.name)}</label>`
          )
          .join("")
      : `<span class="sub">No non-admin users yet.</span>`;
    return `<div class="group-head">
        <input id="group-name" maxlength="60" value="${esc(group.name)}" aria-label="Group name" />
        <button data-action="rename-group">Rename</button>
        <button class="danger" data-action="delete-group">${this._confirmDelete === group.id ? "Click again to delete" : "Delete group"}</button>
      </div>
      <h3>Members</h3>
      <div class="members">${members}</div>
      <h3>Access</h3>
      <p class="explain">Items you haven't changed here follow the Default.</p>
      ${this._items((item) => this._itemRow(item, group.effective[item.key]))}`;
  }

  // ---- events ---------------------------------------------------------

  _bind() {
    const root = this.shadowRoot;
    root.querySelectorAll("[data-tab]").forEach((el) =>
      el.addEventListener("click", () => {
        this._tab = el.dataset.tab;
        this._render();
      })
    );
    root.querySelectorAll("[data-select]").forEach((el) =>
      el.addEventListener("click", () => {
        this._confirmDelete = null;
        this._selected[this._tab] = el.dataset.select;
        this._render();
      })
    );
    root.querySelectorAll("input[data-item]").forEach((el) =>
      el.addEventListener("change", () => this._toggle(el.dataset.item, el.checked))
    );
    root.querySelectorAll("[data-reset]").forEach((el) =>
      el.addEventListener("click", () => this._toggle(el.dataset.reset, null))
    );
    root.querySelectorAll("input[data-member]").forEach((el) =>
      el.addEventListener("change", () => this._saveMembers())
    );
    root.querySelector('[data-action="create-group"]')?.addEventListener("click", () =>
      this._createGroup()
    );
    root.querySelector("#new-group-name")?.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") this._createGroup();
    });
    root.querySelector('[data-action="rename-group"]')?.addEventListener("click", () =>
      this._saveMembers()
    );
    root.querySelector('[data-action="delete-group"]')?.addEventListener("click", () =>
      this._deleteGroup()
    );
  }

  _toggle(item, allowed) {
    if (this._tab === "users") {
      this._call({ type: "ha_acl/set", scope: "user", target_id: this._selected.users, item, allowed });
    } else if (this._selected.groups === DEFAULT_ID) {
      this._call({ type: "ha_acl/set", scope: "default", item, allowed });
    } else {
      this._call({ type: "ha_acl/set", scope: "group", target_id: this._selected.groups, item, allowed });
    }
  }

  async _createGroup() {
    const input = this.shadowRoot.querySelector("#new-group-name");
    const name = input?.value.trim();
    if (!name) {
      input?.focus();
      return;
    }
    const result = await this._call({ type: "ha_acl/save_group", name, members: [] });
    if (result?.group_id) {
      this._selected.groups = result.group_id;
      this._render();
    }
  }

  _saveMembers() {
    const root = this.shadowRoot;
    const group = this._data.groups.find((g) => g.id === this._selected.groups);
    if (!group) return;
    const name = root.querySelector("#group-name")?.value.trim() || group.name;
    const members = [...root.querySelectorAll("input[data-member]")]
      .filter((el) => el.checked)
      .map((el) => el.dataset.member);
    this._call({ type: "ha_acl/save_group", group_id: group.id, name, members });
  }

  _deleteGroup() {
    const group = this._data.groups.find((g) => g.id === this._selected.groups);
    if (!group) return;
    if (this._confirmDelete !== group.id) {
      // Ask for a second click instead of a pop-up (pop-ups don't work in every app).
      this._confirmDelete = group.id;
      this._render();
      return;
    }
    this._confirmDelete = null;
    this._selected.groups = DEFAULT_ID;
    this._call({ type: "ha_acl/delete_group", group_id: group.id });
  }
}

const STYLE = `
  :host {
    display: flex; flex-direction: column; height: 100%;
    background: var(--primary-background-color); color: var(--primary-text-color);
    font-family: var(--ha-font-family-body, Roboto, sans-serif);
  }
  :host([busy]) .items { opacity: .6; pointer-events: none; }
  .toolbar {
    display: flex; align-items: center; height: var(--header-height, 56px); padding: 0 12px;
    background: var(--app-header-background-color, var(--primary-color));
    color: var(--app-header-text-color, white); box-sizing: border-box;
    border-bottom: var(--app-header-border-bottom, none); flex: none;
  }
  .title { font-size: 20px; margin-left: 12px; }
  .banner { margin: 12px 16px 0; padding: 10px 14px; border-radius: 8px; }
  .warn { background: rgba(255, 152, 0, .15); border-left: 4px solid var(--warning-color, #ff9800); }
  .error { background: rgba(244, 67, 54, .12); border-left: 4px solid var(--error-color, #f44336); }
  .message { padding: 24px; }
  .tabs { display: flex; gap: 4px; padding: 12px 16px 0; flex: none; }
  .tab {
    border: none; background: none; color: var(--secondary-text-color); font: inherit;
    font-size: 15px; padding: 8px 16px; border-bottom: 2px solid transparent; cursor: pointer;
  }
  .tab.active { color: var(--primary-color); border-bottom-color: var(--primary-color); }
  .layout { display: flex; flex: 1; min-height: 0; gap: 16px; padding: 12px 16px 16px; }
  .list {
    width: 260px; flex: none; overflow-y: auto; background: var(--card-background-color);
    border-radius: var(--ha-card-border-radius, 12px); padding: 6px;
    border: 1px solid var(--divider-color);
  }
  .detail {
    flex: 1; overflow-y: auto; background: var(--card-background-color); padding: 8px 20px 20px;
    border-radius: var(--ha-card-border-radius, 12px); border: 1px solid var(--divider-color);
  }
  :host([narrow]) .layout { flex-direction: column; overflow-y: auto; }
  :host([narrow]) .list { width: auto; max-height: 220px; }
  :host([narrow]) .detail { overflow: visible; }
  .row {
    display: block; width: 100%; text-align: left; border: none; background: none; font: inherit;
    color: inherit; padding: 10px 12px; border-radius: 8px; cursor: pointer;
  }
  .row:hover { background: var(--secondary-background-color); }
  .row.selected { background: rgba(var(--rgb-primary-color, 3, 169, 244), .15); }
  .name { font-weight: 500; }
  .sub, .hint { font-size: 12px; color: var(--secondary-text-color); }
  .hint { font-style: italic; margin-left: 4px; }
  h2 { font-weight: 400; margin: 12px 0 4px; }
  h3 { font-weight: 500; font-size: 15px; margin: 20px 0 6px; }
  .explain { color: var(--secondary-text-color); margin: 4px 0 12px; line-height: 1.4; }
  .items { display: flex; flex-direction: column; }
  .item {
    display: flex; align-items: center; gap: 12px; padding: 10px 0;
    border-bottom: 1px solid var(--divider-color);
  }
  .item:last-child { border-bottom: none; }
  .item ha-icon { color: var(--secondary-text-color); flex: none; }
  .item-text { flex: 1; min-width: 0; }
  .item-text .name, .item-text .sub { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .override { display: flex; align-items: center; gap: 6px; margin-top: 4px; }
  .tag {
    font-size: 11px; padding: 2px 8px; border-radius: 10px; text-transform: uppercase;
    background: rgba(var(--rgb-primary-color, 3, 169, 244), .15); color: var(--primary-color);
  }
  .link {
    border: none; background: none; color: var(--primary-color); cursor: pointer; font: inherit;
    font-size: 13px; padding: 4px;
  }
  .switch { position: relative; width: 40px; height: 22px; flex: none; cursor: pointer; }
  .switch input { opacity: 0; width: 0; height: 0; position: absolute; }
  .slider {
    position: absolute; inset: 0; border-radius: 11px;
    background: var(--switch-unchecked-track-color, #9e9e9e); transition: background .15s;
  }
  .slider::before {
    content: ""; position: absolute; width: 18px; height: 18px; left: 2px; top: 2px;
    border-radius: 50%; background: white; transition: transform .15s;
    box-shadow: 0 1px 2px rgba(0, 0, 0, .3);
  }
  .switch input:checked + .slider { background: var(--switch-checked-track-color, var(--primary-color)); }
  .switch input:checked + .slider::before { transform: translateX(18px); }
  .switch input:focus-visible + .slider { outline: 2px solid var(--primary-color); outline-offset: 2px; }
  .switch.disabled { opacity: .5; cursor: default; }
  .members { display: flex; flex-wrap: wrap; gap: 8px 20px; }
  .member { display: flex; align-items: center; gap: 6px; cursor: pointer; }
  .group-head { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-top: 12px; }
  input:not([type]), #group-name, #new-group-name {
    font: inherit; padding: 8px 10px; border-radius: 6px; min-width: 0;
    border: 1px solid var(--divider-color); background: var(--primary-background-color);
    color: var(--primary-text-color);
  }
  #group-name { flex: 1 1 100%; font-size: 18px; }
  .new-group { display: flex; gap: 6px; padding: 8px 6px 4px; border-top: 1px solid var(--divider-color); margin-top: 6px; }
  .new-group input { flex: 1; }
  button:not(.row):not(.tab):not(.link) {
    font: inherit; padding: 8px 14px; border-radius: 6px; cursor: pointer;
    border: 1px solid var(--divider-color); background: var(--secondary-background-color);
    color: var(--primary-text-color);
  }
  button.primary:not(.row):not(.tab):not(.link) { background: var(--primary-color); color: var(--text-primary-color, white); border-color: transparent; }
  button.danger:not(.row):not(.tab):not(.link) { color: var(--error-color, #f44336); }
  .empty { padding: 16px; color: var(--secondary-text-color); }
`;

if (!customElements.get("ha-acl-panel")) {
  customElements.define("ha-acl-panel", HaAclPanel);
}
