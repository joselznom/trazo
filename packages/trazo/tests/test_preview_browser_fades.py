"""The fades between views and pages of the preview, in Chrome."""

import unittest

from _preview_browser import PreviewBrowserTestCase


class FadeTests(PreviewBrowserTestCase):
    def test_view_changes_fade_and_respect_reduced_motion(self):
        self.open()
        for motion in ("no-preference", "reduce"):
            with self.subTest(motion=motion):
                self.chrome.call("Emulation.setEmulatedMedia", {"features": [
                    {"name": "prefers-reduced-motion", "value": motion}]}, self.session)
                result = self.evaluate('''(() => {
                  document.querySelector('[data-view=figures]').click();
                  const figures = document.querySelector('.pv-figsview');
                  const animated = figures.getAnimations().some(a => a.playState === 'running');
                  const visible = !figures.hidden;
                  document.querySelector('.pv-tabs-top [data-doc=manuscript]').click();
                  const manuscript = document.querySelector('.pv-docview');
                  return {visible, returned: !manuscript.hidden,
                    animated, returnAnimated: manuscript.getAnimations().some(a => a.playState === 'running'),
                    shellVisible: getComputedStyle(document.body).visibility === 'visible'};
                })()''')
                self.assertTrue(result["visible"] and result["returned"] and result["shellVisible"])
                self.assertEqual(result["animated"], motion != "reduce")
                self.assertEqual(result["returnAnimated"], motion != "reduce")

    def test_reduced_motion_stops_the_pulse_and_slides_but_keeps_the_mark_of_a_place(self):
        self.open()
        for motion, running in (("no-preference", ["pv-dot", "pk-toast", "pv-flash"]), ("reduce", ["pv-flash"])):
            with self.subTest(motion=motion):
                self.chrome.call("Emulation.setEmulatedMedia", {"features": [
                    {"name": "prefers-reduced-motion", "value": motion}]}, self.session)
                self.assertEqual(self.evaluate("""(() => {
                  const els = ['pv-dot building', 'pk-toast', 'pv-flash'].map((name) => h('div', { class: name }));
                  document.body.append(...els);
                  const running = els.filter((el) => el.getAnimations().some(
                    (animation) => animation.effect.getComputedTiming().endTime > 100)).map((el) => el.classList[0]);
                  for (const el of els) el.remove();
                  return running;
                })()"""), running)

    def test_a_fade_skipped_while_the_page_is_hidden_raises_nothing(self):
        self.open()
        self.assertEqual(self.evaluate("""(async () => {
          document.body.style.visibility = 'hidden';
          const viewTransition = document.startViewTransition();
          dispatchEvent(Object.assign(new Event('pagereveal'), {viewTransition}));
          await viewTransition.finished;
          await new Promise(resolve => setTimeout(resolve));
          return JSON.parse(sessionStorage.getItem('trazoUncaught') ?? '[]');
        })()"""), [])


if __name__ == "__main__":
    unittest.main()
