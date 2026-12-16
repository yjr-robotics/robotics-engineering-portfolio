"""Run from the repository root with python3 -B -m unittest discover -s tests."""
import math
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from examples import event_check, placement, wall_velocity as wall

ROOT = Path(__file__).resolve().parents[1]


class PlacementTest(unittest.TestCase):
    def test_identical_depth_spreads_can_lead_to_different_hints(self):
        rows = placement.evaluate(placement.SAMPLE)
        self.assertEqual([r[2] for r in rows], [4, 4, 4])
        self.assertEqual([r[3].label for r in rows], ["IN_WINDOW", "ADJUST", "REPOSITION"])
        self.assertEqual(rows[1][3].outside, ("du_px",))

    def test_inner_boundary_inclusive_on_each_axis(self):
        limits = placement.DEMO.inner
        self.assertEqual(placement.classify(limits).label, "IN_WINDOW")
        for k, axis in enumerate(placement.AXES):
            offset = list(limits)
            offset[k] *= -1.001
            self.assertEqual(placement.classify(offset), ("ADJUST", (axis,)))

    def test_outer_boundary_and_priority(self):
        edge = placement.DEMO.outer
        self.assertEqual(placement.classify(edge).label, "ADJUST")
        self.assertEqual(placement.classify((-31, 20, 90, 0, 0)),
                         ("REPOSITION", ("dx_mm", "dz_mm")))

    def test_missing_values_never_default_to_zero(self):
        for x in ((0,) * 4, (0,) * 6, (1, 1, math.nan, 0, 0), (1, math.inf, 0, 0, 0)):
            with self.assertRaises(ValueError):
                placement.classify(x)

    def test_windows_preserve_the_validated_limits(self):
        inner = [1] * 5
        windows = placement.Windows(inner, (str(2) for _ in range(5)))
        inner[0] = 9
        self.assertEqual(placement.classify((1.5, 0, 0, 0, 0), windows),
                         ("ADJUST", ("dx_mm",)))
        self.assertEqual(placement.classify((2.5, 0, 0, 0, 0), windows),
                         ("REPOSITION", ("dx_mm",)))

    def test_invalid_windows(self):
        for x in (0, -1, math.inf, 2):
            with self.assertRaises(ValueError):
                placement.Windows((x,) * 5, (2,) * 5)

    def test_bad_csv(self):
        header = ",".join(placement.COLUMNS) + "\n"
        row = "p,5,490,493,0,0,0,0,0\n"
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "bad.csv"
            for x in ("", header, header + row * 2, header + row.replace("493", "480"),
                      header + row.replace(",5,", ",0,"), header + row.rstrip()[:-2],
                      header + row.replace("493", "nan"), header.replace("du_px", "du_mm") + row):
                f.write_text(x, encoding="utf8")
                with self.assertRaises(ValueError):
                    placement.evaluate(f)

    def test_custom_data_needs_explicit_windows(self):
        with TemporaryDirectory() as tmp:
            f = Path(tmp) / "custom.csv"
            f.write_bytes(placement.SAMPLE.read_bytes())
            proc = subprocess.run([sys.executable, "-B", placement.__file__, str(f)],
                                  capture_output=True, text=True)
            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("requires explicit", proc.stderr)


class WallTest(unittest.TestCase):
    def test_same_ttc_different_gap(self):
        a = wall.project((0.80, 0.3), (1, 0), 0.16)
        b = wall.project((0.52, 0.3), (1, 0), 0.104)
        self.assertAlmostEqual(a.ttc_s, b.ttc_s)
        self.assertEqual((a.mode, b.mode), ("SLOW", "NEAR_TTC_STOP"))
        self.assertAlmostEqual(a.output[0], 0.24)
        self.assertEqual(a.output[1], 0.3)
        self.assertEqual(b.output, (0, 0))

    def test_gap_limit_stops_translation_even_with_long_ttc(self):
        self.assertEqual(wall.project((0.01, 0.6), (1, 0), 0.1).mode, "GAP_STOP")

    def test_both_edges_of_the_ttc_condition(self):
        cfg = wall.Limits()
        edge = cfg.stop_m * cfg.band
        x = edge / cfg.short_s
        self.assertEqual(wall.project((x, 0), (1, 0), edge).mode, "NEAR_TTC_STOP")
        self.assertEqual(wall.project((x - 0.01, 0), (1, 0), edge).mode, "SLOW")
        self.assertEqual(wall.project((10, 0), (1, 0), edge + 0.0001).mode, "SLOW")

    def test_tangent_or_receding(self):
        for v in ((-0.01, 0.2), (0, 0.2), (0, 0)):
            self.assertEqual(wall.project(v, (1, 0), 0.05), ("CLEAR", v, math.inf))

    def test_rotation_invariance_of_tangent_and_speed(self):
        for angle in range(0, 360, 5):
            nx, ny = math.cos(math.radians(angle)), math.sin(math.radians(angle))
            v = (0.4 * nx - 0.3 * ny, 0.4 * ny + 0.3 * nx)
            for gap in (0.11, 0.15, 0.20, 0.25, 0.29):
                ux, uy = wall.project(v, (7 * nx, 7 * ny), gap).output
                self.assertAlmostEqual(-ny * ux + nx * uy, 0.3)
                self.assertAlmostEqual(nx * ux + ny * uy, 0.4 * (gap - 0.1) / 0.2)
                self.assertLessEqual(math.hypot(ux, uy), 0.5)

    def test_far_and_slow_edge_pass_through(self):
        for gap in (0.30, 1.0):
            self.assertEqual(wall.project((1, 2), (1, 0), gap).output, (1, 2))

    def test_invalid_inputs(self):
        for v, n, gap in [((0, 1), (0, 0), 1), ((1, 1), (1, 0), -1),
                          ((math.nan, 0), (1, 0), 1), ((0, 0), (0, math.inf), 0)]:
            with self.assertRaises(ValueError):
                wall.project(v, n, gap)
        with self.assertRaises(ValueError):
            wall.Limits(stop_m=0.2, slow_m=0.21, band=1.2)


class OtherExamplesTest(unittest.TestCase):
    def test_synthetic_event_order(self):
        cases = event_check.read_cases(ROOT / "examples" / "synthetic_events.csv")
        result = {tag: event_check.check(event_check.EXPECTED[key], items)
                  for (key, tag), items in cases.items()}
        self.assertEqual(result["A"], result["C"])
        self.assertIn("额外", result["B"])
        self.assertIn("第 2 步", result["D"])

    def test_entry_points_outside_repo(self):
        for name in ("placement", "wall_velocity", "depth_summary", "event_check"):
            with self.subTest(script=name), TemporaryDirectory() as tmp:
                p = subprocess.run([sys.executable, "-B", ROOT / "examples" / (name + ".py")],
                                   cwd=tmp, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                self.assertEqual(p.returncode, 0, p.stderr)
                self.assertGreater(len(p.stdout.splitlines()), 2)


if __name__ == "__main__":
    unittest.main()
