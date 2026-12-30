// Table editor: the save state, short notices (flash) and the banner above the
// table, with what a save says about other programs' writes (trazo.source_publish).
// editor.js calls TableEditor.messages(h, unsaved) with its element builder and
// a function that tells if an edit is not saved yet.
(function () {
  "use strict";
  const T = (window.TableEditor = window.TableEditor || {});
  T.messages = function (h, unsaved) {
    const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
    function setSave(text, error) {
      const el = $("#te-save");
      el.textContent = text;
      el.classList.toggle("err", !!error);
      $("#te-ftext").textContent = text.startsWith("Saved") ? "Saved automatically · ⌘Z undoes" : text;
      $("#te-fdot").className = "te-dot" + (error ? " err" : unsaved() ? " warn" : "");
    }
    let flashTimer = null;
    // A short notice; with `action` ({label, run}) it stays longer and offers
    // a button (Undo after a comment change). Hovering keeps it open.
    function flash(text, action) {
      let el = $(".te-flash");
      if (!el) {
        el = h("div", { class: "te-flash", role: "status" });
        el.addEventListener("mouseenter", () => clearTimeout(flashTimer));
        el.addEventListener("mouseleave", () => { flashTimer = setTimeout(() => el.remove(), 2600); });
        document.body.append(el);
      }
      el.textContent = text;
      if (action) el.append(h("button", { type: "button", text: action.label,
        onclick: () => { clearTimeout(flashTimer); el.remove(); action.run(); } }));
      clearTimeout(flashTimer);
      flashTimer = setTimeout(() => el.remove(), action ? 6000 : 2600);
    }
    function banner(content, kind, actions) {
      const el = $("#te-banner");
      el.replaceChildren();
      if (!content) { el.hidden = true; return; }
      el.className = "te-banner" + (kind ? " " + kind : "");
      el.append(h("div", { class: "te-grow" }, content), ...(actions || []),
        h("button", { type: "button", class: "te-icon", "aria-label": "Dismiss", text: "✕", onclick: () => banner(null) }));
      el.hidden = false;
    }
    // The text fields in the save under way, in the last save that failed, and all
    // those whose text was refused and not saved since.
    let sent = [], lost = [];
    const refused = new Set();
    function sending(ops, { typed, shared }) {
      sent = typed ? ops.map((op) => (shared ? "shared:" : "") + op.path) : [];
      setSave("Saving…");
    }
    function notSaved(content) {
      lost = sent;
      banner(content, "err unsaved");
    }
    // The issues of a refused save: beside the field each one names, else in the banner.
    function clearFieldErrors() {
      $$(".te-fielderr").forEach((e) => e.remove());
      $$(".te-in.bad").forEach((e) => e.classList.remove("bad"));
    }
    function showIssues(issues, message) {
      if (!refused.size) clearFieldErrors();
      sent.forEach((path) => refused.add(path));
      const rest = [], rows = new Set();
      for (const it of issues) {
        const field = it.id && $$("[data-ids]").find((el) => el.dataset.ids.split(" ").includes(it.id));
        if (field) {
          field.classList.add("bad");
          const row = field.closest(".te-row") || field.parentElement;
          if (!rows.has(row)) row.querySelectorAll(".te-fielderr").forEach((e) => e.remove());  // of an earlier save
          rows.add(row);
          row.append(h("div", { class: "te-fielderr", text: it.message }));
        } else rest.push(it);
      }
      if (rest.length || !issues.length) {
        notSaved(h("div", null, h("b", { text: message || "Not saved" }),
          rest.length ? h("ul", null, rest.map((it) => h("li", { text: it.message }))) : null));
      }
    }
    // After a save: the notice of a failed one goes when the author made this edit after
    // reading it, or when this edit is of the same text fields. The errors beside the
    // fields stay until those fields are saved or drawn again. `warning` is trouble
    // after the file was written.
    function saved(data, noticeAtEdit, file) {
      sent.forEach((path) => refused.delete(path));
      if (!$(".te-in.bad")) refused.clear();
      if (!refused.size) clearFieldErrors();
      setSave(refused.size ? "Not saved: fix the errors" : `Saved · ${file}`, refused.size > 0);
      const el = $("#te-banner"), again = el.matches(".unsaved") && lost.length && lost.every((path) => sent.includes(path));
      if ((again || el.firstChild === noticeAtEdit) && !el.matches(".err:not(.unsaved)")) banner(null);
      if (data.warning) banner(data.warning, "err");
    }
    // A 409. `kept`: another program wrote the file during the save, and these copies hold the edits.
    function conflict(data, reload) {
      if ($("#te-banner.conflict:not([hidden])")) return;
      const kept = data.kept ? ` A copy of them is at ${data.kept.join(", ")}.` : "";
      banner(`This table changed on disk since it was loaded (another edit or an agent). Your last edits are not saved.${kept}`, "err conflict",
        [h("button", { type: "button", class: "pv-btn sm", text: "Reload (lose my edits)", onclick: reload })]);
    }
    // A refused reply: one that names copies of what was not written (`kept`) stays as a banner.
    function failed(data, fallback) {
      if (data.kept) banner(data.error, "err");
      else flash(data.error || fallback);
    }
    function undone(data) {
      banner(data.warning, "err");
      flash(data.undone.replace(/^undone: /, "Undone: ").replace(/; next undo: .*$/, ""));
    }
    return { setSave, sending, showIssues, flash, banner, notSaved, saved, conflict, failed, undone };
  };
})();
