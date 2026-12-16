"""Produce the three project diagrams, redesigned for wide and narrow READMEs.
Only the Python standard library is needed. Run python3 tools/draw_systems.py.
"""
from pathlib import Path
from xml.sax.saxutils import escape

DEST = Path(__file__).resolve().parents[1] / "figures"
FONT = "-apple-system, BlinkMacSystemFont, Segoe UI, Helvetica, Arial, PingFang SC, Microsoft YaHei, sans-serif"
THEMES = {
    "light": dict(panel="#f6f8fa", card="#ffffff", edge="#d2dae3", ink="#1f2328", sub="#536274",
                  teal="#08796b", blue="#0969da", purple="#7444c8", amber="#905e04"),
    "dark": dict(panel="#161b22", card="#0d1117", edge="#394453", ink="#e6edf3", sub="#aab9c8",
                 teal="#48d9c0", blue="#65b4ff", purple="#bd97ff", amber="#f0c35c")
}


class Diagram:
    def __init__(self, title, subtitle, theme, width, height):
        self.c = THEMES[theme]
        self.w = width
        self.h = height
        self.nodes = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
            f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="t d" font-family="{FONT}">',
            f'<title id="t">{escape(title)}</title><desc id="d">{escape(subtitle)}</desc>',
            '<defs>',
            *(f'<marker id="tip-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="5.6" '
              f'markerHeight="5.6" orient="auto"><path d="M0 0L10 5L0 10Z" fill="{self.c[k]}"/>'
              f'</marker>' for k in ("blue", "teal", "purple", "sub", "amber")),
            '</defs>'
        ]
        self.rect(1, 1, width-2, height-2, "panel", "edge", 13)

    def rect(self, x, y, w, h, color, border=None, r=6, opacity=1):
        edge = self.c[border] if border else "none"
        self.nodes.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" '
                          f'fill="{self.c[color]}" fill-opacity="{opacity}" stroke="{edge}"/>')

    def text(self, x, y, s, color="ink", size=16, weight=500, align="middle"):
        self.nodes.append(f'<text x="{x}" y="{y}" fill="{self.c[color]}" font-size="{size}" '
                          f'font-weight="{weight}" text-anchor="{align}">{escape(s)}</text>')

    def path(self, d, color="sub", arrow=True, dash=False):
        tip = f' marker-end="url(#tip-{color})"' if arrow else ""
        style = ' stroke-dasharray="4 4"' if dash else ""
        self.nodes.append(f'<path d="{d}" fill="none" stroke="{self.c[color]}" '
                          f'stroke-linejoin="round" stroke-width="1.7"{tip}{style}/>')

    def box(self, x, y, w, title, detail="", tone="blue", height=65, size=17):
        self.rect(x, y, w, height, "card", "edge", 8)
        self.rect(x+1, y+10, 3, height-20, tone, r=1.5)
        mid = y+height/2
        self.text(x+w/2, mid-4 if detail else mid+5.5, title, tone, size, 630)
        if detail:
            self.text(x+w/2, mid+18, detail, "sub", 15 if self.w > 500 else 14)

    def strip(self, y, chunks, w, start, gap=30, height=65):
        for j, (title, note, col) in enumerate(chunks):
            x = start+j*(w+gap)
            if j:
                self.path(f"M{x-gap+3} {y+height/2} h{gap-7}")
            self.box(x, y, w, title, note, col, height)

    def title(self, text, code, color="blue"):
        x = 18 if self.w < 500 else 24
        self.rect(x, 19, 17, 4, color, r=2)
        self.text(x+26, 27, text, size=16 if self.w < 500 else 18, weight=640, align="start")
        self.text(self.w-x, 26, code, "sub", 14 if self.w < 500 else 15, 550, "end")

    def export(self):
        return "\n".join(self.nodes + ["</svg>", ""])


