"""四只卡通动物（大熊猫 / 斑马 / 企鹅 / 卡皮巴拉）的还原对照页。"""
from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
OUT = ROOT / "out"
METRICS = ROOT / ".tools" / "metrics"

ANIMALS = [
    ("panda", "大熊猫"),
    ("zebra", "斑马"),
    ("penguin", "企鹅"),
    ("capybara", "卡皮巴拉"),
]


def b64(p: Path) -> str:
    return base64.b64encode(p.read_bytes()).decode()


def metric(tag: str) -> dict:
    f = METRICS / f"{tag}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def cell(img: str, label: str, sub: str, inner: str, cls: str = "") -> str:
    return (
        f'<figure class="{cls}"><figcaption>{label}<small>{sub}</small></figcaption>{inner}</figure>'
    )


def main() -> None:
    blocks = []
    for key, name in ANIMALS:
        src = cell(
            "src", "原图", f"1024×1024",
            f'<img src="data:image/png;base64,{b64(SAMPLES / f"animal_{key}.png")}">',
        )
        cells = [src]
        for t in ("0", "0.6"):
            tag = f"animal_{key}_t{t}"
            m = metric(tag)
            svg_path = OUT / "animal" / tag / f"animal_{key}.svg"
            if svg_path.exists():
                svg = svg_path.read_text(encoding="utf-8")
                sub = f"{m.get('infer_s', 0):.0f}s · {m.get('out_tokens', 0)} tok · {len(svg.encode()):,} B"
                cells.append(cell("", f"温度 {t}", sub, f'<div class="svgbox">{svg}</div>'))
            else:
                sub = f"{m.get('infer_s', 0):.0f}s · 输出 {m.get('out_tokens', 0)} tok"
                note = "未闭合" if m else "未跑"
                cells.append(
                    cell(
                        "",
                        f"温度 {t} · 失败",
                        sub,
                        f'<div class="svgbox fail"><b>没有产出 SVG</b><br>'
                        f'输出在 {note}前退化成重复坐标，无法解析</div>',
                        "bad",
                    )
                )
        blocks.append(
            f'<section><h3>{name}<code>animal_{key}</code></h3><div class="trio">{"".join(cells)}</div></section>'
        )

    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>卡通动物还原对照 · Unlimited-SVG</title>
<style>
:root{{--bg:#0b0e13;--card:#151a21;--line:#242c38;--fg:#e6edf3;--dim:#8b949e;--bad:#f85149}}
*{{box-sizing:border-box}}body{{margin:0;padding:30px 20px 60px;background:var(--bg);color:var(--fg);
font:13.5px/1.7 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto}}
h1{{font-size:19px;margin:0 0 3px;font-weight:600}}
.sub{{color:var(--dim);font-size:12.5px;margin-bottom:24px}}
h3{{font-size:13px;margin:0 0 10px;font-weight:600}}
h3 code{{color:var(--dim);font-weight:400;font-size:11.5px;margin-left:7px}}
section{{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:15px;margin-bottom:13px}}
.trio{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}}
figure{{margin:0}}figcaption{{color:var(--dim);font-size:11.5px;margin-bottom:6px}}
figcaption small{{display:block;color:#5f6a78;font-size:10.5px;margin-top:1px}}
img{{width:100%;border-radius:7px;background:#fff;display:block}}
.svgbox{{background:#fff;border-radius:7px;overflow:hidden}}
.svgbox svg{{width:100%;height:auto;display:block}}
.svgbox.fail{{background:#1a0f10;color:#f0a0a0;padding:34px 14px;text-align:center;font-size:12px;
border:1px dashed #4a1f22;line-height:1.9}}
.note{{color:var(--dim);font-size:12.5px;margin-top:16px;line-height:1.9;background:var(--card);
border:1px solid var(--line);border-radius:10px;padding:14px 16px}}
.note b{{color:var(--fg)}}
@media(max-width:820px){{.trio{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>四只卡通动物 · 原图 / 温度 0 / 温度 0.6</h1>
<div class="sub">RTX 4070 Ti SUPER 16GB · bf16 · max_new_tokens 24000（熊猫温度 0 那次用 30000）· SVG 由浏览器内联渲染</div>
{''.join(blocks)}
<div class="note">
<b>这张表能说明什么：</b>卡通动物这类"形状多、细节碎"的插画，是当前最吃 token 的场景。
大熊猫在温度 0 下直接退化成坐标刷屏（760 个 path、7.2 万字符、末尾全是重复的 <code>220</code>），
跑满 30000 token 仍未闭合，<b>等于完全失败</b>；同样一张图换温度 0.6 就正常收敛到 16 KB。
其余三只在 0.6 下都能一次画完，但耗时 61–159 秒，明显长于几何图（13–25 秒）。
</div>
</div></body></html>"""

    (OUT / "report-animals.html").write_text(html, encoding="utf-8")
    print("wrote", OUT / "report-animals.html", len(html))


if __name__ == "__main__":
    main()
