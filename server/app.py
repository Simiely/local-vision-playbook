"""本地 HTTP 服务（仅 127.0.0.1）。

接口：
  GET    /health              服务与显存状态
  POST   /convert             {"image": "...", "size": 2048, "temperature": 0.6, "max_new_tokens": 24000}
  GET    /jobs                全部任务快照
  GET    /jobs/<id>           单个任务快照
  DELETE /jobs/<id>           取消（排队中立即取消，运行中在下一个 token 停下）
  GET    /jobs/<id>/svg       取结果

启动：python server/app.py --port 8788
"""
from __future__ import annotations

import argparse
import json
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine import Engine  # noqa: E402

ENGINE: Engine | None = None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    # ---------- 工具 ----------
    def _send(self, code: int, body: bytes, ctype: str = "application/json; charset=utf-8") -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, obj) -> None:  # noqa: ANN001
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def _body(self) -> dict:
        length = int(self.headers.get("Content-Length") or 0)
        if not length:
            return {}
        try:
            return json.loads(self.rfile.read(length).decode("utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"请求体不是合法 JSON：{exc}") from exc

    def log_message(self, fmt: str, *args) -> None:
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))

    # ---------- 路由 ----------
    def do_GET(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/") or "/"
        assert ENGINE is not None
        if path == "/health":
            return self._json(200, ENGINE.health())
        if path == "/jobs":
            return self._json(200, {"jobs": [j.snapshot() for j in ENGINE.jobs.values()]})
        parts = path.strip("/").split("/")
        if len(parts) >= 2 and parts[0] == "jobs":
            job = ENGINE.get(parts[1])
            if not job:
                return self._json(404, {"error": "任务不存在"})
            if len(parts) == 3 and parts[2] == "svg":
                if job.status != "done" or not job.svg_path:
                    return self._json(409, {"error": f"任务状态为 {job.status}，没有可取的 SVG"})
                svg = Path(job.svg_path).read_bytes()
                return self._send(200, svg, "image/svg+xml; charset=utf-8")
            return self._json(200, job.snapshot())
        return self._json(404, {"error": "未知路径"})

    def do_POST(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/")
        assert ENGINE is not None
        if path != "/convert":
            return self._json(404, {"error": "未知路径"})
        try:
            body = self._body()
            job = ENGINE.submit(
                image=body.get("image", ""),
                size=int(body.get("size", 2048)),
                temperature=float(body.get("temperature", 0.6)),
                max_new_tokens=int(body.get("max_new_tokens", 24000)),
            )
        except FileNotFoundError as exc:
            return self._json(400, {"error": str(exc)})
        except (ValueError, TypeError) as exc:
            return self._json(400, {"error": str(exc)})
        return self._json(202, job.snapshot())

    def do_DELETE(self) -> None:  # noqa: N802
        path = urlparse(self.path).path.rstrip("/")
        assert ENGINE is not None
        parts = path.strip("/").split("/")
        if len(parts) == 2 and parts[0] == "jobs":
            if ENGINE.cancel(parts[1]):
                return self._json(200, {"canceled": parts[1]})
            return self._json(404, {"error": "任务不存在"})
        return self._json(404, {"error": "未知路径"})


def main() -> None:
    global ENGINE
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8788)
    ap.add_argument("--model", default=str(Path(__file__).resolve().parent.parent / "models" / "Unlimited-SVG"))
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent.parent / "out" / "service"))
    ap.add_argument("--no-warmup", action="store_true")
    args = ap.parse_args()

    ENGINE = Engine(model_dir=Path(args.model), out_dir=Path(args.out))
    if not args.no_warmup:
        ENGINE.warmup()

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"Unlimited-SVG service -> http://127.0.0.1:{args.port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("bye", flush=True)


if __name__ == "__main__":
    main()
