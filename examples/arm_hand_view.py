"""Render the controller's own samples as offline HTML or README figures.

python3 examples/arm_hand_view.py --html replay.html
python3 examples/arm_hand_view.py --figures figures
"""
import argparse
import inspect
import json
from pathlib import Path
from xml.sax.saxutils import escape

if __package__:
    from . import arm_hand as model
else:
    import arm_hand as model

HERE = Path(__file__).resolve().parent
PALETTE = {
    "light": ("#ffffff", "#1f2328", "#536274", "#d5dde6", "#0969da",
              "#087a6c", "#7845ce", "#e4f3ff", "#e6f7f2", "#f0e9ff", "#963c20"),
    "dark": ("#161b22", "#e6edf3", "#acbac8", "#343f4c", "#64b4ff",
             "#45d9bf", "#be98ff", "#193554", "#123931", "#33294b", "#ffad8e"),
}


def points(frames, read):
    """Keep the endpoints of linear runs, including the end of each hold."""
    values = [read(f.cmd) for f in frames]
    last = len(values) - 1
    return [(k, v) for k, v in enumerate(values)
            if k in (0, last) or abs(values[k-1] - 2*v + values[k+1]) > 1e-10]


def figure(frames, theme="light", small=False, live=False):
    bg, text, sub, grid, blue, teal, purple, sky, mint, lilac, alert = PALETTE[theme]
    width, height = (352, 354) if small else (850, 354)
    left, right = (31, width-23) if small else (48, width-38)
    last = frames[-1].tick

    def x(tick):
        return left + (right - left) * tick / last

    def label(px, py, s, fill=text, size=15, anchor="start", weight=500):
        return (f'<text x="{px:.2f}" y="{py}" fill="{fill}" font-size="{size}" '
                f'text-anchor="{anchor}" font-weight="{weight}">{escape(s)}</text>')

    def line(x1, y1, x2, y2, color, stroke=1, extra=""):
        return (f'<path d="M{x1:.2f} {y1}L{x2:.2f} {y2}" stroke="{color}" '
                f'stroke-width="{stroke}" {extra}/>')

    def curve(read, base, scale, color, extra=""):
        path = " ".join(f"{x(k):.2f},{base-scale*v:.2f}" for k, v in points(frames, read))
        return (f'<polyline points="{path}" stroke="{color}" stroke-width="2.6" '
                f'fill="none" stroke-linejoin="round" stroke-linecap="round" {extra}/>')

    font = "-apple-system, BlinkMacSystemFont, Segoe UI, Arial, PingFang SC, Microsoft YaHei, sans-serif"
    g = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
         f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="ttl desc" font-family="{font}">',
         '<title id="ttl">臂手时序 · 合成指令</title>',
         '<desc id="desc">上图为肩俯仰和肘部的归一化目标，中间为离散手型，下图为接管权重。'
         '手指切换期间关节目标保持不变。所有轨迹均由离线程序生成。</desc>',
         f'<rect width="{width}" height="{height}" rx="10" fill="{bg}"/>',
         label(left, 29, "合成目标" if small else "关节目标 · 合成示例", text, 16, weight=650),
         line(right-166, 24, right-145, 24, blue, 3),
         label(right-139, 29, "肩俯仰", blue, 15),
         line(right-74, 24, right-54, 24, teal, 3, 'stroke-dasharray="6 3"'),
         label(right-48, 29, "肘关节", teal, 15)]
    first = next(f.tick for f in frames if f.state == "thumb") - 1
    end = next(f.tick for f in frames if f.state in ("lift", "refold")) - 1
    g.append(f'<rect x="{x(first):.2f}" y="55" width="{x(end)-x(first):.2f}" height="120" fill="{lilac}"/>')
    g.append(label(x((first+end)/2), 49, "保持" if small else "手臂保持", purple, 13, "middle"))
    step = (4 if small else 2) * model.HZ
    ticks = [k for k in range(0, last, step) if last-k >= (1.8 if small else 1)*model.HZ] + [last]
    for k in ticks:
        g += [line(x(k), 55, x(k), 315, grid, 1, 'stroke-dasharray="3 4"'),
              label(x(k), 340, f"{k/model.HZ:g}" + (" s" if k == last else ""), sub, 14, "middle")]
    for y, s in ((55, "1"), (115, "½"), (175, "0"), (268, "1"), (315, "0")):
        g += [line(left, y, right, y, grid), label(left-10, y+5, s, sub, 13, "end")]
    g += [curve(lambda c: c.arm[0], 175, 120, blue),
          curve(lambda c: c.arm[3], 175, 120, teal, 'stroke-dasharray="7 4"'),
          label(left, 203, "手型指令", text, 14, weight=600),
          label(left, 257, "控制权重", text, 14, weight=600),
          curve(lambda c: c.weight, 315, 47, purple)]
    styles = {"open": ("张开", sky, blue), "ready": ("预备", lilac, purple), "grip": ("握紧", mint, teal)}
    changes = [frames[0]] + [b for a, b in zip(frames, frames[1:]) if a.cmd.hand != b.cmd.hand]
    for n, f in enumerate(changes):
        x1 = x(f.tick)
        x2 = x(changes[n+1].tick) if n+1 < len(changes) else right
        word, fill, ink = styles[f.cmd.hand]
        mid = (x1 + x2) / 2
        g.append(f'<rect x="{x1:.2f}" y="211" width="{x2-x1:.2f}" height="26" fill="{fill}"/>')
        if f.cmd.hand == "ready":
            g += [label(mid, 202, "拇指预备", ink, 13, "middle"),
                  line(mid, 205, mid, 219, ink, 1.2)]
        else:
            g.append(label(mid, 229, word, ink, 14, "middle", 600))
    note = next((f.event for f in frames if f.event), "")
    if note:
        g.append(label(right, 202, "中断张手" if note == "open_and_retract" else "告警后闭合",
                       alert, 13, "end", 600))
    if live:
        g += [f'<g id="cursor" data-left="{left}" data-right="{right}">',
              line(0, 55, 0, 179, text, 1.5),
              line(0, 238, 0, 242, text, 2),
              line(0, 265, 0, 316, text, 1.5),
              f'<path d="M-4 240 L0 234 L4 240 Z" fill="{text}"/>',
              *(f'<circle id="dot-{name}" cx="0" cy="0" r="4.4" fill="{color}" '
                f'stroke="{bg}" stroke-width="1.6"/>' for name, color in
                (("pitch", blue), ("elbow", teal), ("weight", purple))),
              '</g>']
    return "\n".join(g + ["</svg>"])


