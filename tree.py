# 살아있는 트리 썸네일: 구독자 1명 = 전구 1개, 댓글 단 사람 닉네임 = 장식.
# ops_robots.py 가 불러서 쓰고, 맥에서는 `python3 tree.py 85 이름1 이름2 ...` 로 미리보기(out.png).
import io, math, os, random, sys, urllib.request
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1280, 720
SLOTS = 200          # 전구 자리. 200명이면 꼭대기 별까지 켜짐
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_URL = "https://github.com/google/fonts/raw/main/ofl/notosanskr/NotoSansKR%5Bwght%5D.ttf"
FONT_CACHE = os.path.join(HERE, "state", "NotoSansKR.ttf")
MAC_FONT = "/System/Library/Fonts/AppleSDGothicNeo.ttc"
COLORS = ["#FFD84D", "#FF5A5A", "#5AD1FF", "#7CFF7A", "#FF9DF0", "#FFFFFF"]


def font(size):
    if os.path.exists(MAC_FONT):
        return ImageFont.truetype(MAC_FONT, size, index=8)
    if not os.path.exists(FONT_CACHE):
        os.makedirs(os.path.dirname(FONT_CACHE), exist_ok=True)
        urllib.request.urlretrieve(FONT_URL, FONT_CACHE)
    f = ImageFont.truetype(FONT_CACHE, size)
    try:
        f.set_variation_by_axes([900])
    except Exception:
        pass
    return f


# 트리 모양(왼쪽 영역): 꼭대기 (TX, TOP), 바닥 폭 BASE
TX, TOP, BOT, BASE = 400, 110, 600, 560


def slots():
    pts, rows = [], 14
    for r in range(rows):
        t = (r + 0.7) / rows
        y = TOP + 40 + t * (BOT - TOP - 60)
        half = (BASE / 2) * (y - TOP) / (BOT - TOP)
        n = max(3, round(4 + t * 22))
        for i in range(n):
            u = (i + 0.5) / n
            x = TX - half + 26 + u * (2 * half - 52)
            pts.append((x, y + 10 * math.sin(u * math.pi * 2 + r)))
    rnd = random.Random(1225)
    pts = pts[:SLOTS] if len(pts) >= SLOTS else pts
    while len(pts) < SLOTS:
        pts.append(pts[len(pts) % 50])
    order = list(range(len(pts))); rnd.shuffle(order)
    return [pts[i] for i in order]


def clean(name):
    name = "".join(ch for ch in name if ch.isprintable()).strip().lstrip("@")
    low = name.lower()
    if not name or "http" in low or "www" in low or ".com" in low:
        return None
    return name[:8]


def render(subs, names=(), headline=None):
    img = Image.new("RGB", (W, H), "#0B1530")
    d = ImageDraw.Draw(img)
    for y in range(H):   # 밤하늘 그라데이션
        c = int(11 + 18 * y / H)
        d.line([(0, y), (W, y)], fill=(c // 2, c, 48 + c))
    rnd = random.Random(7)
    for _ in range(90):
        x, y = rnd.randrange(W), rnd.randrange(H)
        d.ellipse([x, y, x + 3, y + 3], fill="#DDE6FF")
    # 나무
    for k in range(4):
        y0 = TOP + k * (BOT - TOP) / 4 - 10
        y1 = TOP + (k + 1) * (BOT - TOP) / 4 + 30
        h0 = (BASE / 2) * max(0.08, (y0 - TOP) / (BOT - TOP))
        h1 = (BASE / 2) * (y1 - TOP) / (BOT - TOP)
        d.polygon([(TX - h0 * 0.6, y0), (TX + h0 * 0.6, y0), (TX + h1, y1), (TX - h1, y1)], fill=("#1F7A3A", "#1B6E34", "#18632F", "#14572A")[k])
    d.rectangle([TX - 40, BOT + 20, TX + 40, BOT + 90], fill="#6B3E1E")
    lit = max(0, min(SLOTS, subs))
    P = slots()
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(glow)
    for i, (x, y) in enumerate(P):
        if i < lit:
            col = COLORS[i % len(COLORS)]
            g.ellipse([x - 16, y - 16, x + 16, y + 16], fill=col + "88")
            d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=col)
        else:
            d.ellipse([x - 6, y - 6, x + 6, y + 6], fill="#33415C")
    img.paste(glow.filter(ImageFilter.GaussianBlur(9)), (0, 0), glow.filter(ImageFilter.GaussianBlur(9)))
    d = ImageDraw.Draw(img)
    for i, (x, y) in enumerate(P[:lit]):
        d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=COLORS[i % len(COLORS)])
    # 꼭대기 별 (200명이면 켜짐)
    star = [(TX + (34 if j % 2 == 0 else 14) * math.cos(-math.pi / 2 + j * math.pi / 5), TOP - 10 + (34 if j % 2 == 0 else 14) * math.sin(-math.pi / 2 + j * math.pi / 5)) for j in range(10)]
    d.polygon(star, fill="#FFE14D" if lit >= SLOTS else "#4A536B")
    # 닉네임 장식
    tags = [n for n in (clean(x) for x in names) if n][:8]
    spots = [(250, 330), (540, 300), (300, 450), (560, 420), (220, 560), (420, 520), (600, 560), (400, 250)]
    f = font(26)
    for (x, y), n in zip(spots, tags):
        w = d.textlength(n, font=f)
        d.line([(x, y - 26), (x, y - 12)], fill="#E8D7A0", width=3)
        d.rounded_rectangle([x - w / 2 - 14, y - 12, x + w / 2 + 14, y + 26], 10, fill="#C8352E", outline="#FFE7A0", width=3)
        d.text((x, y + 7), n, font=f, fill="white", anchor="mm")
    # 오른쪽 글자
    def t(xy, s, size, fill, stroke=8):
        d.text(xy, s, font=font(size), fill=fill, stroke_width=stroke, stroke_fill="#0B1530")
    t((760, 120), headline or "구독자 1명 =", 70, "white")
    t((760, 205), "전구 1개", 110, "#FFD84D", 10)
    t((760, 370), f"{lit}개 켜짐", 104, "white", 10)
    t((760, 515), f"{SLOTS}개면 별이 켜져요 ⭐".replace(" ⭐", ""), 44, "#BFC9E6", 6)
    t((760, 580), "로봇이 몇 시간마다 다시 그려요", 36, "#8E9BC2", 5)
    return img


def png(subs, names=(), headline=None):
    buf = io.BytesIO(); render(subs, names, headline).save(buf, "PNG"); return buf.getvalue()


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 85
    render(n, sys.argv[2:]).save(os.path.join(HERE, "out.png"))
    print("out.png")
