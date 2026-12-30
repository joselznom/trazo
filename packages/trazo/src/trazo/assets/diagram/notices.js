/* Diagram editor: the short notice (Trazo.toast with an icon) and the banner above the canvas,
 * with what a save says about other programs' writes (trazo.source_publish).
 * editor.js calls DiagramNotices(h) with its element builder. */
(function () {
  "use strict";
  window.DiagramNotices = function (h) {
    const $ = (sel) => document.querySelector(sel);
    const toast = (text, icon = "check", action = null) => Trazo.toast([Icons.node(icon, 15), text], action);

    function showBanner(message, lines, buttons = []) {
      const b = $("#banner");
      b.replaceChildren(Icons.node("error", 18),
        h("div", {}, h("div", { class: "msg" }, message),
          lines.length ? h("ul", {}, lines.map((l) => h("li", {}, l))) : null,
          h("div", { class: "buttons" }, ...buttons,
            h("button", { type: "button", class: "btn small ghost", onclick: () => { b.hidden = true; } }, "Dismiss"))));
      for (const btn of b.querySelectorAll(".buttons button:not(.btn)")) btn.className = "btn small";
      b.hidden = false;
    }
    // After a save: `warning` is trouble after the file was written; true when shown.
    function warned(data) {
      if (data.warning) showBanner(data.warning, []);
      return !!data.warning;
    }

    // `file` changed on disk while the page has edits; `actions` are the editor's
    // keepMine, loadTheirs and downloadMine. A 409's `kept`: another program wrote
    // the file during the save, and a copy holds this page's version.
    function conflict(file, state, actions) {
      showBanner(
        `${file} changed on disk while this page also has edits. `
        + "Nothing was overwritten.", [
          "Keep mine writes this page over the file, using the hash that is on disk now.",
          "Load theirs discards the unsaved edits in this page and reloads the file.",
          ...(state && state.kept ? [`This page's version is also kept at ${state.kept.join(", ")}.`] : []),
        ], [
          h("button", { type: "button", class: "btn small primary", onclick: actions.keepMine }, "Keep mine"),
          h("button", { type: "button", onclick: actions.loadTheirs }, "Load theirs"),
          h("button", { type: "button", onclick: actions.downloadMine }, "Download my version"),
        ]);
    }
    // The page could not read the diagram's inputs again (`issues` say why). While a save is
    // `conflicted` the banner on screen stays: only it has the choices and where this page's
    // version was kept.
    function staleInputs(issues, conflicted) {
      if (conflicted && !$("#banner").hidden) return;
      showBanner("Scientific inputs could not be refreshed; showing the last usable drawing.",
        (issues || []).map((item) => item.message));
    }
    return { toast, showBanner, warned, conflict, staleInputs };
  };
})();
