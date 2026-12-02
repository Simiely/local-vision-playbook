---
id: docs.usage
title: 使用手册
summary: 从双击 exe 到接 HTTP 接口，以及五类输入该怎么选预设。
type: how-to
kind: note
status: active
owner: "@wandou"
topics: [deployment, image-to-svg]
source_type: doc
source: gui/launcher.py
last_reviewed: 2026-12-03
related: []
---
# 使用手册

## 三条路，选一条

| 你是 | 用什么 |
|---|---|
| 平时转几张图 | 双击桌面 `图片转SVG.exe` |
| 要批量或接进别的工具 | HTTP 接口（见文末） |
| 只转一张、要看详细指标 | `scripts/infer_local.py` |

## 图形界面

打开后：

1. 顶部状态点变绿、显示「服务已在运行」就可以用了。第一次启动要等模型加载，约 11 秒。
2. 点「添加图片」（可多选）或「添加文件夹」。**也可以把图拖到 exe 图标上**，
   启动后自动排队——这是最快的方式。
3. 表格里每行会走：排队中 → 转换中 → 完成。`token` 列是真在涨的数字，
   `tok/s` 约 47，`耗时` 累计到结束。
4. 完成后双击那一行，用浏览器打开生成的 SVG；点「打开输出目录」可看全部产物。

关窗口会把本程序拉起的服务一起收掉，不留后台进程。

### 预设怎么选

先看你的图属于哪类，不是看它"好不好看"：

| 你的图 | 选 | 为什么 |
|---|---|---|
| 图标、单色线稿、扁平 UI | 图标 / 线稿 | 形状少，低温保几何；高温反而乱 |
| CAD、流程图、论文配图 | 图纸 / 框图 | 需要保住文字和连线关系 |
| 卡通动物、表情包、插画 | 卡通插画 | 元素多，必须 0.6 以上防退化 |
| 照片、3D 渲染 | 照片 / 实景 | 连续色调，越高越不容易塌成色块 |
| 12GB 显卡 | 12GB 省显存 | `size=1024`，峰值从 12.9 GB 降到 7 GB |

拿不准就先用「卡通插画」，它是覆盖面最宽的一档。

### 什么时候要改参数

只在这三种情况下手动改：

- **输出被截断**（没有完整的 `</svg>`，或表格结果列写"失败"）：把 token 上限调到 30000。
- **画面糊成一团大色块**：确认尺寸是 2048，不是 1024。
- **小字看不清 / 细线丢了**：同上，或者换「图纸 / 框图」预设。

温度不是"越低越准"。实测温度 0 在插画上会让模型陷入重复，画 274 秒吐出一堆零尺寸路径。
默认 0.6 是有原因的。

## 命令行

单图，带指标：

```bash
.venv/Scripts/python.exe scripts/infer_local.py 图.png -o out/ \
  --temperature 0.6 --max-new-tokens 24000 --metrics out/m.json
```

12GB 机型加 `--size 1024`。

## HTTP 接口

```bash
.venv/Scripts/python.exe server/app.py --port 8788
```

```bash
curl -X POST http://127.0.0.1:8788/convert \
  -H "Content-Type: application/json" \
  -d '{"image":"E:/path/a.png","size":2048,"temperature":0.6,"max_new_tokens":24000}'
# -> 202 {"id":"...","status":"queued",...}

curl http://127.0.0.1:8788/jobs/<id>        # 轮询 tokens / tokens_per_s
curl -X DELETE http://127.0.0.1:8788/jobs/<id>   # 取消，下个 token 边界停下
curl http://127.0.0.1:8788/jobs/<id>/svg -o a.svg
```

服务只绑 `127.0.0.1`，外网访问不到。模型常驻，第一个请求不用等加载。

## 常见报错

见 [DEVELOPMENT.md 的排错表](../DEVELOPMENT.md#排错)，以及 [坑位目录](pitfalls/)。
