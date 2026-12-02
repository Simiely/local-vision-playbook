---
id: docs.generated.backlinks
title: 反向链接
summary: 从 related 与 pitfall 的 applies_to 自动派生的反向链接；勿手改。
type: reference
kind: index
status: active
owner: "@platform"
source_type: doc
source: schema/taxonomy.json
last_reviewed: 2026-11-11
related: []
---

# 反向链接

> 生成文件，勿手改。方向性关系只存一侧，本页是派生结果；对称关系按规范边去重。
> `applies_to` 是 pitfall 的专用字段，可指向页面 id 或技能 name；技能没有页面可链，故只出现在目标列。

| 目标 id / 技能 | 来源 id | 关系 | 来源页面 |
|---|---|---|---|
| `docs.usage` | [权重 safetensors 缺 header metadata 时，transformers 会抛 NoneType.get](../pitfalls/safetensors-no-metadata.md) | applies-to（反向：has-pitfall；来自 applies_to 字段） | `docs/pitfalls/safetensors-no-metadata.md` |
| `docs.usage` | [全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来](../pitfalls/tcl-library-pollution.md) | applies-to（反向：has-pitfall；来自 applies_to 字段） | `docs/pitfalls/tcl-library-pollution.md` |
| `docs.usage` | [温度 0 会让插画退化成重复坐标刷屏，画不满却仍不报错](../pitfalls/temperature-zero-degeneration.md) | applies-to（反向：has-pitfall；来自 applies_to 字段） | `docs/pitfalls/temperature-zero-degeneration.md` |
| `docs.usage` | [PyPI 的 torch 在 Windows 是 CPU 构建，装完 CUDA 不可用](../pitfalls/torch-cpu-on-windows.md) | applies-to（反向：has-pitfall；来自 applies_to 字段） | `docs/pitfalls/torch-cpu-on-windows.md` |
| `docs.usage` | [显存峰值由输入尺寸决定，2048 输入会瞬时多占 6.5 GB](../pitfalls/vram-2048-spike.md) | applies-to（反向：has-pitfall；来自 applies_to 字段） | `docs/pitfalls/vram-2048-spike.md` |
