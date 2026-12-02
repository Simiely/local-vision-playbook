"""模型常驻引擎：单例加载 + 单 worker 队列 + token 级进度 + 可取消。

设计约束（来自 T-050 实测）：
- 模型加载一次约 11 秒，绝不能每请求加载；
- 生成 47 tok/s，一张复杂插画可能 2–3 分钟，必须能报进度、能中途取消；
- 显存峰值由输入分辨率决定，所以 size 是唯一降级旋钮。
"""
from __future__ import annotations

import re
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

import torch
from PIL import Image, ImageOps
from transformers import StoppingCriteria

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_MODEL = ROOT / "models" / "Unlimited-SVG"

# 显存档位：T-050 实测，size=2048 峰值 12972 MiB，size=1024 峰值约 7000 MiB
VRAM_PROFILE = {2048: 13200, 1024: 7200}


class Canceled(Exception):
    """用户取消。"""


@dataclass
class Job:
    id: str
    image: str
    size: int
    temperature: float
    max_new_tokens: int
    status: str = "queued"          # queued / running / done / failed / canceled
    tokens: int = 0
    started_at: float = 0.0
    finished_at: float = 0.0
    svg_path: str = ""
    error: str = ""
    cancel: bool = False
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def snapshot(self) -> dict:
        elapsed = (self.finished_at or time.time()) - self.started_at if self.started_at else 0.0
        rate = self.tokens / elapsed if elapsed > 0.5 and self.tokens else 0.0
        return {
            "id": self.id,
            "image": self.image,
            "size": self.size,
            "temperature": self.temperature,
            "max_new_tokens": self.max_new_tokens,
            "status": self.status,
            "tokens": self.tokens,
            "elapsed_s": round(elapsed, 1),
            "tokens_per_s": round(rate, 1),
            "svg_path": self.svg_path,
            "error": self.error,
        }


class _Progress(StoppingCriteria):
    """每个解码步调一次：累加 token 数、响应取消。"""

    def __init__(self, job: Job):
        self.job = job

    def __call__(self, input_ids, scores=None, **kwargs):  # noqa: ANN001
        self.job.tokens += 1
        if self.job.cancel:
            raise Canceled()
        return False


def _flatten_alpha(image: Image.Image) -> Image.Image:
    if image.mode not in ("RGBA", "LA", "PA") and "transparency" not in image.info:
        return image.convert("RGB")
    rgba = image.convert("RGBA")
    white = Image.new("RGB", rgba.size, (255, 255, 255))
    white.paste(rgba, mask=rgba.getchannel("A"))
    return white


def _prepare(src: Path, dst: Path, size: int) -> None:
    with Image.open(src) as image:
        ImageOps.pad(
            _flatten_alpha(ImageOps.exif_transpose(image)),
            (size, size),
            method=Image.Resampling.BICUBIC,
            color=(127, 127, 127),
        ).save(dst)


def _extract(raw: str) -> str:
    match = re.search(r"<svg\b.*?</svg>", raw, re.DOTALL)
    if not match:
        raise RuntimeError("模型输出里没有完整的 SVG（多为 token 预算耗尽导致截断）")
    svg = match.group()
    ElementTree.fromstring(svg)
    return svg


