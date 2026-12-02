# local-vision-playbook

把**百度文心 Unlimited-SVG** 在 Windows 上落成"双击即用"的本地图片转矢量工具：
拖入一张图，出来一个分好层、文字可编辑的 SVG。全部离线，不调任何 API。

> 模型侧一切归功于百度 ERNIE 多模态团队（MIT 许可）。本仓库只负责**让它在这台机器上稳定跑起来、用得顺手**。

---

## 能做什么

| 输入 | 输出 | 实测耗时（4070 Ti SUPER 16GB） |
|---|---|---|
| 图标、线稿、扁平 UI 图 | 分组命名的 path，几何精确 | 13–25 秒 |
| CAD 图纸、流程框图、论文配图 | `<rect>` + `<text>` + 连线箭头 | 17–22 秒 |
| 卡通插画、表情包 | 大量 path，带图层分组 | 61–159 秒 |
| 照片、3D 渲染 | 大色块近似，精度最低 | 132–274 秒 |

关键点：**图里的文字会变成真正的 `<text>` 元素**，不是描边路径。可以直接在 Illustrator / Figma 里改字。

## 不能做什么

- **不是描边工具**。它理解画面后"重画"，不是沿像素边缘取点，所以位置会漂、比例会偏。要像素级还原请用 potrace / vtracer。
- **复杂插画有 token 天花板**。一次最多输出 24000–30000 个 token，元素极密的图会被硬截断，拿不到完整 SVG。
- **不保证一次成型**。温度设 0 会让插画退化成坐标刷屏（实测熊猫 760 个 path 全是重复坐标），默认已给到 0.6。

## 快速开始

已装好的机器上，直接双击桌面上的 **`图片转SVG.exe`**。

也可以把图片或文件夹**拖到图标上**，启动后自动排队转换。

第一次在别的机器上部署：

```bash
# 1. 依赖（Windows / NVIDIA，需 Python 3.12）
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe \
  torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124
uv pip install --python .venv/Scripts/python.exe \
  transformers==4.46.3 tokenizers==0.20.3 safetensors==0.8.0 pillow==13.0.0 \
  einops==0.8.2 addict==2.4.0 easydict==1.14 accelerate==1.16.0 \
  requests==2.34.2 huggingface_hub==0.36.0

# 2. 权重（约 6.69 GB，走国内镜像）
#    hf-mirror.com 或 modelscope.cn 的 baidu/Unlimited-SVG，落到 models/Unlimited-SVG/
```

细节见 [docs/usage.md](docs/usage.md)，环境坑见 [docs/pitfalls/](docs/pitfalls/)。

## 三个入口

| 场景 | 用哪个 |
|---|---|
| 日常用 | 桌面 `图片转SVG.exe`（tkinter 界面，管服务、排队、进度、取消） |
| 写脚本 / 接别的程序 | `python server/app.py --port 8788`，HTTP 接口见下 |
| 单张图调试 | `python scripts/infer_local.py 图.png -o out/` |

HTTP 接口（只绑 127.0.0.1）：

```
GET    /health              # 模型状态、队列深度、显存占用
POST   /convert             # {image, size, temperature, max_new_tokens} -> 202
GET    /jobs/<id>           # status / tokens / tokens_per_s / elapsed_s
DELETE /jobs/<id>           # 取消（在下一个 token 边界停下）
GET    /jobs/<id>/svg       # 取结果
```

## 预设

界面顶部下拉框，选中即套用并显示该预设的特点。

| 预设 | 温度 | token 上限 | 尺寸 | 适合 |
|---|---|---|---|---|
| 图标 / 线稿 | 0.2 | 10000 | 2048 | Logo、单色图标、扁平 UI 小图 |
| 图纸 / 框图 | 0.2 | 16000 | 2048 | CAD、流程图、论文配图 |
| 卡通插画 | 0.6 | 24000 | 2048 | 卡通动物、表情包、扁平插画 |
| 照片 / 实景 | 0.7 | 16000 | 2048 | 真实照片、3D 渲染 |
| 12GB 省显存 | 0.6 | 20000 | 1024 | 12GB 显卡，或 16GB 卡要同时跑别的 |

## 显存与性能（实测，不是估算）

| 指标 | 数值 |
|---|---|
| 模型常驻显存 | **6457 MiB**（bf16 权重） |
| `size=2048` 推理峰值 | **12972 MiB** —— 视觉编码器瞬时再吃约 6.5 GB |
| `size=1024` 推理峰值 | **6930–7070 MiB** |
| 生成速度 | **47–48 token/s**（全流程稳定） |
| 冷加载 | 10.7–12.6 秒（E 盘机械硬盘） |

结论：**16GB 卡跑 2048 没问题；12GB 卡必须降到 1024**，且 `max_new_tokens` 不能跟着压——压到 6000 复杂图直接截断。

## 目录

```
gui/          launcher.py（界面）· boot.py（exe 引导器）
server/       engine.py（常驻模型 + 队列）· app.py（HTTP 路由）
scripts/      infer_local.py（单图）· make_samples.py（测试集）
              make_report*.py（报告）· test_service.py（服务验收）
              progress_server.py（部署进度面板）
schema/       taxonomy.json · sources.json · kit.lock.json
docs/         使用手册 + 坑位 + 生成索引
tools/        repo-kit（检查工具，勿手改）
assets/       app.ico
```

`models/` `.venv/` `out/` `dist/` 不进版本库，见 [.gitignore](.gitignore)。

## 硬件

- Windows 10/11，NVIDIA 显卡，**16GB 显存推荐，12GB 需 size=1024**
- 磁盘：模型 6.7 GB + venv 约 4.6 GB
- 驱动：实测 621.47 / CUDA UMD 13.5

## 许可与出处

- 模型：`baidu/Unlimited-SVG`，**MIT**。GitHub `baidu/Unlimited-SVG`，HuggingFace `baidu/Unlimited-SVG`。
- 本仓库代码：见 [LICENSE](LICENSE)。

## 校验

```bash
python tools/repo-kit/check_repo.py --root .
python tools/repo-kit/generate.py --root . --check
pwsh tools/update-repo-kit.ps1 -Check
```
