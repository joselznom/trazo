/* Diagram editor: the choice between two versions when the file changed on
 * disk while the page has edits. Both choices count as a save in progress, so
 * the page stays on this diagram until the answer arrives. editor.js calls
 * DiagramConflict with its state and helpers. */
(function () {
  "use strict";
  window.DiagramConflict = function ({ S, h, api, fileUrl, folder, reason, issueLines, conflict, showBanner, toast, written,
    finishTextEdit, applyDiskVersion, scheduleAutosave }) {
    function downloadMine() {
      const blob = new Blob([JSON.stringify(S.diagram, null, 2) + "\n"], { type: "application/json" });
      const a = h("a", { href: URL.createObjectURL(blob), download: `${S.name}.mine.json` });
      document.body.append(a);
      a.click();
      a.remove();
    }

    function showConflict(found = S.conflict) {
      S.conflict = found;
      conflict(`${folder}/${S.name}.json`, S.conflict, { keepMine, loadTheirs, downloadMine });
    }

    async function request(method, body) {
      S.saving = true;
      const res = await api(method, fileUrl(), body);
      S.saving = false;
      return res;
    }

    /* Take the text of an inspector field or of the text editor into the diagram. */
    function finishTyping() {
      const { activeElement } = document;
      if (activeElement instanceof HTMLElement && activeElement.closest("#inspector")) activeElement.blur();
      finishTextEdit(true);
    }

    async function keepMine() {
      const sha = S.conflict && S.conflict.sha256;
      if (!sha || !S.diagram || S.saving) return;
      finishTyping();
      const json = JSON.stringify(S.diagram);
      const res = await request("POST", {
        diagram: JSON.parse(json), base_sha256: sha, autosave: false, client: S.clientId, label: "keep mine" });
      if (res.status === 200) {
        toast("Kept your version");
        written(res.data, json);
        scheduleAutosave();
      } else if (res.status === 409) {
        showConflict(res.data);
      } else if (res.status === 422) {
        showBanner("Keep mine was refused: the diagram is invalid. Nothing was written.", issueLines(res));
      } else {
        showBanner(`Keep mine failed: ${reason(res)}`, []);
      }
    }

    async function loadTheirs() {
      if (!S.diagram || S.saving) return;
      finishTyping();
      const mine = JSON.stringify(S.diagram);
      const res = await request("GET");
      finishTyping();
      if (!res.ok || !res.data.diagram) {
        showBanner(`Could not load the file: ${reason(res)}`, []);
      } else if (S.drag || JSON.stringify(S.diagram) !== mine) {
        showConflict();
        toast("You edited the diagram while the file loaded; choose again", "info");
      } else {
        toast("Loaded the version on disk");
        await applyDiskVersion(res.data.diagram, res.data.sha256);
      }
    }

    return { showConflict, downloadMine };
  };
})();
