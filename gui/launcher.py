"""Unlimited-SVG 本地启动器（tkinter，零第三方依赖）。

职责：
- 拉起 / 复用本地服务（server/app.py）
- 选图或选文件夹，批量提交、显示真实 token 进度
- 配置落程序目录 config.json，可整目录搬走
- 关闭窗口时把服务一起收掉，不留后台进程

启动：.venv\\Scripts\\pythonw.exe gui\\launcher.py [图片或文件夹...]
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config.json"
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}

# 实测推荐值（T-050）：温度 0.6 对插画与自然画面最稳；24000 是多数学情的上限
DEFAULTS = {
    "port": 8788,
    "temperature": 0.6,
    "max_new_tokens": 24000,
    "size": "auto",          # auto / 2048 / 1024
    "out_dir": str(ROOT / "out" / "service"),
    "preset": "卡通插画",
}
SMALL_VRAM_MIB = 14000        # 低于此值按 12GB 机型处理，降到 size=1024

# 预设：参数全部来自 T-050 / 卡通动物实测，不是拍脑袋
PRESETS = [
    {
        "name": "图标 / 线稿",
        "temperature": 0.2,
        "max_new_tokens": 10000,
        "size": 2048,
        "fit": "Logo、单色图标、简单线稿、扁平 UI 小图",
        "measured": "实测 13–25 秒 · 数百 token · 峰值 12.9 GB（size=2048）",
        "risk": "极简图在低温下偶发重复刷屏；一旦输出没有 </svg>，改用「卡通插画」预设",
    },
    {
        "name": "图纸 / 框图",
        "temperature": 0.2,
        "max_new_tokens": 16000,
        "size": 2048,
        "fit": "CAD 机械图、流程框图、论文配图、带标注的技术插图",
        "measured": "实测 17–22 秒 · 800–1000 token · 文字会保留成真正的 <text>",
        "risk": "尺寸标注的小字号可能糊；低于 0.2 易丢细节，高于 0.4 易乱连线",
    },
    {
        "name": "卡通插画",
        "temperature": 0.6,
        "max_new_tokens": 24000,
        "size": 2048,
        "fit": "卡通动物、表情包、扁平插画、有花纹和毛发的图",
        "measured": "实测 61–159 秒 · 2000–9000 token · 温度 0 会退化成坐标刷屏",
        "risk": "元素极密的插画可能吃满 24000 token 被截断，届时只出得到残缺 SVG",
    },
    {
        "name": "照片 / 实景",
        "temperature": 0.7,
        "max_new_tokens": 16000,
        "size": 2048,
        "fit": "真实照片、3D 渲染、渐变与光影复杂的画面",
        "measured": "实测 132–274 秒 · 6000–13000 token · 全流程最慢的一档",
        "risk": "还原精度天然最低——连续色调会被压成大色块，不要期待像素级贴合",
    },
    {
        "name": "12GB 省显存",
        "temperature": 0.6,
        "max_new_tokens": 20000,
        "size": 1024,
        "fit": "RTX 4070 SUPER 等 12GB 显卡；或 16GB 卡要同时跑别的东西",
        "measured": "实测峰值 6.9–7.1 GB（对比 2048 的 12.9 GB）· 耗时基本不变",
        "risk": "输入被压到 1024，小字与细线明显吃亏；token 上限不能跟着压，压了会截断",
    },
]

CUSTOM_NAME = "自定义"

BG = "#0f1319"
CARD = "#171d26"
LINE = "#242c38"
FG = "#e6edf3"
DIM = "#8b949e"
ACCENT = "#4c9aff"
OK = "#3fb950"
WARN = "#e3b341"
BAD = "#f85149"
FONT = ("Microsoft YaHei UI", 9)


def load_config() -> dict:
    cfg = dict(DEFAULTS)
    if CONFIG_PATH.exists():
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except Exception:  # noqa: BLE001
            pass
    return cfg


def save_config(cfg: dict) -> None:
    CONFIG_PATH.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def http(method: str, path: str, body: dict | None = None, base: str = "", timeout: float = 10.0):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()
    except Exception as exc:  # noqa: BLE001
        return 0, str(exc).encode()


class App:
    def __init__(self, root: tk.Tk, cfg: dict, initial_paths: list[str]):
        self.root = root
        self.cfg = cfg
        self.base = f"http://127.0.0.1:{cfg['port']}"
        self.proc: subprocess.Popen | None = None
        self.rows: dict[str, str] = {}          # job_id -> tree iid
        self.jobs: dict[str, dict] = {}
        self.pending: list[Path] = []
        self.service_state = "未知"
        self.busy = False

        root.title("Unlimited-SVG · 本地图片转矢量")
        root.geometry("880x620")
        root.minsize(760, 520)
        root.configure(bg=BG)

        self._build_ui()
        self._apply_vram_default()
        threading.Thread(target=self._boot_service, daemon=True).start()
        self.root.after(1200, self._poll)
        if initial_paths:
            self.root.after(2500, lambda: self._add_paths(initial_paths))

    # ---------------- UI ----------------
    def _build_ui(self) -> None:
        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(
            "Jobs.Treeview", background=CARD, fieldbackground=CARD, foreground=FG,
            rowheight=26, borderwidth=0, font=FONT,
        )
        style.configure(
            "Jobs.Treeview.Heading", background="#1d242e", foreground=DIM,
            borderwidth=0, font=("Microsoft YaHei UI", 9),
        )
        style.map("Jobs.Treeview", background=[("selected", "#22303f")])
        style.map("Jobs.Treeview.Heading", background=[("active", "#1d242e")])

        head = tk.Frame(self.root, bg=BG)
        head.pack(fill="x", padx=16, pady=(14, 6))
        tk.Label(head, text="Unlimited-SVG", bg=BG, fg=FG,
                 font=("Microsoft YaHei UI", 14, "bold")).pack(side="left")
        tk.Label(head, text="本地图片转可编辑矢量", bg=BG, fg=DIM, font=FONT).pack(side="left", padx=10)
        self.state_dot = tk.Label(head, text="●", bg=BG, fg=DIM, font=("Microsoft YaHei UI", 11))
        self.state_dot.pack(side="right")
        self.state_text = tk.Label(head, text="正在启动…", bg=BG, fg=DIM, font=FONT)
        self.state_text.pack(side="right", padx=6)

        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill="x", padx=16, pady=(0, 10))
        self._btn(bar, "添加图片", self._pick_files, primary=True).pack(side="left")
        self._btn(bar, "添加文件夹", self._pick_folder).pack(side="left", padx=6)
        self._btn(bar, "清空列表", self._clear).pack(side="left")
        self._btn(bar, "设置", self._open_settings).pack(side="left", padx=6)
        self._btn(bar, "打开输出目录", self._open_out).pack(side="right")
        self._btn(bar, "停止服务", self._stop_service).pack(side="right", padx=6)

        # ---- 预设选择 + 说明 ----
        pre = tk.Frame(self.root, bg=BG)
        pre.pack(fill="x", padx=16, pady=(0, 6))
        tk.Label(pre, text="预设", bg=BG, fg=DIM, font=FONT).pack(side="left")
        self.preset_var = tk.StringVar(value=self.cfg.get("preset", "卡通插画"))
        self.preset_box = ttk.Combobox(
            pre, textvariable=self.preset_var, state="readonly", width=20, font=FONT,
            values=[p["name"] for p in PRESETS] + [CUSTOM_NAME],
        )
        self.preset_box.pack(side="left", padx=(8, 12))
        self.preset_box.bind("<<ComboboxSelected>>", self._on_preset)
        tk.Label(pre, text="选预设即套用参数；要微调点「设置」", bg=BG, fg="#5f6a78",
                 font=("Microsoft YaHei UI", 8)).pack(side="left")

        helpwrap = tk.Frame(self.root, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        helpwrap.pack(fill="x", padx=16, pady=(0, 10))
        self.preset_help = tk.Label(
            helpwrap, text="", bg=CARD, fg="#a8b3c2", font=("Microsoft YaHei UI", 9),
            justify="left", anchor="w", wraplength=790, padx=13, pady=10,
        )
        self.preset_help.pack(fill="x")

        wrap = tk.Frame(self.root, bg=CARD, highlightbackground=LINE, highlightthickness=1)
        wrap.pack(fill="both", expand=True, padx=16, pady=(0, 10))
        cols = ("file", "status", "tokens", "rate", "elapsed", "result")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings", style="Jobs.Treeview")
        for c, t, w, anchor in [
            ("file", "文件", 230, "w"), ("status", "状态", 84, "center"),
            ("tokens", "token", 74, "e"), ("rate", "tok/s", 66, "e"),
            ("elapsed", "耗时", 70, "e"), ("result", "结果", 100, "w"),
        ]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor=anchor)
        self.tree.pack(fill="both", expand=True, side="left")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        sb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.bind("<Double-1>", self._open_row)

        self.hint = tk.Label(
            self.root, text="提示：也可以把图片或文件夹直接拖到桌面图标上打开",
            bg=BG, fg="#5f6a78", font=("Microsoft YaHei UI", 8),
        )
        self.hint.pack(anchor="w", padx=18)
        self.status = tk.Label(self.root, text="", bg=BG, fg=DIM, font=FONT, anchor="w")
        self.status.pack(fill="x", padx=18, pady=(2, 12))
        self._show_preset_help()

    def _btn(self, parent, text, cmd, primary=False):
        bg = ACCENT if primary else "#212936"
        fg = "#0b0e13" if primary else FG
        b = tk.Button(
            parent, text=text, command=cmd, bg=bg, fg=fg, font=FONT,
            relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            activebackground="#3b82f6" if primary else "#2a3442",
            activeforeground=fg,
        )
        return b

    # ---------------- 服务 ----------------
    def _apply_vram_default(self) -> None:
        """按显存自动决定 size：16GB 用 2048，12GB 用 1024。"""
        if self.cfg.get("size") != "auto":
            return
        vram = self._detect_vram()
        self.cfg["_auto_size"] = 1024 if 0 < vram < SMALL_VRAM_MIB else 2048
        self.cfg["_vram"] = vram

    @staticmethod
    def _detect_vram() -> int:
        try:
            out = subprocess.run(
                ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=8,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            ).stdout.strip().splitlines()
            return int(out[0].strip()) if out else 0
        except Exception:  # noqa: BLE001
            return 0

    def _effective_size(self) -> int:
        s = self.cfg.get("size", "auto")
        return s if isinstance(s, int) else int(self.cfg.get("_auto_size", 2048))

    def _boot_service(self) -> None:
        code, _ = http("GET", "/health", base=self.base, timeout=2)
        if code == 200:
            self._set_state("ready", "服务已在运行")
            return
        exe = sys.executable
        if exe.lower().endswith("python.exe"):
            cand = Path(exe).with_name("pythonw.exe")
            if cand.exists():
                exe = str(cand)
        self._set_state("loading", "正在加载模型…")
        try:
            self.proc = subprocess.Popen(
                [exe, str(ROOT / "server" / "app.py"), "--port", str(self.cfg["port"])],
                cwd=str(ROOT), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except Exception as exc:  # noqa: BLE001
            self._set_state("bad", f"启动失败：{exc}")
            return
        for _ in range(120):
            time.sleep(1)
            code, raw = http("GET", "/health", base=self.base, timeout=2)
            if code == 200:
                info = json.loads(raw)
                if info.get("model_state") == "ready":
                    self._set_state("ready", f"就绪 · 显存 {info.get('vram_used_mib', 0)} MiB")
                    return
        self._set_state("bad", "服务启动超时")

    def _set_state(self, kind: str, text: str) -> None:
        self.service_state = kind          # 供 _submit 判断，必须同步写
        color = {"ready": OK, "loading": WARN, "bad": BAD}.get(kind, DIM)
        self.root.after(0, lambda: (self.state_dot.config(fg=color), self.state_text.config(text=text)))

    def _stop_service(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc = None
            self._set_state("", "服务已停止")
        else:
            self._set_state("", "服务不是本程序启动的，未处理")

    # ---------------- 任务 ----------------
    def _pick_files(self) -> None:
        files = filedialog.askopenfilenames(
            title="选择图片",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.webp *.bmp"), ("全部", "*.*")],
        )
        if files:
            self._add_paths(list(files))

    def _pick_folder(self) -> None:
        folder = filedialog.askdirectory(title="选择文件夹（只转一级目录）")
        if folder:
            self._add_paths([folder])

    def _add_paths(self, paths: list[str]) -> None:
        files: list[Path] = []
        for p in paths:
            path = Path(p)
            if path.is_dir():
                files += [f for f in sorted(path.iterdir()) if f.suffix.lower() in IMAGE_EXT]
            elif path.suffix.lower() in IMAGE_EXT:
                files.append(path)
        if not files:
            self._flash("没有找到可转换的图片")
            return
        for f in files:
            self._submit(f)

    def _submit(self, path: Path) -> None:
        if self.service_state != "ready":
            self._flash("模型还没就绪，稍等再提交")
            return
        iid = self.tree.insert("", "end", values=(path.name, "排队中", "-", "-", "-", ""))
        self.rows[str(path)] = iid

        def work() -> None:
            code, raw = http(
                "POST", "/convert",
                {
                    "image": str(path),
                    "size": self._effective_size(),
                    "temperature": float(self.cfg["temperature"]),
                    "max_new_tokens": int(self.cfg["max_new_tokens"]),
                },
                base=self.base, timeout=20,
            )
            if code != 202:
                try:
                    msg = json.loads(raw).get("error", "")
                except Exception:  # noqa: BLE001
                    msg = raw.decode("utf-8", "replace")[:80]
                self.root.after(0, lambda: self._mark(iid, "失败", error=msg))
                return
            snapshot = json.loads(raw)
            self.jobs[snapshot["id"]] = snapshot
            self.root.after(0, lambda: self.tree.set(iid, "status", "已提交"))

        threading.Thread(target=work, daemon=True).start()

    def _mark(self, iid: str, status: str, error: str = "") -> None:
        if iid and self.tree.exists(iid):
            self.tree.set(iid, "status", status)
            if error:
                self.tree.set(iid, "result", error[:22])

    def _poll(self) -> None:
        def work() -> None:
            code, raw = http("GET", "/jobs", base=self.base, timeout=4)
            if code != 200:
                return
            try:
                jobs = json.loads(raw)["jobs"]
            except Exception:  # noqa: BLE001
                return
            self.root.after(0, lambda: self._render(jobs))

        threading.Thread(target=work, daemon=True).start()
        self.root.after(1500, self._poll)

    def _render(self, jobs: list[dict]) -> None:
        by_image = {j["image"]: j for j in jobs}
        for path_str, iid in list(self.rows.items()):
            job = by_image.get(path_str)
            if not job or not self.tree.exists(iid):
                continue
            status = {
                "queued": "排队中", "running": "转换中", "done": "完成",
                "failed": "失败", "canceled": "已取消",
            }.get(job["status"], job["status"])
            self.tree.set(iid, "status", status)
            self.tree.set(iid, "tokens", job["tokens"] or "-")
            self.tree.set(iid, "rate", job["tokens_per_s"] or "-")
            self.tree.set(iid, "elapsed", f"{job['elapsed_s']:.0f}s" if job["elapsed_s"] else "-")
            if job["status"] == "done":
                self.tree.set(iid, "result", Path(job["svg_path"]).name)
            elif job["status"] == "failed":
                self.tree.set(iid, "result", (job["error"] or "")[:22])
        done = sum(1 for j in jobs if j["status"] == "done")
        running = sum(1 for j in jobs if j["status"] == "running")
        waiting = sum(1 for j in jobs if j["status"] == "queued")
        self.status.config(
            text=f"完成 {done} · 进行 {running} · 排队 {waiting} · "
                 f"预设 {self.preset_var.get()} / 温度 {self.cfg['temperature']} / "
                 f"上限 {self.cfg['max_new_tokens']} / 尺寸 {self._effective_size()}"
        )

    def _on_preset(self, _event=None) -> None:
        name = self.preset_var.get()
        p = next((x for x in PRESETS if x["name"] == name), None)
        if p:
            self.cfg["preset"] = p["name"]
            self.cfg["temperature"] = p["temperature"]
            self.cfg["max_new_tokens"] = p["max_new_tokens"]
            self.cfg["size"] = p["size"]
            save_config({k: v for k, v in self.cfg.items() if not k.startswith("_")})
            self._flash(f"已套用预设：{name}")
        self._show_preset_help()
        self._refresh_status()

    def _show_preset_help(self) -> None:
        name = self.preset_var.get()
        p = next((x for x in PRESETS if x["name"] == name), None)
        if not p:
            self.preset_help.config(
                text="自定义 —— 参数由你手动设定，不会随预设变化。\n"
                     f"当前：温度 {self.cfg['temperature']} · token 上限 "
                     f"{self.cfg['max_new_tokens']} · 尺寸 {self._effective_size()}"
            )
            return
        self.preset_help.config(
            text=f"【{p['name']}】温度 {p['temperature']} · token 上限 {p['max_new_tokens']}"
                 f" · 尺寸 {p['size']}\n"
                 f"适合：{p['fit']}\n"
                 f"实测：{p['measured']}\n"
                 f"注意：{p['risk']}"
        )

    def _refresh_status(self) -> None:
        self.status.config(
            text=f"配置：预设 {self.preset_var.get()} / 温度 {self.cfg['temperature']} / "
                 f"上限 {self.cfg['max_new_tokens']} / 尺寸 {self._effective_size()}"
        )

    def _open_settings(self) -> None:
        win = tk.Toplevel(self.root)
        win.title("设置")
        win.configure(bg=BG)
        w, h = 560, 628
        cx = self.root.winfo_rootx() + (self.root.winfo_width() - w) // 2
        cy = self.root.winfo_rooty() + (self.root.winfo_height() - h) // 2
        win.geometry(f"{w}x{h}+{max(cx, 40)}+{max(cy, 40)}")
        win.transient(self.root)
        win.grab_set()

        body = tk.Frame(win, bg=BG)
        body.pack(fill="x", padx=18, pady=(12, 2))
        body.columnconfigure(1, weight=1)

        def field(row: int, label: str, widget, hint: str):
            tk.Label(body, text=label, bg=BG, fg=FG, font=FONT, anchor="w").grid(
                row=row, column=0, sticky="nw", pady=(9, 0)
            )
            widget.grid(row=row, column=1, sticky="ew", padx=(12, 0), pady=(9, 0))
            tk.Label(
                body, text=hint, bg=BG, fg="#6b7787", font=("Microsoft YaHei UI", 8),
                justify="left", anchor="w", wraplength=370,
            ).grid(row=row + 1, column=1, sticky="w", padx=(12, 0), pady=(3, 0))

        v_temp = tk.StringVar(value=str(self.cfg["temperature"]))
        v_tok = tk.StringVar(value=str(self.cfg["max_new_tokens"]))
        v_size = tk.StringVar(value=str(self.cfg.get("size", "auto")))
        v_port = tk.StringVar(value=str(self.cfg["port"]))
        v_out = tk.StringVar(value=self.cfg["out_dir"])

        field(
            0, "温度",
            tk.Spinbox(body, from_=0.0, to=1.0, increment=0.1, textvariable=v_temp,
                       bg=CARD, fg=FG, insertbackground=FG, relief="flat", font=FONT),
            "范围 0–1。越低越守原图几何，越高越自由发散。\n"
            "实测：0 会让插画退化成坐标刷屏；图纸/图标用 0.1–0.3；插画与照片用 0.6–0.7。",
        )
        field(
            2, "token 上限",
            tk.Entry(body, textvariable=v_tok, bg=CARD, fg=FG,
                     insertbackground=FG, relief="flat", font=FONT),
            "一次最多输出多少 token，直接决定能画多细。\n"
            "24000 够一张复杂插画；低于 6000 复杂图会被硬截断，拿不到完整 SVG。\n"
            "加大不占更多显存，只增加耗时（约 45 token/秒）。",
        )
        field(
            4, "输入尺寸",
            ttk.Combobox(body, textvariable=v_size, values=["auto", "2048", "1024"],
                         state="readonly", font=FONT),
            "图片先等比缩放、再居中填充到这个边长（灰底 #7f7f7f）。\n"
            "2048 细节最好，峰值显存约 12.9 GB；1024 峰值约 7 GB，小字与细线吃亏。\n"
            "auto = 按显卡显存自动选：16GB 用 2048，12GB 用 1024。",
        )
        field(
            6, "端口",
            tk.Entry(body, textvariable=v_port, bg=CARD, fg=FG,
                     insertbackground=FG, relief="flat", font=FONT),
            "本地服务监听端口，只绑 127.0.0.1，外网访问不到。\n"
            "被占用时换一个（例如 8789）；改动需重开程序才生效。",
        )

        outbox = tk.Frame(body, bg=BG)
        outbox.grid(row=8, column=1, sticky="ew", padx=(12, 0), pady=(9, 0))
        outbox.columnconfigure(0, weight=1)
        tk.Entry(outbox, textvariable=v_out, bg=CARD, fg=FG, insertbackground=FG,
                 relief="flat", font=FONT).grid(row=0, column=0, sticky="ew")
        tk.Label(body, text="输出目录", bg=BG, fg=FG, font=FONT).grid(
            row=8, column=0, sticky="nw", pady=(9, 0)
        )
        tk.Label(
            body, text="SVG 原件与原始输出放这里，双击表格里的结果可直接打开。",
            bg=BG, fg="#6b7787", font=("Microsoft YaHei UI", 8),
            justify="left", anchor="w", wraplength=370,
        ).grid(row=9, column=1, sticky="w", padx=(12, 0), pady=(3, 0))

        tk.Label(
            body,
            text=f"当前显卡显存 {self.cfg.get('_vram', 0)} MiB · "
                 f"auto 规则：≥14 GB 用 2048，否则 1024",
            bg=BG, fg="#4f5a68", font=("Microsoft YaHei UI", 8), justify="left",
        ).grid(row=10, column=0, columnspan=2, sticky="w", pady=(12, 0))

        def do_save() -> None:
            try:
                temp = float(v_temp.get())
                tok = int(v_tok.get())
                port = int(v_port.get())
            except ValueError:
                messagebox.showwarning("设置", "温度 / token 上限 / 端口必须是数字", parent=win)
                return
            if not 0.0 <= temp <= 1.0:
                messagebox.showwarning("设置", "温度应在 0 到 1 之间", parent=win)
                return
            self.cfg["temperature"] = temp
            self.cfg["max_new_tokens"] = tok
            self.cfg["port"] = port
            self.cfg["size"] = v_size.get() if v_size.get() == "auto" else int(v_size.get())
            self.cfg["out_dir"] = v_out.get()
            if self.cfg["size"] == "auto":
                self._apply_vram_default()
            # 手改参数后，若不再匹配任何预设，就切成「自定义」
            match = next(
                (p for p in PRESETS
                 if abs(p["temperature"] - temp) < 1e-6
                 and p["max_new_tokens"] == tok
                 and p["size"] == self.cfg["size"]),
                None,
            )
            self.preset_var.set(match["name"] if match else CUSTOM_NAME)
            self.cfg["preset"] = self.preset_var.get()
            save_config({k: v for k, v in self.cfg.items() if not k.startswith("_")})
            self._show_preset_help()
            win.destroy()
            self._flash("设置已保存（端口改动需重开程序）")

        btns = tk.Frame(win, bg=BG)
        btns.pack(fill="x", padx=18, pady=(0, 16))
        self._btn(btns, "保存", do_save, primary=True).pack(side="right")
        self._btn(btns, "取消", win.destroy).pack(side="right", padx=8)

    def _open_row(self, _event=None) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        for path_str, iid in self.rows.items():
            if iid == sel[0]:
                out = Path(self.cfg["out_dir"])
                for svg in out.glob("*.svg"):
                    if svg.stat().st_mtime > time.time() - 3600:
                        webbrowser.open(svg.as_uri())
                        return
                self._open_out()

    def _open_out(self) -> None:
        out = Path(self.cfg["out_dir"])
        out.mkdir(parents=True, exist_ok=True)
        os.startfile(str(out))  # noqa: S606

    def _clear(self) -> None:
        for iid in self.tree.get_children():
            self.tree.delete(iid)
        self.rows.clear()

    def _flash(self, msg: str) -> None:
        self.status.config(text=msg, fg=WARN)
        self.root.after(2500, lambda: self.status.config(fg=DIM))

    def on_close(self) -> None:
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                self.proc.kill()
        self.root.destroy()


def _sanitize_tcl_env() -> None:
    """本机 TCL_LIBRARY/TK_LIBRARY 被别的打包程序设成了全局变量，
    版本与当前 Python 的 Tcl 不匹配会导致 tk.Tk() 直接抛 TclError。
    只保留指向本解释器前缀的那份，其余一律忽略。"""
    prefix = Path(sys.base_prefix).resolve()
    for key in ("TCL_LIBRARY", "TK_LIBRARY"):
        raw = os.environ.get(key)
        if not raw:
            continue
        try:
            inside = prefix in Path(raw).resolve().parents
        except OSError:
            inside = False
        if not inside:
            os.environ.pop(key, None)


def main() -> None:
    _sanitize_tcl_env()
    cfg = load_config()
    save_config({k: v for k, v in cfg.items() if not k.startswith("_")})
    root = tk.Tk()
    app = App(root, cfg, sys.argv[1:])
    root.protocol("WM_DELETE_WINDOW", app.on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
