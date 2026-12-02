---
id: docs.generated.index
title: 生成索引
summary: 从 frontmatter 自动生成的导航；勿手改。
type: reference
kind: index
status: active
owner: "@platform"
source_type: doc
source: schema/taxonomy.json
last_reviewed: 2026-11-11
related: []
---

# 生成索引

> 生成文件，勿手改。运行 `python tools/repo-kit/generate.py --root . --write` 重建。

## 按 type

### how-to

| 页面 | kind | status | owner | tier | source |
|---|---|---|---|---|---|
| [使用手册](../usage.md) | note | active | @wandou | normal | `gui/launcher.py` |

### reference

| 页面 | kind | status | owner | tier | source |
|---|---|---|---|---|---|
| [文档索引](../index.md) | index | active | @wandou | normal | `README.md` |

## Pitfalls

| 坑 | severity | 症状 | applies_to | status |
|---|---|---|---|---|
| [PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用](../pitfalls/torch-cpu-on-windows.md) | critical | 依赖装完没有报错，但 torch.cuda.is_available() 返回 False，模型一跑就说没 GPU。 | `docs.usage` | active |
| [权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get](../pitfalls/safetensors-no-metadata.md) | high | 加载模型时立刻崩，栈顶是 metadata.get("format")，报 'NoneType' object has no attribute 'get'。 | `docs.usage` | active |
| [全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来](../pitfalls/tcl-library-pollution.md) | high | 任何 tkinter 程序启动即崩，报 Can't find a usable init.tcl，并扯到某个陌生目录。 | `docs.usage` | active |
| [温度 0 会让插画退化成重复坐标刷屏，画不满却仍不报错](../pitfalls/temperature-zero-degeneration.md) | high | 单张图跑了十几分钟，输出几万字符，末尾是一串重复数字，始终等不到完整的 </svg>。 | `docs.usage` | active |
| [显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB](../pitfalls/vram-2048-spike.md) | high | 12GB 显卡一跑就 OOM，但看模型文件只有 6.7 GB，觉得不该装不下。 | `docs.usage` | active |

## 全部页面

| id | 标题 | type | kind | status |
|---|---|---|---|---|
| `docs.index` | [文档索引](../index.md) | reference | index | active |
| `docs.usage` | [使用手册](../usage.md) | how-to | note | active |
| `pitfalls.safetensors-no-metadata` | [权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get](../pitfalls/safetensors-no-metadata.md) | how-to | pitfall | active |
| `pitfalls.tcl-library-pollution` | [全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来](../pitfalls/tcl-library-pollution.md) | how-to | pitfall | active |
| `pitfalls.temperature-zero-degeneration` | [温度 0 会让插画退化成重复坐标刷屏，画不满却仍不报错](../pitfalls/temperature-zero-degeneration.md) | how-to | pitfall | active |
| `pitfalls.torch-cpu-on-windows` | [PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用](../pitfalls/torch-cpu-on-windows.md) | how-to | pitfall | active |
| `pitfalls.vram-2048-spike` | [显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB](../pitfalls/vram-2048-spike.md) | how-to | pitfall | active |
