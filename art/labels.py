#!/usr/bin/env python3
"""Factory chip marking, and the paper, brand marks of the Havana box."""
import math, os, random
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageFilter
H = os.path.dirname(os.path.abspath(__file__)); os.makedirs(f'{H}/lab', exist_ok=True)
F = lambda n, s: ImageFont.truetype(f'{H}/fonts/{n}', int(s))
GOLD, RED, GREEN, CREAM, INK = (196, 150, 58), (142, 22, 24), (22, 74, 48), (232, 214, 172), (44, 26, 16)

def chip():
    """Laser marking on a moulded TQFP: part marking from TI's packaging table, then maker, lot trace code and finish."""
    random.seed(5); n = 1200; im = Image.new('RGB', (n, n), (24, 24, 26)); px = Image.effect_noise((n, n), 16).convert('L'); im = ImageChops.add(im, Image.merge('RGB', (px,) * 3), 1, -124)
    m = Image.new('L', (n, n), 0); d = ImageDraw.Draw(m)
    def line(t, y, s, sx=.80):
        g = F('LiberationSans-Regular.ttf', s); w = int(g.getlength(t)) + 8; q = Image.new('L', (w, int(s * 1.25)), 0); ImageDraw.Draw(q).text((2, 0), t, font=g, fill=255); q = q.resize((int(w * sx), q.height)); m.paste(q, (250, y), q)
    line('PCM4222', 330, 210); line('TI   71K', 560, 168); line('A87N   G4', 760, 168)
    m = m.filter(ImageFilter.GaussianBlur(1.4)); grain = Image.effect_noise((n, n), 60).convert('L').point(lambda v: 175 + v // 4); m = ImageChops.multiply(m, grain)
    im.paste((158, 158, 154), (0, 0), m); im.save(f'{H}/lab/chip.png')

def torn(im, edge=26, step=7, sides='lrtb', seed=0):
    random.seed(seed); w, h = im.size; a = Image.new('L', (w, h), 255); d = ImageDraw.Draw(a)
    def prof(n):
        v, o = edge / 2, []
        for _ in range(0, n + step, step): v = min(edge, max(0, v + random.uniform(-edge / 3, edge / 3))); o.append(v)
        return o
    for s in sides:
        n = h if s in 'lr' else w; q = prof(n); pts = [(i * step, v) for i, v in enumerate(q)]; pts = [(0, -5)] + pts + [(n + step, -5)]
        d.polygon([{'l': (v, t), 'r': (w - v, t), 't': (t, v), 'b': (t, h - v)}[s] for t, v in pts], fill=0)
    r = im.convert('RGBA'); rim = a.filter(ImageFilter.MinFilter(9)); r.paste((236, 226, 204, 255), (0, 0), ImageChops.subtract(a, rim)); r.putalpha(a); return r
def age(im, k=.5):
    w, h = im.size; n = Image.effect_noise((w // 24 + 2, h // 24 + 2), 90).resize((w, h), Image.BICUBIC).point(lambda v: 150 + v * 105 // 255); return Image.blend(im, ImageChops.multiply(im, Image.merge('RGB', (n, n.point(lambda v: int(v * .93)), n.point(lambda v: int(v * .80))))), k)
def arc_text(im, t, cx, cy, r, a0, a1, font, fill, flip=False):
    for i, c in enumerate(t):
        a = a0 + (a1 - a0) * (i + .5) / len(t); s = font.size * 2; g = Image.new('L', (s, s), 0); ImageDraw.Draw(g).text((s / 2, s / 2), c, font=font, fill=255, anchor='mm'); g = g.rotate(-(a + 90) + (180 if flip else 0), resample=Image.BICUBIC)
        im.paste(fill, (int(cx + r * math.cos(math.radians(a)) - s / 2), int(cy + r * math.sin(math.radians(a)) - s / 2)), g)

def paper():
    w, h = 1500, 600; im = Image.new('RGB', (w, h), CREAM); d = ImageDraw.Draw(im)          # the box label
    for i, c in enumerate((GOLD, RED, GOLD, GREEN)): d.rectangle((16 + 14 * i, 16 + 14 * i, w - 17 - 14 * i, h - 17 - 14 * i), outline=c, width=12 if i != 1 else 14)
    d.rectangle((74, 74, w - 75, h - 75), fill=(238, 200, 120)); 
    for i in range(36):
        a = math.radians(180 + i * 5.1); d.line((w / 2, 440, w / 2 + 1200 * math.cos(a), 440 + 1200 * math.sin(a)), fill=(246, 222, 158), width=26)
    d.rectangle((74, 420, w - 75, h - 75), fill=(52, 104, 118)); d.ellipse((w / 2 - 90, 330, w / 2 + 90, 510), fill=(214, 92, 40)); d.rectangle((74, 440, w - 75, h - 75), fill=(40, 92, 108))
    for x, s in ((190, 1), (300, .8), (w - 190, 1), (w - 310, .85)):
        d.line((x, 470, x + 14 * s, 470 - 210 * s), fill=(74, 48, 26), width=int(16 * s))
        for k in range(7): a = math.radians(-170 + 27 * k); X, Y = x + 14 * s, 470 - 210 * s; d.line((X, Y, X + 60 * s * math.cos(a), Y + 46 * s * math.sin(a) - 10, X + 112 * s * math.cos(a), Y + 80 * s * math.sin(a) + 26), fill=GREEN, width=int(13 * s), joint='curve')
    d.rectangle((74, 462, w - 75, h - 75), fill=RED); d.text((w / 2, 215), 'La 4222', font=F('Limelight-Regular.ttf', 210), fill=INK, anchor='mm', stroke_width=5, stroke_fill=(250, 232, 180)); d.text((w / 2, 494), 'HABANA · CUBA', font=F('PlayfairDisplaySC-Bold.ttf', 62), fill=(248, 220, 150), anchor='mm')
    d = ImageDraw.Draw(im); torn(age(im, .8), 44, 9, 'rb', 3).save(f'{H}/lab/label.png')
    w, h = 3000, 120; im = Image.new('RGB', (w, h), CREAM); d = ImageDraw.Draw(im)           # edging strip
    d.rectangle((0, 8, w, 20), fill=GOLD); d.rectangle((0, 100, w, 112), fill=GOLD); d.rectangle((0, 24, w, 96), fill=GREEN)
    for x in range(0, w, 500):
        d.text((x + 170, 60), 'HABANA', font=F('PlayfairDisplaySC-Bold.ttf', 56), fill=(240, 212, 140), anchor='mm'); d.ellipse((x + 312, 32, x + 368, 88), fill=RED, outline=GOLD, width=6); d.text((x + 430, 60), 'CUBA', font=F('PlayfairDisplaySC-Bold.ttf', 44), fill=(240, 212, 140), anchor='mm')
    im = age(im, .8)
    for i in range(3): torn(im.crop((i * 700, 0, i * 700 + 1500, h)), 34, 8, 'lrtb', 20 + i).save(f'{H}/lab/edge{i}.png')

def burn(im, seed):
    """hot iron: uneven pressure, scorched halo"""
    random.seed(seed); w, h = im.size; n = Image.effect_noise((w // 14 + 2, h // 14 + 2), 120).resize((w, h), Image.BICUBIC).point(lambda v: min(255, 130 + v)); a = ImageChops.multiply(im, n); return ImageChops.lighter(a, im.filter(ImageFilter.GaussianBlur(9)).point(lambda v: int(v * .42)))
def brands():
    im = Image.new('L', (1380, 420), 0); d = ImageDraw.Draw(im); d.text((690, 170), 'PURE 2', font=F('StardosStencil-Bold.ttf', 250), fill=255, anchor='mm'); d.text((690, 345), 'LINEAR SUPPLY', font=F('StardosStencil-Bold.ttf', 88), fill=255, anchor='mm'); im.save(f'{H}/lab/pure2.png')
    im = Image.new('L', (2400, 560), 0); d = ImageDraw.Draw(im); d.text((1200, 230), 'THE 4222', font=F('Rye-Regular.ttf', 440), fill=255, anchor='mm'); d.text((1200, 500), 'HABANA  ·  CUBA', font=F('PlayfairDisplaySC-Bold.ttf', 104), fill=255, anchor='mm'); burn(im, 1).save(f'{H}/lab/title.png')
    im = Image.new('L', (900, 900), 0); d = ImageDraw.Draw(im)
    for r, w in ((430, 14), (300, 8)): d.ellipse((450 - r, 450 - r, 450 + r, 450 + r), outline=255, width=w)
    f = F('StardosStencil-Bold.ttf', 92); arc_text(im, 'HECHO EN CUBA', 450, 450, 364, -165, -15, f, 255); arc_text(im, 'TOTALMENTE A MANO', 450, 450, 364, 172, 8, F('StardosStencil-Bold.ttf', 78), 255, True)
    d.text((450, 400), '25', font=F('StardosStencil-Bold.ttf', 230), fill=255, anchor='mm'); d.text((450, 560), 'TABACOS', font=F('StardosStencil-Bold.ttf', 104), fill=255, anchor='mm'); burn(im, 2).save(f'{H}/lab/stamp.png')
if __name__ == '__main__':
    chip(); paper(); brands()
