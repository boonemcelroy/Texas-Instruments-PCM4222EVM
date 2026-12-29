#!/usr/bin/env python3
"""The PCM4222EVM: one placement table for the artwork (this file) and the 3D parts (scene.py).
Positions were read off TI's product photo of the module; parts and designators follow the bill of
materials and schematics in SBAU124. The converter and the SW1/SW2/SW3 switch blocks are drawn larger
than life, so that the marking can be read and the switches can be used."""
import os
H = os.path.dirname(os.path.abspath(__file__))
K = 1.6                                               # interface pixels per photo pixel
X0, Y0 = 90.5, 38.5                                   # board corner in the photo
W, HT = 468.5 * K, 287 * K
px = lambda x: (x - X0) * K
py = lambda y: (y - Y0) * K
CX, CY, CHIP = px(320), py(187), 68                   # U1
SW1 = dict(ref='SW1', x=px(119.6), y=py(187), dx=14, dy=0, names=['HPFDR', 'HPFDL', 'FS0', 'FS1', 'DF', 'DSDEN', 'PCMEN', 'MODEN', 'DSDMODE', 'NC'])
SW2 = dict(ref='SW2', x=px(98.5), y=py(187), dx=14, dy=0, names=['SUB0', 'SUB1'])
SW3 = dict(ref='SW3', x=px(417), y=py(201) - 36, dx=0, dy=8, names=['FMT0', 'FMT1', 'OWL0', 'OWL1', 'S/M', '/DIT', 'DITCLK1', 'DITCLK0', 'DITFMT', 'DITMONO'])
LIVE = {'HPFDR': 'hpfr', 'HPFDL': 'hpfl', 'DF': 'df', 'DSDEN': 'dsden', 'MODEN': 'moden', 'DSDMODE': 'dsdmode', 'OWL0': 'owl0', 'OWL1': 'owl1'}
P = []                                                # sizes below are in photo pixels too
def add(kind, ref, x, y, w=0, h=0, **k): P.append(dict(kind=kind, ref=ref, x=px(x), y=py(y), w=w * K, h=h * K, **k))

for d, r in ((0, dict(J='J1', U='U4', B='U2', C=('C1', 'C2'), T=('TP3', 'TP1', 'TP2'), n='R7 R8 R11 R12 R15 C7 R16 C8 R21 R22 C62 R5 R6'.split(), b='C32 C31 R24 C30'.split(), s=1)),
             (229.5, dict(J='J2', U='U5', B='U3', C=('C3', 'C4'), T=('TP6', 'TP4', 'TP5'), n='R3 R4 R9 R10 R13 C5 R14 C6 R19 R20 C61 R1 R2'.split(), b='C14 C15 R23 C13'.split(), s=-1))):
    n = r['n']; add('combo', r['J'], 205.5 + d + (d > 0) * 3, 64, 61, 54)
    add('foot', r['C'][0], 180 + d, 110, 24, 24); add('foot', r['C'][1], 231 + d, 110, 24, 24)
    for i, (x, y) in enumerate(((201.5, 99), (210, 99), (201.5, 112), (210, 112))): add('res', n[i], x + d, y, 3, 5.5, quiet=1)
    for i, (x, y) in enumerate(((188, 127), (188, 131.5), (222.5, 127), (222.5, 131.5))): add('res' if i % 2 == 0 else 'film', n[4 + i], x + d, y, 8.5, 3.4, side=-1 if i < 2 else 1)
    add('msop', r['U'], 205.5 + d, 129, 11, 7, pins=4)
    add('resw', n[8], 190.5 + d, 138, 10, 6.4, side=-1); add('resw', n[9], 220.5 + d, 138, 10, 6.4, side=1); add('cap', n[10], 205.5 + d, 138, 6, 3.4, quiet=1)
    add('res', n[11], 192 + d, 146, 7, 3.4, side=-1); add('res', n[12], 219 + d, 146, 7, 3.4, side=1)
    for i, t in enumerate(('VINL+' if d == 0 else 'VINR+', 'AGND', 'VINL-' if d == 0 else 'VINR-')): add('tp', r['T'][i], 194 + 11.8 * i + d, 153.5, 6, 6, legend=t)
    bx = 254.5 if d == 0 else 386; s = r['s']
    add('soic', r['B'], bx, 124, 9.5, 11, pins=4, v=1, side=-s * 1.0)
    for i, (x, y, w, h) in enumerate(((13.5, 119, 3.2, 5.5), (13.5, 128, 3.2, 5.5), (1 * s, 134.5, 6, 3.2), (1 * s, 113.6, 6, 3.2))): add('cap' if i != 2 else 'res', r['b'][i], bx + (x * s if i < 2 else x), y, w, h, side=s if i < 2 else 0)
