"""exe 引导器：只负责把 .venv 里的 GUI 拉起来，不重复打包 torch。

放在桌面也能用：项目根目录优先取环境变量 SVG_LOCAL_ROOT，
否则用打包时写入的默认路径。
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

DEFAULT_ROOT = Path(r"E:\lattice\代码\local-vision-playbook")


def resolve_root() -> Path:
    env = os.environ.get("SVG_LOCAL_ROOT")
    if env and Path(env).exists():
        return Path(env)
    # exe 就在项目里（portable 用法）
    here = Path(sys.executable).resolve().parent
    for cand in (here, here.parent):
        if (cand / "gui" / "launcher.py").exists():
            return cand
    return DEFAULT_ROOT


def main() -> int:
    root = resolve_root()
    py = root / ".venv" / "Scripts" / "pythonw.exe"
    app = root / "gui" / "launcher.py"
    if not py.exists():
        # 没有 pythonw 就退回 python，至少能看见报错
        py = root / ".venv" / "Scripts" / "python.exe"
    if not py.exists() or not app.exists():
        import ctypes

        ctypes.windll.user32.MessageBoxW(
            0,
            f"找不到运行环境：\n{root}\n\n请确认项目目录完整（.venv 与 gui/launcher.py 都在）。",
            "图片转SVG",
            0x10,
        )
        return 1
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen([str(py), str(app), *sys.argv[1:]], cwd=str(root), **kwargs)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
