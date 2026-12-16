# 机器人软件与真机项目

[G1 抓瓶](projects/manipulation.md) · [语音问答](projects/voice.md) · [巡航](projects/navigation.md) · [运行示例](examples/README.md)

## [01　G1 左臂与灵巧手协同抓瓶](projects/manipulation.md)

**G1 抓起水瓶，移到箱口松手，再空手收臂。** 我用 Python 协调左臂五个关节与 Revo2 灵巧手。按视觉提示人工摆位后，左臂执行固定轨迹。

**[48 秒实拍](media/g1-transfer.mp4)** · [关键帧](media/sequence.jpg) · [完整时序](examples/arm_hand.md) · [示例源码](examples/arm_hand.py)

<a href="media/g1-transfer.mp4"><picture>
  <source media="(max-width: 560px)" srcset="media/held.jpg">
  <img src="media/sequence.jpg" alt="G1 沿固定轨迹抓起水瓶。实拍第 23 秒可见瓶底已离开桌面。点击播放完整动作。">
</picture></a>

**手型切换，五轴保持。** 我把手臂和手指分阶段调度。图中是独立的合成指令。

<p align="center">
<a href="examples/arm_hand.md"><picture>
  <source media="(max-width: 665px) and (prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="figures/replay/pick-dark-small.png">
  <source media="(max-width: 665px) and (prefers-reduced-motion: reduce)" srcset="figures/replay/pick-light-small.png">
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="figures/replay/pick-dark-wide.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="figures/replay/pick-light-wide.png">
  <source media="(max-width: 665px) and (prefers-color-scheme: dark)" srcset="figures/replay/pick-dark-small.gif">
  <source media="(max-width: 665px)" srcset="figures/replay/pick-light-small.gif">
  <source media="(prefers-color-scheme: dark)" srcset="figures/replay/pick-dark-wide.gif">
  <img width="760" src="figures/replay/pick-light-wide.gif" alt="合成指令。预抓到抬臂的半速回放。五轴目标从 4.50 秒保持到 6.00 秒，拇指预备后发出握瓶指令，6.02 秒开始抬臂。">
</picture></a>
</p>

```python
PICK = (
    Phase("reach", 75, arm=REACH),
    Phase("thumb", 35, hand="ready"),
    Phase("close", 40, hand="grip"),
    Phase("lift",  60, arm=LIFT),
)
```

[Python 示例](examples/arm_hand.py)中，`thumb` 和 `close` 只改变手型。五轴保持预抓目标 1.50 秒（75 步），进入 `lift` 后开始插值。手型继续保持握紧。

<details>
<summary>核心实现 · 保持目标与检查指令冲突</summary>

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

示例把五轴目标、手型和控制权重分成三类。`replace` 只替换本段指定的一类，其余沿用上一段的末值。`0.0` 是有效的交还权重，只有 `None` 表示保持。

</details>

[真机控制](projects/manipulation.md) · [完整回放与插值](examples/arm_hand.md) · [时序测试](tests/test_arm_hand.py)

## [02　G1 实时语音问答](projects/voice.md)

**用户说出问题，G1 检索并播报答案，播报中支持口令打断。** 我开发了流式降噪前端和异步问答模块。机载处理 20 ms 音频帧时，纯计算耗时 **P95 为 6.07 ms**。10 秒纯风噪回放中，RMS 电平下降 **13.13 dB**。

[从麦克风到播报](projects/voice.md) · [查看逐秒噪声电平](measurements/fan-levels.csv)

## [03　ROS 1 自主巡航](projects/navigation.md)

**小车按视觉线索选择任务点，到点后触发播报。** 我开发了巡航状态机，在 `move_base` 和底盘之间加入激光限速节点，靠墙减速时保留沿墙分量。一次实车复测中，**4 处线索均识别正确**。

[任务调度与速度保护](projects/navigation.md) · [单墙限速示例](examples/wall_velocity.py)

---

### [在电脑上复现控制逻辑](examples/README.md)

[臂手协同](examples/arm_hand.md) · [摆位判断](examples/placement.py) · [速度分解](examples/wall_velocity.py)　使用合成输入与 Python 标准库。
