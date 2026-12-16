"""Properties of the offline command sequence, independent of the UI."""
import csv
import math
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from examples import arm_hand as model

ROOT = Path(__file__).resolve().parents[1]


class CoordinationTest(unittest.TestCase):
    def setUp(self):
        self.runs = {case: list(model.trace(case)) for case in model.CASES}
        self.normal = self.runs["normal"]

    def test_time_contiguous_including_start_and_end(self):
        for case, frames in self.runs.items():
            ticks = 510 if case == "interrupted" else 700
            self.assertEqual([f.tick for f in frames], list(range(ticks + 1)))
            self.assertEqual(frames[0].cmd, frames[-1].cmd)
            self.assertEqual(frames[-1].cmd, model.Command())

    def test_order_and_branch_coverage(self):
        phases = set()
        for case, frames in self.runs.items():
            route = [b.state for a, b in zip(frames, frames[1:]) if a.state != b.state]
            middle = ["abort"] if case == "interrupted" else ["close", "lift", "carry", "lower", "open"]
            self.assertEqual(route, ["take", "check", "fold", "raise", "reach", "thumb"]
                             + middle + ["refold", "clear", "home", "release"])
            phases.update(route)
        self.assertEqual(phases, set(model.PROGRAM))

    def test_handoff_holds_pose_and_is_strictly_monotone(self):
        for frames in self.runs.values():
            for segment, sign in ((frames[:51], 1), (frames[-51:], -1)):
                self.assertTrue(all(f.cmd.arm == model.HOME for f in segment))
                for a, b in zip(segment, segment[1:]):
                    self.assertAlmostEqual(b.cmd.weight - a.cmd.weight, sign / model.HZ)
            self.assertTrue(all(f.cmd.weight == 1 for f in frames[50:-50]))

    def test_finger_commands_hold_the_arm_for_the_entire_dwell(self):
        for frames in self.runs.values():
            for a, b in zip(frames, frames[1:]):
                phase = model.PROGRAM[b.state][0]
                if phase.hand is not None:
                    self.assertEqual(a.cmd.arm, b.cmd.arm)
                    self.assertEqual(b.cmd.hand, phase.hand)
                    self.assertEqual(b.cmd.weight, 1.0)
                else:
                    self.assertEqual(a.cmd.hand, b.cmd.hand)

    def test_every_axis_and_endpoint(self):
        for frames in self.runs.values():
            i = 0
            while i + 1 < len(frames):
                phase = model.PROGRAM[frames[i + 1].state][0]
                start = frames[i].cmd.arm
                end = phase.arm if phase.arm is not None else start
                seq = frames[i+1:i+1+phase.ticks]
                self.assertEqual(len(seq), phase.ticks)
                self.assertEqual(seq[-1].cmd.arm, end)
                for k, f in enumerate(seq, 1):
                    self.assertEqual(len(f.cmd.arm), 5)
                    for j, x in enumerate(f.cmd.arm):
                        self.assertAlmostEqual(x, ((phase.ticks-k)*start[j] + k*end[j]) / phase.ticks)
                i += phase.ticks

    def test_fingers_close_before_lifting(self):
        self.assertEqual(self.normal[225].cmd.arm, model.REACH)
        self.assertTrue(all(f.cmd.arm == model.REACH for f in self.normal[225:301]))
        self.assertEqual([f.tick for f in self.normal if f.state == "thumb"], list(range(226, 261)))
        self.assertEqual([f.tick for f in self.normal if f.state == "close"], list(range(261, 301)))
        self.assertEqual(self.normal[301].cmd.hand, "grip")
        self.assertNotEqual(self.normal[301].cmd.arm, model.REACH)

    def test_no_feedback_warns_once_and_preserves_targets(self):
        warn = self.runs["thumb_missing"]
        self.assertEqual([(f.tick, f.event) for f in warn if f.event], [(261, "warn_and_continue")])
        self.assertFalse(any(f.event for f in self.normal))
        self.assertEqual([f.cmd for f in warn], [f.cmd for f in self.normal])

    def test_interrupt_retracts_without_grip_or_lift(self):
        abort = self.runs["interrupted"]
        self.assertEqual(abort[:261], self.normal[:261])
        self.assertEqual(abort[261].event, "open_and_retract")
        self.assertEqual(abort[261].cmd.arm, abort[260].cmd.arm)
        self.assertTrue(all(f.cmd.hand == "open" for f in abort[261:]))
        self.assertFalse(any(f.state in ("close", "lift", "carry", "lower") for f in abort))

    def test_explicit_zero_releases_weight_and_holds_other_channels(self):
        start = model.Command(model.REACH, "ready", 1.0)
        hold = model.Phase("hold", 2)
        self.assertEqual(list(model.sample(start, hold)), [start, start])
        release = model.Phase("release", 2, weight=0.0)
        self.assertEqual(list(model.sample(start, release)), [
            model.Command(model.REACH, "ready", 0.5),
            model.Command(model.REACH, "ready", 0.0),
        ])

    def test_all_mixed_phase_targets_fail_before_the_first_sample(self):
        start = model.Command(model.LIFT, "grip", 1.0)
        for changes in (dict(arm=model.REACH, hand="open"),
                        dict(hand="open", weight=0.0),
                        dict(arm=model.REACH, weight=0.0),
                        dict(arm=model.REACH, hand="open", weight=0.0)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                next(model.sample(start, model.Phase("mixed", 1, **changes)))

    def test_dwell_length_changes_only_lift_start_in_a_pick(self):
        # Vary the close duration without changing the global program.
        # The first lift sample moves all five axes together after the hold.
        reach, thumb, close, lift = model.PICK
        for dwell in (1, 17, 40, 85):
            with self.subTest(ticks=dwell):
                q = model.Command(model.RAISED, "open", 1.0)
                commands = []
                for phase in (reach, thumb, model.Phase("close", dwell, hand=close.hand), lift):
                    commands.extend(model.sample(q, phase))
                    q = commands[-1]
                onset = reach.ticks + thumb.ticks + dwell
                self.assertTrue(all(c.arm == model.REACH for c in commands[reach.ticks-1:onset]))
                self.assertTrue(all(c.hand == "grip" for c in commands[onset-1:]))
                self.assertTrue(all(x != y for x, y in zip(commands[onset].arm, model.REACH)))
                self.assertEqual(commands[-1], model.Command(model.LIFT, "grip", 1.0))
                self.assertEqual(len(commands), onset + lift.ticks)

    def test_fault_is_not_a_general_recovery_controller(self):
        for state in model.PROGRAM:
            if state == "thumb":
                continue
            for event in ("interrupted", "thumb_missing"):
                with self.subTest(state=state, event=event), self.assertRaises(ValueError):
                    model.transition(state, event)

    def test_bad_branch_or_case(self):
        with self.assertRaises(ValueError):
            list(model.trace("unknown"))
        with self.assertRaises(ValueError):
            model.transition("take", "interrupted")

    def test_invalid_targets_and_ticks_rejected_before_first_command(self):
        for bad in (model.Phase("x", 20, model.REACH, hand="ready"),
                    model.Phase("x", 20, model.REACH, weight=.9),
                    model.Phase("x", 20, hand="wrong"),
                    model.Phase("x", 20, arm=(.4, .2)),
                    model.Phase("x", 20, arm=(.2, .2, .2, .2, math.nan)),
                    model.Phase("x", 20, weight=math.inf),
                    model.Phase("x", 20, weight=-.1),
                    *(model.Phase("x", n) for n in (0, -1, 2.5, True))):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                next(model.sample(model.Command(), bad))

    def test_single_tick_reaches_exact_target(self):
        frames = list(model.sample(model.Command(), model.Phase("unit", 1, arm=model.ACROSS)))
        self.assertEqual(len(frames), 1)
        self.assertEqual(frames[0].arm, model.ACROSS)

    def test_cli_export_outside_repo_and_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            dest = Path(tmp) / "trace.csv"
            cmd = [sys.executable, "-B", str(ROOT / "examples/arm_hand.py"),
                   "--case", "thumb_missing", "--csv", str(dest)]
            run = subprocess.run(cmd, cwd=tmp, capture_output=True, check=True, text=True)
            self.assertIn("warn_and_continue", run.stdout)
            with dest.open(encoding="utf-8", newline="") as stream:
                rows = list(csv.DictReader(stream))
            self.assertEqual(len(rows), 701)
            self.assertEqual(rows[261]["time_s"], "5.22")
            self.assertEqual(rows[261]["hand"], "grip")
            self.assertEqual(rows[261]["event"], "warn_and_continue")
            self.assertEqual(float(rows[-1]["weight"]), 0)
            existing = dest.read_bytes()
            self.assertNotEqual(subprocess.run(cmd, cwd=tmp, capture_output=True).returncode, 0)
            self.assertEqual(dest.read_bytes(), existing)


if __name__ == "__main__":
    unittest.main()
