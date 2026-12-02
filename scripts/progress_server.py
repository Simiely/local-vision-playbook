"""本地部署进度面板：服务端直出数据，整页自刷新（不依赖前端 fetch）。

启动：py -3 tools/progress_server.py
访问：http://127.0.0.1:8790
"""
from __future__ import annotations

import json
import subprocess
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL_DIR = ROOT / "models" / "Unlimited-SVG"
TORCH_DIR = ROOT / ".venv" / "Lib" / "site-packages" / "torch"
UV_CACHE = Path.home() / "AppData" / "Local" / "uv" / "cache"
TORCH_LOG = ROOT / ".tools" / "torch.log"
OUT_DIR = ROOT / "out"

MODEL_MANIFEST = {
    "config.json": 2898,
    "configuration.json": 76,
    "configuration_deepseek_v2.py": 10646,
    "conversation.py": 9253,
    "deepencoder.py": 38008,
    "model-00001-of-000001.safetensors": 6672547088,
    "model.safetensors.index.json": 257611,
    "modeling_deepseekv2.py": 82954,
    "modeling_unlimitedsvg.py": 40143,
    "processor_config.json": 460,
    "special_tokens_map.json": 801,
    "tokenizer.json": 10350376,
    "tokenizer_config.json": 760325,
}
MODEL_TOTAL = sum(MODEL_MANIFEST.values())
TORCH_TARGET = 3_500_000_000

_LIVE = {"ts": 0.0, "alive": False}


def human(n: float | None) -> str:
    if n is None:
        return "—"
    if n >= 1e9:
        return f"{n / 1e9:.2f} GB"
    if n >= 1e6:
        return f"{n / 1e6:.0f} MB"
    return f"{n / 1e3:.0f} KB"


def dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for p in path.rglob("*"):
        try:
            if p.is_file():
                total += p.stat().st_size
        except OSError:
            pass
    return total


def uv_running() -> bool:
    now = time.time()
    if now - _LIVE["ts"] < 5:
        return bool(_LIVE["alive"])
    alive = False
    try:
        out = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq uv.exe", "/NH"],
            capture_output=True, text=True, timeout=8,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout
        alive = "uv.exe" in out.lower()
    except Exception:  # noqa: BLE001
        pass
    _LIVE.update(ts=now, alive=alive)
    return alive


def tail(path: Path, n: int = 4) -> list[str]:
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").strip().splitlines()
        return [ln for ln in lines[-n:] if ln.strip()]
    except OSError:
        return []


def torch_version() -> str:
    vf = TORCH_DIR / "version.py"
    try:
        for line in vf.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith("__version__"):
                return line.split("=", 1)[1].strip().strip("'\"")
    except OSError:
        pass
    return ""


def uv_temp_dirs() -> int:
    """uv 解包时的临时目录总量（C 盘 cache 下 .tmp*）。"""
    total = 0
    try:
        for d in UV_CACHE.glob(".tmp*"):
            total += dir_size(d)
    except OSError:
        pass
    return total


