"""把 T-050 的实测结果汇总成一页可看的报告（自包含 HTML）。

用法：python scripts/make_report.py
"""
from __future__ import annotations

import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
OUT = ROOT / "out"
METRICS = ROOT / ".tools" / "metrics"

CATS = [
    ("tonal", "连续色调（3D 渲染/照片）", "无清晰边缘，最容易退化成大色块"),
    ("sticker", "卡通表情包 + 大字", "形状简化与文字位置"),
    ("cad", "机械图纸", "细线 / 虚线 / 尺寸标注 / 剖面线"),
    ("paper", "论文配图", "多个小字号文本 + 箭头连接"),
]


def b64png(p: Path) -> str:
    return base64.b64encode(p.read_bytes()).decode()


def load(tag: str) -> dict:
    f = METRICS / f"{tag}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


def svg_of(tag: str, stem: str) -> str | None:
    p = OUT / "base" / tag / f"{stem}.svg"
    if p.exists():
        return p.read_text(encoding="utf-8")
    return None


def row(cells: list[str], tag: str = "td") -> str:
    return "<tr>" + "".join(f"<{tag}>{c}</{tag}>" for c in cells) + "</tr>"


def main() -> None:
    # ---------- 基线表 ----------
    base_rows = []
    for key, label, _ in CATS:
        for t in ("0", "0.6"):
            m = load(f"{key}_t{t}")
            if not m:
                continue
            base_rows.append(
                row([
                    label if t == "0" else "",
                    f"<code>{t}</code>",
                    f"{m['infer_s']:.1f} s",
                    f"{m['out_tokens']}",
                    f"{m['svg_bytes']:,} B",
                    f"{m['peak_mib']:,} MiB",
                    "✅" if m["ok"] else "❌",
                ])
            )

    # ---------- 降级表 ----------
    deg = [
        ("paper", 2048, 12000, "paper_s2048_m12000"),
        ("paper", 1024, 12000, "paper_s1024_m12000"),
        ("tonal", 1024, 12000, "tonal_s1024_m12000"),
        ("tonal", 1024, 6000, "tonal_s1024_m6000"),
    ]
    deg_rows = []
    for img, size, maxtok, tag in deg:
        m = load(tag)
        if not m:
            continue
        deg_rows.append(
            row([
                img,
                f"<code>{size}</code>",
                f"<code>{maxtok}</code>",
                f"{m['infer_s']:.1f} s",
                f"{m.get('peak_load_mib', '-')}",
                f"{m.get('peak_infer_mib', '-')}",
                f"<b>{m['peak_mib']:,}</b>",
                "✅" if m["ok"] else "❌ 截断",
            ])
        )

    # ---------- 对照图 ----------
    grid = []
    for key, label, note in CATS:
        s0 = svg_of(f"{key}_t0", key)
        s6 = svg_of(f"{key}_t0.6", key)
        m0, m6 = load(f"{key}_t0"), load(f"{key}_t0.6")
        cells = [f"""<figure class="src"><figcaption>原图<small>{note}</small></figcaption>
                     <img src="data:image/png;base64,{b64png(SAMPLES / f'{key}.png')}"></figure>"""]
        for svg, m, name in ((s0, m0, "温度 0"), (s6, m6, "温度 0.6")):
            if svg:
                cells.append(
                    f"""<figure><figcaption>{name}<small>{m.get('infer_s', 0):.1f}s · {m.get('out_tokens', 0)} tok · {m.get('svg_bytes', 0):,} B</small></figcaption>
                         <div class="svgbox">{svg}</div></figure>"""
                )
            else:
                cells.append('<figure><figcaption>失败</figcaption><div class="svgbox fail">无输出</div></figure>')
        grid.append(f"""<section><h3>{label}<code>{key}</code></h3>
                        <div class="trio">{''.join(cells)}</div></section>""")

    html = f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<title>Unlimited-SVG · T-050 质量与性能基线</title>