def payload():
    code = inspect.getsource(model)
    start = code.index("PICK = (")
    stop = code.index("\n)", start) + 2
    result = {"hz": model.HZ, "pick": code[start:stop],
              "hold": inspect.getsource(model.target_for).strip(), "cases": {}, "code": code,
              "decide": inspect.getsource(model.after_thumb).strip(),
              "sample": inspect.getsource(model.interpolate).strip()}
    for case in model.CASES:
        frames = list(model.trace(case))
        result["cases"][case] = {
            "samples": [[f.state, f.cmd.hand, round(f.cmd.weight, 6),
                         *[round(a, 6) for a in f.cmd.arm], f.event] for f in frames],
            "charts": {key + size: figure(frames, key, size == "small", True)
                       for key in PALETTE for size in ("small", "wide")}}
    return result


def render():
    template = (HERE / "replay.html.in").read_text(encoding="utf-8")
    blob = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    return template.replace("@@TRACE@@", blob)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    dest = parser.add_mutually_exclusive_group(required=True)
    dest.add_argument("--html", type=Path, help="create one self-contained HTML file")
    dest.add_argument("--figures", type=Path, help="regenerate the four timeline SVGs")
    args = parser.parse_args()
    if args.html:
        try:
            with args.html.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(render())
        except OSError as exc:
            parser.error(str(exc))
    else:
        args.figures.mkdir(parents=True, exist_ok=True)
        frames = list(model.trace())
        for key in PALETTE:
            for size in ("small", "wide"):
                target = args.figures / f"timing-{key}-{size}.svg"
                target.write_text(figure(frames, key, size == "small") + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