def snapshot() -> dict:
    installing = uv_running()
    version = torch_version()
    cuda = "+cu" in version

    # ① 环境
    py_exe = ROOT / ".venv" / "Scripts" / "python.exe"
    env_done = py_exe.exists()

    # ② 依赖
    torch_bytes = dir_size(TORCH_DIR)
    tmp_bytes = uv_temp_dirs() if installing else 0
    deps_done = cuda
    if deps_done:
        deps_pct = 1.0
    elif installing:
        deps_pct = min(0.99, max(torch_bytes, tmp_bytes) / TORCH_TARGET)
    else:
        deps_pct = 0.0

    deps_items = [
        {
            "name": "取轮子",
            "note": "torch 2.6.0+cu124 · 2.4 GiB · download.pytorch.org",
            "state": "done" if (torch_bytes or tmp_bytes) else ("run" if installing else "wait"),
            "pct": 1.0 if (torch_bytes or tmp_bytes) else 0.0,
        },
        {
            "name": "解包到缓存",
            "note": f"{human(tmp_bytes)}" if installing else ("已完成" if deps_done else "等待"),
            "state": "run" if (installing and tmp_bytes) else ("done" if deps_done else "wait"),
            "pct": 1.0 if deps_done else (tmp_bytes / TORCH_TARGET if installing else 0.0),
        },
        {
            "name": "落盘到 venv",
            "note": f"{human(torch_bytes)} / ≈{human(TORCH_TARGET)}（E 盘机械硬盘，这是当前瓶颈）",
            "state": "run" if (installing and torch_bytes) else ("done" if deps_done else "wait"),
            "pct": 1.0 if deps_done else min(1.0, torch_bytes / TORCH_TARGET),
        },
    ]

    # ③ 权重
    got = 0
    model_items = []
    for name, size in MODEL_MANIFEST.items():
        f = MODEL_DIR / name
        cur = f.stat().st_size if f.exists() else 0
        got += min(cur, size)
        model_items.append(
            {
                "name": name,
                "note": f"{human(cur)} / {human(size)}",
                "state": "done" if cur == size else ("run" if cur else "wait"),
                "pct": 1.0 if size == 0 else min(1.0, cur / size),
            }
        )
    model_done = got >= MODEL_TOTAL

    # ④ 首跑
    svgs = sorted(OUT_DIR.glob("*.svg")) if OUT_DIR.exists() else []
    run_done = bool(svgs)

    stages = [
        {
            "no": "①", "name": "运行时环境", "pct": 1.0 if env_done else 0.0,
            "state": "done" if env_done else "wait",
            "summary": "Python 3.12.13 venv" if env_done else "未创建",
            "items": [
                {"name": "Python 3.12 解释器", "note": "uv 管理的独立 CPython 3.12.13", "state": "done" if env_done else "wait", "pct": 1.0 if env_done else 0.0},
                {"name": "venv 创建", "note": str(ROOT / ".venv"), "state": "done" if env_done else "wait", "pct": 1.0 if env_done else 0.0},
            ],
        },
        {
            "no": "②", "name": "推理依赖", "pct": deps_pct,
            "state": "done" if deps_done else ("run" if installing else "wait"),
            "summary": f"torch {version or '未安装'}" + ("（CUDA 版）" if cuda else "（CPU 版，需替换）" if version else ""),
            "items": deps_items,
        },
        {
            "no": "③", "name": "模型权重", "pct": got / MODEL_TOTAL,
            "state": "done" if model_done else ("run" if got else "wait"),
            "summary": f"{sum(1 for i in model_items if i['state']=='done')}/13 文件 · {human(got)}",
            "items": model_items,
        },
        {
            "no": "④", "name": "首次推理", "pct": 1.0 if run_done else 0.0,
            "state": "done" if run_done else "wait",
            "summary": f"{len(svgs)} 个 SVG 产出" if run_done else "等 ②③ 就绪",
            "items": [
                {"name": "加载模型", "note": "约 6.7 GB 权重进显存", "state": "done" if run_done else "wait", "pct": 1.0 if run_done else 0.0},
                {"name": "生成 SVG 并通过 XML 校验", "note": "", "state": "done" if run_done else "wait", "pct": 1.0 if run_done else 0.0},
            ],
        },
    ]

    overall = 0.05 * stages[0]["pct"] + 0.50 * stages[1]["pct"] + 0.35 * stages[2]["pct"] + 0.10 * stages[3]["pct"]

    return {
        "ts": time.strftime("%H:%M:%S"),
        "overall": overall,
        "alive": installing,
        "stages": stages,
        "log": tail(TORCH_LOG) or tail(ROOT / ".tools" / "pip.log"),
    }


def cls(state: str) -> str:
    return {"done": "done", "run": "run"}.get(state, "wait")


def render(data: dict) -> str:
    pct = data["overall"] * 100
    cards = []
    for st in data["stages"]:
        items = "".join(
            f"""<div class="item">
                  <div class="irow"><span class="iname">{it['name']}</span>
                    <span class="ival">{it['note']}</span></div>
                  <div class="ibar {cls(it['state'])}"><i style="width:{it['pct']*100:.1f}%"></i></div>
                </div>"""
            for it in st["items"]
        )
        cards.append(
            f"""<section class="card {cls(st['state'])}">
              <header>
                <span class="no">{st['no']}</span>
                <span class="title">{st['name']}</span>
                <span class="badge {cls(st['state'])}">{ {'done':'完成','run':'进行中','wait':'等待'}[st['state']] }</span>
                <span class="pct">{st['pct']*100:.0f}%</span>
              </header>
              <div class="summary">{st['summary']}</div>
              <div class="bar {cls(st['state'])}"><i style="width:{st['pct']*100:.1f}%"></i></div>
              <div class="items">{items}</div>
            </section>"""
        )

    log = "\n".join(data["log"]) or "（暂无可显示日志）"
    live = '<span class="dot on"></span>安装进程在跑' if data["alive"] else '<span class="dot"></span>安装进程已退出'

    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>Unlimited-SVG 部署进度</title>
