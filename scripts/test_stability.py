"""稳定性验收：连续 N 次转换，观察是否崩溃、显存是否递增。

用法：.venv\\Scripts\\python.exe scripts/test_stability.py --n 10
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def call(method: str, path: str, body: dict | None = None, base: str = ""):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--n", type=int, default=10)
    ap.add_argument("--image", default="icon.png")
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"
    img = str(ROOT / "samples" / args.image)

    vrams = []
    ok = 0
    print(f"{'#':>3} {'status':10s} {'tokens':>7} {'秒':>6} {'vram':>6}")
    for i in range(1, args.n + 1):
        t0 = time.time()
        job = call("POST", "/convert",
                   {"image": img, "size": 2048, "temperature": 0.6, "max_new_tokens": 24000},
                   base)
        jid = job["id"]
        while True:
            snap = call("GET", f"/jobs/{jid}", base=base)
            if snap["status"] in {"done", "failed", "canceled"}:
                break
            time.sleep(1)
        health = call("GET", "/health", base=base)
        vram = health.get("vram_used_mib", 0)
        vrams.append(vram)
        ok += snap["status"] == "done"
        print(f"{i:>3} {snap['status']:10s} {snap['tokens']:>7} "
              f"{time.time() - t0:>6.1f} {vram:>6}")

    drift = vrams[-1] - vrams[0]
    print(f"\n成功 {ok}/{args.n} · 显存首末差 {drift:+d} MiB · 峰值 {max(vrams)} MiB")
    print("结论：" + ("通过（无递增、无崩溃）" if ok == args.n and drift <= 200 else "需复查"))


if __name__ == "__main__":
    main()
