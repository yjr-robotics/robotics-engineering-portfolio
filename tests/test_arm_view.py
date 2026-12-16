"""The figure and the HTML replay must be derived from the same control model."""
import inspect
import json
import re
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET

from examples import arm_hand as arm
from examples import arm_hand_view as view

ROOT = Path(__file__).resolve().parents[1]


class ReplayTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = view.payload()

    def test_replay_is_sampled_from_model(self):
        self.assertEqual(self.data["hz"], arm.HZ)
        self.assertEqual(set(self.data["cases"]), set(arm.CASES))
        for case, output in self.data["cases"].items():
            rows = output["samples"]
            frames = list(arm.trace(case))
            self.assertEqual(len(frames), len(rows))
            for f, row in zip(frames, rows):
                self.assertEqual(row[:2], [f.state, f.cmd.hand])
                self.assertEqual(len(row), 9)
                for value, drawn in zip((f.cmd.weight, *f.cmd.arm), row[2:8]):
                    self.assertAlmostEqual(value, drawn, delta=0.00000051)
                self.assertEqual(row[8], f.event)

    def test_snippets_match_source(self):
        self.assertEqual(inspect.getsource(arm), self.data["code"])
        self.assertIn(self.data["decide"], self.data["code"])
        self.assertIn(self.data["sample"], self.data["code"])

    def test_phase_table_and_guard_are_the_executed_definitions(self):
        self.assertIn(self.data["pick"], self.data["code"])
        self.assertTrue(self.data["pick"].startswith("PICK = ("))
        self.assertEqual(self.data["hold"], inspect.getsource(arm.target_for).strip())
        for phase in arm.PICK:
            self.assertIs(arm.PROGRAM[phase.name][0], phase)
            self.assertIn('Phase("' + phase.name + '"', self.data["pick"])

    def test_documented_python_is_from_the_runnable_example(self):
        # Keep the three most visible code excerpts in sync with the model.
        for name in ("README.md", "projects/manipulation.md", "examples/arm_hand.md"):
            text = (ROOT / name).read_text(encoding="utf-8")
            snippets = re.findall(r"```python\n(.*?)\n```", text, flags=re.S)
            self.assertTrue(snippets, name)
            for snippet in snippets:
                self.assertIn(snippet, self.data["code"], name)
            if name == "README.md":
                self.assertEqual(snippets[0], self.data["pick"])
                self.assertIn(self.data["hold"], snippets)

    def test_polyline_retains_all_values_to_roundoff(self):
        for case in arm.CASES:
            frames = list(arm.trace(case))
            for read in (lambda c: c.arm[0], lambda c: c.arm[3], lambda c: c.weight):
                points = view.points(frames, read)
                self.assertEqual((points[0][0], points[-1][0]), (0, len(frames)-1))
                for (a, y0), (b, y1) in zip(points, points[1:]):
                    self.assertGreater(b, a)
                    for k in range(a, b+1):
                        self.assertAlmostEqual(read(frames[k].cmd), y0+(y1-y0)*(k-a)/(b-a))

    def test_svg_views_and_readme_figures(self):
        for case, result in self.data["cases"].items():
            self.assertEqual(len(result["charts"]), 4)
            for value in result["charts"].values():
                svg = ET.fromstring(value)
                self.assertEqual(len(svg.findall("{*}polyline")), 3)
                self.assertIsNotNone(svg.find(".//*[@id='cursor']"))
        for theme in ("light", "dark"):
            for size in ("small", "wide"):
                path = ROOT / "figures" / f"timing-{theme}-{size}.svg"
                expected = view.figure(list(arm.trace()), theme, size == "small")
                self.assertEqual(path.read_text(encoding="utf-8").strip(), expected)
                self.assertNotIn('id="cursor"', expected)

    def test_offline_cli_with_paths_containing_spaces(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "local replay.html"
            cmd = [sys.executable, "-B", str(ROOT / "examples/arm_hand_view.py"), "--html", str(path)]
            subprocess.run(cmd, cwd=tmp, check=True, capture_output=True)
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("@@TRACE@@", text)
            self.assertNotRegex(text, r'<(?:script|img|link)\s[^>]*(?:src|href)="https?://')
            match = re.search(r'<script id="trace" type="application/json">(.*?)</script>', text, re.S)
            self.assertIsNotNone(match)
            self.assertEqual(json.loads(match.group(1)), self.data)
            self.assertNotEqual(subprocess.run(cmd, cwd=tmp, capture_output=True).returncode, 0)
            self.assertEqual(path.read_text(encoding="utf-8"), text)


if __name__ == "__main__":
    unittest.main()
