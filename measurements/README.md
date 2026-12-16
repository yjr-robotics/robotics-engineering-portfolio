[← 作品集](../README.md)　/　测量说明

# 两组独立的机载与相机测量

## 静态 RGB-D 摆位

[摆位汇总](placements.csv)每行代表同一静态摆位下 20 帧有效观测。F1–F4 为四个固定摆位，REF 是参考摆位，R1–R3 为另外三个摆位。坐标偏差由组均值减去 REF 均值得到，三轴坐标用毫米，图像中心两轴用像素。

在作品集根目录运行[摆位示例](../examples/placement.py)，显式传入这次比较所用的内、外窗口。

```bash
python3 examples/placement.py measurements/placements.csv \
  --inner 15 20 30 12 12 \
  --outer 40 40 80 45 45
```

| 提示 | 摆位 |
| --- | --- |
| 内窗以内 | REF、F4 |
| 需微调 | R2、R3 |
| 超出外窗 | F1、F2、F3、R1 |

REF 本身就定义了参考位置。逐组比较的是窗口与读数，8 组均没有对应的抓取成败标签。[返回抓瓶项目](../projects/manipulation.md)

## 纯风噪回放

[逐秒 RMS](fan-levels.csv)由同一组处理前后的 16 kHz 单声道 PCM 计算，每秒一个不重叠窗口，共 10 段。时间列为左闭右开的秒区间，后两列是相对于数字满刻度的 RMS 电平。

要复算整段电平，先把每秒的 dBFS 转成线性功率，再对等长窗口取平均。直接平均分贝值会得到不同结果。

```python
import csv
import math
from statistics import mean

with open("measurements/fan-levels.csv", encoding="utf-8") as stream:
    rows = list(csv.DictReader(stream))

def level(column):
    power = mean(10 ** (float(row[column]) / 10) for row in rows)
    return 10 * math.log10(power)

src = level("in_rms_dbfs")
dst = level("out_rms_dbfs")
print(round(src, 2), round(dst, 2), round(src - dst, 2))
```

复算结果为输入 −44.21 dBFS，输出 −57.34 dBFS，相差 13.13 dB。降噪程序的计时取自单独的重启后回归。[返回语音项目](../projects/voice.md)