class Engine:
    def __init__(self, model_dir: Path = DEFAULT_MODEL, out_dir: Path = ROOT / "out" / "service"):
        self.model_dir = Path(model_dir)
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.jobs: dict[str, Job] = {}
        self._queue: list[str] = []
        self._cv = threading.Condition()
        self._tokenizer = None
        self._model = None
        self._load_lock = threading.Lock()
        self._load_state = "idle"        # idle / loading / ready / failed
        self._load_error = ""
        self._worker = threading.Thread(target=self._loop, daemon=True)
        self._worker.start()

    # ---------- 对外 ----------
    def health(self) -> dict:
        info = {
            "status": "ok",
            "model_state": self._load_state,
            "model_error": self._load_error,
            "queue_depth": len(self._queue),
            "jobs": len(self.jobs),
        }
        if torch.cuda.is_available():
            info["gpu"] = torch.cuda.get_device_name(0)
            info["vram_total_mib"] = round(torch.cuda.get_device_properties(0).total_memory / 1024**2)
            info["vram_used_mib"] = round(torch.cuda.memory_allocated() / 1024**2)
        return info

    def submit(self, image: str, size: int = 2048, temperature: float = 0.6,
               max_new_tokens: int = 24000) -> Job:
        src = Path(image)
        if not src.exists():
            raise FileNotFoundError(f"图片不存在：{image}")
        if src.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp", ".bmp"}:
            raise ValueError(f"不支持的扩展名：{src.suffix}")
        if size not in VRAM_PROFILE:
            raise ValueError(f"size 只支持 {sorted(VRAM_PROFILE)}")
        job = Job(
            id=uuid.uuid4().hex[:12],
            image=str(src),
            size=size,
            temperature=temperature,
            max_new_tokens=max_new_tokens,
        )
        with self._cv:
            self.jobs[job.id] = job
            self._queue.append(job.id)
            self._cv.notify()
        return job

    def cancel(self, job_id: str) -> bool:
        job = self.jobs.get(job_id)
        if not job:
            return False
        job.cancel = True
        if job.status == "queued":
            job.status = "canceled"
            job.finished_at = time.time()
        return True

    def get(self, job_id: str) -> Job | None:
        return self.jobs.get(job_id)

    def warmup(self) -> None:
        threading.Thread(target=self._ensure_model, daemon=True).start()

    # ---------- 内部 ----------
    def _ensure_model(self):  # noqa: ANN202
        if self._load_state == "ready":
            return self._tokenizer, self._model
        with self._load_lock:
            if self._load_state == "ready":
                return self._tokenizer, self._model
            self._load_state = "loading"
            try:
                self._tokenizer, self._model = self._load()
                self._load_state = "ready"
            except Exception as exc:  # noqa: BLE001
                self._load_state = "failed"
                self._load_error = f"{type(exc).__name__}: {exc}"
                raise
            return self._tokenizer, self._model

    def _load(self):  # noqa: ANN202
        from safetensors import safe_open
        from safetensors.torch import load_file
        from transformers import AutoModel, AutoTokenizer

        path = str(self.model_dir)
        tok = AutoTokenizer.from_pretrained(path, trust_remote_code=True)
        options: dict = {"low_cpu_mem_usage": True}
        weights = sorted(self.model_dir.glob("model*.safetensors"))
        # 该权重的 safetensors header 无 metadata，transformers 4.46 会抛 AttributeError
        if len(weights) == 1:
            with safe_open(weights[0], framework="pt", device="cpu") as shard:
                if shard.metadata() is None:
                    options = {"low_cpu_mem_usage": False, "state_dict": load_file(weights[0])}
        model = (
            AutoModel.from_pretrained(
                path, trust_remote_code=True, use_safetensors=True,
                torch_dtype=torch.bfloat16, attn_implementation="eager", **options,
            )
            .eval()
            .cuda()
        )
        return tok, model

    def _loop(self) -> None:
        while True:
            with self._cv:
                while not self._queue:
                    self._cv.wait()
                job_id = self._queue.pop(0)
            job = self.jobs.get(job_id)
            if job is None or job.status != "queued":
                continue
            self._run(job)

    def _run(self, job: Job) -> None:
        job.status = "running"
        job.started_at = time.time()
        try:
            tokenizer, model = self._ensure_model()
            original_generate = model.generate

            def generate(*a, **kw):  # noqa: ANN002, ANN003
                kw.pop("temperature", None)
                kw.update(
                    max_new_tokens=job.max_new_tokens,
                    no_repeat_ngram_size=0,
                    do_sample=job.temperature > 0,
                    repetition_penalty=1,
                    stopping_criteria=[_Progress(job)],
                )
                if job.temperature > 0:
                    kw["temperature"] = job.temperature
                return original_generate(*a, **kw)

            model.generate = generate
            try:
                with TemporaryDirectory() as tmp:
                    prepared = Path(tmp) / "input.png"
                    _prepare(Path(job.image), prepared, job.size)
                    with torch.inference_mode():
                        raw = model.infer(
                            tokenizer,
                            prompt="<image> SVG:",
                            image_file=str(prepared),
                            output_path=tmp,
                            base_size=job.size,
                            image_size=job.size,
                            crop_mode=False,
                            eval_mode=True,
                        )
            finally:
                model.generate = original_generate

            svg = _extract(raw)
            out = self.out_dir / f"{job.id}.svg"
            out.write_text(svg, encoding="utf-8")
            (self.out_dir / f"{job.id}.raw.txt").write_text(raw, encoding="utf-8")
            job.svg_path = str(out)
            job.status = "done"
        except Canceled:
            job.status = "canceled"
            job.error = "用户取消"
        except Exception as exc:  # noqa: BLE001
            job.status = "failed"
            job.error = f"{type(exc).__name__}: {exc}"
        finally:
            job.finished_at = time.time()
