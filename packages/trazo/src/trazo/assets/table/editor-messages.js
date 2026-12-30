// Table editor: the save state, short notices (flash) and the banner above the
// table, with what a save says about other programs' writes (trazo.source_publish).
// editor.js calls TableEditor.messages(h, unsaved) with its element builder and
// a function that tells if an edit is not saved yet.
(function () {
  "use strict";
  const T = (window.TableEditor = window.TableEditor || {});
  T.messages = function (h, unsaved) {
    const $ = (s) => document.querySelector(s);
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
    const notSaved = (content) => banner(content, "err unsaved");
    // After a save: `warning` is trouble after the file was written.
    function saved(data, noticeAtEdit) {
      const el = $("#te-banner");
      if (el.firstChild === noticeAtEdit && !el.matches(".err:not(.unsaved)")) banner(null);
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
    return { setSave, flash, banner, notSaved, saved, conflict, failed, undone };
  };
})();
