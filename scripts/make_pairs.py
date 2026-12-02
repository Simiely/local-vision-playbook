"""原图与 SVG 并排 + 可拖动叠图对照（同一尺寸，便于判断还原度）。"""
from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
OUT = ROOT / "out"
METRICS = ROOT / ".tools" / "metrics"

ANIMALS = [("panda", "大熊猫"), ("zebra", "斑马"), ("penguin", "企鹅"), ("capybara", "卡皮巴拉")]


def b64(p: Path) -> str:
    return base64.b64encode(p.read_bytes()).decode()


def metric(tag: str) -> dict:
    f = METRICS / f"{tag}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def block(key: str, name: str) -> str:
    tag = f"animal_{key}_t0.6"
    m = metric(tag)
    svg_path = OUT / "animal" / tag / f"animal_{key}.svg"
    if not svg_path.exists():
        return ""
    svg = svg_path.read_text(encoding="utf-8")
    paths = svg.count("<path")
    subs = f"{m.get('infer_s', 0):.0f}s · {m.get('out_tokens', 0)} tok · {len(svg.encode()):,} B · {paths} path"
    return f"""
<section>
  <h2>{name}<code>animal_{key}</code><span class="meta">{subs}</span></h2>
  <div class="pair">
    <figure><figcaption>原图 PNG</figcaption>
      <img src="data:image/png;base64,{b64(SAMPLES / f'animal_{key}.png')}" alt="">
    </figure>
    <figure><figcaption>模型输出 SVG（矢量原件）</figcaption>
      <div class="svgbox">{svg}</div>
    </figure>
  </div>
  <div class="overlayWrap">
    <div class="ov">
      <img src="data:image/png;base64,{b64(SAMPLES / f'animal_{key}.png')}" alt="">
      <div class="ovsvg" id="ov-{key}">{svg}</div>
    </div>
    <label class="slider">
      <span>叠图透明度</span>
      <input type="range" min="0" max="100" value="50" oninput="document.getElementById('ov-{key}').style.opacity=this.value/100">
      <span class="hint">0 = 只看原图　100 = 只看 SVG</span>
    </label>
  </div>
</section>"""


def main() -> None:
    body = "".join(block(k, n) for k, n in ANIMALS)
    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>原图 vs SVG · 卡通动物</title>
<style>
:root{{--bg:#0b0e13;--card:#151a21;--line:#242c38;--fg:#e6edf3;--dim:#8b949e}}
*{{box-sizing:border-box}}body{{margin:0;padding:28px 20px 60px;background:var(--bg);color:var(--fg);
font:13.5px/1.7 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto}}
h1{{font-size:19px;margin:0 0 4px;font-weight:600}}
.sub{{color:var(--dim);font-size:12.5px;margin-bottom:24px}}
h2{{font-size:14px;margin:0 0 11px;font-weight:600;display:flex;align-items:baseline;gap:10px;flex-wrap:wrap}}
h2 code{{color:var(--dim);font-size:11.5px;font-weight:400;background:#0a0d12;padding:1px 6px;border-radius:4px}}
.meta{{margin-left:auto;color:#65707e;font-size:11.5px;font-variant-numeric:tabular-nums;font-weight:400}}
section{{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:16px;margin-bottom:14px}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}
figure{{margin:0}}figcaption{{color:var(--dim);font-size:11.5px;margin-bottom:6px}}
img,.svgbox,.ov{{width:100%;border-radius:8px;background:#fff;display:block}}
.svgbox{{overflow:hidden}}.svgbox svg{{width:100%;height:auto;display:block}}
.overlayWrap{{margin-top:14px}}
.ov{{position:relative;overflow:hidden}}
.ov>img{{display:block;border-radius:8px}}
.ovsvg{{position:absolute;inset:0;transition:opacity .12s;opacity:.5}}
.ovsvg svg{{width:100%;height:100%;display:block}}
.slider{{display:flex;align-items:center;gap:11px;margin-top:9px;color:var(--dim);font-size:11.5px}}
.slider input{{flex:1;max-width:320px;accent-color:#58a6ff}}
.hint{{color:#5a6472}}
@media(max-width:820px){{.pair{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>原图 vs SVG · 四只卡通动物</h1>
<div class="sub">左原图、右 SVG，同一尺寸并排；下方叠图可拖动透明度，直接看哪里偏了。全部为内联渲染，不是截图。</div>
{body}
</div></body></html>"""
    (OUT / "animal-pairs.html").write_text(html, encoding="utf-8")
    print("wrote", OUT / "animal-pairs.html", len(html))


if __name__ == "__main__":
    main()