add('jmp', 'JMP3', 168, 84, 4, 10); add('jmp', 'JMP4', 397, 84, 4, 10)
add('term', 'J3', 300, 55, 35, 19, legend='ANALOG POWER', pinsat=1)
for r, x, s in (('C85', 272.5, 1), ('C86', 302, 1), ('C87', 347.5, -1)): add('ecap', r, x, 92, 15.5, 15.5, face=s)
for r, x in (('C74', 274), ('C75', 303), ('C76', 346)): add('cap', r, x, 103, 6, 3.2, quiet=1)
add('sot', 'U23', 308, 137.5, 20, 15); add('tant', 'C90', 302.5, 118.5, 6, 9); add('res', 'R31', 316, 122, 3.4, 7); add('cap', 'C91', 294, 141, 3.4, 6)
add('res', 'R32', 323.5, 107, 3.2, 6); add('res', 'R33', 329.5, 107, 3.2, 6); add('melf', 'D1', 326.5, 123, 6, 9); add('melf', 'D2', 326.5, 139, 6, 9)
add('jmp', 'JMP6', 344, 125, 10, 10, legend=''); add('jmp', 'JMP1', 344, 139, 10, 4.6)
# around the converter
add('poly', 'C67', 283.5, 192, 10, 8.5); add('pad', 'C68', 284, 176, 11, 7); add('poly', 'C63', 356.5, 192, 10, 8.5); add('pad', 'C69', 356, 176, 11, 7); add('poly', 'C66', 320, 221.5, 10, 8, side=1); add('jmp', 'JMP2', 335, 226, 4.6, 9)
for r, x, y in (('C25', 291.6, 172), ('C24', 291.6, 201), ('C17', 348.6, 172), ('C16', 348.6, 201)): add('cap', r, x, y, 3, 5, quiet=1)
add('cap', 'C18', 310, 218.5, 6, 3.2, quiet=1)
# switches and what hangs on them, lower left
add('rnet', 'RN1', 214, 189, 7, 16, v=1, pins=8); add('rnet', 'RN2', 106, 224, 14, 6, pins=8)
add('soic', 'U6', 148.7, 229, 15, 9, pins=10); add('soic', 'U7', 148, 262, 15, 9, pins=10); add('rnet', 'RN5', 144, 245.5, 7, 6, pins=4, side=-1); add('rnet', 'RN6', 152.6, 245.5, 7, 6, pins=4, side=1)
add('cap', 'C19', 166, 246, 6, 3, side=1); add('sot5', 'U8', 165, 252.6, 6, 6, side=1); add('rnet', 'RN4', 140.5, 278, 7, 6, pins=4, side=-1); add('rnet', 'RN3', 152.6, 278, 7, 6, pins=4, side=1)
add('hdr', 'J4', 139.6, 309.4, 57, 11.4, cols=10, rows=2, legend='MODULATOR OUTPUT PORT', shroud=1, nets='GND GND MOD6 MOD5 MOD4 MOD3 MOD2 MOD1 MCKO WCKO'.split())
add('soic', 'U9', 210.5, 263, 15, 9, pins=10, side=-1); add('rnet', 'RN16', 226.6, 263, 6, 7, v=1, pins=4); add('rnet', 'RN15', 211.5, 279, 7, 6, pins=4, side=-1); add('cap', 'C20', 221.6, 273, 5, 3, quiet=1); add('tp', 'TP7', 228, 285, 7, 7, legend='DGND')
add('hdr', 'J5', 205.8, 311, 28.5, 11.4, cols=5, rows=2, legend='DSD DATA PORT', nets='GND GND DSDR DSDL DSDCLK'.split())
add('jmp', 'JMP5', 246, 232, 10, 10); add('sotv', 'U22', 266, 233.5, 15, 20); add('tant', 'C84', 258, 251, 11, 6); add('tant', 'C83', 275.5, 251, 11, 6)
add('ecap', 'C89', 242, 268, 15.5, 15.5, face=0); add('ecap', 'C88', 266, 268, 15.5, 15.5, face=0); add('cap', 'C70', 244, 282.5, 6, 3.2, quiet=1); add('cap', 'C73', 264.5, 282.5, 6, 3.2, quiet=1)
add('term', 'J12', 254.3, 308, 34, 19, legend='DIGITAL POWER', pinsat=-1)
add('rnet', 'RN8', 302, 239, 7, 5, pins=4, side=-1); add('rnet', 'RN9', 302, 247, 7, 5, pins=4, side=-1); add('soic', 'U10', 305.5, 263, 15, 9, pins=10); add('cap', 'C42', 292, 257, 6, 3, quiet=1); add('soic', 'U21', 291, 278, 7, 9, pins=7, v=1); add('rnet', 'RN10', 308.4, 279, 7, 6, pins=4, side=1)
add('hdr', 'J6', 303.6, 311, 28.5, 11.4, cols=5, rows=2, legend='AUDIO SERIAL PORT', nets='GND DATA BCK LRCK MCKO'.split())
add('soic', 'U11', 325, 249.5, 9.5, 15, pins=10, v=1); add('cap', 'C43', 333, 238.4, 6, 3, quiet=1); add('rnet', 'RN12', 339.8, 247.5, 6, 7, pins=4, v=1); add('sot5', 'U24', 321, 272, 6, 6)
# overflow, format switch, clocks, resets
add('led', 'LED1', 350.5, 211.5, 11, 5.4, side=0); add('led', 'LED2', 376, 211.5, 11, 5.4, side=0)
for r, x, c, q in (('U17', 345, 'C28', 'R25'), ('U18', 370.5, 'C29', 'R26')): add('sot5', r, x, 223, 6, 7, side=-1); add('cap', c, x + 9, 219.6, 6, 3, quiet=1); add('res', q, x + 9, 224.4, 6, 3, quiet=1)
add('rnet', 'RN13', 417, 168, 14, 6, pins=8, side=1)
add('res', 'R27', 433.5, 186, 3.2, 6, quiet=1); add('res', 'R28', 438, 186, 3.2, 6, quiet=1); add('cap', 'C34', 435.7, 194, 7, 3.2, quiet=1); add('soic', 'U15', 451, 192, 11, 11, pins=7); add('soic', 'U16', 468, 192, 11, 11, pins=7); add('sot5', 'U19', 440.4, 209.5, 6, 6); add('cap', 'C35', 433.6, 208.5, 3, 6, quiet=1)
add('xo', 'X1', 457.5, 217, 13, 15.5, legend=''); add('xo', 'X2', 476.8, 217, 12.5, 16, dark=1, legend=''); add('cap', 'C71', 447.6, 220, 3, 6, quiet=1); add('cap', 'C72', 467.2, 220, 3, 6, quiet=1)
add('tact', 'SW4', 501.7, 181.7, 19, 15, side=1, legend='ADC RESET'); add('tact', 'SW5', 501.7, 204, 19, 15, side=1, legend='DIT RESET'); add('res', 'R17', 484.5, 188, 6, 3.2, quiet=1); add('res', 'R18', 484.5, 195, 6, 3.2, quiet=1); add('cap', 'C36', 486, 176, 3, 6, quiet=1)
add('bnc', 'J11', 534, 202.5, 26, 26, legend='EXT CLOCK'); add('sot5', 'U20', 492.4, 222, 6, 6, quiet=1); add('cap', 'C12', 492.4, 229, 7, 3.4); add('res', 'R34', 534, 221.5, 8, 3.4)
add('rnet', 'RN14', 442.5, 248, 6, 15, v=1, pins=8); add('dip4', 'SW6', 462, 250, 14, 13)
# the two AES3 outputs
for d, r in ((0, 'U14 T2 J9 J10 C81 C82 C45 C46 C47 R30 C37'.split()), (109, 'U13 T1 J7 J8 C79 C80 C38 C39 C40 R29 C41'.split())):
    add('xfmr', r[1], 384 + d, 250, 28, 21); add('soic', r[0], 416 + d, 253, 11, 21, pins=14, v=1); add('tant', r[4], 409.5 + d, 235.8, 10, 5.4, quiet=1); add('tant', r[5], 414 + d, 268, 10, 5.4, quiet=1)
    for i in range(3): add('cap', r[6 + i], 401.6 + d, 243 + 6 * i, 5.4, 3, quiet=1)
    add('res', r[9], 373 + d, 267, 3.2, 6); add('cap', r[10], 412 + d, 274, 7, 3, quiet=1)
    n = 2 if d == 0 else 1; add('xlrm', r[2], 364.4 + d, 300, 57, 50, legend=f'AES3 OUTPUT #{n} 110 ohms'); add('rca', r[3], 418.4 + d, 315, 23, 24, legend=f'AES3 OUTPUT #{n} 75 ohms')

