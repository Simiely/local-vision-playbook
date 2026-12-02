---
id: pitfalls.torch-cpu-on-windows
title: PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用
summary: 从默认源装 torch，拿到 2.6.0+cpu，cuda.is_available() 恒为 False。
type: how-to
kind: pitfall
status: active
owner: "@wandou"
severity: critical
silence: silent
scope: general
symptom: 依赖装完没有报错，但 torch.cuda.is_available() 返回 False，模型一跑就说没 GPU。
symptoms:
  - Torch not compiled with CUDA enabled
  - torch 版本号带 +cpu
cause: Windows 平台上 PyPI 分发的 torch 轮子是 CPU-only 构建；CUDA 轮子只发布在 download.pytorch.org。国内镜像同步的是 PyPI，所以同样只给 CPU 版。
detect: python -c "import torch;print(torch.__version__, torch.cuda.is_available())" —— 出现 +cpu 或 False 即命中。
avoid: 装 torch 时显式指定 --index-url https://download.pytorch.org/whl/cu124，不要依赖默认源。
recover: 用 --reinstall-package torch --reinstall-package torchvision 从 cu124 源重装，约 33 分钟（2.4 GiB 下载 + 落盘）。
applies_to: [docs.usage]
source_type: doc
source: DEVELOPMENT.md
last_reviewed: 2026-12-03
confidence: high
related: []
---

# PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用

## 症状

装依赖全程无报错，`uv pip install torch` 也显示成功。但一 import 就发现：

```
torch 2.6.0+cpu  cuda None  avail False
AssertionError: Torch not compiled with CUDA enabled
```

## 根因

PyPI 在 Windows 上只分发 CPU 构建。CUDA 轮子由 PyTorch 官方索引提供
（`download.pytorch.org/whl/cu124`），国内镜像同步的是 PyPI 内容，所以镜像再快也拿不到 CUDA 版。
阿里云的 `pytorch-wheels` 索引有轮子文件，但 uv 解析不了它的索引格式（No solution found）。

## 判据

```bash
python -c "import torch;print(torch.__version__, torch.cuda.is_available())"
```

输出含 `+cpu` 或 `False` 即命中；输出 `+cu124` 且 `True` 表示已修好。

## 避免

装 torch 永远带源：

```bash
uv pip install --python .venv/Scripts/python.exe \
  torch==2.6.0 torchvision==0.21.0 \
  --index-url https://download.pytorch.org/whl/cu124
```

其余包再单独从普通源装——混在一起会被 torch 源解析失败。

## 恢复

1. `--reinstall-package torch --reinstall-package torchvision` 重装。
2. 重跑上面那条判据确认 `+cu124`。
3. 清理 uv 缓存里的 CPU 轮子，避免下次又被复用。

## 证据

- 实测：首次安装得到 `2.6.0+cpu`，换源后 `2.6.0+cu124`，`cuda.is_available()=True`。
- 记录：`docs/usage.md`、`DEVELOPMENT.md` 排错表。
