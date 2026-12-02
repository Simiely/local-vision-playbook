# AGENTS.md · local-vision-playbook 项目规则

> 📌 **文档基线**：2026-12-03（`initial`）—— 由 knowledge-base 单项目规范建仓
> **更新文档/代码后，请更新此行**（日期 + 新 commit hash），并在 CHANGELOG 追加版本

本仓库是「本地视觉大模型部署」参考库。第一个落地模型是百度的 Unlimited-SVG（图片转 SVG），
后续视觉类模型按同一套骨架往里加。回答相关问题前先读这份，再读 [docs/index.md](docs/index.md)。

## 技术栈

- Python 3.12（uv 管理的独立 CPython，不碰系统 3.13）
- torch 2.6.0+cu124 / transformers 4.46.3 / tokenizers 0.20.3 / safetensors 0.8.0
- **attn_implementation="eager"**：模型代码不硬依赖 flash-attn，Windows 才能原生跑
- GUI 只用 tkinter，服务只用 `http.server`，两者都零第三方依赖
- 打包用 PyInstaller onefile，exe 只含引导器，不打包 torch

## 关键坑（代码里看不出的，全部实测过）

1. **PyPI 的 torch 在 Windows 是 CPU 构建**（`2.6.0+cpu`，`cuda.is_available()` 为 False）。
   必须 `--index-url https://download.pytorch.org/whl/cu124`。腾讯镜像给的是 CPU 版，
   阿里云 `pytorch-wheels` 索引 uv 解析不了。
2. **权重 safetensors header 没有 metadata**，transformers 4.46 会在
   `metadata.get("format")` 抛 `AttributeError`。必须 `safe_open(...).metadata() is None`
   → `load_file()` 显式注入 state_dict。官方 README 有这段，别漏。
3. **温度 0 会让插画退化成坐标刷屏**。实测熊猫：760 个 path、7.2 万字符、末尾全是重复的
   `220 220 220`，跑满 30000 token 仍无 `</svg>`。插画/照片一律 0.6–0.7。
4. **显存峰值由输入尺寸决定，不是模型本身**。模型常驻 6457 MiB，`size=2048` 时视觉编码器
   瞬时再吃 6.5 GB 顶到 12972 MiB；`size=1024` 只有约 7000 MiB。降级只能压 size，不能压 token 上限。
5. **`TCL_LIBRARY` / `TK_LIBRARY` 被别的打包程序设成了全局变量**（指向 Tcl 8.6.12），
   与 Python 3.12 自带的 8.6.15 冲突，`tk.Tk()` 直接崩。`gui/launcher.py::_sanitize_tcl_env`
   已做防御，别删。

## 约定

- 中文文档；标题与文件名一致，不带空格
- 改真源时，**同一个 PR** 带上所有引用它的文档
- 同一命令、清单、报错表只允许一个权威位置；别处链接，不复制
- 未验证的内容不写进正文；确需提及就标「暂未验证」
- `docs/_generated/` 由生成器产出，不要手改
- **性能数字必须带实测来源**，不允许写"大约""应该"。基准表在 README，样本在 `samples/`
- 调参前先看 [docs/pitfalls/](docs/pitfalls/)：三个坑都是花了时间才定位的

## 常用命令

```bash
# 校验（入库前必跑）
python tools/repo-kit/check_repo.py --root .
python tools/repo-kit/generate.py --root . --check
pwsh tools/update-repo-kit.ps1 -Check

# 跑起来
.venv/Scripts/python.exe server/app.py --port 8788
.venv/Scripts/pythonw.exe gui/launcher.py

# 重建产物
.venv/Scripts/pyinstaller.exe --onefile --noconsole --name "图片转SVG" \
  --icon assets/app.ico gui/boot.py
```

## 结构边界

- `gui/` 只管交互，不碰模型；所有推理都走 `server/` 的 HTTP 接口
- `server/engine.py` 是唯一持有模型的模块，模型只加载一次
- `scripts/` 放一次性工具与验收脚本，可以被删掉不影响主流程
- `tools/repo-kit/` 是外部安装的检查工具，**不要手改**，升级走 `update-repo-kit.ps1`

## 当前规模

- 页面：见 [docs/index.md](docs/index.md) 与生成索引
- 坑位：4 篇（见 `docs/pitfalls/`）
- 词表版本：2.10.0（spec 3.0.0）

## 边界

机器只保结构、链接、真源与新鲜度；语义正确性靠人审。不要把本文件写成第二本规范。
