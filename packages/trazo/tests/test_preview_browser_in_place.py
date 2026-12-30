"""The preview takes a new build of its document in place: in Chrome, against
the real handler and real builds."""

import base64
import time
import unittest
from unittest.mock import patch

import _support
from _preview_writing import TEXT, WritingCase

from trazo import preview

PNG = "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="

ASKED = ("performance.getEntriesByType('resource').map(e => new URL(e.name).pathname)"
         ".filter(path => path === '/__workspace' || path === '/__status').length")

# What a fresh load and an in-place update must agree on: the page as the viewer
# made it (white space, comments and the order of classes aside), its labels,
# index, counts and export sections.
SNAPSHOT = r"""(() => {
  const html = page.innerHTML.replace(/<!--[\s\S]*?-->/g, "").replace(/>\s+</g, "><")
    .replace(/ style="[^"]*"/g, "").replace(/ class="([^"]*)"/g, (m, c) => ` class="${c.split(" ").sort().join(" ")}"`);
  return { html, labels: model.entries.map((e) => e.label), index: leftBody.innerText,
    outline: outlineHeads.map((x) => `${x.text}:${x.words}`), counts: JSON.stringify(COUNTS),
    writable: [...blockMark.values()].filter(Boolean).length,
    exports: exportSections.map((s) => `${s.id}:${s.text}`) };
})()"""


class InPlaceTests(WritingCase):
    maxDiff = None

    def assert_same_as_a_fresh_load(self):
        shown = self.evaluate(SNAPSHOT)
        self.open()
        fresh = self.evaluate(SNAPSHOT)
        self.assertEqual({k: v for k, v in shown.items() if k != "html"}, {k: v for k, v in fresh.items() if k != "html"})
        self.assertEqual(shown["html"], fresh["html"])

    def test_changed_blocks_and_the_numbers_after_them_change_in_place(self):
        self.build()
        self.evaluate("window.samePage = true")
        start = self.evaluate("scroller.scrollTop")
        self.built_again(TEXT.replace(
            "A second paragraph with plain words in it.",
            "A new paragraph [@smith2020].\n\nA second paragraph with plain words in it."))
        self.wait_for("!!document.querySelector('[data-label=\"Writing ¶3\"]')")
        self.assertTrue(self.evaluate("window.samePage === true"))
        self.assertEqual(self.evaluate("scroller.scrollTop"), start)
        self.assert_same_as_a_fresh_load()

    def test_the_paragraph_left_takes_its_build_in_place(self):
        self.build()
        self.evaluate("window.samePage = true")
        self.write_in("plain")
        self.type("very ")
        self.leave()
        self.wait_for("saves === 0")
        version = self.built_again(self.source())
        self.wait_for(f"loaded?.manuscript === {version}")
        self.assertTrue(self.evaluate("window.samePage === true"))
        self.assertIn("very", self.evaluate("document.querySelector('.pv-page').textContent"))
        self.assert_same_as_a_fresh_load()

    def test_new_values_reach_the_page_and_its_value_tips(self):
        values = _support.ROOT / "data/values.json"
        self.keep_files(values)
        self.build()
        self.assertEqual(self.evaluate("loadValues().then((v) => v['cohort.n'].text)"), "120")
        values.write_text(values.read_text().replace('"value": 120, "text": "120"', '"value": 121, "text": "121"'))
        version = self.built_again(TEXT)
        self.wait_for(f"loaded?.manuscript === {version}")
        self.assertIn("121 fields", self.evaluate("document.querySelector('.pv-page').textContent"))
        self.assertEqual(self.evaluate("loadValues().then((v) => v['cohort.n'].text)"), "121")

    def test_a_new_section_reloads_the_page(self):
        self.build()
        self.evaluate("window.samePage = true")
        self.built_again(TEXT + "\n## Another part\n\nIts words.\n")
        self.wait_for("window.samePage === undefined")
        self.wait_for("!!document.querySelector('[data-label=\"Another part ¶1\"]')")


    def test_citations_from_another_document_stay_after_an_update(self):
        other = preview.OUT_DIR / "supplementary.html"
        other.write_text(other.read_text().replace("<p>Another paragraph.</p>",
            '<p>As in <a href="manuscript.html#fig:external">Figure 1</a>.</p>'))
        self.open()
        cites = "model.items.find((it) => it.id === 'fig:external').cites.filter((c) => c.from).length"
        self.wait_for(f"{cites} === 1")  # the other documents are read after the page starts
        # The new page comes after the other documents are read again for the same poll.
        self.evaluate("""(() => { const fetch = window.fetch; window.fetch = (url, options) => String(url).startsWith('/manuscript.html')
          ? new Promise((resolve) => setTimeout(resolve, 500)).then(() => fetch(url, options)) : fetch(url, options); })()""")
        page = preview.OUT_DIR / "manuscript.html"
        page.write_text(page.read_text().replace("Another paragraph.", "Another paragraph, rewritten."))
        with preview.LOCK:
            preview.STATE["manuscript"]["version"] += 1
        self.wait_for("document.querySelector('[data-label=\"Introduction ¶2\"]')?.textContent.includes('rewritten')")
        self.assertEqual(self.evaluate(cites), 1)

    def test_go_to_text_finds_a_figure_whose_caption_changed_while_it_was_enlarged(self):
        self.open()
        self.evaluate("window.samePage = true; document.querySelector('[id=\"fig:external\"] img').click()")
        page = preview.OUT_DIR / "manuscript.html"
        page.write_text(page.read_text().replace("External image.", "External image, rewritten."))
        with preview.LOCK:
            preview.STATE["manuscript"]["version"] += 1
        self.wait_for("document.getElementById('fig:external').textContent.includes('rewritten')")
        self.evaluate("document.querySelector('[data-lb=go]').click()")
        self.wait_for("document.getElementById('fig:external').classList.contains('pv-flash')")
        self.assertTrue(self.evaluate("window.samePage === true"))

    def test_an_image_rebuilt_at_the_same_path_reloads_the_page(self):
        image = _support.ROOT / "figures/output/diagrams/ordinary.png"
        self.keep_files(image)
        image.parent.mkdir(parents=True, exist_ok=True)
        image.write_bytes(base64.b64decode(PNG))
        self.open()
        self.evaluate("window.samePage = true")
        image.write_bytes(base64.b64decode(PNG) + b"\0")  # a new build of it: the page's HTML is the same
        with preview.LOCK:
            preview.STATE["manuscript"]["version"] += 1
        self.wait_for("window.samePage === undefined")

    def test_an_idle_page_asks_about_twice_a_second_and_still_takes_a_build(self):
        self.open()
        self.wait_for("performance.getEntriesByType('resource')"
                      ".filter(e => new URL(e.name).pathname === '/__workspace').length >= 2")
        self.evaluate("performance.clearResourceTimings()")
        self.evaluate("new Promise(resolve => setTimeout(resolve, 3000))")
        self.assertIn(self.evaluate(ASKED), range(4, 8))
        with patch.object(preview, "render", lambda name, out: ("", [])):
            self.assertTrue(preview.build("manuscript"))
        built = time.monotonic()
        self.wait_for(f"loaded?.manuscript === {preview.STATE['manuscript']['version']} && document.readyState === 'complete'")
        self.assertLess(time.monotonic() - built, 1)


if __name__ == "__main__":
    unittest.main()
