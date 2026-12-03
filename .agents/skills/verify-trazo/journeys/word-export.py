# Export > Full manuscript builds output/manuscript.docx in the background; the menu shows
# progress, then the file is a valid Word document. Works on any launch (blank papers too).
import zipfile

DOCX = "output/manuscript.docx"

check(not (run.paper / DOCX).exists(), f"{DOCX} exists before the export; launch a fresh run")
page.goto("/")
page.click(".pv-export-toggle")
page.wait_for("!document.querySelector('#pv-export-menu').hidden")
page.shot("export-menu")
page.click('.pv-docx[data-act="build"]')
run.wait(lambda: run.status()["docx"]["state"] != "idle", "the Word build starts")
page.shot("building")
run.wait(lambda: run.status()["docx"]["state"] != "running", "the Word build ends", timeout=300)
state = run.status()["docx"]
check(state["state"] == "ok" and state["exit_code"] == 0, f"Word build: {state}")
check((run.paper / DOCX).is_file(), f"{DOCX} written")
with zipfile.ZipFile(run.paper / DOCX) as docx:
    check(docx.testzip() is None, "the DOCX zip is intact")
    body = docx.read("word/document.xml").decode("utf-8")
check("Verification paper" in body, "the title is in the document")
page.goto("/")
page.click(".pv-export-toggle")
page.wait_for("!document.querySelector('#pv-export-menu').hidden")
page.shot("after-build")
run.keep(DOCX)
