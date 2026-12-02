---
id: docs.generated.pitfalls
title: 踩坑索引
summary: 从 kind=pitfall 页面自动生成的失败模式索引；勿手改。
type: reference
kind: index
status: active
owner: "@platform"
source_type: doc
source: schema/taxonomy.json
last_reviewed: 2026-11-11
related: []
---

# 踩坑索引

> 生成文件，勿手改。运行 `python tools/repo-kit/generate.py --root . --write` 重建。
> 每个坑的权威内容在它自己的页面；本页只做导航。

## 未解决（5）

| 严重度 | 坑 | 症状 | scope | 曝光/采纳/事故 | status |
|---|---|---|---|---|---|
| critical | [PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用](../pitfalls/torch-cpu-on-windows.md) | 依赖装完没有报错，但 torch.cuda.is_available() 返回 False，模型一跑就说没 GPU。（+2 别名） | `general` | — | active |
| high | [权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get](../pitfalls/safetensors-no-metadata.md) | 加载模型时立刻崩，栈顶是 metadata.get("format")，报 'NoneType' object has no attribute 'get'。（+2 别名） | `project:local-vision-playbook` | — | active |
| high | [全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来](../pitfalls/tcl-library-pollution.md) | 任何 tkinter 程序启动即崩，报 Can't find a usable init.tcl，并扯到某个陌生目录。（+2 别名） | `general` | — | active |
| high | [温度 0 会让插画退化成重复坐标刷屏，画不满却仍不报错](../pitfalls/temperature-zero-degeneration.md) | 单张图跑了十几分钟，输出几万字符，末尾是一串重复数字，始终等不到完整的 </svg>。（+3 别名） | `project:local-vision-playbook` | — | active |
| high | [显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB](../pitfalls/vram-2048-spike.md) | 12GB 显卡一跑就 OOM，但看模型文件只有 6.7 GB，觉得不该装不下。（+2 别名） | `project:local-vision-playbook` | — | active |

## 已解决（0）

（无）

## 按适用范围

### `docs.usage`

- [PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用](../pitfalls/torch-cpu-on-windows.md)（critical）
- [权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get](../pitfalls/safetensors-no-metadata.md)（high）
- [全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来](../pitfalls/tcl-library-pollution.md)（high）
- [温度 0 会让插画退化成重复坐标刷屏，画不满却仍不报错](../pitfalls/temperature-zero-degeneration.md)（high）
- [显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB](../pitfalls/vram-2048-spike.md)（high）


## 按 scope

### `general`（2）

- [PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用](../pitfalls/torch-cpu-on-windows.md)（critical）
- [全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来](../pitfalls/tcl-library-pollution.md)（high）

### `project:local-vision-playbook`（3）

- [权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get](../pitfalls/safetensors-no-metadata.md)（high）
- [温度 0 会让插画退化成重复坐标刷屏，画不满却仍不报错](../pitfalls/temperature-zero-degeneration.md)（high）
- [显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB](../pitfalls/vram-2048-spike.md)（high）