def paint():
    from PIL import Image, ImageDraw, ImageFont
    S = 5; F = lambda n: ImageFont.truetype(f'{H}/fonts/ShareTechMono-Regular.ttf', int(n * S))
    mask, cu, tr, silk, tin, hole = (5, 50, 42), (6, 57, 48), (10, 80, 65), (198, 214, 206), (188, 192, 194), (10, 18, 16)
    im = Image.new('RGB', (int(W * S), int(HT * S)), mask); d = ImageDraw.Draw(im); q = lambda *a: [v * S for v in a]
    b = lambda *a: [px(v) if i % 2 == 0 else py(v) for i, v in enumerate(a)]
    d.rounded_rectangle(q(*b(93, 41, 556.5, 158)), 4 * S, fill=cu); d.rounded_rectangle(q(*b(93, 161, 556.5, 323)), 4 * S, fill=(5, 54, 45))
    def track(pts, w=1.1, c=tr): d.line([v * S for v in b(*[v for p in pts for v in p])], fill=c, width=int(w * S), joint='curve')
    def bus(pts, n, pitch, w=1.0):
        """parallel tracks with mitred corners, laid out from one centre line"""
        for i in range(n):
            o = (i - (n - 1) / 2) * pitch; out = []
            for j, (x, y) in enumerate(pts):
                def nrm(a, e): dx, dy = e[0] - a[0], e[1] - a[1]; l = (dx * dx + dy * dy) ** .5; return -dy / l, dx / l
                a = nrm(pts[j - 1], pts[j]) if j else nrm(pts[0], pts[1]); e = nrm(pts[j], pts[j + 1]) if j < len(pts) - 1 else a; k = 1 + a[0] * e[0] + a[1] * e[1]; out.append((x + o * (a[0] + e[0]) / k, y + o * (a[1] + e[1]) / k))
            track(out, w)
    def via(x, y, r=1.5, ring=tin): x, y = px(x), py(y); d.ellipse(q(x - r, y - r, x + r, y + r), fill=ring); d.ellipse(q(x - r * .45, y - r * .45, x + r * .45, y + r * .45), fill=hole)
    # wide analog pairs from the test points to the converter, supply pours, digital buses
    bus([(222, 155), (302, 155), (310, 163)], 2, 4.4, 3.2); bus([(420, 155), (338, 155), (330, 163)], 2, 4.4, 3.2)
    for pts, w in (([(289, 66), (289, 74), (278, 85), (278, 144), (298, 144)], 7), ([(296, 66), (296, 118), (303, 124)], 7), ([(312, 66), (312, 80), (322, 90), (340, 90)], 7), ([(341, 100), (341, 118)], 7), ([(318, 137), (326, 137), (340, 126)], 5), ([(254, 296), (254, 284), (245, 276)], 6), ([(262, 296), (262, 282)], 6), ([(258, 252), (244, 262)], 5), ([(266, 260), (266, 245)], 5)): track(pts, w, (8, 68, 56))
    bus([(294, 191), (212, 191 + 8), (200, 211), (200, 222), (196, 226)], 9, 1.9); bus([(294, 206), (238, 206), (232, 212), (232, 252), (217, 258)], 5, 1.9)
    bus([(346, 196), (384, 196), (390, 190), (404, 190)], 7, 1.9); bus([(330, 214), (330, 230), (326, 236), (326, 241)], 5, 1.8); bus([(311, 214), (311, 228), (303, 236)], 4, 1.8)
    bus([(148, 214), (148, 222)], 8, 1.7); bus([(148, 236), (148, 256)], 8, 1.7); bus([(146, 269), (146, 300)], 10, 5.2); bus([(210, 270), (210, 304)], 4, 3.4); bus([(306, 270), (306, 304)], 4, 3.4); bus([(316, 249), (308, 254)], 4, 1.8); bus([(334, 249), (352, 249), (360, 240), (360, 232), (366, 226), (398, 226), (404, 220)], 5, 1.8)
    bus([(430, 222), (436, 228), (436, 262), (426, 262)], 5, 1.8); bus([(458, 226), (458, 243)], 3, 2.4); bus([(476, 226), (476, 232), (466, 242)], 2, 2.6); bus([(521, 203), (512, 212), (498, 216)], 2, 2.2); bus([(500, 222), (512, 232), (512, 238)], 2, 2.2)
    for o in (0, 109):
        bus([(371 + o, 247), (366 + o, 252), (366 + o, 277)], 2, 5, 2); bus([(394 + o, 264), (402 + o, 272), (402 + o, 294), (414 + o, 306)], 2, 4, 1.6); bus([(397 + o, 250), (406 + o, 250)], 3, 3.4)
    for i in range(9): via(182.5 + i * 1.65, 226 - i * 1.65, 1.0)
    for x, y in ((226, 98), (177, 138), (234.5, 138), (278, 107), (278, 144.5), (320, 151), (333, 148), (293, 115), (288, 208), (351, 183), (256, 244), (278, 243), (237, 259), (261, 259), (252, 282.5), (257.5, 282.5), (407, 138), (463, 138), (171, 232), (171, 270), (254, 144)): via(x, y, 1.9)
    for x, y in ((183, 200), (186, 203), (292, 240), (293, 248), (341, 253), (349, 247), (381, 232), (396, 226), (406, 262), (406, 276), (430, 240), (430, 248), (430, 256), (434, 254), (447, 231), (467, 231), (448, 261), (480, 231), (539, 244), (539, 252), (539, 260), (515, 262), (507, 271), (461, 178), (482, 183), (512, 193), (180, 247), (292, 262), (200, 252), (213, 250), (346, 198), (358, 200), (366, 190), (372, 186), (390, 180)): via(x, y, 1.05)
    def word(x, y, t, n, col=silk, a='mm', rot=0):
        f = F(n); w = int(d.textlength(t, font=f)) + 4; g = Image.new('L', (w, int(n * S * 1.2)), 0); ImageDraw.Draw(g).text((2, 0), t, font=f, fill=255); g = g.rotate(rot, expand=True) if rot else g
        X = x * S - (g.width / 2 if a[0] == 'm' else 0 if a[0] == 'l' else g.width); Y = y * S - (g.height / 2 if a[1] == 'm' else 0 if a[1] == 't' else g.height); d.bitmap((int(X), int(Y)), g, fill=col)
    land = lambda x, y, w, h: d.rectangle(q(x - w / 2, y - h / 2, x + w / 2, y + h / 2), fill=tin)
    for p in P:
        x, y, w, h, k = p['x'], p['y'], p['w'], p['h'], p['kind']; big = k in ('combo', 'xlrm', 'rca', 'bnc', 'term', 'xfmr', 'tact', 'hdr', 'dip4'); ln = int(.7 * S)
        if k in ('res', 'resw', 'cap', 'film', 'poly', 'tant', 'melf', 'pad', 'led'):
            for s in (-1, 1): land(x + s * w * .40, y, w * .34, h * 1.1) if w >= h else land(x, y + s * h * .40, w * 1.1, h * .34)
        if k == 'foot':                                                       # the unfitted film capacitors
            d.rounded_rectangle(q(x - w / 2, y - h * .44, x + w / 2, y + h * .44), 6 * S, outline=silk, width=ln); d.arc(q(x - w * .3, y - h * .54, x + w * .3, y - h * .30), 180, 360, fill=silk, width=ln); d.arc(q(x - w * .3, y + h * .30, x + w * .3, y + h * .54), 0, 180, fill=silk, width=ln)
            for s in (-1, 1): d.rectangle(q(x + s * w * .39 - w * .25, y - h * .17, x + s * w * .39 + w * .25, y + h * .17), fill=cu); land(x + s * w * .39, y, w * .44, h * .22)
        elif k in ('pad', 'poly', 'ecap', 'sot', 'sotv', 'led', 'jmp', 'xlrm', 'rca', 'combo', 'term', 'xo') or p.get('shroud'):
            g = 8 if p.get('shroud') else 2; d.rectangle(q(x - w / 2 - g, y - h / 2 - g, x + w / 2 + g, y + h / 2 + g), outline=silk, width=ln)
        if k == 'tp': d.ellipse(q(x - w * .62, y - w * .62, x + w * .62, y + w * .62), outline=silk, width=ln)
        if p.get('quiet'): continue
        n = 8 if big else 5.4; s = p.get('side')
        if k == 'hdr': word(x - w / 2 - (10 if p.get('shroud') else 3), y - h / 2 - 1, p['ref'], 7, a='rb')
        elif k == 'term': word(x - w / 2 - 4, y - h / 2 + 4, p['ref'], 7, a='rm')
        elif k == 'combo': word(x - w / 2 - 6, y - h / 2 + 24, p['ref'], 8, rot=90)
        elif k == 'xlrm': word(x - w / 2 + 3, y - h / 2 + 7, p['ref'], 8, a='lm')
        elif k == 'rca': word(x + w / 2 - 3, y - h / 2 - 7, p['ref'], 7, a='rm')
        elif k == 'bnc': word(x, y - h / 2 - 19, p['ref'], 8)
        elif k == 'tp': word(x, y + 9.5, p['ref'], 4.6)
        elif s in (-1, 1): word(x + s * (w / 2 + 3), y, p['ref'], n, a='rm' if s < 0 else 'lm')
        else: word(x, y - h / 2 - (8.5 if p.get('pins') and not p.get('v') and h > 8 else 5.6), p['ref'], n)
        t = p.get('legend')
        if not t: continue
        if k == 'tp': word(x, y + 14.4, t, 4.4)
        elif k == 'hdr':
            word(x + (6 if p.get('shroud') else 0), y + h / 2 + (13.5 if p.get('shroud') else 6.5), t, 5.8); pi = w / p['cols']
            for i, m in enumerate(p['nets']): word(x - w / 2 + pi * (i + .5), y - h / 2 - (11 if p.get('shroud') else 4), m, 5, a='mb', rot=90)
        elif k == 'term':
            up = p['pinsat'] < 0; word(x, y + (h / 2 + 6.5 if up else -h / 2 - 7), t, 6)
            for i, m in enumerate(('+5V', '-5V', 'GND', 'EXT') if not up else ('EXT', 'DGND', 'DGND', '+4V')): word(x + (i - 1.5) * w / 4, y + (-h / 2 - 4 if up else h / 2 + 4), m, 5, a='mb' if up else 'mt', rot=90)
        elif k in ('xlrm', 'rca'): word(x + (-w / 2 - 6 if k == 'xlrm' else w / 2 + 6), y + (0 if k == 'xlrm' else -18), t, 5, rot=90)
        elif k == 'bnc': word(x, y - h / 2 - 9, t, 7)
        elif k == 'tact': word(x, y + h / 2 + 4.5, t, 5)
    word(px(243), py(66), 'J1 LEFT CH ANALOG IN', 5, rot=90); word(px(475.5), py(66), 'J2 RIGHT CH ANALOG IN', 5, rot=90)
    for sw in (SW1, SW2):
        n = len(sw['names'])
        for i, t in enumerate(sw['names']): word(sw['x'] + sw['dx'] * i, sw['y'] + 20, t, 7.2, a='mt', rot=90)
        word(sw['x'] + (n - 1) * sw['dx'] / 2, sw['y'] - 23, sw['ref'], 7)
    word(px(206.8), SW1['y'] - 9, 'HI', 5.4); word(px(206.8), SW1['y'] + 9, 'LO', 5.4)
    for i, t in enumerate(SW3['names']): word(SW3['x'] - 20, SW3['y'] + SW3['dy'] * i, t, 6.2, a='rm')
    word(SW3['x'] - 9, SW3['y'] - 9, 'HI', 5); word(SW3['x'] + 10, SW3['y'] - 9, 'LO', 5); word(SW3['x'], SW3['y'] + 84, 'SW3', 6)
    d.ellipse(q(CX - 45, CY - 45, CX - 41, CY - 41), fill=silk); word(CX + 47, CY - 43, 'U1', 6)
    word(px(481.5), py(68), 'TEXAS INSTRUMENTS', 7.5, a='lm'); word(px(481.5), py(76.5), 'PCM4222EVM', 19, a='lm')
    for i, t in enumerate(('PCA : 6469500', 'PWB : 6469498', 'BOM : 6469497')): word(px(481.5), py(84.5 + 5.6 * i), t, 8, a='lm')
    im.save(f'{H}/pcb.png')
if __name__ == '__main__':
    paint()
