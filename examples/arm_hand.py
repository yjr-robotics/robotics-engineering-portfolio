"""A deterministic, hardware-free model of arm and hand sequencing.

All targets and dwell times are illustrative. There are no joint angles, bus
addresses or robot drivers here. A tick records the target, never the feedback.
Run: python3 examples/arm_hand.py --case thumb_missing
"""
import argparse
import csv
import math
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Iterator, Optional, Tuple

HZ = 50
CASES = ("normal", "thumb_missing", "interrupted")
AXES = ("shoulder_pitch", "shoulder_roll", "shoulder_yaw", "elbow", "wrist_roll")
Pose = Tuple[float, ...]
HOME = (.12, .10, .30, .32, .18)
FOLDED = (.25, .15, .24, .92, .34)
RAISED = (.70, .25, .31, .88, .40)
REACH = (.84, .33, .36, .25, .59)
LIFT = (.94, .39, .27, .54, .52)
ACROSS = (.80, .74, .51, .62, .38)
LOWER = (.57, .69, .49, .38, .29)
CLEAR = (.35, .58, .24, .75, .28)


@dataclass(frozen=True)
class Command:
    arm: Pose = HOME
    hand: str = "open"
    weight: float = 0.0


@dataclass(frozen=True)
class Phase:
    name: str
    ticks: int
    arm: Optional[Pose] = None
    hand: Optional[str] = None
    weight: Optional[float] = None


# A stage specifies only the channel that should change. A missing
# target holds the channel at its previous command, even across stages.
PICK = (
    Phase("reach", 75, arm=REACH),
    Phase("thumb", 35, hand="ready"),
    Phase("close", 40, hand="grip"),
    Phase("lift",  60, arm=LIFT),
)

NORMAL = (
    Phase("take", HZ, weight=1.0),
    Phase("check", 10),  # Assumed to pass in this offline example.
    Phase("fold", 40, arm=FOLDED),
    Phase("raise", 50, arm=RAISED),
    *PICK,
    Phase("carry", 60, arm=ACROSS),
    Phase("lower", 30, arm=LOWER),
    Phase("open", 35, hand="open"),
    Phase("refold", 50, arm=RAISED),
    Phase("clear", 40, arm=CLEAR),
    Phase("home", 75, arm=HOME),
    Phase("release", HZ, weight=0.0),
)

# Build the nominal edges directly from the ordered program. Only the
# pre-close interruption joins the return path early, at refold.
PROGRAM = {
    phase.name: (phase, successor.name if successor else None)
    for phase, successor in zip(NORMAL, NORMAL[1:] + (None,))
}
PROGRAM["abort"] = (Phase("abort", 35, hand="open"), "refold")


def target_for(start, phase):
    updates = {}
    for key in ("arm", "hand", "weight"):
        value = getattr(phase, key)
        if value is not None:
            updates[key] = value
    if len(updates) > 1:
        raise ValueError("mixed targets")
    return replace(start, **updates)


def after_thumb(event):
    """Only this transition accepts a fault, injected before closing."""
    following = PROGRAM["thumb"][1]
    if event == "interrupted":
        return "abort", "open_and_retract"
    if event == "thumb_missing":
        return following, "warn_and_continue"
    if event == "done":
        return following, ""
    raise ValueError("unexpected event")


def transition(state, event):
    if state == "thumb":
        return after_thumb(event)
    if event != "done":
        raise ValueError("unexpected event for " + state)
    return PROGRAM[state][1], ""


def validate(cmd):
    if len(cmd.arm) != len(AXES) or cmd.hand not in ("open", "ready", "grip"):
        raise ValueError("expected five targets and a known hand command")
    if not all(math.isfinite(x) and 0 <= x <= 1 for x in (*cmd.arm, cmd.weight)):
        raise ValueError("targets and weight must be finite and in [0, 1]")


def lerp(a, b, u):
    return b if u == 1 else a + (b - a) * u


def sample(start: Command, phase: Phase) -> Iterator[Command]:
    """Sample (start, end] in virtual 20 ms steps. No wall-clock scheduling."""
    if type(phase.ticks) is not int or phase.ticks <= 0:
        raise ValueError("a phase needs a positive integer number of ticks")
    goal = target_for(start, phase)
    validate(start)
    validate(goal)
    yield from interpolate(start, goal, phase.ticks)


def interpolate(start, goal, ticks):
    axes = tuple(zip(start.arm, goal.arm))
    w0, w1 = start.weight, goal.weight
    for k in range(1, ticks + 1):
        u = k / ticks
        arm = tuple(lerp(a, b, u)
                    for a, b in axes)
        weight = lerp(w0, w1, u)
        yield Command(arm, goal.hand, weight)


@dataclass(frozen=True)
class Frame:
    tick: int
    state: str
    cmd: Command
    event: str = ""


def trace(case="normal") -> Iterator[Frame]:
    if case not in CASES:
        raise ValueError("unknown case")
    state, note, tick, cmd = "take", "", 0, Command()
    yield Frame(tick, "initial", cmd)
    while state is not None:
        phase, _ = PROGRAM[state]
        for cmd in sample(cmd, phase):
            tick += 1
            yield Frame(tick, phase.name, cmd, note)
            note = ""
        event = case if state == "thumb" and case != "normal" else "done"
        state, note = transition(state, event)


def export_csv(path, frames):
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream)
        writer.writerow(["tick", "time_s", "phase", "weight", "hand", *AXES, "event"])
        for f in frames:
            writer.writerow([f.tick, f"{f.tick/HZ:.2f}", f.state, f"{f.cmd.weight:.4f}",
                             f.cmd.hand, *(f"{x:.6f}" for x in f.cmd.arm), f.event])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=CASES, default="normal")
    parser.add_argument("--csv", type=Path, help="write every sample to a new CSV")
    args = parser.parse_args()
    frames = list(trace(args.case))
    if args.csv:
        try:
            export_csv(args.csv, frames)
        except OSError as exc:
            parser.error(str(exc))
    print("Synthetic targets | first sample per phase + final sample | 20 ms virtual step")
    print("time/s  phase       hand    weight  event")
    prev = None
    for f in frames:
        if f.state != prev or f == frames[-1]:
            stamp = f"{f.tick/HZ:6.2f}  {f.state:10}  {f.cmd.hand:6}"
            print(f"{stamp}  {f.cmd.weight:6.2f}  {f.event}".rstrip())
        prev = f.state


if __name__ == "__main__":
    main()
