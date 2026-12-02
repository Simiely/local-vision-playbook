"""Unlimited-SVG 本地推理入口（Windows 友好版）。

与官方 infer_hf.py 的差异：
1. 模型目录可指定（不依赖 HF 在线拉取），默认 ./models/Unlimited-SVG
2. 输入输出路径走命令行参数，不写死 cwd
3. 记录耗时 / 峰值显存 / 输出 token 估算，便于做基线表
4. 失败时保留原始 raw 文本，方便归因（截断？循环？）

用法：
    .venv\\Scripts\\python.exe scripts\\infer_local.py input.png -o out/
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree

import torch
from PIL import Image, ImageOps


def flatten_alpha(image: Image.Image) -> Image.Image:
    """把透明像素合成到白底，否则输出会变黑。"""
    if image.mode not in ("RGBA", "LA", "PA") and "transparency" not in image.info:
        return image.convert("RGB")
    rgba = image.convert("RGBA")
    white = Image.new("RGB", rgba.size, (255, 255, 255))
    white.paste(rgba, mask=rgba.getchannel("A"))
    return white


def prepare_image(src: Path, dst: Path, size: int = 2048) -> None:
    with Image.open(src) as image:
        ImageOps.pad(
            flatten_alpha(ImageOps.exif_transpose(image)),
            (size, size),
            method=Image.Resampling.BICUBIC,
            color=(127, 127, 127),
        ).save(dst)


def extract_svg(raw: str) -> str:
    match = re.search(r"<svg\b.*?</svg>", raw, re.DOTALL)
    if match is None:
        raise RuntimeError("未找到完整 <svg> 片段，模型输出可能被截断；见 .raw.txt")
    svg = match.group()
    ElementTree.fromstring(svg)  # 校验 XML 合法性，失败直接抛
    return svg


def build_model(model_path: str, dtype: str):
    from safetensors import safe_open
    from safetensors.torch import load_file
    from transformers import AutoModel, AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(model_path, trust_remote_code=True)
    torch_dtype = {"bf16": torch.bfloat16, "fp16": torch.float16, "fp32": torch.float32}[dtype]

    # 官方兜底：该权重文件的 safetensors header 没有 metadata，
    # transformers 4.46 会在 metadata.get("format") 处抛 AttributeError，
    # 此时改为显式读 state_dict 再注入。
    options: dict = {"low_cpu_mem_usage": True}
    weights = sorted(Path(model_path).glob("model*.safetensors"))
    if len(weights) == 1:
        with safe_open(weights[0], framework="pt", device="cpu") as shard:
            if shard.metadata() is None:
                options = {"low_cpu_mem_usage": False, "state_dict": load_file(weights[0])}

    model = (
        AutoModel.from_pretrained(
            model_path,
            trust_remote_code=True,
            use_safetensors=True,
            torch_dtype=torch_dtype,
            attn_implementation="eager",
            **options,
        )
        .eval()
        .cuda()
    )
    return tokenizer, model


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("image", type=Path)
    ap.add_argument("-o", "--out-dir", type=Path, default=Path("out"))
    ap.add_argument("--model", default="models/Unlimited-SVG")
    ap.add_argument("--dtype", default="bf16", choices=["bf16", "fp16", "fp32"])
    ap.add_argument("--max-new-tokens", type=int, default=30000)
    ap.add_argument("--temperature", type=float, default=0.0)
    ap.add_argument("--size", type=int, default=2048)
    ap.add_argument("--metrics", type=Path, default=None, help="把本次指标写成 JSON")
    args = ap.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = args.image.stem

    torch.cuda.reset_peak_memory_stats()
    t_load = time.perf_counter()
    tokenizer, model = build_model(args.model, args.dtype)
    load_s = time.perf_counter() - t_load
    peak_load_mib = torch.cuda.max_memory_allocated() / 1024**2
    torch.cuda.reset_peak_memory_stats()

    original_generate = model.generate

    def generate(*a, **kw):
        kw.pop("temperature", None)
        kw.update(
            max_new_tokens=args.max_new_tokens,
            no_repeat_ngram_size=0,
            do_sample=args.temperature > 0,
            repetition_penalty=1,
        )
        if args.temperature > 0:
            kw["temperature"] = args.temperature
        return original_generate(*a, **kw)

    model.generate = generate

    with TemporaryDirectory() as directory:
        prepared = Path(directory) / "input.png"
        prepare_image(args.image, prepared, args.size)
        t_infer = time.perf_counter()
        with torch.inference_mode():
            raw = model.infer(
                tokenizer,
                prompt="<image> SVG:",
                image_file=str(prepared),
                output_path=directory,
                base_size=args.size,
                image_size=args.size,
                crop_mode=False,
                eval_mode=True,
            )
        infer_s = time.perf_counter() - t_infer

    peak_infer_mib = torch.cuda.max_memory_allocated() / 1024**2
    peak_mib = max(peak_load_mib, peak_infer_mib)
    (args.out_dir / f"{stem}.raw.txt").write_text(raw, encoding="utf-8")

    def emit(ok: bool, svg_bytes: int, note: str = "") -> None:
        if args.metrics is None:
            return
        try:
            out_tokens = len(tokenizer(raw, add_special_tokens=False)["input_ids"])
        except Exception:  # noqa: BLE001
            out_tokens = 0
        record = {
            "image": args.image.name,
            "size": args.size,
            "temperature": args.temperature,
            "max_new_tokens": args.max_new_tokens,
            "dtype": args.dtype,
            "ok": ok,
            "load_s": round(load_s, 2),
            "infer_s": round(infer_s, 2),
            "peak_mib": round(peak_mib),
            "peak_load_mib": round(peak_load_mib),
            "peak_infer_mib": round(peak_infer_mib),
            "svg_bytes": svg_bytes,
            "raw_chars": len(raw),
            "out_tokens": out_tokens,
            "note": note,
        }
        args.metrics.parent.mkdir(parents=True, exist_ok=True)
        args.metrics.write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    try:
        svg = extract_svg(raw)
    except Exception as exc:  # noqa: BLE001
        print(f"[FAIL] {exc}")
        print(f"raw={len(raw)} chars  load={load_s:.1f}s infer={infer_s:.1f}s peak={peak_mib:.0f}MiB")
        emit(False, 0, str(exc))
        return 2

    out_svg = args.out_dir / f"{stem}.svg"
    out_svg.write_text(svg, encoding="utf-8")
    print(f"[OK] {out_svg}")
    print(
        f"load={load_s:.1f}s infer={infer_s:.1f}s "
        f"svg={len(svg)}B raw={len(raw)}chars peak={peak_mib:.0f}MiB"
    )
    emit(True, len(svg.encode("utf-8")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
