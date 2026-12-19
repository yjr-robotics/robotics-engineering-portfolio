[← 作品集](../README.md)　/　02　人机交互

# G1 实时语音问答与播报打断

https://github.com/user-attachments/assets/b3bf6fe7-954d-4c2f-a7c5-ac01a0fb1e82

**模拟座舱实拍 · 40 秒**　[下载 4K 原版（153 MB，含可选中文字幕）](https://github.com/yjr-robotics/robotics-engineering-portfolio/releases/download/g1-voice-demo/G1-voice-demo-4K60-HDR.mp4)

两轮问答都保留了从提问到播报的实际等待时间。视频收音经轻度降噪和响度调整。

**口述问题后，G1 从本地知识库找到对应条目并播报。** 在另一次真机交互中，用户说出停止口令，机器人中断播报并恢复监听。

我负责人机协同交互模块，开发实时降噪前端和异步问答流程，接入本地检索与 G1 播报，后续迁移了云端流式语音识别接口。

<picture>
  <source media="(max-width: 640px) and (prefers-color-scheme: dark)" srcset="../figures/voice-dark-small.svg">
  <source media="(max-width: 640px)" srcset="../figures/voice-light-small.svg">
  <source media="(prefers-color-scheme: dark)" srcset="../figures/voice-dark-wide.svg">
  <img src="../figures/voice-light-wide.svg" alt="机载降噪与云端流式识别通过有界队列衔接后台检索。根据机型、匹配得分和分差，选择播报、追问机型或跳过。">
</picture>

## 机载测量

**噪声电平。** 在 G1 机载计算机上回放 10 秒纯风噪，整段 RMS 由 −44.21 降到 −57.34 dBFS，相差 **13.13 dB**。纯噪声里没有人声，不能从这组数值推断语音质量或识别字错率的变化。

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="../measurements/levels-dark.svg">
  <img width="460" src="../measurements/levels-light.svg" alt="10 秒内每秒的输入、输出 RMS 电平，输出在前几秒存在波动。分段结果来自配对的纯风噪回放。">
</picture>

[逐秒 RMS 汇总](../measurements/fan-levels.csv) · [计算方法](../measurements/README.md)

**前端耗时。** 重启后的一次机载回归使用 20 ms 输入帧。下表两项来自同一次回归，计时都截至降噪前端输出。

| 计时范围 | P95 |
| --- | ---: |
| 每帧纯计算 | 6.07 ms |
| 计算加 16 ms 算法延迟 | 22.07 ms |

20 ms 是输入帧长。识别、排队、检索和播放仍需另外计时。

## 说话时，放慢噪声谱更新

持续运转的风扇会改变麦克风的噪声底。若把说话声也计入噪声估计，滤波器可能削弱用户的声音。我利用语音活动检测（VAD）控制噪声谱的更新速度。

- **起始估计。** 以机身风噪录音的频谱为初值，用启动后的 2 秒安静段适应现场。
- **流式处理。** 对 16 kHz 单声道输入做高通和谱线陷波，再用 512 点短时傅里叶变换、256 点帧移计算 Wiener 增益。
- **随语音状态调整。** 检测到候选语音或正在说话时，平滑系数从 0.94 增至 0.998，每次新观测的权重由 6% 降至 0.2%。

## 什么时候回答，什么时候追问

**识别回调与后台问答分开执行。** 识别回调只处理最终结果，滤掉重复文本。遇到累积转写时，去掉已处理的前缀，将新增内容以非阻塞方式写入有界队列。工作线程负责检索和播报。队列已满时丢弃新结果并计数，过载时可能漏答。

**检索同时看得分与候选差距。** 我用字符 n-gram 和问题里的机型信息给本地条目排序，区分下面三种处理方式。

- **追问。** 用户没有说明机型，靠前条目描述相同故障、处理方式因机型而异且分数接近时，先请用户补充机型。
- **播报。** 排除上述歧义后，唯一精确匹配且排在首位的条目可以直接回答。模糊匹配则要求首选得分和领先第二名的分差都达标。
- **不播报。** 故障信息不足、得分偏低或普通候选差距过小时，跳过本次回答。

<details>
<summary>同音字和转写错误会不会让检索选错条目？</summary>

我用 60 条预设文本核对返回条目。口语改写、同音字替换和模拟转写错误各 20 条，均命中预期条目。另有 30 条非目标输入，均被拒绝。

这些问法对应 46 条来源记录。回归时直接输入文本，跳过麦克风和语音识别，结果只说明这批已知用例的检索行为。

</details>

**避免把回声当成新问题。** 播报时只保留停止类口令，抑制旧识别会话迟到的结果，并在结束后短暂等待再恢复正常问答。

[用合成事件检查重复播报](../examples/event_check.py) · [下一个项目　ROS 1 自主巡航 →](navigation.md)
