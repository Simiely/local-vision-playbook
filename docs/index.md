---
id: docs.index
title: 文档索引
summary: "local-vision-playbook 的人工导航；生成索引见 _generated/index.md。"
type: reference
kind: index
status: active
owner: "@wandou"
topics: [governance]
source_type: doc
source: README.md
last_reviewed: 2026-12-03
related: []
---
# 文档索引

本页只做人工导航；完整页面索引由生成器产出，见 [生成索引](_generated/index.md)。

## 开始

- [使用手册](usage.md) —— 从双击 exe 到接 HTTP 接口，含预设怎么选。
- [README](../README.md) —— 一页看懂能做什么、不能做什么、实测数字。

## 坑位

按「遇到什么现象」查，不要按技术栈查。

- [PyPI 的 torch 在 Windows 是 CPU 版](pitfalls/torch-cpu-on-windows.md) —— CUDA 不可用的第一嫌疑。
- [权重 safetensors 没有 metadata](pitfalls/safetensors-no-metadata.md) —— 加载时抛 `NoneType.get`。
- [温度 0 会让插画退化成坐标刷屏](pitfalls/temperature-zero-degeneration.md) —— 输出几万字符却没有完整的 `</svg>`。
- [TCL_LIBRARY 全局污染](pitfalls/tcl-library-pollution.md) —— tkinter 直接起不来。
- [2048 输入会多占 6.5 GB 显存](pitfalls/vram-2048-spike.md) —— 12GB 卡 OOM 的真因。

## 开发

- [DEVELOPMENT.md](../DEVELOPMENT.md) —— 环境、架构不变量、打包、排错表。
