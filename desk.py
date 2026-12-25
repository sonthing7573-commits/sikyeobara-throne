# 살아있는 '클로드 책상' 썸네일: 구독자 5명마다 도구 하나. 그 도구가 다음 사용법 영상의 주제.
# ops_robots.py 가 불러서 쓰고, 맥에서는 `python3 desk.py 111` 로 미리보기(out-desk.png).
import io, os, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import tree

S = 3
START, STEP = 110, 5
TOOLS = ["계산기", "메일함", "달력", "파일 폴더", "메모지", "책", "전등", "시계"]
INK, YEL, BG = "#1A1A1A", "#FFD633", "#F4EBDD"


def font(size):
    return ImageFont.truetype(tree.MAC_FONT, size, index=6) if os.path.exists(tree.MAC_FONT) else tree.font(size)


def count(subs):
    return max(1, min(len(TOOLS), (subs - START) // STEP + 1))


def next_at(subs):
    n = count(subs)
    return START + STEP * n if n < len(TOOLS) else None


def tool(i, size=200):
    """200x200 칸, 바닥선 y=190 에 놓인 도구"""
    im = Image.new("RGBA", (200 * S, 200 * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    def b(x0, y0, x1, y1): return [x0 * S, y0 * S, x1 * S, y1 * S]
    def rr(x0, y0, x1, y1, r, fill, w=5): d.rounded_rectangle(b(x0, y0, x1, y1), r * S, fill=fill, outline=INK, width=w * S)
    def ln(pts, fill=INK, w=5): d.line([(x * S, y * S) for x, y in pts], fill=fill, width=w * S, joint="curve")
    def pg(pts, fill):
        d.polygon([(x * S, y * S) for x, y in pts], fill=fill); ln(pts + [pts[0], pts[1]])
    if i == 0:
        rr(45, 20, 155, 190, 14, "#3D4B5C"); rr(59, 35, 141, 72, 6, "#CFE8C9", 4)
        d.text((134 * S, 54 * S), "0", font=font(28 * S), fill=INK, anchor="rm")
        for r in range(4):
            for c in range(3): rr(60 + c * 28, 84 + r * 25, 82 + c * 28, 103 + r * 25, 4, YEL if c == 2 and r == 3 else "white", 3)
    elif i == 1:
        rr(90, 120, 110, 190, 2, "#8A6A4A"); rr(30, 45, 170, 128, 34, "#D9503F"); rr(46, 78, 120, 90, 4, INK, 1)
        rr(146, 20, 153, 62, 2, YEL, 3); pg([(153, 20), (180, 20), (180, 40), (153, 40)], YEL)
        pg([(56, 60), (112, 60), (112, 84), (56, 84)], "white"); ln([(56, 60), (84, 76), (112, 60)], w=3)
    elif i == 2:
        rr(30, 38, 170, 190, 12, "white"); d.rounded_rectangle(b(33, 41, 167, 78), 9 * S, fill="#D9503F"); ln([(32, 79), (168, 79)], w=4)
        for x in (65, 135): rr(x - 5, 22, x + 5, 54, 5, "#BBBBBB", 3)
        for r in range(3):
            for c in range(4):
                k = r == 1 and c == 2; d.rectangle(b(48 + c * 28, 94 + r * 30, 66 + c * 28, 112 + r * 30), fill=YEL if k else "#DDD6C8", outline=INK if k else None, width=3 * S)
    elif i == 3:
        pg([(22, 60), (78, 60), (94, 80), (178, 80), (178, 190), (22, 190)], "#E0A92B"); pg([(48, 44), (150, 44), (150, 110), (48, 110)], "white")
        for y in (60, 74): ln([(62, y), (134, y)], "#999999", 4)
        rr(22, 94, 178, 190, 8, YEL)
    elif i == 4:
        pg([(40, 60), (160, 50), (168, 180), (48, 190)], "#FF9FB0"); pg([(34, 66), (150, 66), (150, 164), (124, 190), (34, 190)], "#FFF08A"); pg([(150, 164), (124, 164), (124, 190)], "#D8C75A")
        for y in (92, 114, 136): ln([(52, y), (132 if y < 130 else 100, y)], w=4)
    elif i == 5:
        for x, w, h, c in ((26, 36, 150, "#3E7CB1"), (62, 30, 128, "#D9503F"), (92, 42, 160, "#4B8B5A"), (134, 34, 138, YEL)):
            rr(x, 190 - h, x + w, 190, 4, c); ln([(x + 8, 210 - h), (x + w - 8, 210 - h)], "white", 4)
    elif i == 6:
        rr(48, 176, 128, 190, 6, "#3D4B5C"); ln([(88, 176), (62, 108), (120, 56)], w=9)
        d.polygon([(x * S, y * S) for x, y in [(104, 96), (186, 96), (200, 190), (118, 190)]], fill="#FFE98866"); pg([(112, 36), (142, 28), (188, 92), (98, 100)], YEL)
    else:
        d.ellipse(b(28, 38, 172, 182), fill="white", outline=INK, width=9 * S); ln([(100, 66), (100, 112), (132, 128)], w=8)
        for x in (56, 144): ln([(x, 172), (x + (-12 if x < 100 else 12), 190)], w=8)
        for x, y in ((100, 54), (100, 166), (44, 110), (156, 110)): d.ellipse(b(x - 4, y - 4, x + 4, y + 4), fill=INK)
    return im.resize((size, size), Image.LANCZOS)


def scene(n, w=640, highlight=None):
    """선반 4칸 + 책상 4칸. 아직 없는 자리는 흐린 그림자. 비율 640:600"""
    k = w / 640; h = round(600 * k); im = Image.new("RGB", (w, h), BG); d = ImageDraw.Draw(im); R = lambda *a: [round(x * k) for x in a]
    d.rectangle(R(20, 262, 620, 282), fill="#B9834F", outline=INK, width=round(4 * k))
    d.rectangle(R(0, 540, 640, 600), fill="#C98F58"); d.line(R(0, 540, 640, 540), fill=INK, width=round(6 * k))
    sz = round(150 * k)
    for i in range(len(TOOLS)):
        x, base = 22 + (i % 4) * 149, 541 if i < 4 else 263    # 책상부터 채움
        t = tool(i, sz); pos = (round(x * k), round((base - 143) * k)); a = t.getchannel("A")
        if i < n:
            sh = Image.new("RGBA", t.size, (0, 0, 0, 0)); sh.putalpha(a.point(lambda v: v // 4)); im.paste(sh, (pos[0] + round(7 * k), pos[1]), sh)
            if highlight == i:
                g = Image.new("L", (w, h), 0); g.paste(a, pos); g = g.filter(ImageFilter.GaussianBlur(16 * k)).point(lambda v: min(255, v * 2)); im.paste(Image.new("RGB", (w, h), YEL), (0, 0), g)
            im.paste(t, pos, t)
        else:
            im.paste(Image.new("RGB", t.size, "#DCCFBB"), pos, a)
    return im


def render(subs, topic=None):
    """쇼츠 썸네일(세로 1080x1920). 위 글자, 가운데 책상, 아래 구독자 수. topic 이 있으면 그 편의 주제를 위에 적는다"""
    n = count(subs); img = Image.new("RGB", (1080, 1920), INK); d = ImageDraw.Draw(img)
    d.rectangle([0, 548, 1080, 560], fill=YEL); img.paste(scene(n, 1080, TOOLS.index(topic) if topic in TOOLS[:n] else n - 1), (0, 560)); d.rectangle([0, 1572, 1080, 1584], fill=YEL)
    def t(y, s, size, fill):
        while size > 30 and d.textlength(s, font=font(size)) > 980: size -= 4
        d.text((540, y), s, font=font(size), fill=fill, anchor="mm")
    t(170, "클로드 사용법", 100, YEL); t(300, "오늘의 도구" if topic else "새로 생긴 도구", 60, "white"); t(430, topic or TOOLS[n - 1], 150, "white")
    t(1665, f"구독자 {subs:,}명", 90, "white"); nx = next_at(subs)
    t(1785, f"{nx}명이면 {TOOLS[n]}" if nx else "책상이 다 찼어요", 80, YEL); t(1870, "로봇이 다시 그려요", 38, "#AAAAAA")
    return img


def png(subs, topic=None):
    buf = io.BytesIO(); render(subs, topic).save(buf, "PNG"); return buf.getvalue()


if __name__ == "__main__":
    render(int(sys.argv[1]) if len(sys.argv) > 1 else 111, sys.argv[3] if len(sys.argv) > 3 else None).save(sys.argv[2] if len(sys.argv) > 2 else "out-desk.png")
