[← G1 抓瓶](../projects/manipulation.md) · [全部示例](README.md) · [Python 源码](arm_hand.py) · [时序测试](../tests/test_arm_hand.py)

# G1 臂手协同 · 从接管到交还

**拇指预备和五指闭合时，左臂保持预抓目标。抬臂时，手型保持握紧。** 下图直接回放正常流程的合成指令。蓝色实线和绿色虚线分别表示肩俯仰和肘关节目标，底部紫线表示控制权重。

<p align="center">
<picture>
  <source media="(max-width: 665px) and (prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="../figures/replay/cycle-dark-small.png">
  <source media="(max-width: 665px) and (prefers-reduced-motion: reduce)" srcset="../figures/replay/cycle-light-small.png">
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="../figures/replay/cycle-dark-wide.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="../figures/replay/cycle-light-wide.png">
  <source media="(max-width: 665px) and (prefers-color-scheme: dark)" srcset="../figures/replay/cycle-dark-small.gif">
  <source media="(max-width: 665px)" srcset="../figures/replay/cycle-light-small.gif">
  <source media="(prefers-color-scheme: dark)" srcset="../figures/replay/cycle-dark-wide.gif">
  <img width="760" src="../figures/replay/cycle-light-wide.gif" alt="合成指令。完整指令回放。接管和交还控制时权重渐变，手臂保持起姿。手型在预抓和松手阶段切换。">
</picture>
</p>

紫色区间对应预抓位的手型切换。接管时权重从 0 升到 1，交还时从 1 降到 0。这两段内五轴均保持起姿。

本示例在 Codex 协助下独立编写，使用归一化目标和合成事件，不连接硬件。时间轴与实拍独立。[看同一镜头的 48 秒实拍](../media/g1-transfer.mp4)。

## 1　把预抓拆成四段

```python
PICK = (
    Phase("reach", 75, arm=REACH),
    Phase("thumb", 35, hand="ready"),
    Phase("close", 40, hand="grip"),
    Phase("lift",  60, arm=LIFT),
)
```

`reach` 插值到预抓位，`thumb` 和 `close` 只指定手型，`lift` 才给出新的五轴目标。每个时间步代表 20 ms，35 步预备和 40 步闭合一共保持 1.50 秒。

| 合成时间 | 指令变化 | 五轴目标 |
| --- | --- | --- |
| 4.50 s | 伸展结束 | 到达 `REACH` |
| 4.52 s | 拇指预备 | 保持 |
| 5.22 s | 五指闭合 | 保持 |
| 6.02 s | 保持握瓶手型 | 开始向 `LIFT` 插值 |

## 2　让未指定的目标保持不变

```python
def target_for(start, phase):
    updates = {}
    for key in ("arm", "hand", "weight"):
        value = getattr(phase, key)
        if value is not None:
            updates[key] = value
    if len(updates) > 1:
        raise ValueError("mixed targets")
    return replace(start, **updates)
```

`replace` 复制上一阶段末尾的指令，只修改本段指定的字段。比如 `close` 只替换 `hand`，五轴和控制权重都被保留。交还时 `weight=0.0` 仍会生效。一次指定多类目标会抛出异常。

## 3　五轴共用同一插值进度

```python
def interpolate(start, goal, ticks):
    axes = tuple(zip(start.arm, goal.arm))
    w0, w1 = start.weight, goal.weight
    for k in range(1, ticks + 1):
        u = k / ticks
        arm = tuple(lerp(a, b, u)
                    for a, b in axes)
        weight = lerp(w0, w1, u)
        yield Command(arm, goal.hand, weight)
```

通过 `sample()` 校验目标和步数后，插值从 `k=1` 开始，到 `k=ticks` 精确返回目标。每段省去重复的起始点。手型是离散指令，关节和权重分别在各自的阶段做线性插值。

这里按 20 ms 步长生成离线序列。真机程序的标称控制频率为 50 Hz，实际发送周期和抖动需要单独测量。

## 4　如何判断可以抬臂

示例按阶段推进。正常和拇指反馈缺失两种情形的所有动作指令相同。后者在第 261 帧记录一次告警，依然发出握瓶指令。程序没有用接触或抓持反馈确认抓稳。

<details>
<summary>对比反馈缺失和闭合前中断</summary>

| 情形 | 5.22 s 的指令 | 后续动作 |
| --- | --- | --- |
| 正常 | 握紧 | 抬起、转移、张手、回撤 |
| 拇指反馈缺失 | 告警并握紧 | 继续正常动作 |
| 闭合前中断 | 张手 | 从预抓位折臂外撤，跳过握瓶和抬起 |

```python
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
```

只在拇指预备结束时注入事件。示例假设起姿检查通过，其他阶段的故障处理见[真机控制说明](../projects/manipulation.md)。

</details>

## 在电脑上逐帧查看

在作品集根目录运行以下命令。使用 Python 3.9 或更高版本的标准库。

```bash
python3 examples/arm_hand_view.py --html replay.html
```

打开 `replay.html`，切换三种情形。按方向键逐帧对照指令和源码，或在任意时刻选看阶段表、目标保持、插值和异常分支。若文件已存在，请换一个输出名。

<details>
<summary>导出指令、运行测试或重新生成图形</summary>

```bash
python3 examples/arm_hand.py
python3 examples/arm_hand.py --case thumb_missing
python3 examples/arm_hand.py --case interrupted --csv abort.csv
python3 -B -m unittest discover -s tests -v
```

正常和告警各有 701 个采样点，中断有 511 个，均含第 0 帧。CSV 包含阶段、时间、控制权重、手型、五轴目标与事件。动图按展示帧率取样，逐帧检查请使用离线回放或 CSV。

[控制测试](../tests/test_arm_hand.py) · [图表与源码测试](../tests/test_arm_view.py) · [回放生成器](arm_hand_view.py) · [页面模板](replay.html.in)

```bash
python3 examples/arm_hand_view.py --figures figures
python3 tools/draw_systems.py
```

以上命令会刷新同名的静态时序图和[技术架构图](../tools/draw_systems.py)。单独重绘 README 动图还需 Node.js、`@napi-rs/canvas`、中文字体和含调色板滤镜的 FFmpeg。运行 [动图生成器](../tools/render_timing.cjs) 会从同一份 Python 示例读取合成指令，写入新目录。

```bash
node tools/render_timing.cjs rendered
```

</details>
