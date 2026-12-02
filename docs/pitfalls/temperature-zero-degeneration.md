---
id: pitfalls.temperature-zero-degeneration
title: 温度 0 会让插画退化成重复坐标刷屏，画不满却仍不报错
summary: 贪心解码在元素密集的插画上陷入循环，吐几万字符却没有可用的 SVG。
type: how-to
kind: pitfall
status: active
owner: "@wandou"
severity: high
silence: silent
scope: project:local-vision-playbook
symptom: 单张图跑了十几分钟，输出几万字符，末尾是一串重复数字，始终等不到完整的 </svg>。
symptoms:
  - 跑满 max_new_tokens 仍未结束
  - 输出里出现大量重复坐标
  - SVG 里全是零尺寸路径
cause: 贪心解码（do_sample=False）在长序列上容易进入重复子序列；插画元素多、序列长，概率更高。模型本身没有截断保护。
detect: 检查输出尾部是否呈周期性重复（例如连续几十个相同数字）；或统计 path 数量是否远超同复杂度样本。
avoid: 插画与照片类一律用 0.6–0.7 的温度采样；温度 0 只用于图纸、图标这类几何要求高的输入。
recover: 换温度重跑（0.6 起步）；若仍退化，降低输入尺寸减少元素数量。
applies_to: [docs.usage]
source_type: doc
source: gui/launcher.py
last_reviewed: 2026-12-03
confidence: high
related: []
---

# 温度 0 会让插画退化成重复坐标刷屏

## 症状

同一张卡通熊猫：

| 温度 | 耗时 | 输出 | path 数 | 结果 |
|---|---|---|---|---|
| 0 | **13 分钟** | 72597 字符 | 760 | 无完整 `</svg>`，失败 |
| 0.6 | 158 秒 | 16609 字符 | 104 | 正常 |

温度 0 的原始输出末尾长这样：

```
220 220 220 220 220 220 220 220 220 220 ...
```

## 根因

贪心解码每一步取最高概率 token，长序列上容易锁定到一个重复模式出不来。
插画元素多、序列长（上万 token），进入循环的概率显著高于图纸和图标。
温度 0 不会"更准"，只会"更死板"——死板到卡在同一个坐标上。

## 判据

```bash
tail -c 300 out/<job>/<name>.raw.txt
```

出现连续重复数字即命中；或比较同类样本的 `path` 数量差值超过一个数量级。

## 避免

- 插画 / 表情包 / 照片：温度 **0.6–0.7**。
- 图纸 / 图标：温度 **0.1–0.3**，几何精度靠低温，但别到 0。
- 界面里的「卡通插画」「照片 / 实景」两个预设已经带了这个值，不要手动调回 0。

## 恢复

1. 温度提到 0.6 重跑。
2. 仍退化就 `size=1024` 降低元素密度，再试。
3. 实在不行换更简单的构图——这类模型对"元素多且碎"的图本来就吃力。

## 证据

- 实测样本：`samples/animal_panda.png`，两次运行指标见 `.tools/metrics/`。
- 官方 README 亦提示：自然场景与照片使用 0.5–0.8 以避免重复循环。