def arm(theme, small):
    d = Diagram("G1 左臂与灵巧手的分段协同",
                "视觉提示人工摆位。接管后检查起姿。手臂保持预抓目标时先调拇指、再闭合五指，松手后收臂并交还控制。",
                theme, 352 if small else 864, 468 if small else 304)
    d.title("臂手协同", "G1  /  Revo2")
    if small:
        d.text(176, 56, "人工对位后，沿固定轨迹执行", "sub", 15)
        d.box(19, 76, 140, "1 s 接管", "权重 0 → 1", "purple", 57, 16)
        d.path("M162 104 H190")
        d.box(193, 76, 140, "起姿检查", "必要时缓慢回位", "purple", 57, 16)
        d.text(89, 165, "左臂 · 50 Hz", "blue", 15, 640)
        d.text(263, 165, "手指 · Modbus", "teal", 15, 640)
        for i, (arm_label, hand_label) in enumerate([
            ("伸向瓶侧", "手指张开"), ("保持预抓位", "拇指预备再握紧"),
            ("抬起并转移", "维持握姿"), ("保持松手位", "张开手指")]):
            y = 179+57*i
            if i:
                d.path(f"M89 {y-15} v13", "blue")
                d.path(f"M263 {y-15} v13", "teal")
            d.box(19, y, 140, arm_label, tone="blue", height=40, size=15)
            d.path(f"M161 {y+20} H191", "sub", False, True)
            d.box(193, y, 140, hand_label, tone="teal", height=40, size=15)
        d.text(176, 414, "同一行表示同一阶段", "sub", 14)
        d.text(176, 444, "空手收臂后交还控制权　1 → 0", "purple", 15, 620)
    else:
        d.strip(49, [("按提示摆位","YOLOv8 + RGB-D","sub"),
                     ("姿态保持","张手 · 1 s 接管","purple"),("起姿检查","必要时回位","purple"),
                     ("分段抓放","固定轨迹","blue"),("收臂后交还","权重 1 → 0","purple")], 142, 21, 28)
        d.text(25, 148, "抓放阶段", size=16, weight=640, align="start")
        d.text(839, 148, "同一列表示同一阶段", "sub", 15, 500, "end")
        for j, (a, b) in enumerate([("伸向瓶侧", "手指张开"),("保持预抓位", "拇指预备再握紧"),
                                     ("抬起并转移", "维持握姿"),("保持松手位", "张开手指")]):
            x = 155+175*j
            d.path(f"M{x+78} 215 v14", "sub", False, True)
            for y, name, color in [(169, a, "blue"), (232, b, "teal")]:
                if j:
                    d.path(f"M{x-17} {y+22} h15", color)
                d.box(x, y, 156, name, tone=color, height=44, size=16)
        d.text(24, 197, "左臂 · 50 Hz", "blue", 16, 600, "start")
        d.text(24, 260, "手指 · Modbus", "teal", 16, 600, "start")
    return d.export()