<style>
:root{{--bg:#0b0e13;--card:#151a21;--line:#242c38;--fg:#e6edf3;--dim:#8b949e;--ok:#3fb950;--bad:#f85149;--warn:#e3b341}}
*{{box-sizing:border-box}}body{{margin:0;padding:30px 20px 60px;background:var(--bg);color:var(--fg);
font:13.5px/1.7 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif}}
.wrap{{max-width:1180px;margin:0 auto}}
h1{{font-size:19px;margin:0 0 3px;font-weight:600}}
.sub{{color:var(--dim);font-size:12.5px;margin-bottom:22px}}
h2{{font-size:14.5px;margin:30px 0 10px;font-weight:600;padding-bottom:7px;border-bottom:1px solid var(--line)}}
h3{{font-size:13px;margin:0 0 10px;font-weight:600}}
h3 code{{color:var(--dim);font-weight:400;font-size:11.5px;margin-left:7px}}
table{{width:100%;border-collapse:collapse;font-size:12.5px;font-variant-numeric:tabular-nums}}
th,td{{padding:7px 9px;border-bottom:1px solid #1c232d;text-align:left}}
th{{color:var(--dim);font-weight:500;font-size:11.5px;text-transform:uppercase;letter-spacing:.4px}}
tbody tr:hover{{background:#11161d}}
code{{font:11.5px ui-monospace,Consolas,monospace;background:#0a0d12;padding:1px 5px;border-radius:4px}}
section{{background:var(--card);border:1px solid var(--line);border-radius:11px;padding:15px;margin-bottom:13px}}
.trio{{display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px}}
figure{{margin:0}}figcaption{{color:var(--dim);font-size:11.5px;margin-bottom:6px}}
figcaption small{{display:block;color:#5f6a78;font-size:10.5px;margin-top:1px}}
img{{width:100%;border-radius:7px;background:#fff;display:block}}
.svgbox{{background:#fff;border-radius:7px;overflow:hidden}}
.svgbox svg{{width:100%;height:auto;display:block}}
.svgbox.fail{{background:#1a0f10;color:var(--bad);padding:40px 10px;text-align:center;font-size:12px;border-radius:7px}}
.kpi{{display:grid;grid-template-columns:repeat(4,1fr);gap:11px;margin-bottom:8px}}
.kpi div{{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px 14px}}
.kpi b{{display:block;font-size:19px;font-variant-numeric:tabular-nums}}
.kpi span{{color:var(--dim);font-size:11.5px}}
.note{{color:var(--dim);font-size:12px;margin-top:9px;line-height:1.8}}
.note b{{color:var(--fg)}}
.bad{{color:var(--bad)}}
@media(max-width:820px){{.trio,.kpi{{grid-template-columns:1fr}}}}
</style></head><body><div class="wrap">
<h1>Unlimited-SVG · 质量与性能基线</h1>
<div class="sub">RTX 4070 Ti SUPER 16GB · torch 2.6.0+cu124 · bf16 · 贪心/采样对照 · 全部数据来自 .tools/metrics/*.json</div>

<div class="kpi">
  <div><b>47–48</b><span>生成速度 tok/s</span></div>
  <div><b>6.46 GB</b><span>模型常驻显存</span></div>
  <div><b>+6.5 GB</b><span>2048 输入的额外峰值</span></div>
  <div><b>10.7 s</b><span>冷加载（E 盘机械）</span></div>
</div>

<h2>一、基线：4 类图 × 温度 0 / 0.6（size=2048）</h2>
<table><thead><tr><th>类别</th><th>温度</th><th>耗时</th><th>输出 token</th><th>SVG</th><th>峰值显存</th><th>结果</th></tr></thead>
<tbody>{''.join(base_rows)}</tbody></table>
<div class="note">
<b>温度的实际效果（与官方建议一致）：</b>连续色调图在温度 0 时明显退化——耗时 274 秒（全表最长）、
输出 13079 token，末尾出现 <code>d="M0 0H0V0H0Z"</code> 这类零尺寸退化路径；升到 0.6 后耗时砍半（132 s）、
token 降到 6250，画面反而更收敛。<b>反过来</b>，表情包在温度 0 时把"笑死"整段吞掉（0 个 text 元素），
0.6 时才吐出 2 个 text。所以"温度越低越准"这个直觉对这类模型是错的，要按内容类型分档。
</div>

<h2>二、12GB 机型降级验证</h2>
<table><thead><tr><th>图</th><th>size</th><th>max_new_tokens</th><th>耗时</th><th>加载峰值</th><th>推理峰值</th><th>总峰值 MiB</th><th>结果</th></tr></thead>
<tbody>{''.join(deg_rows)}</tbody></table>
<div class="note">
<b>结论：</b>模型本体只吃 <b>6457 MiB</b>；<code>size=2048</code> 时视觉编码器瞬时再吃约 6.5 GB，
把总峰值顶到 12972 MiB，<b class="bad">12GB 卡放不下</b>。改 <code>size=1024</code> 后总峰值降到
<b>6930–7070 MiB</b>，12GB 卡有 5 GB 余量。<br>
<b>代价：</b><code>max_new_tokens=6000</code> 会让复杂图直接截断（图出不来 <code>&lt;/svg&gt;</code>），
所以降级只能压 <code>size</code>，不能压 token 上限——12GB 机型建议 <code>size=1024 · max_new_tokens=20000</code>。
</div>

<h2>三、逐类目对照（原图 / 温度 0 / 温度 0.6）</h2>
{''.join(grid)}
<div class="note">
图由模型输出 SVG 直接内联渲染，浏览器所见即成品。可以重点看：CAD 的尺寸标注文字是否保留、
论文配图的箭头是否连上、表情包的大字是否变成路径、连续色调图有没有塌成大色块。
</div>
</div></body></html>"""

    (OUT / "report-t050.html").write_text(html, encoding="utf-8")
    print("wrote", OUT / "report-t050.html", len(html), "bytes")


if __name__ == "__main__":
    main()
