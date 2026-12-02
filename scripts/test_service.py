"""服务层验收脚本：进度 / 排队 / 取消 三项一次跑完。

用法：.venv\\Scripts\\python.exe scripts/test_service.py [--port 8788]
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def call(method: str, path: str, body: dict | None = None, base: str = "") -> tuple[int, bytes]:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        base + path, data=data, method=method,
        headers={"Content-Type": "application/json"} if data else {},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read()


def submit(img: str, base: str, **kw) -> dict:
    payload = {"image": str(ROOT / "samples" / img), **kw}
    code, raw = call("POST", "/convert", payload, base)
    assert code == 202, f"提交失败 {code}: {raw[:200]}"
    return json.loads(raw)


def wait(job_id: str, base: str, limit: float = 400) -> dict:
    t0 = time.time()
    last = -1
    while time.time() - t0 < limit:
        _, raw = call("GET", f"/jobs/{job_id}", base=base)
        snap = json.loads(raw)
        if snap["tokens"] // 500 != last:
            last = snap["tokens"] // 500
            print(f"  {snap['status']:8s} tokens={snap['tokens']:6d} "
                  f"{snap['tokens_per_s']:5.1f} tok/s  {snap['elapsed_s']:6.1f}s")
        if snap["status"] in {"done", "failed", "canceled"}:
            return snap
        time.sleep(2)
    raise TimeoutError(f"{job_id} 超时")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8788)
    args = ap.parse_args()
    base = f"http://127.0.0.1:{args.port}"

    print("== 1. 进度轮询：企鹅（中等复杂度）==")
    job = submit("animal_penguin.png", base, temperature=0.6, max_new_tokens=24000)
    print(f"  job={job['id']}")
    snap = wait(job["id"], base)
    print(f"  结果：{snap['status']} tokens={snap['tokens']} {snap['elapsed_s']}s")
    code, svg = call("GET", f"/jobs/{job['id']}/svg", base=base)
    print(f"  取件：HTTP {code}，{len(svg)} 字节，开头 {svg[:40]!r}")

    print("== 2. 排队：连提 3 个，看是否串行 ==")
    ids = [submit("animal_penguin.png", base, temperature=0.6, max_new_tokens=8000)["id"] for _ in range(3)]
    time.sleep(3)
    _, raw = call("GET", "/jobs", base=base)
    states = [(j["id"][:6], j["status"]) for j in json.loads(raw)["jobs"] if j["id"] in ids]
    print(f"  提交后 3 秒状态：{states}")
    for i in ids:
        call("DELETE", f"/jobs/{i}", base=base)
    print("  已全部取消")

    print("== 3. 取消：提交复杂图，运行 8 秒后取消 ==")
    job2 = submit("animal_panda.png", base, temperature=0.6, max_new_tokens=30000)
    print(f"  job={job2['id']}")
    time.sleep(8)
    _, raw = call("GET", f"/jobs/{job2['id']}", base=base)
    before = json.loads(raw)
    print(f"  取消前：{before['status']} tokens={before['tokens']}")
    code, _ = call("DELETE", f"/jobs/{job2['id']}", base=base)
    print(f"  取消请求：HTTP {code}")
    time.sleep(3)
    _, raw = call("GET", f"/jobs/{job2['id']}", base=base)
    after = json.loads(raw)
    print(f"  取消后：{after['status']} tokens={after['tokens']} error={after['error']}")

    _, raw = call("GET", "/health", base=base)
    print("== 收尾 health ==")
    print(" ", json.loads(raw))


if __name__ == "__main__":
    main()
