[← 作品集](../README.md)　/　离线示例

# 三个可以离线运行的控制示例

在作品集根目录运行下面的命令。需要 Python 3.9 或更新版本，无第三方依赖。示例在 Codex 协助下为作品集单独编写，默认使用合成输入，不连接机器人。

## 1　五轴目标怎样配合手型切换

[直接看时序回放](arm_hand.md) · [控制代码](arm_hand.py) · [边界测试](../tests/test_arm_hand.py)

```bash
python3 examples/arm_hand.py
python3 examples/arm_hand_view.py --html replay.html
```

打开 `replay.html`，拖到 **4.50–6.00 秒**，对照阶段表查看五轴保持和手型变化。切换到闭合前中断，观察程序如何跳过抬起阶段。时间均来自合成指令。

## 2　深度很稳定，为什么还要挪瓶子

```bash
python3 examples/placement.py
```

[三组样例](synthetic_placements.csv)的组内深度极差都是 4 mm。[判定程序](placement.py)同时检查相机坐标的三轴偏差（mm）和图像中心的两轴偏差（px）。

| 组别 | 改变的条件 | 提示 |
| --- | --- | --- |
| center | 各轴偏差为 0 | 就位 |
| pixel | 水平像素偏差为 10 px | 微调 |
| far | 深度偏差为 90 mm | 重新摆放 |

将 pixel 组的 `du_px` 从 10 改为 8，观察内窗边界是否被包含。没有提供完整观测时，示例会报错。提示结果不向机械臂发出控制命令。

[用另一次静态测量的 8 组汇总和对应窗口复算](../measurements/README.md)

## 3　TTC 相同，为什么小车的动作不同

```bash
python3 examples/wall_velocity.py
```

[单墙模型](wall_velocity.py)假设墙位于正 x 方向，y 方向与墙平行。两个场景的碰撞时间都是 0.20 秒，沿墙初速度均为 0.30 m/s。

- 间隙 0.16 m，朝墙速度 0.80 m/s。输出为 **(0.24, 0.30) m/s**，保留沿墙速度。
- 间隙 0.104 m，朝墙速度 0.52 m/s。间隙与时间同时满足停止条件，输出为 **(0, 0) m/s**。

示例硬停止距离取 0.10 m，减速起点取 0.30 m，TTC 门槛取 0.25 s。单墙算例省略激光筛点、多障碍和转动，参数仅用于离线演示。

自定义输入依次是平面速度两分量、指向墙的法向量两分量、间隙。试着把朝墙速度改为负值。

```bash
python3 examples/wall_velocity.py --case -0.8 0.3 1 0 0.16
```

## 测试与补充练习

```bash
python3 -B -m unittest discover -s tests -v
python3 examples/depth_summary.py
python3 examples/event_check.py
```

[臂手控制](../tests/test_arm_hand.py)和[回放一致性](../tests/test_arm_view.py)分别检查时序和图表。[其余测试](../tests/test_examples.py)包含边界值、单位和列序、无效观测、旋转后的法向与切向分量、事件顺序与命令行入口。

另有两项基础练习。[深度统计](depth_summary.py)读取[合成深度](synthetic_depth.csv)，[事件检查](event_check.py)读取[合成事件](synthetic_events.csv)，从中找到重复播报和到点前播报。
