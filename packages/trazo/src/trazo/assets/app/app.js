// Shared workspace services. No build step or external browser dependencies.
(function () {
  "use strict";
  if (window.Trazo) return;
  // A page change fades into the new page's first frame. On a loaded machine Chrome can show that
  // frame while app.css still hides the body; skip that fade rather than fade into a blank page.
  addEventListener("pagereveal", (e) => {
    const shown = document.body && getComputedStyle(document.body).visibility === "visible";
    if (!e.viewTransition || shown) return;
    e.viewTransition.ready.catch(() => {});
    e.viewTransition.skipTransition();
  });
  const KEY = "trazo-preview";
  const modes = ["auto", "light", "dark"];
  const palettes = [
    { id: "coral", name: "Ink & coral", colors: ["#e3e8f0", "#17233b", "#d14a22"] },
    { id: "classic", name: "Classic", colors: ["#e4e7ec", "#1f2430", "#2a58c8"] },
    { id: "paper", name: "Paper", colors: ["#e8e4db", "#26231f", "#0f6e66"] },
    { id: "indigo", name: "Indigo", colors: ["#dcdcec", "#1d1c36", "#4f46e5"] },
    { id: "polar", name: "Polar", colors: ["#d6e0e8", "#0f2533", "#0e7490"] },
  ];
  function readPrefs(fallback = {}) {
    try {
      const value = JSON.parse(localStorage.getItem(KEY) || "{}");
      return value && typeof value === "object" && !Array.isArray(value) ? value : {};
    } catch (e) { return fallback; }
  }
  let memory = readPrefs();
  function theme() {
    return { mode: modes.includes(memory.theme) ? memory.theme : "auto",
      palette: palettes.some(p => p.id === memory.palette) ? memory.palette : "coral" };
  }
  function applyTheme() {
    const root = document.documentElement, chosen = theme();
    for (const [key, value, fallback] of [["theme", chosen.mode, "auto"], ["palette", chosen.palette, "coral"]]) {
      if (value === fallback) root.removeAttribute("data-" + key); else root.setAttribute("data-" + key, value);
    }
    window.dispatchEvent(new Event("trazo-theme"));
  }
  function savePrefs(extra) {
    memory = { ...readPrefs(memory), ...extra };
    try { localStorage.setItem(KEY, JSON.stringify(memory)); } catch (e) { /* private storage */ }
    applyTheme();
    return memory;
  }
  window.addEventListener("storage", e => {
    if (e.key === KEY || e.key === null) { memory = readPrefs(memory); applyTheme(); }
  });
  applyTheme();

  // Page changes use the browser's own cross-document view transition (see
  // app.css) and reloads keep the old page painted until the new one is
  // ready. The shell marker in app.css also guards browsers without native
  // render blocking. reveal() is only for switching views inside a shown page.
  const reducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  let reloadPending = false;
  function reveal(element) {
    for (const animation of element.getAnimations()) animation.cancel();
    if (!reducedMotion()) element.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 180, easing: "ease-out" });
  }
  window.addEventListener("pageshow", () => { reloadPending = false; });
  function reload() {
    if (reloadPending) return false;
    reloadPending = true;
    location.reload();
    return true;
  }

  // Writes answered so far: a status asked for before the last of them may
  // not know of it yet (its `building`), so a page does not show that build.
  let writes = 0;
  async function api(url, body, method) {
    const verb = method || (body === undefined ? "GET" : "POST");
    const response = await fetch(url, { method: verb,
      cache: "no-store", headers: body === undefined ? {} : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body) });
    let ok = response.ok;
    const data = await response.json().catch(() => { ok = false; return { error: `HTTP ${response.status}` }; });
    if (verb !== "GET") { writes++; pollSoon(); }  // a save starts a build: learn of it now, not at the next poll
    return { ok, status: response.status, data };
  }

  // One request at a time. Between workspace scans a preview page asks for document
  // state, and the server holds that request until the state changes or the next scan
  // is due (trazo.preview_status); catalogs and input fingerprints keep their one-second
  // cadence. Document names colliding with status metadata use workspace only.
  let listener = null, held = false;
  let timer = null, polling = false, again = false, latest = null, workspaceAt = 0, digest = "", leaving = false;
  // Leaving the page aborts the held request: that is no lost server.
  addEventListener("pagehide", () => { leaving = true; });
  addEventListener("pageshow", () => { leaving = false; });
  function pollSoon() {
    if (polling) { again = true; return; }  // that answer may predate the request
    if (!listener) return;
    clearTimeout(timer);
    timer = setTimeout(poll, 0);
  }
  const tell = (status, error) => listener(status, error).catch(() => {});
  async function poll() {
    if (polling || !listener) return;
    clearTimeout(timer);
    polling = true;
    const fast = held
      && !["comments", "docx", "synced", "building", "digest", "server"].some(name => Object.hasOwn(latest?.documents || {}, name));
    let failed = false;
    const asked = writes;
    try {
      const due = workspaceAt + 1000 - performance.now();
      const workspace = !fast || !latest || due <= 0;
      const result = await api(workspace ? "/__workspace"
        : `/__status?since=${encodeURIComponent(digest)}&wait=${Math.ceil(due) / 1000}`);
      if (!result.ok) throw new Error(result.data.error || "Workspace unavailable");
      if (workspace) {
        latest = { ...result.data, writes: asked };
        workspaceAt = performance.now();
      } else {
        digest = result.data.digest;
        latest = { ...latest,
          documents: Object.fromEntries(Object.keys(latest.documents).map(name => [name, result.data[name]])),
          comments: result.data.comments, docx: result.data.docx, building: result.data.building, writes: asked };
      }
      await tell(latest, null);
    } catch (error) {
      failed = true;
      if (!leaving) await tell(null, error);
    } finally {
      polling = false;
      // The server paces held requests; only a failed one waits. A page without them
      // learns of the build of a file written from it within a tenth of a second.
      const wait = again ? 0 : document.hidden ? 5000 : fast ? (failed ? 250 : 0) : latest?.building ? 100 : 1000;
      again = false;
      timer = setTimeout(poll, wait);
    }
  }
  function watch(fn, { preview = false } = {}) {
    listener = fn;
    held = preview;
    pollSoon();
  }
  document.addEventListener("visibilitychange", () => { if (!document.hidden) poll(); });

  function el(tag, attrs, ...children) {
    const node = document.createElement(tag);
    for (const [key, value] of Object.entries(attrs || {})) {
      if (value == null || value === false) continue;
      if (key === "text") node.textContent = value;
      else if (key === "dataset" || (key === "style" && typeof value === "object")) Object.assign(node[key], value);
      else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
      else node.setAttribute(key, value === true ? "" : value);
    }
    for (const child of children.flat()) if (child != null && child !== false) node.append(child);
    return node;
  }

  // A short notice; with `action` ({label, run}) it stays longer and offers
  // a button (Undo after a comment change). Hovering keeps it open.
  const notice = el("div", { class: "pk-toast", role: "status" });
  let noticeTimer = null;
  function closeNotice() { clearTimeout(noticeTimer); notice.remove(); }
  function closeNoticeIn(ms) { clearTimeout(noticeTimer); noticeTimer = setTimeout(closeNotice, ms); }
  notice.addEventListener("mouseenter", () => clearTimeout(noticeTimer));
  notice.addEventListener("mouseleave", () => closeNoticeIn(2400));
  function toast(content, action) {
    notice.replaceChildren(...[content].flat());
    if (action) notice.append(el("button", { type: "button", text: action.label, onclick: () => { closeNotice(); action.run(); } }));
    if (!notice.isConnected) document.body.append(notice);
    closeNoticeIn(action ? 6000 : 2400);
  }

  // The keys of an open menu: arrows, Home and End move the focus between `items()`;
  // Escape calls `leave`, which closes the menu and gives the focus back.
  function menuKeys(menu, items, leave) {
    menu.addEventListener("keydown", e => {
      const list = items(), index = list.indexOf(document.activeElement), step = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (step) { e.preventDefault(); list[(index + step + list.length) % list.length].focus(); }
      else if (e.key === "Home" || e.key === "End") { e.preventDefault(); list.at(e.key === "Home" ? 0 : -1).focus(); }
      else if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); leave(); }
    });
  }
  function themeMenu(button, existing) {
    const menu = existing || el("div", { class: "pv-theme-menu", role: "menu", "aria-label": "Theme", hidden: true });
    if (!existing) document.body.append(menu);
    button.setAttribute("aria-haspopup", "menu");
    button.setAttribute("aria-expanded", "false");
    const make = (key, value, label, colors) => el("button", { type: "button", class: "pv-tm-item", role: "menuitemradio", ["data-" + key]: value },
      el("span", { class: "pv-tm-check", "aria-hidden": "true" }), el("span", { text: label }),
      colors ? el("span", { class: "pv-tm-swatch", "aria-hidden": "true", style: `background:linear-gradient(90deg,${colors[0]} 0 34%,${colors[1]} 34% 67%,${colors[2]} 67%)` }) : null);
    menu.replaceChildren(el("div", { class: "pv-tm-head", text: "Mode" }),
      ...modes.map(mode => make("theme", mode, mode === "auto" ? "Auto (system)" : mode === "dark" ? "Dark" : "Light")),
      el("div", { class: "pv-tm-head", text: "Theme" }), ...palettes.map(p => make("palette", p.id, p.name, p.colors)));
    const items = [...menu.querySelectorAll("button")];
    function update() {
      const chosen = theme(), name = palettes.find(p => p.id === chosen.palette).name;
      button.title = `Theme: ${name}, ${chosen.mode}`;
      button.setAttribute("aria-label", button.title);
      for (const item of items) item.setAttribute("aria-checked", String(item.dataset.theme ? item.dataset.theme === chosen.mode : item.dataset.palette === chosen.palette));
    }
    function close(focus) { menu.hidden = true; button.setAttribute("aria-expanded", "false"); if (focus) button.focus(); }
    function open() {
      menu.hidden = false; button.setAttribute("aria-expanded", "true");
      const rect = button.getBoundingClientRect();
      menu.style.left = `${Math.max(8, Math.min(rect.right - menu.offsetWidth, innerWidth - menu.offsetWidth - 8))}px`;
      menu.style.top = `${rect.bottom + 6}px`;
      (items.find(item => item.getAttribute("aria-checked") === "true") || items[0]).focus();
    }
    button.addEventListener("click", () => menu.hidden ? open() : close());
    button.addEventListener("keydown", e => { if (e.key === "ArrowDown") { e.preventDefault(); open(); } });
    menu.addEventListener("click", e => {
      const item = e.target.closest(".pv-tm-item");
      if (item) savePrefs(item.dataset.theme ? { theme: item.dataset.theme } : { palette: item.dataset.palette });
    });
    menuKeys(menu, () => items, () => close(true));
    document.addEventListener("click", e => { if (!menu.contains(e.target) && !button.contains(e.target)) close(); });
    window.addEventListener("trazo-theme", update);
    update();
  }

  function safeReturn(value) {
    if (!value || !value.startsWith("/") || value.startsWith("//")) return null;
    try { const url = new URL(value, location.origin); return url.origin === location.origin ? url.pathname + url.search + url.hash : null; }
    catch (e) { return null; }
  }
  const returnUrl = safeReturn(new URLSearchParams(location.search).get("return"));
  function editorLink(path, name, from = location.pathname + location.search + location.hash) {
    return `${path}?return=${encodeURIComponent(safeReturn(from) || "/")}#${encodeURIComponent(name)}`;
  }
  // The theme button: the page's own, or a new one appended to `host`.
  function mountTheme(host, options = {}) {
    const themeButton = options.themeButton || el("button", { type: "button", class: "pk-button pk-theme", text: "◐" });
    if (!options.themeButton) host.append(themeButton);
    themeMenu(themeButton, options.themeMenu);
  }
  const review = {
    load: (scope, name) => api(`/__review?scope=${scope}${name == null ? "" : "&name=" + encodeURIComponent(name)}`),
    change: (scope, body) => api("/__review", { ...body, scope }),
  };
  const commentStates = { open: "Open", review: "To check", done: "Resolved" };
  // Deleting comments: a trash button in a card shown in full, a selection mode
  // for the Resolved list (its bar and ticks), and a warning first, since a
  // deletion has no undo. `redraw` redraws the panel; `purge(body, message)`
  // sends the deletion and resolves truthy once it is saved. The panel calls
  // `sync` before drawing. What it adds stops its clicks, so the clickable row
  // under it ignores them.
  function commentDeletion(redraw, purge) {
    const ticked = new Set();
    let picking = false;  // the Resolved list is in selection mode
    let resolved = null;  // the ids of the Resolved list while it is shown and not empty, else null
    let asking = null;  // {ids, at}: `at` is the card's id or "bar"
    const ask = (ids, at) => { asking = { ids, at }; redraw(); };
    const quiet = (node) => { node.addEventListener("click", (e) => e.stopPropagation()); return node; };
    const cancel = () => { asking = null; redraw(); };
    const unpick = () => { picking = false; ticked.clear(); };
    // The ticks changed: a warning from the bar named other comments.
    const changed = () => { if (asking && asking.at === "bar") asking = null; redraw(); };
    const toggle = (id, on) => { ticked[on ? "add" : "delete"](id); changed(); };
    // The warning about the deletion asked at `at`, or null. Cancel takes the
    // focus unless the reader is elsewhere; Escape cancels.
    function box(at) {
      if (!asking || asking.at !== at) return null;
      // The bar sends ids, which the server takes only when all are still resolved.
      const { ids } = asking, n = ids.length, body = at === "bar" ? { op: "purge", ids } : { op: "purge", id: ids[0] };
      const no = el("button", { type: "button", class: "pv-btn sm", text: "Cancel", onclick: cancel });
      const node = el("div", { class: "pk-confirm", role: "alertdialog", "aria-label": "Delete comments" },
        el("b", { text: n === 1 ? "Delete this comment?" : `Delete ${n} comments?` }),
        "Deleted comments are gone for good: Undo can't bring them back.",
        el("div", { class: "pk-confirm-acts" }, no, el("button", { type: "button", class: "pv-btn sm pk-danger", text: "Delete",
          onclick: async () => {
            asking = null;
            if (await purge(body, `${n} comment${n === 1 ? "" : "s"} deleted`) && at === "bar") { unpick(); redraw(); }
          } })));
      node.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.preventDefault(); e.stopPropagation(); cancel(); } });
      requestAnimationFrame(() => {
        const a = document.activeElement;
        if (node.isConnected && (!a || a === document.body)) no.focus();
      });
      return quiet(node);
    }
    const button = (text, onclick, cls, disabled) => el("button", { type: "button", class: `pv-btn sm ${cls}`, text, onclick, disabled });
    // The comment's tick in selection mode, else null.
    const tick = (id) => (picking ? quiet(el("input", { type: "checkbox", class: "pk-check", "aria-label": "Select for deletion",
      checked: ticked.has(id), onchange: (e) => toggle(id, e.target.checked) })) : null);
    // The Resolved list's bar while that list is shown and not empty, else
    // null: a Select button beside the filter, or in selection mode the
    // whole bar, in place of the filter.
    function bar() {
      if (!resolved) return null;
      if (!picking) return button("Select", () => { picking = true; redraw(); }, "ghost");
      const n = ticked.size, done = resolved;
      const all = quiet(el("input", { type: "checkbox", class: "pk-check", checked: n > 0 && n === done.length,
        onchange: (e) => {
          ticked.clear();
          if (e.target.checked) for (const id of done) ticked.add(id);
          changed();
        } }));
      all.indeterminate = n > 0 && n < done.length;
      return el("div", { class: "pk-bar", role: "toolbar", "aria-label": "Delete resolved comments" },
        el("label", { class: "pk-all" }, all, "All"), el("span", { class: "pk-count", text: `${n} selected` }),
        button("Cancel", () => { unpick(); cancel(); }, "ghost"),
        button(n ? `Delete ${n}` : "Delete", () => ask([...ticked], "bar"), "pk-danger", n === 0));
    }
    return {
      box,
      picking: () => picking,
      // Keep only ticks on `done` and a warning about `shown` (comment ids);
      // `onResolved` says the panel shows the Resolved list. Selection mode
      // ends when it shows another list or the resolved one is empty.
      sync(done, shown, onResolved) {
        resolved = onResolved && done.length ? done : null;
        if (!resolved) unpick();
        for (const id of ticked) if (!done.includes(id)) ticked.delete(id);
        if (asking && !asking.ids.every((id) => shown.includes(id))) asking = null;
      },
      ticked: (id) => ticked.has(id),
      // A resolved comment in one line, a card of class `cls`: its first line and
      // its `place`. The click shows it in full (`show`), or ticks it in selection mode.
      row(c, cls, place, show) {
        return el("div", { class: `${cls} done compact pk-row${ticked.has(c.id) ? " selected" : ""}`, "data-id": c.id,
          title: picking ? "Click to select it" : `${c.resolved ? `Resolved ${c.resolved}. ` : ""}Click to show the thread`,
          onclick: () => (picking ? toggle(c.id, !ticked.has(c.id)) : show()) },
        tick(c.id), el("span", { class: "pk-row-ok", "aria-hidden": "true", text: "✓" }),
        el("span", { class: "pk-row-text", text: c.comment.split("\n")[0] }), el("span", { class: "pk-row-place", text: place }));
      },
      tick,
      // The comment's trash button, in the panel's class, with `icon` (markup or a node).
      trash(id, cls, icon) {
        const node = el("button", { type: "button", "data-op": "delete", class: `${cls} pk-del`, "aria-label": "Delete comment", title: "Delete",
          onclick: (e) => { e.stopPropagation(); ask([id], id); } });
        if (typeof icon === "string") node.innerHTML = icon; else node.append(icon);
        return node;
      },
      bar,
      // An editor's filter bar (class `cls`): its `filter`, `extra` (an Undo
      // button) and the bar above, then the warning about the ticked comments.
      head(cls, filter, extra) {
        const pick = bar();
        return el("div", { class: cls }, picking ? pick
          : [filter, extra || pick ? el("span", { class: "pk-bar-end" }, extra, pick) : null], box("bar"));
      },
    };
  }
  // A click on a comment card itself, not on one of its controls and not the
  // end of a text selection inside it: one that may fold the card.
  function plainClick(e) {
    const sel = getSelection();
    return !e.target.closest("a, button, input, textarea") && (!sel || sel.isCollapsed || !e.currentTarget.contains(sel.anchorNode));
  }
  window.Trazo = { api, watch, el, toast, commentStates, commentDeletion, plainClick, readPrefs, savePrefs, menuKeys, mountTheme, editorLink, returnUrl, review, reveal, reload, reloading: () => reloadPending, writes: () => writes };
})();