def voice(theme, small):
    d = Diagram("从机载降噪到语音问答",
                "机载降噪后流式识别，最终文本去重后进入有界队列。后台检索决定回答、追问或不播报。",
                theme, 352 if small else 864, 488 if small else 286)
    d.title("实时语音问答", "G1  /  Audio", "teal")
    if small:
        for i, (name, verb, tone) in enumerate([
                ("机载降噪", "VAD 调节噪声谱 · Wiener", "teal"),
                ("云端流式识别", "定稿去重", "blue"),
                ("有界队列", "满时丢弃新结果", "purple"),
                ("后台检索", "结合得分、分差与机型", "blue")]):
            y = 47+66*i
            d.rect(17, y, 318, 48, "card", "edge", 8)
            d.text(30, y+30, name, tone, 15, 630, "start")
            d.text(322, y+30, verb, "sub", 14, 500, "end")
            if i < 3:
                d.path(f"M176 {y+50} v14")
        for j, (word, out, tone) in enumerate([("可靠命中","播报答案","teal"),("机型歧义","追问机型","purple"),("依据不足","跳过播报","sub")]):
            x = 14+111*j
            d.path(f"M176 295 V313 H{x+51} V331", "sub")
            d.box(x, 334, 102, out, word, tone, 64, 15)
        d.text(176, 433, "播报期间只接受停止口令", "teal", 15, 610)
        d.text(176, 459, "结束后短暂等待，再恢复问答", "sub", 14)
    else:
        d.strip(48, [("机载降噪", "VAD 调节 · Wiener", "teal"),
                     ("云端流式识别", "最终文本去重", "blue"),
                     ("有界队列", "满时丢弃新结果", "purple"),
                     ("后台检索", "得分、分差与机型", "blue")], 181, 22, 32)
        d.path("M751 115 V135 H148 V157", "sub")
        d.path("M432 135 V157", "sub")
        d.path("M718 135 V157", "sub")
        for j, (word, out, tone) in enumerate([("可靠命中","播报答案","teal"),("同一故障存在机型歧义","追问机型","purple"),("信息不足或匹配过弱","跳过播报","sub")]):
            d.box(22+285*j, 161, 251, out, word, tone, 60)
        d.text(432, 259, "播报期间只接受停止口令　·　结束后短暂等待，再恢复问答", "sub", 16)
    return d.export()


def nav(theme, small):
    d = Diagram("ROS 1 巡航中的任务与速度控制",
                "视觉线索交给任务状态机。到点和播放回执控制任务进度，TEB 速度指令经激光保护后发到底盘。",
                theme, 352 if small else 864, 425 if small else 275)
    d.title("巡航任务与速度控制", "ROS 1", "purple")
    if small:
        d.box(17, 52, 142, "视觉线索", "无效时换位补拍", "blue", 59, 16)
        d.path("M161 82 H190")
        d.box(193, 52, 142, "任务状态机", "选择下一站", "blue", 59, 16)
        d.path("M264 113 V129 H176 V144")
        d.box(17, 147, 318, "move_base  /  TEB", tone="purple", height=45, size=16)
        for j, (name, a, b, label, tone) in enumerate([
           ("任务进度","到点判定","位置与朝向","播报与回执","blue"),
           ("底盘速度","激光限速","间隙与 TTC","底盘执行","teal")]):
            x = 17+176*j
            d.path(f"M176 194 V207 H{x+71} V221", tone)
            d.text(x+71, 246, name, tone, 15, 630)
            d.box(x, 261, 142, a, b, tone, 59, 16)
            d.path(f"M{x+71} 322 V344", tone)
            d.box(x, 347, 142, label, tone=tone, height=48, size=15)
    else:
        d.strip(49,[("视觉线索","无效时换位补拍","blue"),("任务状态机","选择下一站","blue"),
                    ("move_base","TEB 局部规划","purple")], 174, 24, 32)
        d.path("M612 81 H640")
        d.box(643, 49, 197, "到点判定", "位置与朝向", "blue")
        d.path("M741 116 V163","blue")
        d.box(643, 166, 197, "播报与回执", "Python ↔ C++", "blue")
        d.path("M523 116 V163", "teal")
        d.box(436, 166, 174, "激光限速", "间隙与 TTC", "teal")
        d.path("M434 198 H401", "teal")
        d.box(230, 166, 168, "底盘执行", "保护后的速度", "teal")
        d.text(25, 189, "任务进度", "blue", 16, 620, "start")
        d.text(25, 219, "速度指令", "teal", 16, 620, "start")
        d.rect(108, 181, 54, 4, "blue", r=2)
        d.rect(108, 211, 54, 4, "teal", r=2)
    return d.export()


def export(dest=DEST):
    dest.mkdir(parents=True, exist_ok=True)
    for name, func in (("arm", arm), ("voice", voice), ("nav", nav)):
        for theme in THEMES:
            for size in ("small", "wide"):
                (dest / f"{name}-{theme}-{size}.svg").write_text(
                    func(theme, size == "small"), encoding="utf-8")


if __name__ == "__main__":
    export()