<meta http-equiv="refresh" content="2">
<style>
:root{{--bg:#0b0e13;--card:#151a21;--line:#242c38;--fg:#e6edf3;--dim:#8b949e;
--ok:#3fb950;--run:#e3b341;--wait:#39424f;--accent:#58a6ff}}
*{{box-sizing:border-box}}
body{{margin:0;padding:26px 18px 40px;background:var(--bg);color:var(--fg);
font:13.5px/1.65 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}}
.wrap{{max-width:720px;margin:0 auto}}
h1{{font-size:17px;margin:0 0 3px;font-weight:600;letter-spacing:.2px}}
.meta{{color:var(--dim);font-size:12px;margin-bottom:20px;display:flex;gap:14px;align-items:center;flex-wrap:wrap}}
.dot{{width:7px;height:7px;border-radius:99px;background:#4a5563;display:inline-block;margin-right:5px}}
.dot.on{{background:var(--ok);animation:pulse 1.6s infinite}}
@keyframes pulse{{0%,100%{{opacity:1}}50%{{opacity:.25}}}}
.overall{{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:15px 17px;margin-bottom:14px}}
.otop{{display:flex;align-items:baseline;gap:10px;margin-bottom:9px}}
.otop b{{font-size:24px;font-variant-numeric:tabular-nums;letter-spacing:-.5px}}
.otop span{{color:var(--dim);font-size:12px}}
.bar{{height:7px;background:#0a0d12;border:1px solid var(--line);border-radius:99px;overflow:hidden}}
.bar>i{{display:block;height:100%;width:0;border-radius:99px;transition:width .5s}}
.bar.done>i{{background:var(--ok)}}
.bar.run>i{{background:linear-gradient(90deg,#8a6d1f,#e3b341,#8a6d1f);background-size:200% 100%;animation:flow 1.3s linear infinite}}
.bar.wait>i{{background:var(--wait)}}
@keyframes flow{{0%{{background-position:0 0}}100%{{background-position:200% 0}}}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:14px 17px;margin-bottom:11px}}
.card.done{{border-color:#1d5f30}}
.card.run{{border-color:#6d5417}}
header{{display:flex;align-items:center;gap:9px}}
.no{{color:var(--dim);font-size:12px}}
.title{{font-weight:600}}
.badge{{font-size:11px;padding:1px 8px;border-radius:99px}}
.badge.done{{background:rgba(63,185,80,.14);color:var(--ok)}}
.badge.run{{background:rgba(227,179,65,.14);color:var(--run)}}
.badge.wait{{background:rgba(139,148,158,.1);color:var(--dim)}}
.pct{{margin-left:auto;font-variant-numeric:tabular-nums;color:var(--dim);font-size:12.5px}}
.summary{{color:var(--dim);font-size:12px;margin:5px 0 9px;word-break:break-all}}
.items{{margin-top:10px;display:flex;flex-direction:column;gap:8px}}
.item{{border-top:1px dashed #1e2530;padding-top:7px}}
.irow{{display:flex;gap:10px;align-items:baseline}}
.iname{{font-size:12.5px;color:#c9d3df}}
.ival{{margin-left:auto;font-size:11.5px;color:var(--dim);font-variant-numeric:tabular-nums;text-align:right;word-break:break-all}}
.ibar{{height:3px;background:#0a0d12;border-radius:99px;overflow:hidden;margin-top:5px}}
.ibar>i{{display:block;height:100%;border-radius:99px}}
.ibar.done>i{{background:#2c7a43}}
.ibar.run>i{{background:#b08d2a}}
.ibar.wait>i{{background:#2a323d}}
pre{{margin:14px 0 0;background:#0a0d12;border:1px solid var(--line);border-radius:9px;
padding:11px 13px;font:11px/1.7 ui-monospace,Consolas,monospace;color:var(--dim);
white-space:pre-wrap;word-break:break-all;max-height:120px;overflow:auto}}
.foot{{color:#5c6672;font-size:11px;text-align:center;margin-top:16px;line-height:1.7}}
</style></head><body><div class="wrap">
<h1>Unlimited-SVG · 本地部署进度</h1>
<div class="meta"><span>{live}</span><span>刷新 {data['ts']}</span><span>整页 2 秒自动重载</span></div>
<div class="overall">
  <div class="otop"><b>{pct:.1f}%</b><span>整体（环境 5% · 依赖 50% · 权重 35% · 首跑 10%）</span></div>
  <div class="bar{' done' if pct>=100 else ' run'}"><i style="width:{pct:.1f}%"></i></div>
</div>
{''.join(cards)}
<pre>{log}</pre>
<div class="foot">数据取自磁盘实际字节数与进程状态，进度条的分母为官方标注体积<br>E 盘为机械硬盘，② 的解包落盘会明显偏慢，属正常</div>
</div></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        data = snapshot()
        if self.path.startswith("/progress"):
            body = json.dumps(data, ensure_ascii=False).encode("utf-8")
            ctype = "application/json; charset=utf-8"
        else:
            body = render(data).encode("utf-8")
            ctype = "text/html; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args) -> None:
        pass


if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 8790), Handler).serve_forever()
