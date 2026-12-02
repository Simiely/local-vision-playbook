---
id: pitfalls.vram-2048-spike
title: 显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB
summary: 模型常驻只 6457 MiB，但 size=2048 时视觉编码器把峰值顶到 12972 MiB。
type: how-to
kind: pitfall
status: active
owner: "@wandou"
severity: high
silence: error
scope: project:local-vision-playbook
symptom: 12GB 显卡一跑就 OOM，但看模型文件只有 6.7 GB，觉得不该装不下。
symptoms:
  - CUDA out of memory
  - 显存峰值恰好 12972 MiB 且每次都一样
cause: 2048×2048 输入被切成多块送进视觉编码器，激活值瞬时膨胀约 6.5 GB；这部分与权重无关，与序列长度也无关。
detect: 分别记录加载后与推理后的 torch.cuda.max_memory_allocated()——两者相差约 6.5 GB 即命中。
avoid: 12GB 机型固定 size=1024（峰值约 7 GB）；并且不要试图用压低 max_new_tokens 来省这部分显存。
recover: 改成 size=1024 重跑；若已 OOM，先结束进程确认显存回落，再启动。
applies_to: [docs.usage]
source_type: doc
source: server/engine.py
last_reviewed: 2026-12-03
confidence: high
related: []
---

# 显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB

## 症状

12GB 卡跑默认参数直接 OOM；但 `model-00001-of-000001.safetensors` 只有 6.67 GB，
按理说装得下。更迷惑的是：**每次跑的峰值都是 12972 MiB，一模一样**。

## 根因

峰值不是推理过程累积出来的，是**视觉编码器处理 2048×2048 时的瞬时激活**。
把加载段和推理段分开测就一目了然：

| 阶段 | size=2048 | size=1024 |
|---|---|---|
| 加载后 | 6457 MiB | 6457 MiB |
| 推理峰值 | **12972 MiB** | 6930–7070 MiB |

权重只占 6.46 GB，多出来的 6.5 GB 全是编码器激活。它和输出长度无关，
所以**压 max_new_tokens 完全没用**。

## 判据

在加载完成后 reset 一次峰值统计，推理完再读一次：

```python
torch.cuda.reset_peak_memory_stats()   # 加载后
# ... infer ...
print(torch.cuda.max_memory_allocated() / 1024**2)
```

两次差值约 6500 MiB 即命中。

## 避免

- 16GB 卡：`size=2048` 安全。
- 12GB 卡：固定 `size=1024`，界面里选「12GB 省显存」预设。
- 不要用降 token 上限来换显存，那是另一个维度。

## 恢复

1. 改 `size=1024` 重跑。
2. 若 OOM 后显存没释放，确认进程已退出（`nvidia-smi` 掉回基线）再启动。
3. 12GB 机型同时压 token 上限会截断复杂图，两者别一起用。

## 证据

- 实测：`paper` 图在 2048 峰值 12972 MiB，1024 峰值 6930 MiB；
  `tonal` 图在 1024 峰值 7070 MiB。
- 报告：`out/report-t050.html` 第二节「12GB 机型降级验证」。
