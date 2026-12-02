# CHANGELOG

## v1.0.0 · 2026-12-03

首个可用版本：本地图片转 SVG 的完整链路，从环境到桌面。

### 新增

- `server/engine.py`：模型常驻单例 + 单 worker 队列 + token 级进度 + 中途取消。
  实测模型加载 6457 MiB，取消在 token 边界生效，显存回落到基线无泄漏。
- `server/app.py`：本地 HTTP 服务（仅 127.0.0.1），5 个端点
  （health / convert / jobs / cancel / svg）。
- `gui/launcher.py`：tkinter 启动器。服务自启与复用、批量与文件夹、真实进度显示、
  5 个预设 + 自定义、参数辅助说明、配置落 `config.json`。
- `gui/boot.py` + PyInstaller：7.2 MB 单文件 exe，无控制台，已投放桌面。
- `scripts/infer_local.py`：单图入口，输出耗时 / 峰值显存 / token 数，可写 JSON 指标。
- `scripts/make_samples.py`：四类测试集，代码绘制可复现。
- `scripts/make_report.py` / `make_report_animals.py` / `make_pairs.py`：自包含对照报告。
- `scripts/test_service.py`：服务层三项验收。
- `scripts/progress_server.py`：部署期实时进度面板（服务端直出 HTML）。

### 实测基线（RTX 4070 Ti SUPER 16GB / bf16）

- 生成速度 **47–48 token/s**；冷加载 10.7–12.6 秒。
- 显存：模型常驻 **6457 MiB**；`size=2048` 峰值 **12972 MiB**；`size=1024` 峰值 **6930–7070 MiB**。
- 四类图：图标 13–25 秒、图纸 17–22 秒、表情包 13–25 秒、连续色调 132–274 秒。
- 卡通动物：企鹅 61 秒 / 斑马 159 秒 / 卡皮巴拉 127 秒 / 熊猫 159 秒（温度 0.6）。
- 中文被还原为真正的 `<text>` 元素，非描边路径。

### 已知限制

- 复杂插画受 24000–30000 token 上限约束，会截断。
- 温度 0 在插画上会退化成重复坐标（熊猫 760 个 path、72560 字符）。
- 12GB 显卡必须 `size=1024`，且不能同时压 `max_new_tokens`。
- GUI 不支持窗口内拖拽（tkinter 无原生 DnD），替代方案是拖到 exe 图标上。

### 修复的环境坑

- `TCL_LIBRARY` / `TK_LIBRARY` 全局污染导致 tkinter 崩溃 → `_sanitize_tcl_env()` 防御。
- PyPI 的 torch 在 Windows 为 CPU 构建 → 固定 cu124 源。
- 权重 safetensors 无 metadata → `safe_open` + `load_file` 兜底。

### 入库

- 按 repo-kit 2.10.0 / spec 3.0.0 `monorepo` profile 建仓，四件套齐备，
  `check_repo` / `generate --check` / `update-repo-kit -Check` 三项通过。
