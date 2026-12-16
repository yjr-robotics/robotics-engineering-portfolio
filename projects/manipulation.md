[← 作品集](../README.md)　/　01　操作控制

# G1 左臂与 Revo2 灵巧手协同抓瓶

人工对位后，**G1 沿固定轨迹抓起水瓶，移到箱口松手，再空手收臂。** 我用 Python 编写控制程序，通过 `unitree_sdk2py` 下发左臂关节目标，经 Modbus 控制 Revo2 灵巧手。视觉只给人提供摆位提示。

**[48 秒实拍](../media/g1-transfer.mp4)** · [臂手时序](../examples/arm_hand.md) · [示例源码](../examples/arm_hand.py) · [测试](../tests/test_arm_hand.py)

<a href="../media/g1-transfer.mp4"><picture>
  <source media="(max-width: 560px)" srcset="../media/held.jpg">
  <img src="../media/sequence.jpg" alt="G1 沿固定轨迹抓起水瓶。实拍第 23 秒可见瓶底已离开桌面。点击播放完整动作。">
</picture></a>

**00:23**　瓶底离桌。**00:30–33**　手指在箱口张开。**00:46**　左臂空手撤回。

[三张关键帧](../media/sequence.jpg) · [另一次拍摄的包握近照](../media/hand-detail.jpg)

同一镜头记录了一次动作。箱壁挡住落点，无法判断瓶子是否放稳，也没有多次随机摆位的成功率数据。

## 切换手型时，怎样保持五轴目标

左臂通过 DDS 接收关节目标，灵巧手通过 Modbus 接收手型指令。我在预抓位保持左臂的五轴目标，先让拇指进入预备姿态，再下发五指闭合指令。**抬臂由闭合阶段结束触发，当前程序没有用抓持反馈确认瓶子已经握稳。**

<p align="center">
<a href="../examples/arm_hand.md"><picture>
  <source media="(max-width: 665px) and (prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="../figures/replay/pick-dark-small.png">
  <source media="(max-width: 665px) and (prefers-reduced-motion: reduce)" srcset="../figures/replay/pick-light-small.png">
  <source media="(prefers-color-scheme: dark) and (prefers-reduced-motion: reduce)" srcset="../figures/replay/pick-dark-wide.png">
  <source media="(prefers-reduced-motion: reduce)" srcset="../figures/replay/pick-light-wide.png">
  <source media="(max-width: 665px) and (prefers-color-scheme: dark)" srcset="../figures/replay/pick-dark-small.gif">
  <source media="(max-width: 665px)" srcset="../figures/replay/pick-light-small.gif">
  <source media="(prefers-color-scheme: dark)" srcset="../figures/replay/pick-dark-wide.gif">
  <img width="760" src="../figures/replay/pick-light-wide.gif" alt="合成指令。预抓到抬臂的半速回放。五轴目标从 4.50 秒保持到 6.00 秒，拇指预备后发出握瓶指令，6.02 秒开始抬臂。">
</picture></a>
</p>

合成示例在第 225 帧到达预抓目标，第 226 帧切换拇指预备，第 261 帧切换握瓶指令，第 301 帧才开始抬臂。示例时间与录像独立。

### 从阶段目标到五轴指令

在离线示例中，`target_for` 只更新当前阶段指定的指令。手型切换时，关节插值的起点和终点相同。抬臂时，五个关节共用进度 `u`，同时到达各自的目标。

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

插值从 `k = 1` 开始，上一段终点只保留一次。手型在新阶段的首个采样点切换，控制权重只在接管和交还阶段变化。

[阶段表与完整回放](../examples/arm_hand.md) · [Python 示例源码](../examples/arm_hand.py) · [检查保持和切换时刻](../tests/test_arm_hand.py)

## 真机接管与抓放流程

<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="../figures/arm-dark-small.svg">
  <source media="(max-width: 640px)" srcset="../figures/arm-light-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="../figures/arm-dark-wide.svg">
  <img src="../figures/arm-light-wide.svg" alt="保持当前姿态接管，再检查起姿。伸至瓶侧后，手臂在拇指预备和五指闭合期间保持目标。随后抬起、转移，在松手位张开手指，收臂后交还控制。">
</picture>

1. **接管控制。** 通过 Unitree SDK2 的 DDS 话题 `rt/lowstate` 读取当前关节角，先张手并保持测得的姿态，在 1 秒内把 `rt/arm_sdk` 控制权重从 0 升到 1。
2. **检查起姿。** 接管后比较当前姿态和预设起始姿态。接近起始位时直接进入动作，偏差在允许范围内时先缓慢回位，超限则退出正常抓取流程。
3. **分段抓放。** 肩部三轴、肘部和腕部滚转共 5 个关节按标称 50 Hz 做分段线性插值。手型切换安排在手臂保持目标的阶段，放开后折臂外撤，再逐步交还控制权。

<details>
<summary>反馈缺失或运行异常时，控制程序如何处理</summary>

拇指预备动作完成后会读取手指反馈。当前实现对读数缺失或拇指辅助轴未达阈值只记录警告，随后仍会下发握瓶指令。

进入异常处理时，程序先尝试张手，再根据接管状态和最后下发的关节目标决定是否回撤。已接管且接近起始位时直接交还控制，离开起始位时尝试折臂、外撤、回位再交还。通信中断时无法保证动作执行完成。

</details>

## 视觉如何持续跟踪同一只瓶子

**连续跟踪。** YOLOv8 给出多个候选框时，我结合置信度和相对上一帧的中心距离选择目标，再平滑更新检测框。短暂漏检时保留原目标。远处候选连续多帧出现在相近区域后才切换，减少单帧高分误检引起的跳变。

[![俯视检测画面，手指遮挡部分瓶身时仍可见检测框和中心点](../media/bottle-detection.jpg)](../media/bottle-detection.jpg)

这是另一段录屏里的检测输出。画面只说明该帧有框和中心点，无法用它推断跟踪稳定率或证明视觉闭环控制。

**摆位判定。** 取检测中心邻域内有效深度的中位数，结合相机内参反投影。将相机坐标的三轴偏差和图像中心的两轴偏差一起与参考位比较。五项都在内窗时提示就位，超出内窗但仍在外窗时提示微调，超出外窗时建议重新摆放。观测无效时不提供就位提示。

## 静态深度测量

每组固定瓶子采集 20 条有效观测。用组内最大深度减去最小深度，8 组极差在 **2–19 mm** 之间。极差描述读数波动，绝对定位精度需要外部真值。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../measurements/depth-dark.svg">
  <img width="450" src="../measurements/depth-light.svg" alt="8 组深度极差依次为 11、11、19、2、3、15、4 和 7.5 毫米。">
</picture>

**R2 组的深度极差仅 4 mm，平均深度却比参考位远 57.55 mm。** 这组读数虽稳定，摆位仍需调整。

[查看 8 组汇总](../measurements/placements.csv) · [复算摆位结果](../measurements/README.md)

[试运行合成摆位示例](../examples/README.md) · [下一个项目　G1 语音问答 →](voice.md)
