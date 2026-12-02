# DEVELOPMENT.md

面向要改这个仓库的人（或 AI）。首次部署步骤见 [docs/usage.md](docs/usage.md)。

## 环境

| 项 | 值 | 说明 |
|---|---|---|
| Python | 3.12.13 | uv 管理的独立解释器，**不要用系统 3.13** |
| venv | `.venv/` | 项目内，删目录即回滚 |
| 权重 | `models/Unlimited-SVG/` | 6.69 GB，13 个文件，不进版本库 |
| 显存 | 16 GB 推荐 | 12 GB 需 `size=1024` |

装依赖：

```bash
uv pip install --python .venv/Scripts/python.exe \
  torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
```

`requirements.txt` 只放**运行/构建**依赖，文档依赖由 CI 显式安装（见 `.github/workflows/repo-check.yml`）。

## 架构

```
gui/launcher.py  ──HTTP──▶  server/app.py  ──▶  server/engine.py  ──▶  torch/transformers
      │                          │                      │
      └ 显示 token 进度 ◀────────┘                      └ 模型单例，只加载一次
```

三条不变量：

1. **模型只加载一次**。加载约 11 秒，任何"每请求加载"的实现都不可接受。
2. **进度必须是真实解码步数**。`StoppingCriteria` 每步累加 `job.tokens`，不用时间估算。
3. **取消在 token 边界生效**。抛 `Canceled` 中断 generate，不杀进程——杀进程要重加载 11 秒。

### 关键实现

- `engine.Engine._ensure_model()`：双重检查锁，并发提交时只会有一个线程加载。
- `engine._Progress(StoppingCriteria)`：同时承担计数与取消检查。
- `engine._run()`：包装 `model.generate` 注入 `stopping_criteria`，`finally` 里还原，
  避免污染后续任务。
- `app.Handler`：`ThreadingHTTPServer`，路径分发手写，不引框架。

## 测试

```bash
# 服务层三项验收：进度 / 排队 / 取消
.venv/Scripts/python.exe scripts/test_service.py

# 单图端到端（含耗时与峰值显存）
.venv/Scripts/python.exe scripts/infer_local.py samples/animal_penguin.png -o out/check

# 重建测试集与报告
.venv/Scripts/python.exe scripts/make_samples.py
.venv/Scripts/python.exe scripts/make_report.py
```

没有单元测试：这个项目的风险集中在**模型行为**与**显存**，这两项只能靠真跑。
验收脚本记录的是可复核的数字（token 数、峰值 MiB、SHA256），不是"看起来对"。

## 打包

```bash
.venv/Scripts/pyinstaller.exe --noconfirm --onefile --noconsole \
  --name "图片转SVG" --icon assets/app.ico \
  --distpath dist --workpath .tools/build --specpath .tools gui/boot.py
```

产物 7.2 MB。**exe 不含 Python 运行时逻辑**，只是把 `.venv/Scripts/pythonw.exe gui/launcher.py`
拉起来——所以改界面代码不需要重新打包，改 `boot.py` 才需要。

`boot.py` 找项目根的顺序：环境变量 `SVG_LOCAL_ROOT` → exe 所在目录及其父目录 → 编译期默认路径。
放桌面也能用，靠的是最后一条。

## 排错

| 现象 | 原因 | 处置 |
|---|---|---|
| `Torch not compiled with CUDA enabled` | 装到了 CPU 版 torch | 用 cu124 源重装 |
| `Can't find a usable init.tcl` | 全局 `TCL_LIBRARY` 污染 | 已内置 `_sanitize_tcl_env()` |
| `'NoneType' object has no attribute 'get'` | safetensors 无 metadata | 已内置 `safe_open` 兜底 |
| 输出没有 `</svg>` | token 预算耗尽 | 调高 `max_new_tokens` 或改用低复杂度预设思路 |
| 输出是海量重复坐标 | 温度过低导致退化 | 温度提到 0.6 以上 |
| 显存不足 OOM | `size=2048` 峰值 12.9 GB | 降到 `size=1024` |

## 版本与入库

```bash
python tools/repo-kit/check_repo.py --root .
python tools/repo-kit/generate.py --root . --check
pwsh tools/update-repo-kit.ps1 -Check
```

三条都过再提交；`docs/_generated/` 的变动是生成器写的，跟着一起提交。
