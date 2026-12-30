// The comment panels of the preview and both editors: what they share, added to Trazo.
(function () {
  "use strict";
  const { el } = Trazo;
  const commentStates = { open: "Open", review: "To check", done: "Resolved" };
  // Deleting comments in the comment panels of the preview and both editors:
  // a trash button in a card shown in full, a selection mode for the Resolved
  // list (its bar and ticks), and a warning first, since a deletion has no
  // undo. `redraw` redraws the panel; `purge(body, message)` sends the
  // deletion and resolves truthy once it is saved. The panel calls `sync`
  // before drawing. What it adds stops its clicks, so the clickable row under
  // it ignores them.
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
  // The buttons of a comment card in an editor, one action per intent: Edit while
  // open, Reply once the agent answered, Resolve for both, Reopen when resolved.
  // The editor makes each `button(label, onclick, class, title)`, the `spacer`
  // and the `trash` in its own look; `change(status, message)` saves a new state.
  function commentActions(status, { button, spacer, trash, edit, reply, change }) {
    const resolve = (cls, title) => button("✓ Resolve", () => change("done", "Comment resolved"), cls, title);
    if (status === "open") {
      return [button("Edit", edit, "ghost"), spacer, resolve("", "You handled it; it leaves the agent's list"), trash];
    }
    if (status === "review") {
      return [button("Reply", reply, "ghost", "Ask the agent for more; reopens the comment"), spacer,
        resolve("primary", "The agent's change is fine"), trash];
    }
    return [button("Reopen", () => change("open", "Comment reopened for the agent"), "ghost", "Send it back to the agent"),
      spacer, trash];
  }
  // A click on a comment card itself, not on one of its controls and not the
  // end of a text selection inside it: one that may fold the card.
  function plainClick(e) {
    const sel = getSelection();
    return !e.target.closest("a, button, input, textarea") && (sel.isCollapsed || !e.currentTarget.contains(sel.anchorNode));
  }
  Object.assign(Trazo, { commentStates, commentDeletion, commentActions, plainClick });
})();
