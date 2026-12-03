# The diagram editor opens a diagram from the paper and Export rewrites its SVG, PDF and PNG
# in figures/external/. Needs the example article (it has fig2_workflow).
import json
import urllib.request

NAME = "fig2_workflow"
OUTPUTS = [run.paper / "figures" / "external" / f"{NAME}.{ext}" for ext in ("svg", "pdf", "png")]


def export_state():
    with urllib.request.urlopen(f"{run.url}__diagrams/export", timeout=5) as reply:
        return json.loads(reply.read())


before = {path: path.stat().st_mtime_ns for path in OUTPUTS}
page.goto(f"/diagrams#{NAME}", ready=f"document.querySelector('#docname')?.textContent.includes('{NAME}')"
          " && document.querySelector('#paper svg')")
page.shot("editor")
page.click('button[data-action="exportDiagram"]')
run.wait(lambda: export_state().get("state") in ("ok", "error"), "the export ends", timeout=120)
state = export_state()
check(state["state"] == "ok", f"export: {state}")
for path in OUTPUTS:
    check(path.stat().st_mtime_ns > before[path], f"{path.name} rewritten")
page.wait_for("document.querySelector('#bar').textContent.includes('Export current')")
page.shot("exported")
run.keep(f"figures/external/{NAME}.png")
