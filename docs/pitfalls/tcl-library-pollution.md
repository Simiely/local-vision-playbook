---
id: pitfalls.tcl-library-pollution
title: 全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来
summary: 别人打包的 Tcl 8.6.12 被写进全局环境变量，与 Python 自带的 8.6.15 冲突。
type: how-to
kind: pitfall
status: active
owner: "@wandou"
severity: high
silence: crash
scope: general
symptom: 任何 tkinter 程序启动即崩，报 Can't find a usable init.tcl，并扯到某个陌生目录。
symptoms:
  - Can't find a usable init.tcl
  - version conflict for package "Tcl"
cause: 某些打包程序（PyInstaller 产物）会把 TCL_LIBRARY / TK_LIBRARY 设为全局用户环境变量，指向自己内嵌的 Tcl。Python 优先读这两个变量，版本不匹配就拒绝启动。
detect: echo %TCL_LIBRARY% —— 指向本机 Python 以外的目录即命中。
avoid: 启动前清掉这两个变量，或只保留指向 sys.base_prefix 的值。
recover: 临时 unset 后启动；彻底解决是删掉这两个用户环境变量并重启。
applies_to: [docs.usage]
source_type: doc
source: gui/launcher.py
last_reviewed: 2026-12-03
confidence: high
related: []
---

# 全局 TCL_LIBRARY 指向别的程序，tkinter 直接起不来

## 症状

```
_tkinter.TclError: Can't find a usable init.tcl in the following directories:
    {D:\Tool\LoginStateSwitcher\_internal\_tcl_data} ...
version conflict for package "Tcl": have 8.6.12, need exactly 8.6.15
```

第一次打开 GUI 就崩，与代码无关。

## 根因

有打包程序（这里是 `LoginStateSwitcher` 的 PyInstaller 产物）把 `TCL_LIBRARY` /
`TK_LIBRARY` 写成了**全局用户环境变量**，指向它内嵌的 Tcl 8.6.12。
Python 3.12 自带 Tcl 8.6.15，启动时优先读环境变量，版本对不上就拒绝加载 init.tcl。

影响面是**所有** tkinter 程序，不只是本项目。

## 判据

```
echo %TCL_LIBRARY%
```

指向 `sys.base_prefix` 之外的目录即命中。程序内判据：

```python
Path(os.environ["TCL_LIBRARY"]).resolve().parents 是否包含 sys.base_prefix
```

## 避免

在 `tk.Tk()` 之前做一次净化，只保留属于当前解释器的值：

```python
def _sanitize_tcl_env():
    prefix = Path(sys.base_prefix).resolve()
    for key in ("TCL_LIBRARY", "TK_LIBRARY"):
        raw = os.environ.get(key)
        if raw and prefix not in Path(raw).resolve().parents:
            os.environ.pop(key, None)
```

## 恢复

1. 程序侧：加上面的净化函数（`gui/launcher.py` 已内置）。
2. 系统侧：删掉这两个用户环境变量（系统属性 → 环境变量 → 用户变量），重启终端。
3. 只删不重启的话，已打开的终端仍带着旧值。

## 证据

- 实测：`TCL_LIBRARY=D:\Tool\LoginStateSwitcher\_internal\_tcl_data`，
  Python 报 `have 8.6.12, need exactly 8.6.15`。
- 修复后 GUI 正常启动，截图为证（会话内 `.tools/screen*.png`）。
