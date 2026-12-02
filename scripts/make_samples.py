"""生成 T-050 的测试集：4 类内容，尺寸统一 1024×1024。

类别划分依据「模型难在哪」，不是题材好看：
1. tonal   连续色调、无清晰边缘（3D 渲染/照片）—— 考验是否退化成大色块
2. sticker 卡通表情包 + 大字 —— 考验形状简化与文字位置
3. cad     机械图纸 —— 考验细线、虚线、尺寸标注、剖面线
4. paper   论文配图 —— 考验多个小字号文本 + 箭头连接关系

用法：python scripts/make_samples.py
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples"
SIZE = 1024
FONT = next(
    (p for p in [
        r"C:\Windows\Fonts\msyh.ttc",
        r"C:\Windows\Fonts\msyhbd.ttc",
        r"C:\Windows\Fonts\simhei.ttf",
    ] if Path(p).exists()),
    None,
)


def font(px: int):
    return ImageFont.truetype(FONT, px) if FONT else ImageFont.load_default()


def make_sticker() -> None:
    im = Image.new("RGB", (SIZE, SIZE), (255, 246, 214))
    d = ImageDraw.Draw(im)
    # 脸
    d.ellipse([232, 150, 792, 710], fill=(255, 214, 64), outline=(180, 130, 10), width=6)
    # 眼睛
    d.ellipse([380, 350, 450, 440], fill=(40, 30, 20))
    d.ellipse([574, 350, 644, 440], fill=(40, 30, 20))
    # 腮红
    d.ellipse([330, 470, 420, 520], fill=(255, 150, 130))
    d.ellipse([604, 470, 694, 520], fill=(255, 150, 130))
    # 嘴
    d.arc([420, 470, 604, 610], start=10, end=170, fill=(60, 40, 30), width=10)
    # 大字
    d.text((300, 745), "笑死", font=font(150), fill=(30, 30, 30))
    d.text((760, 800), "2026", font=font(56), fill=(120, 110, 90))
    im.save(OUT / "sticker.png")


def make_cad() -> None:
    im = Image.new("RGB", (SIZE, SIZE), "white")
    d = ImageDraw.Draw(im)
    L = (20, 20, 20)
    # 零件外轮廓（带圆角的阶梯形）
    body = [(180, 300), (700, 300), (700, 420), (840, 420), (840, 640), (700, 640), (700, 720), (180, 720)]
    d.line(body + [body[0]], fill=L, width=4)
    # 中心孔
    d.ellipse([400, 430, 560, 590], outline=L, width=4)
    d.line([(480, 400), (480, 620)], fill=L, width=2)
    d.line([(370, 510), (590, 510)], fill=L, width=2)
    # 虚线中心线
    for y in range(340, 380):
        d.line([(300, y), (620, y + 60)], fill=(90, 90, 90), width=1)
    # 剖面线
    for x in range(700, 840, 14):
        d.line([(x, 420), (x + 200, 640)], fill=(110, 110, 110), width=1)
    # 尺寸线与箭头
    def dim_h(x1, x2, y, label):
        d.line([(x1, y), (x2, y)], fill=L, width=2)
        d.polygon([(x1, y), (x1 + 16, y - 6), (x1 + 16, y + 6)], fill=L)
        d.polygon([(x2, y), (x2 - 16, y - 6), (x2 - 16, y + 6)], fill=L)
        d.text(((x1 + x2) // 2 - 28, y - 40), label, font=font(30), fill=L)

    def dim_v(y1, y2, x, label):
        d.line([(x, y1), (x, y2)], fill=L, width=2)
        d.polygon([(x, y1), (x - 6, y1 + 16), (x + 6, y1 + 16)], fill=L)
        d.polygon([(x, y2), (x - 6, y2 - 16), (x + 6, y2 - 16)], fill=L)
        d.text((x + 14, (y1 + y2) // 2 - 18), label, font=font(30), fill=L)

    dim_h(180, 700, 240, "520")
    dim_v(300, 720, 120, "420")
    d.text((430, 600), "Ø160", font=font(28), fill=L)
    d.text((250, 800), "SECTION A-A   SCALE 1:2", font=font(26), fill=(70, 70, 70))
    # 标题栏
    d.rectangle([600, 850, 960, 960], outline=L, width=3)
    d.line([(600, 905), (960, 905)], fill=L, width=2)
    d.text((615, 860), "BRACKET-01", font=font(26), fill=L)
    d.text((615, 915), "MAT: AL6061", font=font(24), fill=L)
    im.save(OUT / "cad.png")


def make_paper() -> None:
    im = Image.new("RGB", (SIZE, SIZE), "white")
    d = ImageDraw.Draw(im)
    L = (35, 35, 35)

    def box(x1, y1, x2, y2, title, sub, fill="white"):
        d.rounded_rectangle([x1, y1, x2, y2], radius=10, fill=fill, outline=L, width=3)
        d.text((x1 + 18, y1 + 16), title, font=font(30), fill=L)
        if sub:
            d.text((x1 + 18, y1 + 58), sub, font=font(22), fill=(90, 90, 90))

    def arrow(x1, y1, x2, y2):
        d.line([(x1, y1), (x2, y2)], fill=L, width=4)
        d.polygon([(x2, y2), (x2 - 14, y2 - 9), (x2 - 14, y2 + 9)], fill=L)

    box(90, 110, 430, 260, "Input Image", "1024×1024 RGB")
    box(600, 110, 940, 260, "Visual Encoder", "2048 → 1024 tokens")
    box(300, 430, 730, 600, "MoE Decoder", "0.5B activated / token", fill=(255, 250, 235))
    box(300, 720, 730, 870, "SVG Output", "grouped · editable")

    arrow(430, 185, 600, 185)
    arrow(770, 260, 770, 400)
    arrow(770, 400, 730, 400)
    arrow(515, 600, 515, 720)

    d.text((90, 300), "(a) preprocessing", font=font(24), fill=(80, 80, 80))
    d.text((600, 640), "(b) detokenize → XML", font=font(24), fill=(80, 80, 80))
    d.text((90, 930), "Figure 2: End-to-end pipeline. Latency measured on a single RTX 4090.", font=font(26), fill=(70, 70, 70))
    im.save(OUT / "paper.png")


def make_tonal() -> None:
    src = Path(r"C:\Windows\Web\Wallpaper\Windows\img0.jpg")
    if not src.exists():
        print("跳过 tonal：系统壁纸不存在")
        return
    im = Image.open(src).convert("RGB")
    w, h = im.size
    side = min(w, h)
    im = im.crop(((w - side) // 2, (h - side) // 2, (w + side) // 2, (h + side) // 2))
    im.resize((SIZE, SIZE), Image.Resampling.LANCZOS).save(OUT / "tonal.png")


def make_cartoon() -> None:
    """卡通猫：扁平矢量风格，带轮廓线、花纹、尾巴与阴影——最接近真实插画素材。"""
    im = Image.new("RGB", (SIZE, SIZE), (255, 245, 235))
    d = ImageDraw.Draw(im)
    INK = (74, 55, 40)
    BODY = (242, 166, 90)
    CREAM = (255, 236, 210)
    PINK = (240, 150, 160)

    # 背景圆
    d.ellipse([110, 110, 914, 914], fill=(255, 231, 214))
    # 地面阴影
    d.ellipse([250, 830, 774, 900], fill=(232, 205, 186))

    # 尾巴（先画，压在身体下）
    d.arc([690, 560, 960, 830], start=250, end=20, fill=INK, width=46)
    d.arc([690, 560, 960, 830], start=250, end=20, fill=BODY, width=34)
    for i, (x, y) in enumerate([(742, 592), (800, 606), (852, 640)]):
        d.arc([x - 30, y - 26, x + 30, y + 26], start=200, end=340, fill=INK, width=10)

    # 身体
    d.ellipse([318, 520, 706, 862], fill=BODY, outline=INK, width=7)
    # 胸腹浅色
    d.ellipse([408, 610, 616, 848], fill=CREAM)
    # 前爪
    d.ellipse([330, 780, 452, 862], fill=CREAM, outline=INK, width=6)
    d.ellipse([572, 780, 694, 862], fill=CREAM, outline=INK, width=6)

    # 耳朵
    d.polygon([(340, 330), (298, 148), (470, 246)], fill=BODY, outline=INK, width=7)
    d.polygon([(684, 330), (726, 148), (554, 246)], fill=BODY, outline=INK, width=7)
    d.polygon([(358, 302), (332, 196), (438, 258)], fill=PINK)
    d.polygon([(666, 302), (692, 196), (586, 258)], fill=PINK)

    # 头
    d.ellipse([332, 258, 692, 618], fill=BODY, outline=INK, width=7)
    # 额头花纹
    for x in (466, 512, 558):
        d.line([(x, 288), (x, 340)], fill=INK, width=9)
        d.line([(x - 6, 300), (x + 6, 340)], fill=BODY, width=0)

    # 眼睛
    for cx in (438, 586):
        d.ellipse([cx - 46, 396, cx + 46, 500], fill=(255, 255, 255), outline=INK, width=6)
        d.ellipse([cx - 24, 422, cx + 24, 486], fill=(58, 42, 32))
        d.ellipse([cx - 12, 434, cx + 2, 450], fill=(255, 255, 255))

    # 鼻子 + 嘴
    d.polygon([(492, 528), (532, 528), (512, 552)], fill=PINK, outline=INK, width=4)
    d.arc([448, 540, 512, 596], start=0, end=90, fill=INK, width=6)
    d.arc([512, 540, 576, 596], start=90, end=180, fill=INK, width=6)

    # 胡须
    for dy, dx in [(-14, 1), (0, 1), (14, 1)]:
        d.line([(452, 540 + dy), (330, 516 + dy + dx * 6)], fill=INK, width=5)
        d.line([(572, 540 + dy), (694, 516 + dy + dx * 6)], fill=INK, width=5)

    # 围巾
    d.arc([382, 586, 642, 700], start=0, end=180, fill=(96, 160, 190), width=40)
    d.polygon([(430, 646), (470, 760), (520, 646)], fill=(96, 160, 190), outline=INK, width=5)

    im.save(OUT / "cartoon.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    make_tonal()
    make_sticker()
    make_cad()
    make_paper()
    make_cartoon()
    for p in sorted(OUT.glob("*.png")):
        print(p.name, p.stat().st_size)
