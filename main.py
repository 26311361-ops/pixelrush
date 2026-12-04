import os
import sys
import json
import math
import array
import random
import time
import threading
import gc as _gc
import faulthandler
import pygame

EN_ANDROID = ("ANDROID_ARGUMENT" in os.environ) or ("ANDROID_PRIVATE" in os.environ)

INVERTIR_X = False
INVERTIR_Y = False
ZONA_MUERTA = 0.18
AUTO_ACELERAR = False
_BASE_DIR = os.environ.get("ANDROID_PRIVATE") or os.path.dirname(os.path.abspath(__file__))
ARCHIVO_RECORDS = os.path.join(_BASE_DIR, "records.json")
ARCHIVO_LOG = os.path.join(_BASE_DIR, "pixelrush_log.txt")
try:
    _flog = open(ARCHIVO_LOG, "a")
    faulthandler.enable(file=_flog)
except Exception:
    pass

NUM_AUTOS = 10
W, H = 640, 360
HORIZON = 132
FPS = 30 if EN_ANDROID else 60
MAX_PISTAS_CACHE = 1 if EN_ANDROID else 3
MAX_SPRITES_CACHE = 600 if EN_ANDROID else 4000

SEG_LEN = 200
ROAD_W = 1300
CAM_H = 1000
CAM_DEPTH = 1.0 / math.tan(math.radians(50))
PLAYER_Z = CAM_H * CAM_DEPTH
DRAW_DIST = 210

MAX_SPEED = 8800.0
ACCEL = MAX_SPEED / 4.2
FRENO = MAX_SPEED * 1.15
DECEL = MAX_SPEED / 5.5
FUERA_DECEL = MAX_SPEED / 2.2
FUERA_LIM = MAX_SPEED * 0.34
CENTRIF = 0.19
ATAJO_BONUS = 0.65
PW = 0.25
CAR_WN = 0.27

PINK = (240, 46, 150)
CYAN = (40, 236, 208)
WHITE = (255, 255, 255)
DK = (20, 10, 40)
NAVY = (24, 30, 72)
NAVY2 = (84, 96, 190)
YELLOW = (255, 220, 60)
ORANGE = (255, 150, 30)
RED = (240, 50, 50)
GREEN = (70, 220, 90)
GOLD = (255, 206, 64)
SILVER = (196, 204, 220)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


def fmt_t(t):
    if t is None:
        return "--:--:--"
    t = max(0.0, t)
    return "%02d:%02d:%02d" % (int(t // 60), int(t % 60), int((t * 100) % 100))


def ordinal(n):
    return "%d%s" % (n, "TH" if 10 <= n % 100 <= 20 else {1: "ST", 2: "ND", 3: "RD"}.get(n % 10, "TH"))


def cargar_records():
    if os.path.exists(ARCHIVO_RECORDS):
        try:
            with open(ARCHIVO_RECORDS, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def guardar_nombre_piloto(nombre):
    recs = cargar_records()
    recs["_piloto"] = nombre.strip() or "PILOTO"
    try:
        with open(ARCHIVO_RECORDS, "w", encoding="utf-8") as f:
            json.dump(recs, f, indent=2)
    except Exception:
        pass


def cargar_nombre_piloto():
    return cargar_records().get("_piloto", "")


def guardar_record(mapa_key, tiempo, piloto="PILOTO"):
    if tiempo is None:
        return False
    recs = cargar_records()
    prev = recs.get(mapa_key)
    if prev is None or tiempo < prev:
        recs[mapa_key] = round(tiempo, 3)
        recs["_rec_piloto_" + mapa_key] = piloto
        try:
            with open(ARCHIVO_RECORDS, "w", encoding="utf-8") as f:
                json.dump(recs, f, indent=2)
        except Exception:
            pass
        return True
    return False


def guardar_trofeo(copa_key, lugar):
    recs = cargar_records()
    trofeos = recs.get("_trofeos", {})
    prev = trofeos.get(copa_key)
    if prev is None or lugar < prev:
        trofeos[copa_key] = lugar
        recs["_trofeos"] = trofeos
        try:
            with open(ARCHIVO_RECORDS, "w", encoding="utf-8") as f:
                json.dump(recs, f, indent=2)
        except Exception:
            pass


FONT = {
    '0': ["###", "#.#", "#.#", "#.#", "###"], '1': [".#.", "##.", ".#.", ".#.", "###"],
    '2': ["###", "..#", "###", "#..", "###"], '3': ["###", "..#", "###", "..#", "###"],
    '4': ["#.#", "#.#", "###", "..#", "..#"], '5': ["###", "#..", "###", "..#", "###"],
    '6': ["###", "#..", "###", "#.#", "###"], '7': ["###", "..#", "..#", "..#", "..#"],
    '8': ["###", "#.#", "###", "#.#", "###"], '9': ["###", "#.#", "###", "..#", "###"],
    'A': [".#.", "#.#", "###", "#.#", "#.#"], 'B': ["##.", "#.#", "##.", "#.#", "##."],
    'C': [".##", "#..", "#..", "#..", ".##"], 'D': ["##.", "#.#", "#.#", "#.#", "##."],
    'E': ["###", "#..", "##.", "#..", "###"], 'F': ["###", "#..", "##.", "#..", "#.."],
    'G': [".##", "#..", "#.#", "#.#", ".##"], 'H': ["#.#", "#.#", "###", "#.#", "#.#"],
    'I': ["###", ".#.", ".#.", ".#.", "###"], 'J': ["..#", "..#", "..#", "#.#", ".#."],
    'K': ["#.#", "#.#", "##.", "#.#", "#.#"], 'L': ["#..", "#..", "#..", "#..", "###"],
    'M': ["#.#", "###", "###", "#.#", "#.#"], 'N': ["##.", "#.#", "#.#", "#.#", "#.#"],
    'O': [".#.", "#.#", "#.#", "#.#", ".#."], 'P': ["##.", "#.#", "##.", "#..", "#.."],
    'Q': [".#.", "#.#", "#.#", "##.", ".##"], 'R': ["##.", "#.#", "##.", "#.#", "#.#"],
    'S': [".##", "#..", ".#.", "..#", "##."], 'T': ["###", ".#.", ".#.", ".#.", ".#."],
    'U': ["#.#", "#.#", "#.#", "#.#", "###"], 'V': ["#.#", "#.#", "#.#", "#.#", ".#."],
    'W': ["#.#", "#.#", "###", "###", "#.#"], 'X': ["#.#", "#.#", ".#.", "#.#", "#.#"],
    'Y': ["#.#", "#.#", ".#.", ".#.", ".#."], 'Z': ["###", "..#", ".#.", "#..", "###"],
    ':': ["...", ".#.", "...", ".#.", "..."], '.': ["...", "...", "...", "...", ".#."],
    '/': ["..#", "..#", ".#.", "#..", "#.."], '-': ["...", "...", "###", "...", "..."],
    '!': [".#.", ".#.", ".#.", "...", ".#."], '%': ["#.#", "..#", ".#.", "#..", "#.#"],
    '+': ["...", ".#.", "###", ".#.", "..."], '?': ["##.", "..#", ".#.", "...", ".#."],
    '<': ["..#", ".#.", "#..", ".#.", "..#"], '>': ["#..", ".#.", "..#", ".#.", "#.."],
    ',': ["...", "...", "...", ".#.", "#.."], "'": [".#.", ".#.", "...", "...", "..."],
    '(': ["..#", ".#.", ".#.", ".#.", "..#"], ')': ["#..", ".#.", ".#.", ".#.", "#.."],
    '=': ["...", "###", "...", "###", "..."], '*': ["...", "#.#", ".#.", "#.#", "..."],
    '_': ["...", "...", "...", "...", "###"], ' ': ["...", "...", "...", "...", "..."],
}
_gcache = {}
_NORM_MAP = str.maketrans("ÁÉÍÓÚÜÑáéíóúüñ", "AEIOUUNAEIOUUN")


def _glyph(ch, col, sc):
    k = (ch, col, sc)
    g = _gcache.get(k)
    if g is None:
        rows = FONT.get(ch) or FONT['?']
        g = pygame.Surface((3 * sc, 5 * sc), pygame.SRCALPHA)
        for ry, row in enumerate(rows):
            for rx, c in enumerate(row):
                if c == '#':
                    g.fill(col, (rx * sc, ry * sc, sc, sc))
        _gcache[k] = g
    return g


def text_w(s, sc=2):
    return len(s) * 4 * sc - sc if s else 0


def text(cv, s, x, y, col=WHITE, sc=2, sh=None, align="l"):
    s = str(s).translate(_NORM_MAP).upper()
    x = int(x)
    w = text_w(s, sc)
    if align == "c":
        x -= w // 2
    elif align == "r":
        x -= w
    if sh:
        for i, ch in enumerate(s):
            cv.blit(_glyph(ch, sh, sc), (x + i * 4 * sc + sc, y + sc))
    for i, ch in enumerate(s):
        cv.blit(_glyph(ch, col, sc), (x + i * 4 * sc, y))
    return w


def barra(cv, x, y, w, h, f, col, fondo=(36, 24, 70)):
    cv.fill((8, 4, 20), (x - 2, y - 2, w + 4, h + 4))
    cv.fill(fondo, (x, y, w, h))
    fw = int(w * clamp(f, 0.0, 1.0))
    if fw > 0:
        cv.fill(col, (x, y, fw, h))
        hi = tuple(min(255, int(c * 1.3)) for c in col)
        cv.fill(hi, (x, y, fw, max(1, h // 3)))


def panel(cv, x0, y0, x1, y1, c, fill, borde):
    pts = [(x0 + c, y0), (x1 - c, y0), (x1, y0 + c), (x1, y1 - c),
           (x1 - c, y1), (x0 + c, y1), (x0, y1 - c), (x0, y0 + c)]
    pygame.draw.polygon(cv, (8, 4, 20), [(px + 2, py + 2) for px, py in pts], 0)
    pygame.draw.polygon(cv, fill, pts, 0)
    pygame.draw.polygon(cv, borde, pts, 2)


def S(w, h):
    return pygame.Surface((w, h), pygame.SRCALPHA)


def pix(s, x, y, c):
    if 0 <= x < s.get_width() and 0 <= y < s.get_height():
        s.set_at((x, y), c)


def opaco(s, x, y):
    return 0 <= x < s.get_width() and 0 <= y < s.get_height() and s.get_at((x, y))[3] > 0


def agregar_sombra_base(s, alpha=130, alto_ratio=0.14):
    w, h = s.get_size()
    sh = S(w, h)
    sh_h = max(3, int(h * alto_ratio))
    pygame.draw.ellipse(sh, (10, 6, 24, alpha), (int(w * 0.08), h - sh_h, int(w * 0.84), sh_h))
    sh.blit(s, (0, 0))
    return sh


def tex_puntos(w, h, base, pts, rng, cobertura=0.75):
    s = pygame.Surface((w, h))
    s.fill(base)
    cols = [c for c, _ in pts]
    pesos = [p for _, p in pts]
    tam = ((1, 1), (2, 1), (2, 2), (3, 2), (1, 2), (3, 1), (4, 2))
    for _ in range(int(w * h * cobertura / 2.4)):
        ww, hh = rng.choice(tam)
        s.fill(rng.choices(cols, pesos)[0], (rng.randrange(w), rng.randrange(h), ww, hh))
    return s


def filas(tex):
    return [tex.subsurface((0, y, tex.get_width(), 1)) for y in range(tex.get_height())]


def oscurecer(tex, f):
    t = tex.copy()
    t.fill((int(255 * f),) * 3, special_flags=pygame.BLEND_RGB_MULT)
    return t


def prom_color(tex):
    r = g = b = n = 0
    for _ in range(80):
        c = tex.get_at((random.randrange(tex.get_width()), random.randrange(tex.get_height())))
        r += c[0]; g += c[1]; b += c[2]; n += 1
    return (r // n, g // n, b // n)


def hacer_cielo_degradado(w, h, paradas, nubes_col=None, estrellas=False, aurora=False, rng=None):
    s = pygame.Surface((w, h))
    n_seg = len(paradas) - 1
    for y in range(h):
        t = (y / float(max(1, h - 1))) * n_seg
        i = min(n_seg - 1, int(t))
        f = t - i
        c1, c2 = paradas[i], paradas[i + 1]
        col = (int(lerp(c1[0], c2[0], f)),
               int(lerp(c1[1], c2[1], f)),
               int(lerp(c1[2], c2[2], f)))
        s.fill(col, (0, y, w, 1))
    if estrellas and rng:
        for _ in range(140):
            sx = rng.randrange(w)
            sy = rng.randrange(int(h * 0.78))
            br = rng.randint(150, 255)
            sz = 2 if rng.random() < 0.25 else 1
            s.fill((br, br, min(255, br + 25)), (sx, sy, sz, sz))
    if aurora:
        au = S(w, h)
        for x in range(0, w, 4):
            yy = int(28 + 16 * math.sin(x * 0.025))
            pygame.draw.line(au, (40, 240, 180, 42), (x, yy), (x, yy + 34), 4)
            pygame.draw.line(au, (120, 90, 255, 28), (x, yy + 10), (x, yy + 44), 4)
        s.blit(au, (0, 0))
    if nubes_col and rng:
        nc1, nc2 = nubes_col
        for _ in range(22):
            cx = rng.randint(0, w)
            cy = rng.randint(8, int(h * 0.56))
            rw = rng.randint(40, 120)
            rh = rng.randint(7, 18)
            nb = S(rw * 2, rh * 2)
            for _ in range(6):
                ox = rw + rng.randint(-rw // 2, rw // 2)
                oy = rh + rng.randint(-3, 4)
                pygame.draw.ellipse(nb, (*nc2, 65), (ox - rw // 3, oy - rh // 3, rw // 2, rh))
                pygame.draw.ellipse(nb, (*nc1, 90), (ox - rw // 3, oy - rh // 2, rw // 2, int(rh * 0.72)))
            s.blit(nb, (cx - rw, cy - rh))
    return s


def hacer_montanas(rng, w, hmax, cols, plano, nieve):
    s = pygame.Surface((w, hmax), pygame.SRCALPHA)
    base, osc, luz = cols
    n = 12
    pts = [rng.uniform(0.3, 1.0) for _ in range(n)]
    alt = []
    for x in range(w):
        t = x * n / w
        i = int(t)
        f = t - i
        hh = pts[i % n] * (1 - f) + pts[(i + 1) % n] * f
        hh += 0.05 * math.sin(2 * math.pi * 17 * x / w) + 0.03 * math.sin(2 * math.pi * 43 * x / w + 1.3)
        if plano:
            hh = round(hh * 5) / 5.0
        alt.append(clamp(hh, 0.12, 1.0))
    for x in range(w):
        top = hmax - int(alt[x] * hmax)
        sl = alt[(x + 1) % w] - alt[x - 1]
        for y in range(top, hmax):
            prof = (y - top) / float(max(1, hmax - top))
            if sl > 0.003:
                c_raw = luz if rng.random() < 0.85 else base
            elif sl < -0.003:
                c_raw = osc if rng.random() < 0.88 else base
            else:
                c_raw = base
            if nieve and (y - top) < 8 + (x * 7 % 7):
                c_raw = (250, 252, 255) if sl >= 0 else (200, 215, 240)
            col = (int(lerp(c_raw[0], osc[0], prof * 0.35)),
                   int(lerp(c_raw[1], osc[1], prof * 0.35)),
                   int(lerp(c_raw[2], osc[2], prof * 0.35)))
            s.set_at((x, y), col)
    return s


def hacer_skyline_neon(rng, w, hmax):
    s = pygame.Surface((w, hmax), pygame.SRCALPHA)
    x = 0
    neones = [PINK, CYAN, YELLOW, (170, 90, 255)]
    while x < w:
        bw = rng.randint(26, 56)
        bh = rng.randint(30, hmax - 4)
        top = hmax - bh
        pygame.draw.rect(s, (18, 14, 44), (x, top, bw - 2, bh))
        pygame.draw.rect(s, (34, 28, 76), (x, top, 5, bh))
        neon = rng.choice(neones)
        if rng.random() < 0.75:
            pygame.draw.rect(s, neon, (x, top, bw - 2, 2))
        if rng.random() < 0.35 and bw > 34:
            pygame.draw.rect(s, neon, (x + bw // 2 - 1, max(0, top - 10), 2, 10))
        for wy in range(top + 8, hmax - 6, 8):
            for wx in range(x + 6, x + bw - 8, 7):
                if rng.random() < 0.50:
                    wc = neon if rng.random() < 0.30 else (240, 230, 180)
                    s.fill(wc, (wx, wy, 3, 4))
        x += bw
    return s


def hacer_skyline_estadio(rng, w, hmax):
    s = pygame.Surface((w, hmax), pygame.SRCALPHA)
    x = 0
    while x < w:
        bw = rng.randint(46, 82)
        bh = rng.randint(28, hmax - 10)
        top = hmax - bh
        pygame.draw.rect(s, (30, 34, 58), (x, top, bw - 2, bh))
        pygame.draw.rect(s, (60, 70, 110), (x, top, bw - 2, 4))
        for ty in range(top + 8, hmax - 4, 6):
            pygame.draw.line(s, (90, 102, 150), (x + 4, ty), (x + bw - 6, ty), 2)
        if rng.random() < 0.55:
            tx = x + bw // 2
            pygame.draw.rect(s, (140, 150, 180), (tx - 2, max(2, top - 18), 4, 18))
            pygame.draw.rect(s, (255, 250, 210), (tx - 10, max(2, top - 20), 20, 5))
        x += bw
    return s


def hacer_copas(rng, w, h, tops, pared):
    s = pygame.Surface((w, h), pygame.SRCALPHA)
    x = 0
    while x < w:
        run = rng.randint(3, 8)
        yt = rng.randint(2, 16)
        for dx in range(run):
            if x + dx >= w:
                break
            for y in range(yt, h):
                d = y - yt
                col = tops[0] if d < 4 else tops[1] if d < 10 else tops[2] if d < 16 else pared
                s.set_at((x + dx, y), col)
        x += run
    return s


def spr_arbol(rng, hojas, fruto, w=88, h=108):
    s = S(w, h)
    tx = w // 2
    base = h - 44
    for y in range(base, h):
        tw = 8 + (y - base) // 4
        pygame.draw.rect(s, (96, 56, 30), (tx - tw // 2, y, tw, 1))
        pygame.draw.rect(s, (150, 92, 48), (tx - tw // 2, y, 3, 1))
        pygame.draw.rect(s, (58, 32, 16), (tx + tw // 2 - 2, y, 2, 1))
    pygame.draw.line(s, (96, 56, 30), (tx - 6, h - 2), (tx - 18, h - 6), 4)
    pygame.draw.line(s, (96, 56, 30), (tx + 6, h - 2), (tx + 18, h - 6), 4)
    pygame.draw.line(s, (96, 56, 30), (tx, base + 4), (tx - 16, base - 16), 4)
    pygame.draw.line(s, (96, 56, 30), (tx, base + 4), (tx + 16, base - 16), 4)
    blobs = [(tx + rng.randint(-22, 22), 40 + rng.randint(-18, 16), rng.randint(16, 24)) for _ in range(11)]
    for bx, by, br in blobs:
        pygame.draw.circle(s, hojas[0], (bx + 2, by + 3), br)
    for bx, by, br in blobs:
        pygame.draw.circle(s, hojas[1], (bx - 2, by - 3), max(4, br - 5))
    for bx, by, br in blobs:
        pygame.draw.circle(s, hojas[2], (bx - 6, by - 7), max(2, br - 12))
    for _ in range(180):
        x = rng.randrange(w)
        y = rng.randrange(0, base + 8)
        if opaco(s, x, y):
            s.fill(rng.choice(hojas), (x, y, 2, 2))
    if fruto:
        for _ in range(22):
            x = rng.randrange(12, w - 12)
            y = rng.randrange(12, base)
            if opaco(s, x, y):
                s.fill(fruto, (x, y, 3, 3))
                pix(s, x, y, (255, 220, 220))
    return agregar_sombra_base(s, 140, 0.12).convert_alpha()


def spr_palmera(rng, w=88, h=124):
    s = S(w, h)
    cx = w // 2
    for i in range(18):
        y = h - 4 - i * 5
        off = int(math.sin(i * 0.16) * 8)
        tw = max(6, 12 - i // 3)
        pygame.draw.rect(s, (124, 78, 44), (cx + off - tw // 2, y, tw, 6))
        pygame.draw.rect(s, (168, 114, 68), (cx + off - tw // 2, y, 3, 5))
    tx = cx + int(math.sin(17 * 0.16) * 8)
    ty = h - 90
    for ang in (-2.5, -1.8, -0.9, -0.3, 0.3, 0.9, 1.8, 2.5):
        ex = tx + int(math.sin(ang) * 34)
        ey = ty + int(abs(math.cos(ang)) * 18) - 6
        pygame.draw.line(s, (34, 134, 52), (tx, ty), (ex, ey), 6)
        pygame.draw.line(s, (86, 192, 74), (tx, ty - 2), (ex, ey - 2), 3)
    for ox, oy in ((-5, 3), (4, 4), (0, 7)):
        pygame.draw.circle(s, (92, 52, 28), (tx + ox, ty + oy), 4)
    return agregar_sombra_base(s, 130, 0.10).convert_alpha()


def spr_sombrilla(rng, w=54, h=64):
    s = S(w, h)
    cx = w // 2
    pygame.draw.rect(s, (220, 210, 190), (cx - 2, 22, 4, h - 22))
    col = rng.choice([(236, 60, 80), (40, 180, 230), (250, 190, 40)])
    pygame.draw.polygon(s, col, [(4, 24), (cx, 4), (w - 4, 24)])
    pygame.draw.polygon(s, WHITE, [(14, 24), (cx, 4), (w - 14, 24)])
    return agregar_sombra_base(s, 120, 0.14).convert_alpha()


def spr_roca_lava(rng, w=68, h=52):
    s = S(w, h)
    pygame.draw.polygon(s, (42, 32, 38), [(0, h), (8, h - 24), (22, h - 44), (44, h - 48), (58, h - 26), (w, h)])
    pygame.draw.polygon(s, (74, 54, 62), [(8, h - 24), (22, h - 44), (44, h - 48), (34, h - 20)])
    pygame.draw.line(s, (255, 110, 24), (20, h - 10), (32, h - 32), 2)
    pygame.draw.line(s, (255, 210, 70), (32, h - 32), (40, h - 22), 2)
    return agregar_sombra_base(s, 140, 0.18).convert_alpha()


def spr_grada(w=108, h=76):
    s = S(w, h)
    pygame.draw.rect(s, (56, 62, 90), (4, 14, w - 8, h - 14))
    pygame.draw.rect(s, (220, 48, 72), (2, 10, w - 4, 8))
    for y in range(24, h - 6, 9):
        pygame.draw.rect(s, (92, 100, 134), (8, y, w - 16, 4))
        for px in range(10, w - 12, 6):
            pygame.draw.rect(s, random.choice([YELLOW, CYAN, PINK, WHITE, ORANGE]), (px, y - 3, 3, 3))
    return agregar_sombra_base(s, 140, 0.12).convert_alpha()


def spr_farola_neon(col_luz=CYAN, w=36, h=116):
    s = S(w, h)
    cx = w // 2
    pygame.draw.rect(s, (60, 64, 92), (cx - 2, 16, 4, h - 16))
    pygame.draw.rect(s, (110, 115, 148), (cx - 2, 16, 2, h - 16))
    pygame.draw.rect(s, (80, 84, 114), (cx - 6, h - 8, 12, 8))
    pygame.draw.rect(s, (45, 50, 76), (4, 10, w - 8, 6), border_radius=2)
    pygame.draw.rect(s, col_luz, (6, 13, w - 12, 4))
    halo = S(w, 28)
    pygame.draw.ellipse(halo, (*col_luz, 75), (2, 2, w - 4, 24))
    s.blit(halo, (0, 6))
    return agregar_sombra_base(s, 120, 0.1).convert_alpha()


def spr_cartel_neon(rng, w=68, h=84):
    s = S(w, h)
    col = rng.choice([PINK, CYAN, YELLOW])
    pygame.draw.rect(s, (55, 55, 78), (12, 44, 6, h - 44))
    pygame.draw.rect(s, (55, 55, 78), (w - 18, 44, 6, h - 44))
    pygame.draw.rect(s, (20, 16, 48), (4, 6, w - 8, 40), border_radius=4)
    pygame.draw.rect(s, col, (4, 6, w - 8, 40), 2, border_radius=4)
    text(s, rng.choice(["TURBO", "NEON", "GP 95", "RUSH", "DODGE", "VW"]), w // 2, 20, col, 2, None, "c")
    return agregar_sombra_base(s, 130, 0.12).convert_alpha()


def spr_chevron_curva(dir_, w=34, h=52):
    s = S(w, h)
    cx = w // 2
    pygame.draw.rect(s, (80, 82, 105), (cx - 2, 28, 4, h - 28))
    pygame.draw.rect(s, (24, 20, 44), (2, 2, w - 4, 28), border_radius=3)
    pygame.draw.rect(s, YELLOW, (2, 2, w - 4, 28), 2, border_radius=3)
    pts = [(10, 8), (22, 16), (10, 24), (15, 16)] if dir_ > 0 else [(24, 8), (12, 16), (24, 24), (19, 16)]
    pygame.draw.polygon(s, YELLOW, pts)
    return agregar_sombra_base(s, 115, 0.12).convert_alpha()


def spr_arbusto(rng, c0, c1, flores, w=60, h=36):
    s = S(w, h)
    for _ in range(7):
        pygame.draw.circle(s, c0, (rng.randint(14, w - 14), rng.randint(16, h - 8)), rng.randint(10, 15))
    for _ in range(7):
        pygame.draw.circle(s, c1, (rng.randint(16, w - 16), rng.randint(12, h - 14)), rng.randint(6, 10))
    for _ in range(14):
        x = rng.randrange(6, w - 6)
        y = rng.randrange(6, h - 6)
        if opaco(s, x, y):
            s.fill(rng.choice(flores), (x, y, 3, 3))
    return agregar_sombra_base(s, 120, 0.22).convert_alpha()


def spr_flor(rng, pet, w=32, h=52):
    s = S(w, h)
    cx = w // 2
    pygame.draw.line(s, (34, 110, 46), (cx, h - 2), (cx, 22), 3)
    pygame.draw.polygon(s, (56, 150, 60), [(cx, h - 16), (cx - 14, h - 28), (cx - 6, h - 12)])
    pygame.draw.polygon(s, (56, 150, 60), [(cx, h - 22), (cx + 14, h - 32), (cx + 6, h - 18)])
    for dx, dy in ((-8, 0), (8, 0), (0, -8), (0, 8), (-6, -6), (6, -6), (-6, 6), (6, 6)):
        pygame.draw.circle(s, pet, (cx + dx, 14 + dy), 5)
    pygame.draw.circle(s, (255, 214, 64), (cx, 14), 4)
    s.fill((255, 248, 190), (cx - 2, 12, 2, 2))
    return agregar_sombra_base(s, 95, 0.14).convert_alpha()


def spr_pilar(w=24, h=68):
    s = S(w, h)
    pygame.draw.rect(s, (150, 152, 170), (4, 8, w - 8, h - 8))
    pygame.draw.rect(s, (216, 218, 234), (4, 8, 5, h - 8))
    pygame.draw.rect(s, (88, 88, 112), (w - 9, 8, 5, h - 8))
    pygame.draw.rect(s, (196, 198, 216), (0, 0, w, 9))
    pygame.draw.rect(s, (110, 110, 134), (0, h - 6, w, 6))
    for y in range(16, h - 8, 10):
        s.fill((110, 112, 132), (4, y, w - 8, 2))
    return agregar_sombra_base(s, 135, 0.12).convert_alpha()


def spr_cactus(w=44, h=92):
    s = S(w, h)
    cx = w // 2
    verde, luz, osc = (52, 132, 64), (108, 192, 98), (24, 78, 44)
    pygame.draw.rect(s, verde, (cx - 8, 10, 16, h - 10), border_radius=6)
    pygame.draw.rect(s, luz, (cx - 7, 14, 5, h - 20))
    pygame.draw.rect(s, osc, (cx + 4, 14, 4, h - 20))
    pygame.draw.rect(s, verde, (cx - 22, 40, 8, 24), border_radius=4)
    pygame.draw.rect(s, verde, (cx - 22, 56, 16, 8))
    pygame.draw.rect(s, luz, (cx - 21, 42, 3, 18))
    pygame.draw.rect(s, verde, (cx + 14, 28, 8, 24), border_radius=4)
    pygame.draw.rect(s, verde, (cx + 6, 44, 16, 8))
    pygame.draw.rect(s, osc, (cx + 19, 30, 3, 18))
    for y in range(16, h - 6, 9):
        s.fill((236, 244, 208), (cx - 2, y, 2, 2))
        s.fill((236, 244, 208), (cx + 4, y + 4, 2, 2))
    return agregar_sombra_base(s, 130, 0.11).convert_alpha()


def spr_roca(rng, c0, c1, c2, w=68, h=48):
    s = S(w, h)
    pygame.draw.polygon(s, c0, [(0, h), (6, h - 22), (20, h - 38), (42, h - 44), (58, h - 24), (w, h)])
    pygame.draw.polygon(s, c1, [(6, h - 22), (20, h - 38), (42, h - 44), (34, h - 20), (16, h - 6)])
    pygame.draw.polygon(s, c2, [(42, h - 44), (58, h - 24), (w, h), (48, h), (34, h - 20)])
    for _ in range(36):
        x = rng.randrange(w)
        y = rng.randrange(h)
        if opaco(s, x, y):
            s.fill(rng.choice((c0, c1, c2)), (x, y, 2, 2))
    return agregar_sombra_base(s, 135, 0.18).convert_alpha()


def spr_arbusto_seco(rng, w=44, h=28):
    s = S(w, h)
    for _ in range(18):
        x = rng.randint(6, w - 8)
        pygame.draw.line(s, rng.choice(((150, 112, 60), (190, 150, 80), (120, 88, 48))),
                         (w // 2, h - 2), (x, rng.randint(2, h - 12)), 2)
    return agregar_sombra_base(s, 100, 0.2).convert_alpha()


def spr_pino(rng, w=68, h=116, verde=((22, 84, 68), (44, 134, 94)), con_nieve=True):
    s = S(w, h)
    cx = w // 2
    nieve = (244, 250, 255)
    pygame.draw.rect(s, (88, 54, 34), (cx - 4, h - 18, 8, 18))
    for k in range(4):
        top = 6 + k * 22
        half = 10 + k * 8
        pygame.draw.polygon(s, verde[0], [(cx, top), (cx + half + 2, top + 32), (cx - half - 2, top + 32)])
        pygame.draw.polygon(s, verde[1], [(cx, top), (cx - half - 2, top + 32), (cx - 2, top + 32)])
        if con_nieve:
            pygame.draw.polygon(s, nieve, [(cx, top), (cx + 6 + k * 2, top + 12), (cx - 6 - k * 2, top + 12)])
            for x in range(cx - half, cx + half, 5):
                s.fill(nieve, (x, top + 28, 4, 4))
    return agregar_sombra_base(s, 135, 0.11).convert_alpha()


def spr_muneco(w=36, h=56):
    s = S(w, h)
    cx = w // 2
    pygame.draw.circle(s, (220, 230, 246), (cx, h - 16), 16)
    pygame.draw.circle(s, (250, 252, 255), (cx - 3, h - 18), 12)
    pygame.draw.circle(s, (220, 230, 246), (cx, h - 38), 12)
    pygame.draw.circle(s, (250, 252, 255), (cx - 2, h - 40), 8)
    s.fill((20, 20, 30), (cx - 6, h - 42, 4, 4))
    s.fill((20, 20, 30), (cx + 2, h - 42, 4, 4))
    pygame.draw.polygon(s, (255, 140, 30), [(cx, h - 36), (cx + 12, h - 34), (cx, h - 32)])
    pygame.draw.rect(s, (200, 40, 60), (cx - 10, h - 30, 20, 4))
    pygame.draw.rect(s, (40, 40, 60), (cx - 8, h - 54, 16, 6))
    pygame.draw.rect(s, (40, 40, 60), (cx - 12, h - 50, 24, 2))
    return agregar_sombra_base(s, 130, 0.14).convert_alpha()


def spr_hielo(w=44, h=52):
    s = S(w, h)
    pygame.draw.polygon(s, (150, 206, 244), [(4, h), (12, 16), (20, h)])
    pygame.draw.polygon(s, (190, 230, 255), [(16, h), (26, 2), (38, h)])
    pygame.draw.polygon(s, (110, 170, 224), [(26, 2), (38, h), (28, h)])
    pygame.draw.polygon(s, (240, 250, 255), [(26, 2), (22, 20), (28, 16)])
    return agregar_sombra_base(s, 110, 0.14).convert_alpha()


def spr_nieve_b(rng, w=60, h=28):
    s = S(w, h)
    for _ in range(6):
        pygame.draw.circle(s, (226, 236, 250), (rng.randint(12, w - 12), rng.randint(14, h - 4)), rng.randint(8, 13))
    for _ in range(5):
        pygame.draw.circle(s, (254, 255, 255), (rng.randint(16, w - 16), rng.randint(10, h - 10)), rng.randint(4, 8))
    for _ in range(10):
        x, y = rng.randrange(6, w - 6), rng.randrange(h // 2, h - 2)
        if opaco(s, x, y):
            s.fill((60, 130, 110), (x, y, 2, 2))
    return agregar_sombra_base(s, 110, 0.22).convert_alpha()


def spr_cono(w=20, h=28):
    s = S(w, h)
    pygame.draw.polygon(s, (255, 110, 24), [(w // 2, 0), (w - 4, h - 6), (2, h - 6)])
    pygame.draw.polygon(s, (255, 190, 100), [(w // 2, 0), (6, h - 6), (w // 2, h - 6)])
    s.fill((250, 250, 250), (5, 10, w - 10, 4))
    s.fill((50, 50, 62), (0, h - 6, w, 6))
    return agregar_sombra_base(s, 130, 0.18).convert_alpha()


def spr_barril(w=28, h=32):
    s = S(w, h)
    pygame.draw.rect(s, (196, 40, 48), (2, 2, w - 4, h - 2), border_radius=5)
    s.fill((250, 110, 110), (4, 4, 4, h - 6))
    s.fill((130, 20, 28), (w - 6, 4, 3, h - 6))
    s.fill((250, 220, 40), (2, 10, w - 4, 4))
    s.fill((30, 30, 40), (2, 14, w - 4, 2))
    s.fill((250, 220, 40), (2, 20, w - 4, 4))
    s.fill((30, 30, 40), (2, 6, w - 4, 2))
    return agregar_sombra_base(s, 140, 0.16).convert_alpha()


def spr_moneda(w=24, h=24):
    s = S(w, h)
    pygame.draw.circle(s, (170, 110, 10), (w // 2, h // 2), 11)
    pygame.draw.circle(s, (255, 206, 40), (w // 2, h // 2), 9)
    pygame.draw.circle(s, (255, 246, 160), (w // 2 - 2, h // 2 - 2), 4)
    s.fill((190, 130, 10), (w // 2 - 1, 6, 2, 12))
    return s.convert_alpha()


def spr_nitro(w=20, h=36):
    s = S(w, h)
    pygame.draw.rect(s, (32, 96, 230), (2, 6, w - 4, h - 6), border_radius=5)
    s.fill((140, 205, 255), (4, 8, 4, h - 12))
    s.fill((18, 52, 150), (w - 6, 8, 3, h - 12))
    s.fill((210, 210, 230), (6, 0, 8, 6))
    pygame.draw.polygon(s, (255, 240, 80), [(12, 12), (6, 20), (10, 20), (8, 30), (16, 18), (12, 18)])
    return agregar_sombra_base(s, 120, 0.14).convert_alpha()


def spr_reparar(w=28, h=28):
    s = S(w, h)
    pygame.draw.rect(s, (26, 140, 64), (0, 0, w, h), border_radius=5)
    pygame.draw.rect(s, (110, 235, 140), (2, 2, w - 4, 5), border_radius=3)
    s.fill((255, 255, 255), (w // 2 - 3, 6, 6, h - 12))
    s.fill((255, 255, 255), (6, h // 2 - 3, w - 12, 6))
    return agregar_sombra_base(s, 120, 0.14).convert_alpha()


def spr_cartel(dir_):
    w, h = 60, 60
    s = S(w, h)
    s.fill((110, 70, 40), (w // 2 - 3, 28, 6, 32))
    s.fill((150, 100, 60), (w // 2 - 3, 28, 2, 32))
    pygame.draw.rect(s, (250, 200, 30), (0, 0, w, 30), border_radius=4)
    pygame.draw.rect(s, (255, 235, 120), (2, 2, w - 4, 4), border_radius=2)
    pygame.draw.rect(s, (30, 20, 20), (0, 0, w, 30), 2, border_radius=4)
    text(s, "ATAJO", 10, 4, (30, 20, 20), 2)
    pts = [(w // 2 + dir_ * 18, 22), (w // 2 + dir_ * 10, 16), (w // 2 + dir_ * 10, 28)]
    pygame.draw.polygon(s, (200, 30, 30), pts)
    s.fill((200, 30, 30), (w // 2 - 12 * dir_ if dir_ > 0 else w // 2 - 4, 20, 16, 4))
    return agregar_sombra_base(s, 120, 0.1).convert_alpha()


def spr_arco():
    w, h = 112, 88
    s = S(w, h)
    s.fill((120, 76, 44), (4, 16, 10, h - 16))
    s.fill((120, 76, 44), (w - 14, 16, 10, h - 16))
    s.fill((180, 122, 76), (4, 16, 4, h - 16))
    s.fill((180, 122, 76), (w - 14, 16, 4, h - 16))
    pygame.draw.rect(s, (250, 200, 30), (0, 0, w, 30), border_radius=4)
    for x in range(-24, w, 20):
        pygame.draw.polygon(s, (40, 30, 30), [(x, 30), (x + 10, 30), (x + 22, 0), (x + 12, 0)])
    pygame.draw.rect(s, (250, 200, 30), (20, 4, w - 40, 22))
    text(s, "ATAJO", w // 2, 8, (30, 20, 20), 2, None, "c")
    return s.convert_alpha()


def spr_banner():
    w, h = 224, 112
    s = S(w, h)
    s.fill((190, 190, 210), (4, 12, 12, h - 12))
    s.fill((190, 190, 210), (w - 16, 12, 12, h - 12))
    s.fill((120, 120, 150), (12, 12, 4, h - 12))
    s.fill((120, 120, 150), (w - 8, 12, 4, h - 12))
    for cy in range(2):
        for cxx in range(w // 16):
            s.fill((250, 250, 250) if (cxx + cy) % 2 == 0 else (20, 20, 30), (cxx * 16, cy * 16 + 4, 16, 16))
    s.fill((200, 30, 60), (w // 2 - 40, 8, 80, 24))
    text(s, "META", w // 2, 14, WHITE, 2, None, "c")
    return s.convert_alpha()


# ==============================================================================
# LOGOS DE LAS 9 MARCAS ESTILO ANOS 90
# ==============================================================================
def hacer_logo_marca_90s(marca, w=54, h=38):
    s = S(w, h)
    cx, cy = w // 2, h // 2
    if marca == "DODGE":
        pts = [(9, 4), (w - 9, 4), (w - 6, 18), (cx, h - 3), (6, 18)]
        pygame.draw.polygon(s, (186, 20, 32), pts)
        pygame.draw.polygon(s, SILVER, pts, 2)
        pygame.draw.arc(s, WHITE, (cx - 12, 8, 12, 12), 0.2, 3.2, 2)
        pygame.draw.arc(s, WHITE, (cx, 8, 12, 12), -0.1, 2.9, 2)
        pygame.draw.polygon(s, WHITE, [(cx - 4, 14), (cx + 4, 14), (cx + 2, 25), (cx - 2, 25)])
    elif marca == "CHRYSLER":
        pygame.draw.polygon(s, GOLD, [(3, cy - 3), (w - 3, cy - 3), (w - 10, cy + 4), (10, cy + 4)])
        pygame.draw.polygon(s, (20, 52, 136), [(cx, 5), (cx + 12, 15), (cx + 7, 30), (cx - 7, 30), (cx - 12, 15)])
        pygame.draw.polygon(s, SILVER, [(cx, 5), (cx + 12, 15), (cx + 7, 30), (cx - 7, 30), (cx - 12, 15)], 2)
        pygame.draw.line(s, WHITE, (cx, 8), (cx, 28), 2)
        pygame.draw.line(s, WHITE, (cx - 9, 16), (cx + 9, 16), 2)
    elif marca == "CHEVROLET":
        pygame.draw.polygon(s, SILVER, [(4, cy - 5), (w - 9, cy - 5), (w - 4, cy + 5), (9, cy + 5)])
        pygame.draw.rect(s, SILVER, (cx - 9, cy - 10, 18, 20))
        pygame.draw.polygon(s, GOLD, [(7, cy - 3), (w - 12, cy - 3), (w - 7, cy + 3), (12, cy + 3)])
        pygame.draw.rect(s, GOLD, (cx - 7, cy - 8, 14, 16))
    elif marca == "HONDA":
        pygame.draw.rect(s, (24, 28, 46), (10, 4, w - 20, h - 8), border_radius=5)
        pygame.draw.rect(s, SILVER, (10, 4, w - 20, h - 8), 2, border_radius=5)
        pygame.draw.polygon(s, WHITE, [(16, 9), (20, 9), (21, h - 9), (17, h - 9)])
        pygame.draw.polygon(s, WHITE, [(w - 20, 9), (w - 16, 9), (w - 17, h - 9), (w - 21, h - 9)])
        pygame.draw.rect(s, WHITE, (18, cy - 1, w - 36, 4))
    elif marca == "FORD":
        pygame.draw.ellipse(s, SILVER, (3, 5, w - 6, h - 10))
        pygame.draw.ellipse(s, (14, 54, 148), (5, 7, w - 10, h - 14))
        pygame.draw.ellipse(s, WHITE, (7, 9, w - 14, h - 18), 1)
        pygame.draw.line(s, WHITE, (12, cy + 1), (w - 12, cy + 1), 2)
        text(s, "F", cx, cy - 5, WHITE, 2, None, "c")
    elif marca == "MAZDA":
        pygame.draw.ellipse(s, (28, 32, 52), (5, 5, w - 10, h - 10))
        pygame.draw.ellipse(s, SILVER, (5, 5, w - 10, h - 10), 2)
        pygame.draw.polygon(s, WHITE, [(cx, 9), (cx + 10, cy), (cx, h - 9), (cx - 10, cy)], 2)
        pygame.draw.polygon(s, SILVER, [(cx, 13), (cx + 5, cy), (cx, h - 13), (cx - 5, cy)])
    elif marca == "NISSAN":
        pygame.draw.circle(s, (120, 128, 146), (cx, cy), 14, 3)
        pygame.draw.circle(s, WHITE, (cx - 1, cy - 1), 13, 1)
        pygame.draw.rect(s, (34, 40, 62), (4, cy - 5, w - 8, 10), border_radius=2)
        pygame.draw.rect(s, SILVER, (4, cy - 5, w - 8, 10), 2, border_radius=2)
        pygame.draw.line(s, WHITE, (8, cy - 2), (w - 8, cy - 2), 1)
        text(s, "N", cx, cy - 4, WHITE, 1, None, "c")
    elif marca == "MITSUBISHI":
        d1 = [(cx, 4), (cx + 7, 13), (cx, 21), (cx - 7, 13)]
        d2 = [(cx, 21), (cx - 7, 31), (cx - 17, 31), (cx - 10, 21)]
        d3 = [(cx, 21), (cx + 7, 31), (cx + 17, 31), (cx + 10, 21)]
        for dm in (d1, d2, d3):
            pygame.draw.polygon(s, RED, dm)
            pygame.draw.polygon(s, (255, 145, 145), dm, 1)
    elif marca == "VOLKSWAGEN":
        pygame.draw.circle(s, SILVER, (cx, cy), 15)
        pygame.draw.circle(s, (18, 62, 152), (cx, cy), 13)
        pygame.draw.circle(s, WHITE, (cx, cy), 13, 1)
        pygame.draw.lines(s, WHITE, False, [(cx - 6, cy - 10), (cx, cy - 1), (cx + 6, cy - 10)], 2)
        pygame.draw.lines(s, WHITE, False, [(cx - 9, cy - 2), (cx - 4, cy + 9), (cx, cy + 1), (cx + 4, cy + 9), (cx + 9, cy - 2)], 2)
    return s.convert_alpha()


PAL = {
    "blanco": ((236, 238, 242), (255, 255, 255), (170, 178, 195)),
    "rojo": ((204, 34, 44), (246, 94, 90), (126, 16, 28)),
    "verde_osc": ((24, 78, 48), (58, 128, 80), (14, 46, 28)),
    "negro": ((36, 38, 46), (82, 86, 102), (16, 16, 22)),
    "plata": ((182, 188, 198), (226, 232, 240), (116, 122, 136)),
    "azul_mar": ((24, 44, 108), (64, 96, 178), (14, 24, 66)),
    "vino": ((116, 24, 44), (168, 58, 78), (68, 12, 26)),
    "arena": ((208, 188, 148), (238, 222, 186), (148, 128, 94)),
    "gris_osc": ((74, 78, 88), (122, 128, 142), (40, 44, 52)),
    "dorado": ((212, 186, 124), (244, 224, 168), (154, 130, 78)),
    "azul_claro": ((102, 158, 222), (162, 206, 252), (58, 104, 162)),
    "verde_bosque": ((28, 92, 54), (66, 142, 90), (16, 54, 32)),
    "amarillo": ((238, 196, 34), (255, 236, 118), (172, 132, 16)),
    "azul_osc": ((26, 48, 124), (68, 102, 192), (14, 26, 76)),
    "azul_elec": ((32, 108, 234), (98, 170, 255), (18, 64, 156)),
    "esmeralda": ((26, 138, 86), (74, 194, 132), (14, 86, 52)),
    "champan": ((216, 198, 164), (244, 232, 202), (156, 138, 108)),
    "verde": ((44, 156, 72), (98, 208, 118), (24, 98, 42)),
    "azul": ((42, 92, 212), (104, 154, 248), (22, 52, 140)),
}

COLORES_AGENCIA = [
    ("ORIGINAL", None),
    ("BLANCO PERLA", "blanco"),
    ("ROJO TORNADO", "rojo"),
    ("NEGRO ONIX", "negro"),
    ("PLATA METALICO", "plata"),
    ("GRIS GRAFITO", "gris_osc"),
    ("AZUL MARINO", "azul_mar"),
    ("AZUL ELECTRICO", "azul_elec"),
    ("VERDE BOSQUE", "verde_bosque"),
    ("VINO GUINDA", "vino"),
    ("ARENA CHAMPAN", "champan"),
    ("AMARILLO RALLY", "amarillo"),
]

MARCAS_ORDEN = ["DODGE", "CHRYSLER", "CHEVROLET", "HONDA", "FORD", "MAZDA", "NISSAN", "MITSUBISHI", "VOLKSWAGEN"]


def _c(marca, nombre, gen, color_txt, pal_k, sil, fr, tr, rin, aleron, vel, giro, nitro, armor, moldura=False):
    return dict(
        marca=marca, nombre=nombre, gen=gen, color_txt=color_txt, colores=PAL[pal_k],
        silueta=sil, frente=fr, trasera=tr, rin=rin, aleron=aleron, moldura=moldura,
        vel_mult=0.93 + vel * 0.015, giro_mult=0.86 + giro * 0.032,
        nitro_mult=0.88 + nitro * 0.030, armor_mult=0.88 + armor * 0.045,
        stats=(vel, giro, nitro, armor),
    )


MODELOS_JUGADOR = [
    _c("DODGE", "DODGE STRATUS", "1995-2000", "BLANCO", "blanco", "cloud_sedan", "dodge_cross", "stratus_tri", "alloy5", False, 8, 8, 7, 8),
    _c("DODGE", "DODGE NEON", "1995-1999", "ROJO", "rojo", "compacto", "neon_oval", "neon_round", "sport", True, 8, 9, 9, 6),
    _c("DODGE", "DODGE INTREPID", "1993-1997", "VERDE OSCURO", "verde_osc", "cab_fwd", "dodge_slit", "lightbar", "alloy5", False, 9, 7, 8, 9),
    _c("DODGE", "DODGE AVENGER", "1995-2000", "NEGRO", "negro", "coupe", "dodge_cross", "lightbar", "sport", True, 9, 8, 9, 8),
    _c("DODGE", "DODGE SPIRIT", "1989-1995", "GRIS PLATA", "plata", "boxy_3box", "boxy_80s", "wide_90s", "hubcap", False, 7, 8, 7, 9, True),

    _c("CHRYSLER", "CHRYSLER CIRRUS", "1995-2000", "AZUL MARINO", "azul_mar", "cloud_sedan", "chrysler_wing", "cirrus_bar", "multispoke", False, 8, 8, 8, 8),
    _c("CHRYSLER", "CHRYSLER SEBRING", "1995-2000", "VINO GUINDA", "vino", "coupe", "chrysler_wing", "lightbar", "alloy5", True, 9, 8, 8, 8),
    _c("CHRYSLER", "CHRYSLER CONCORDE", "1993-1997", "ARENA BEIGE", "arena", "cab_fwd", "chrysler_wing", "lightbar", "multispoke", False, 8, 7, 8, 9),
    _c("CHRYSLER", "CHRYSLER 300M", "1999-2004", "GRIS OSCURO", "gris_osc", "lujo", "chrysler_300m", "jewel_bar", "multispoke", False, 10, 8, 9, 9),
    _c("CHRYSLER", "CHRYSLER LHS", "1994-1997", "NEGRO", "negro", "lujo", "chrysler_wing", "lightbar", "multispoke", False, 9, 7, 8, 10),

    _c("CHEVROLET", "CHEVY CAVALIER", "1995-2005", "ROJO", "rojo", "compacto", "chevy_bar", "cavalier_tail", "sport", True, 8, 9, 8, 7),
    _c("CHEVROLET", "CHEVY MALIBU", "1997-2003", "ARENA DORADO", "dorado", "sedan", "chevy_bar", "wide_90s", "alloy5", False, 8, 8, 8, 8),
    _c("CHEVROLET", "CHEVY LUMINA", "1995-2001", "GRIS PLATA", "plata", "cab_fwd", "chevy_bar", "wide_90s", "hubcap", False, 9, 7, 8, 9),
    _c("CHEVROLET", "CHEVY CORSICA", "1987-1996", "AZUL CLARO", "azul_claro", "boxy_3box", "boxy_80s", "wide_90s", "hubcap", False, 7, 8, 7, 8, True),
    _c("CHEVROLET", "CHEVY IMPALA", "2000-2005", "NEGRO", "negro", "lujo", "chevy_bar", "quad_round", "alloy5", True, 10, 7, 9, 10),

    _c("HONDA", "HONDA CIVIC", "1996-2000", "GRIS PLATA", "plata", "compacto", "honda_ek", "civic_ek", "sport", True, 8, 10, 9, 6),
    _c("HONDA", "HONDA ACCORD", "1994-1997", "VERDE BOSQUE", "verde_bosque", "sedan", "honda_bar", "accord_cd5", "alloy5", False, 8, 9, 8, 8),
    _c("HONDA", "HONDA PRELUDE", "1997-2001", "ROJO", "rojo", "coupe", "prelude_5g", "wing_coupe", "sport", True, 9, 9, 9, 7),
    _c("HONDA", "HONDA INTEGRA", "1994-2001", "AMARILLO", "amarillo", "coupe", "quad_round", "wing_coupe", "sport", True, 10, 10, 10, 6),
    _c("HONDA", "HONDA LEGEND", "1991-1995", "AZUL OSCURO", "azul_osc", "lujo", "honda_bar", "wide_90s", "multispoke", False, 9, 8, 8, 9),

    _c("FORD", "FORD CONTOUR", "1995-2000", "VINO GUINDA", "vino", "cloud_sedan", "ford_oval", "stratus_tri", "alloy5", False, 8, 8, 8, 8),
    _c("FORD", "FORD FOCUS", "1998-2004", "AZUL ELECTRICO", "azul_elec", "hatch", "ford_focus", "hatch_tall", "sport", True, 8, 10, 9, 7),
    _c("FORD", "FORD TAURUS", "1996-1999", "VERDE OSCURO", "verde_osc", "taurus_oval", "taurus_oval", "taurus_bar", "alloy5", False, 9, 7, 8, 9),
    _c("FORD", "FORD ESCORT", "1997-2002", "GRIS PLATA", "plata", "compacto", "ford_oval", "split_sedan", "hubcap", False, 7, 9, 8, 7),
    _c("FORD", "FORD CROWN VIC", "1992-1997", "NEGRO", "negro", "boxy_lujo", "ford_crown", "wide_90s", "hubcap", False, 9, 6, 8, 10, True),

    _c("MAZDA", "MAZDA PROTEGE", "1995-1998", "ESMERALDA", "esmeralda", "compacto", "mazda_v", "wide_90s", "alloy5", False, 8, 9, 8, 7),
    _c("MAZDA", "MAZDA 626", "1998-2002", "GRIS PLATA", "plata", "sedan", "mazda_v", "wide_90s", "alloy5", False, 8, 8, 8, 8),
    _c("MAZDA", "MAZDA MILLENIA", "1995-2002", "NEGRO", "negro", "lujo", "mazda_v", "split_sedan", "multispoke", False, 9, 8, 8, 9),
    _c("MAZDA", "MAZDA MX-6", "1993-1997", "ROJO", "rojo", "coupe", "mazda_v", "wing_coupe", "sport", True, 9, 9, 9, 7),
    _c("MAZDA", "MAZDA 929", "1992-1995", "CHAMPAN", "champan", "lujo", "mazda_v", "lightbar", "multispoke", False, 9, 7, 8, 9),

    _c("NISSAN", "NISSAN SENTRA B14", "1995-1999", "ROJO", "rojo", "compacto", "nissan_slit", "wide_90s", "alloy5", True, 8, 9, 8, 7),
    _c("NISSAN", "NISSAN ALTIMA", "1993-1997", "AZUL MARINO", "azul_mar", "cloud_sedan", "nissan_slit", "split_sedan", "alloy5", False, 8, 8, 8, 8),
    _c("NISSAN", "NISSAN MAXIMA", "1995-1999", "GRIS OSCURO", "gris_osc", "lujo", "nissan_slit", "maxima_90s", "alloy5", False, 9, 8, 9, 8),
    _c("NISSAN", "NISSAN TSURU B13", "1992-2017", "GRIS PLATA", "plata", "boxy_3box", "boxy_80s", "tsuru_b13", "hubcap", False, 8, 9, 9, 8, True),
    _c("NISSAN", "NISSAN LUCINO", "1996-2000", "VERDE", "verde", "coupe", "nissan_slit", "wing_coupe", "sport", True, 9, 9, 9, 7),

    _c("MITSUBISHI", "MITSUBISHI GALANT", "1994-1998", "NEGRO", "negro", "sedan", "mitsu_smile", "split_sedan", "alloy5", False, 9, 8, 8, 8),
    _c("MITSUBISHI", "MITSUBISHI LANCER", "1995-2000", "AMARILLO", "amarillo", "compacto", "mitsu_evo", "wing_coupe", "sport", True, 9, 10, 9, 7),
    _c("MITSUBISHI", "MITSUBISHI ECLIPSE", "1995-1999", "ROJO", "rojo", "coupe", "mitsu_smile", "eclipse_2g", "sport", True, 10, 9, 10, 7),
    _c("MITSUBISHI", "MITSUBISHI MIRAGE", "1997-2002", "AZUL", "azul", "hatch", "mitsu_smile", "hatch_tall", "alloy5", False, 8, 9, 8, 7),
    _c("MITSUBISHI", "MITSUBISHI DIAMANTE", "1997-2004", "GRIS PLATA", "plata", "lujo", "mitsu_smile", "lightbar", "multispoke", False, 9, 8, 8, 9),

    _c("VOLKSWAGEN", "VW JETTA A3", "1993-1999", "ROJO", "rojo", "boxy_3box", "vw_a3", "vw_a3_tail", "alloy5", False, 8, 9, 8, 8, True),
    _c("VOLKSWAGEN", "VW JETTA A4", "1999-2005", "AZUL MARINO", "azul_mar", "sedan", "vw_a4", "vw_a4_tail", "multispoke", False, 9, 9, 9, 9),
    _c("VOLKSWAGEN", "VW PASSAT B4", "1994-1997", "GRIS PLATA", "plata", "sedan", "vw_b4_nose", "wide_90s", "alloy5", False, 8, 8, 8, 9, True),
    _c("VOLKSWAGEN", "VW PASSAT B5", "1998-2005", "NEGRO", "negro", "lujo", "vw_a4", "vw_b5_tail", "multispoke", False, 9, 8, 9, 9),
    _c("VOLKSWAGEN", "VW POINTER SEDAN", "1998-2005", "BLANCO", "blanco", "compacto", "vw_a3", "vw_a3_tail", "hubcap", False, 7, 9, 8, 7, True),
]

CATALOGO_MARCAS = {m: [i for i, c in enumerate(MODELOS_JUGADOR) if c["marca"] == m] for m in MARCAS_ORDEN}


def _dibujar_llanta_hd(s, x, y, w_ll, h_ll, rin_tipo):
    pygame.draw.rect(s, (14, 14, 20), (x, y, w_ll, h_ll), border_radius=6)
    pygame.draw.rect(s, (36, 38, 48), (x + 4, y + 4, w_ll - 8, h_ll - 8), border_radius=4)
    rx, ry = x + w_ll // 2, y + h_ll // 2
    if rin_tipo == "sport":
        pygame.draw.circle(s, (195, 202, 218), (rx, ry), 10, 2)
        for ang in range(0, 360, 60):
            px = rx + int(math.cos(math.radians(ang)) * 9)
            py = ry + int(math.sin(math.radians(ang)) * 9)
            pygame.draw.line(s, (225, 232, 248), (rx, ry), (px, py), 2)
    elif rin_tipo == "alloy5":
        pygame.draw.circle(s, (210, 218, 232), (rx, ry), 10)
        pygame.draw.circle(s, (46, 48, 60), (rx, ry), 4)
    elif rin_tipo == "multispoke":
        pygame.draw.circle(s, (225, 230, 242), (rx, ry), 10, 2)
        pygame.draw.circle(s, (158, 166, 184), (rx, ry), 6)
    else:
        pygame.draw.circle(s, (176, 182, 194), (rx, ry), 8)


def hacer_auto_detallado(car, vista="trasera", pal_override=None):
    body, hi, lo = PAL[pal_override] if pal_override else car["colores"]
    sil = car["silueta"]
    W2, H2 = 240, 160
    s = S(W2, H2)

    pygame.draw.ellipse(s, (8, 5, 20, 210), (4, H2 - 32, W2 - 8, 30))
    pygame.draw.ellipse(s, (4, 2, 12, 235), (20, H2 - 24, W2 - 40, 20))

    tw = 34 if sil in ("compacto", "hatch") else 38
    _dibujar_llanta_hd(s, 14, H2 - 50, tw, 42, car["rin"])
    _dibujar_llanta_hd(s, W2 - 14 - tw, H2 - 50, tw, 42, car["rin"])

    cab_top, cab_in, belt_y = 16, 54, 64
    if sil == "boxy_3box":
        cab_top, cab_in, belt_y = 12, 42, 62
    elif sil == "boxy_lujo":
        cab_top, cab_in, belt_y = 12, 40, 62
    elif sil == "coupe":
        cab_top, cab_in, belt_y = 24, 64, 70
    elif sil in ("cab_fwd", "taurus_oval"):
        cab_top, cab_in, belt_y = 18, 62, 64
    elif sil == "cloud_sedan":
        cab_top, cab_in, belt_y = 16, 58, 64
    elif sil == "hatch":
        cab_top, cab_in, belt_y = 10, 44, 62
    elif sil == "lujo":
        cab_top, cab_in, belt_y = 12, 48, 62

    pygame.draw.polygon(s, body, [
        (12, belt_y + 6), (24, belt_y), (W2 - 24, belt_y), (W2 - 12, belt_y + 6),
        (W2 - 10, 128), (W2 - 22, 134), (22, 134), (10, 128)
    ])
    pygame.draw.rect(s, hi, (24, belt_y + 2, W2 - 48, 8), border_radius=4)
    pygame.draw.rect(s, WHITE, (48, belt_y + 4, W2 - 96, 3))
    pygame.draw.rect(s, lo, (12, 108, W2 - 24, 24), border_radius=8)
    pygame.draw.line(s, lo, (16, belt_y + 32), (W2 - 16, belt_y + 32), 2)

    pygame.draw.polygon(s, body, [(cab_in, cab_top), (W2 - cab_in, cab_top),
                                  (W2 - 20, belt_y + 4), (20, belt_y + 4)])
    pygame.draw.polygon(s, hi, [(cab_in, cab_top), (W2 - cab_in, cab_top),
                                (W2 - cab_in - 6, cab_top + 8), (cab_in + 6, cab_top + 8)])

    if sil == "taurus_oval":
        pygame.draw.ellipse(s, (20, 22, 44), (cab_in + 8, cab_top + 12, W2 - (cab_in + 8) * 2, belt_y - cab_top - 12))
        pygame.draw.ellipse(s, (78, 102, 168), (cab_in + 16, cab_top + 16, (W2 - (cab_in + 8) * 2) // 2, belt_y - cab_top - 20))
    else:
        pygame.draw.polygon(s, (20, 22, 44), [(cab_in + 10, cab_top + 12), (W2 - cab_in - 10, cab_top + 12),
                                              (W2 - 34, belt_y), (34, belt_y)])
        pygame.draw.polygon(s, (78, 102, 168), [(cab_in + 14, cab_top + 14), (W2 // 2 + 10, cab_top + 14),
                                                (W2 // 2 - 8, belt_y - 4), (42, belt_y - 4)])
        pygame.draw.line(s, (186, 218, 255), (cab_in + 18, cab_top + 18), (W2 // 2 - 4, cab_top + 18), 2)

    pygame.draw.rect(s, body, (4, belt_y - 10, 14, 10), border_radius=4)
    pygame.draw.rect(s, body, (W2 - 18, belt_y - 10, 14, 10), border_radius=4)

    if vista == "trasera":
        for dy in range(cab_top + 18, belt_y - 4, 6):
            pygame.draw.line(s, (46, 52, 82), (cab_in + 16, dy), (W2 - cab_in - 16, dy), 2)
        pygame.draw.line(s, lo, (48, belt_y + 4), (52, 104), 2)
        pygame.draw.line(s, lo, (W2 - 48, belt_y + 4), (W2 - 52, 104), 2)
        pygame.draw.rect(s, SILVER, (116, belt_y + 4, 8, 6))

        tr = car["trasera"]
        if tr == "lightbar":
            pygame.draw.rect(s, (190, 26, 30), (22, 72, W2 - 44, 20), border_radius=6)
            pygame.draw.rect(s, (255, 110, 75), (26, 74, W2 - 52, 6))
            pygame.draw.rect(s, (255, 225, 160), (32, 78, 28, 4))
            pygame.draw.rect(s, (255, 225, 160), (W2 - 60, 78, 28, 4))
        elif tr == "cirrus_bar":
            pygame.draw.rect(s, (196, 26, 32), (20, 70, W2 - 40, 22), border_radius=6)
            pygame.draw.rect(s, (255, 160, 95), (28, 74, W2 - 56, 4))
            pygame.draw.rect(s, SILVER, (92, 78, 56, 6))
        elif tr == "eclipse_2g":
            pygame.draw.rect(s, (200, 24, 30), (20, 72, W2 - 40, 20), border_radius=8)
            pygame.draw.rect(s, (255, 130, 80), (28, 76, W2 - 56, 6))
            pygame.draw.rect(s, (30, 24, 32), (96, 76, 48, 12), border_radius=4)
        elif tr == "taurus_bar":
            pygame.draw.ellipse(s, (196, 26, 32), (24, 70, W2 - 48, 24))
            pygame.draw.ellipse(s, (255, 140, 85), (36, 74, W2 - 72, 8))
        elif tr == "quad_round":
            pygame.draw.rect(s, (28, 24, 34), (24, 72, W2 - 48, 24), border_radius=6)
            for rx in (40, 68, W2 - 68, W2 - 40):
                pygame.draw.circle(s, (226, 34, 34), (rx, 84), 10)
                pygame.draw.circle(s, (255, 185, 110), (rx, 82), 4)
        elif tr == "jewel_bar":
            for lx in (22, W2 - 90):
                pygame.draw.rect(s, (210, 30, 36), (lx, 72, 68, 22), border_radius=6)
                pygame.draw.rect(s, SILVER, (lx, 72, 68, 4))
                pygame.draw.rect(s, (255, 220, 150), (lx + 12, 82, 36, 6))
        elif tr == "stratus_tri":
            for lx in (22, W2 - 86):
                pygame.draw.polygon(s, (212, 34, 34), [(lx, 72), (lx + 64, 76), (lx + 56, 92), (lx + 4, 92)])
                pygame.draw.rect(s, (255, 180, 90), (lx + 8, 78, 36, 6))
        elif tr == "neon_round":
            for lx in (24, W2 - 84):
                pygame.draw.rect(s, (214, 34, 34), (lx, 72, 60, 22), border_radius=10)
                pygame.draw.circle(s, (255, 170, 50), (lx + (12 if lx < 60 else 48), 82), 6)
        elif tr == "civic_ek":
            for lx in (24, W2 - 84):
                pygame.draw.rect(s, (214, 32, 32), (lx, 72, 60, 12), border_radius=4)
                pygame.draw.rect(s, (240, 242, 250), (lx + 4, 84, 52, 8))
        elif tr == "accord_cd5":
            for lx in (22, W2 - 98):
                pygame.draw.rect(s, (212, 32, 32), (lx, 72, 76, 20), border_radius=4)
                pygame.draw.rect(s, (255, 175, 65), (lx + (4 if lx < 60 else 56), 74, 16, 8))
                pygame.draw.rect(s, (245, 245, 255), (lx + (52 if lx < 60 else 8), 82, 20, 8))
        elif tr == "tsuru_b13":
            pygame.draw.rect(s, (36, 36, 44), (22, 72, W2 - 44, 20))
            for lx in (22, W2 - 90):
                pygame.draw.rect(s, (214, 36, 32), (lx, 72, 68, 20))
                pygame.draw.rect(s, (255, 175, 50), (lx + (4 if lx < 60 else 48), 74, 16, 8))
                pygame.draw.rect(s, (245, 245, 255), (lx + (44 if lx < 60 else 8), 82, 16, 8))
        elif tr == "vw_a3_tail":
            for lx in (22, W2 - 86):
                pygame.draw.rect(s, (44, 42, 52), (lx, 72, 64, 10))
                pygame.draw.rect(s, (210, 32, 36), (lx, 82, 64, 12))
        elif tr == "vw_a4_tail":
            for lx in (24, W2 - 80):
                pygame.draw.rect(s, (212, 30, 36), (lx, 70, 56, 26), border_radius=4)
                pygame.draw.rect(s, (242, 244, 250), (lx + 4, 80, 48, 6))
        elif tr == "vw_b5_tail":
            for lx in (22, W2 - 82):
                pygame.draw.rect(s, (214, 32, 36), (lx, 68, 60, 28), border_radius=6)
                pygame.draw.rect(s, (255, 210, 160), (lx + 8, 78, 44, 8))
        elif tr == "maxima_90s":
            for lx in (22, W2 - 94):
                pygame.draw.rect(s, (200, 28, 34), (lx, 72, 72, 22), border_radius=4)
                pygame.draw.rect(s, (255, 210, 140), (lx + 16, 80, 40, 6))
        elif tr == "cavalier_tail":
            pygame.draw.rect(s, (206, 30, 36), (22, 72, W2 - 44, 20), border_radius=4)
            pygame.draw.rect(s, body, (92, 72, 56, 20))
        elif tr == "wing_coupe":
            for lx in (22, W2 - 90):
                pygame.draw.polygon(s, (214, 34, 34), [(lx, 74), (lx + 68, 70), (lx + 60, 92), (lx + 4, 92)])
                pygame.draw.rect(s, (255, 180, 90), (lx + 8, 78, 48, 4))
        elif tr == "hatch_tall":
            for lx in (20, W2 - 44):
                pygame.draw.rect(s, (220, 38, 36), (lx, 34, 24, 48), border_radius=4)
                pygame.draw.rect(s, (255, 180, 90), (lx + 4, 42, 16, 10))
        else:
            for lx in (22, W2 - 98):
                pygame.draw.rect(s, (214, 40, 30), (lx, 74, 76, 18), border_radius=4)
                pygame.draw.rect(s, (255, 175, 65), (lx + (4 if lx < 60 else 52), 76, 20, 8))
                pygame.draw.rect(s, (245, 245, 255), (lx + (44 if lx < 60 else 12), 80, 20, 8))

        if car.get("moldura"):
            pygame.draw.rect(s, (26, 26, 34), (12, 108, W2 - 24, 10))
        else:
            pygame.draw.rect(s, lo, (20, 112, W2 - 40, 18), border_radius=6)

        pygame.draw.rect(s, (30, 28, 44), (100, 94, 40, 20), border_radius=4)
        pygame.draw.rect(s, (238, 240, 250), (104, 96, 32, 14))
        pygame.draw.rect(s, (56, 56, 68), (48, 124, 22, 14), border_radius=4)
        pygame.draw.rect(s, (165, 170, 190), (52, 126, 14, 4))
        if sil in ("coupe", "lujo", "cab_fwd", "boxy_lujo"):
            pygame.draw.rect(s, (56, 56, 68), (W2 - 70, 124, 22, 14), border_radius=4)
            pygame.draw.rect(s, (165, 170, 190), (W2 - 66, 126, 14, 4))
        if car["aleron"]:
            pygame.draw.rect(s, body, (24, 46, W2 - 48, 10), border_radius=4)
            pygame.draw.rect(s, hi, (28, 46, W2 - 56, 4))
            pygame.draw.rect(s, lo, (36, 54, 10, 14))
            pygame.draw.rect(s, lo, (W2 - 46, 54, 10, 14))
    else:
        pygame.draw.line(s, lo, (48, belt_y + 4), (60, 92), 2)
        pygame.draw.line(s, lo, (W2 - 48, belt_y + 4), (W2 - 60, 92), 2)
        fr = car["frente"]
        if fr == "quad_round":
            for fx in (34, 58, W2 - 58, W2 - 34):
                pygame.draw.circle(s, (220, 235, 255), (fx, 82), 10)
                pygame.draw.circle(s, WHITE, (fx, 82), 6)
        elif fr == "neon_oval":
            for fx in (28, W2 - 68):
                pygame.draw.ellipse(s, (228, 240, 255), (fx, 72, 40, 22))
                pygame.draw.ellipse(s, WHITE, (fx + 8, 76, 24, 14))
        elif fr == "taurus_oval":
            for fx in (26, W2 - 74):
                pygame.draw.ellipse(s, (230, 242, 255), (fx, 72, 48, 22))
                pygame.draw.ellipse(s, WHITE, (fx + 8, 76, 32, 14))
        elif fr in ("boxy_80s", "vw_a3", "vw_a4", "vw_b4_nose"):
            for fx in (24, W2 - 72):
                pygame.draw.rect(s, (230, 240, 255), (fx, 74, 48, 20), border_radius=2)
                pygame.draw.rect(s, (255, 200, 90), (fx + (0 if fx < 60 else 36), 76, 12, 16))
        else:
            for fx in (24, W2 - 76):
                pygame.draw.polygon(s, (225, 238, 255), [(fx, 76), (fx + 52, 72), (fx + 48, 92), (fx + 4, 92)])
                pygame.draw.rect(s, WHITE, (fx + 8, 78, 32, 8))

        if fr in ("dodge_cross", "dodge_slit"):
            pygame.draw.rect(s, (24, 24, 34), (84, 74, 72, 22), border_radius=6)
            pygame.draw.rect(s, hi, (84, 82, 72, 6))
            pygame.draw.rect(s, hi, (116, 74, 8, 22))
        elif fr in ("chrysler_wing", "chrysler_300m"):
            pygame.draw.rect(s, (28, 30, 42), (80, 74, 80, 22), border_radius=8)
            pygame.draw.line(s, SILVER, (84, 80), (156, 80), 4)
            pygame.draw.circle(s, GOLD, (120, 82), 6)
        elif fr == "chevy_bar":
            pygame.draw.rect(s, (24, 24, 34), (80, 76, 80, 20), border_radius=4)
            pygame.draw.rect(s, body, (80, 82, 80, 8))
            pygame.draw.rect(s, GOLD, (110, 80, 20, 12))
        elif fr in ("ford_oval", "ford_focus", "taurus_oval", "ford_crown"):
            pygame.draw.ellipse(s, (24, 28, 42), (86, 74, 68, 22))
            pygame.draw.ellipse(s, (24, 72, 168), (108, 78, 24, 14))
        elif fr == "mazda_v":
            pygame.draw.polygon(s, (26, 28, 38), [(84, 74), (156, 74), (144, 96), (96, 96)])
            pygame.draw.circle(s, SILVER, (120, 84), 6)
        elif fr == "nissan_slit":
            pygame.draw.rect(s, (28, 30, 40), (84, 76, 72, 18), border_radius=4)
            pygame.draw.line(s, SILVER, (88, 84), (152, 84), 4)
            pygame.draw.circle(s, SILVER, (120, 84), 6)
        elif fr in ("mitsu_smile", "mitsu_evo"):
            pygame.draw.rect(s, (22, 22, 30), (92, 76, 56, 14), border_radius=4)
            pygame.draw.polygon(s, RED, [(120, 76), (126, 84), (114, 84)])
        elif fr in ("vw_a3", "vw_a4"):
            pygame.draw.rect(s, (26, 28, 38), (80, 74, 80, 20), border_radius=4)
            for gy in (78, 84, 90):
                pygame.draw.line(s, SILVER if fr == "vw_a4" else (64, 68, 82), (84, gy), (156, gy), 2)
            pygame.draw.circle(s, SILVER, (120, 84), 10)
            pygame.draw.circle(s, (20, 60, 146), (120, 84), 6)
        elif fr == "vw_b4_nose":
            pygame.draw.circle(s, SILVER, (120, 84), 10)
            pygame.draw.circle(s, (20, 60, 146), (120, 84), 6)
        elif fr == "boxy_80s":
            pygame.draw.rect(s, (34, 36, 44), (76, 76, 88, 18))
            for gy in (80, 86, 92):
                pygame.draw.line(s, (84, 88, 100), (80, gy), (156, gy), 2)
        else:
            pygame.draw.rect(s, (26, 28, 38), (86, 76, 68, 16), border_radius=4)
            pygame.draw.rect(s, SILVER, (114, 78, 12, 12))

        if car.get("moldura"):
            pygame.draw.rect(s, (24, 24, 32), (12, 106, W2 - 24, 10))
        pygame.draw.rect(s, (18, 18, 28), (48, 106, W2 - 96, 18), border_radius=6)
        pygame.draw.rect(s, (255, 228, 140), (28, 110, 16, 10), border_radius=2)
        pygame.draw.rect(s, (255, 228, 140), (W2 - 44, 110, 16, 10), border_radius=2)

    return pygame.transform.smoothscale(s, (120, 80)).convert_alpha()


def inclinar(img, k):
    w, h = img.get_size()
    m = abs(k) + 2
    s = S(w + m * 2, h)
    for y in range(h):
        off = int((y - h / 2.0) / h * k * 2) + m
        s.blit(img, (off, y), (0, y, w, 1))
    return s.convert_alpha()


def construir_comunes(progreso_cb=None):
    cm = {}
    cm["cono"] = spr_cono()
    cm["barril"] = spr_barril()
    cm["moneda"] = spr_moneda()
    cm["nitro"] = spr_nitro()
    cm["reparar"] = spr_reparar()
    cm["cartel_r"] = spr_cartel(1)
    cm["cartel_l"] = spr_cartel(-1)
    cm["arco"] = spr_arco()
    cm["banner"] = spr_banner()
    cm["chev_r"] = spr_chevron_curva(1)
    cm["chev_l"] = spr_chevron_curva(-1)
    cm["autos"] = []
    cm["jug_sprites"] = []
    tot = len(MODELOS_JUGADOR)
    for idx, c in enumerate(MODELOS_JUGADOR):
        b = hacer_auto_detallado(c, "trasera")
        cm["autos"].append(b)
        cm["jug_sprites"].append([inclinar(b, -8), b, inclinar(b, 8)])
        if progreso_cb and (idx % 2 == 0 or idx == tot - 1):
            progreso_cb(idx + 1, tot, c["nombre"])
    cm["autos_front"] = [None] * tot
    cm["logos"] = {m: hacer_logo_marca_90s(m) for m in MARCAS_ORDEN}
    return cm


# ==============================================================================
# 20 MAPAS DISTINTOS
# ==============================================================================
MAPAS = {
    "valle": dict(
        nombre="VALLE FLORIDO", semilla=11, laps_km="3.4", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (140, 0, 12), (120, 2, 0), (100, 0, -12), (160, -3, 8), (120, 0, 0),
                (180, 4, 0), (100, 0, 20), (140, 0, -20), (160, -2, 0), (120, 3, 10), (100, 0, -10),
                (200, 4, 0), (90, 0, 0), (160, -4, 16), (120, 0, -16), (180, 3, 0), (100, 0, 12),
                (140, 5, 0), (120, 0, -12), (160, -2, 0), (140, 3, 0), (150, 0, 0)],
        atajos=[6, 14, 18],
        cielo=[(28, 92, 224), (44, 122, 245), (72, 154, 252), (126, 196, 255)],
        nubes=((255, 255, 255), (185, 210, 245)), sol=(510, 46, 22, (255, 250, 210), (255, 225, 130)),
        niebla=(108, 174, 246), reflejo_asfalto=0.22,
        mont=dict(cols=((106, 36, 198), (62, 20, 132), (150, 82, 240)), h=88, plano=False, nieve=False),
        copas=((76, 146, 44), (42, 104, 48), (26, 78, 54)), pared=(11, 60, 54),
        suelo=((40, 36, 92), [((214, 52, 84), 5), ((84, 104, 232), 4), ((150, 74, 196), 3), ((64, 176, 176), 1.5), ((96, 150, 60), 1.5)]),
        camino=((188, 194, 216), [((172, 180, 208), 4), ((206, 210, 228), 3), ((150, 156, 194), 1.5), ((224, 226, 238), 1)]),
        borde=((100, 46, 190), (150, 104, 232)),
        tierra=((150, 104, 66), [((120, 80, 50), 3), ((176, 128, 84), 3), ((100, 66, 40), 1)]),
        polvo=[(110, 170, 70), (214, 52, 84)],
        deco=[("arbol", .13, 1.9, 5.0, .62, "solid", .30), ("arbusto", .08, 1.25, 2.9, .40, "deco", 0),
              ("flor_r", .07, 1.12, 2.3, .20, "deco", 0), ("flor_p", .06, 1.12, 2.3, .20, "deco", 0),
              ("flor_b", .06, 1.12, 2.3, .20, "deco", 0), ("pilar", .012, 2.2, 4.2, .16, "solid", .8)],
    ),
    "costa": dict(
        nombre="COSTA TROPICAL", semilla=55, laps_km="3.6", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (150, 3, 6), (110, -2, -6), (160, 4, 0), (120, 0, 12), (140, -4, -12),
                (180, 3, 0), (100, 0, 0), (150, -5, 8), (120, 2, -8), (180, 4, 0), (140, -3, 0),
                (160, 5, 10), (110, 0, -10), (140, -2, 0), (160, 3, 0), (140, 0, 0)],
        atajos=[4, 9, 13],
        cielo=[(48, 128, 224), (82, 176, 238), (246, 176, 120), (255, 218, 146)],
        nubes=((255, 240, 220), (235, 165, 145)), sol=(160, 74, 30, (255, 246, 165), (255, 154, 72)),
        niebla=(230, 196, 162), reflejo_asfalto=0.35,
        mont=dict(cols=((32, 138, 186), (22, 98, 148), (74, 184, 216)), h=52, plano=False, nieve=False),
        copas=((44, 152, 82), (32, 118, 66), (22, 88, 56)), pared=(22, 82, 72),
        suelo=((236, 206, 144), [((220, 188, 126), 4), ((248, 224, 170), 4), ((40, 164, 204), 1.2)]),
        camino=((120, 126, 146), [((104, 110, 130), 4), ((140, 146, 168), 3), ((92, 98, 118), 2)]),
        borde=((40, 210, 210), (255, 245, 220)),
        tierra=((210, 174, 112), [((186, 150, 92), 3), ((232, 198, 138), 3)]),
        polvo=[(246, 224, 170), (220, 188, 126)],
        deco=[("palmera", .14, 1.5, 4.4, .56, "solid", .28), ("sombrilla", .05, 1.35, 3.0, .34, "solid", .5),
              ("arbusto", .06, 1.25, 2.8, .34, "deco", 0)],
    ),
    "bosque": dict(
        nombre="BOSQUE OTONAL", semilla=73, laps_km="3.8", nocturno=False, clima="hojas",
        tramos=[(100, 0, 0), (140, -4, 14), (110, 3, -14), (160, -5, 0), (120, 2, 10), (150, 4, -10),
                (170, -4, 0), (100, 0, 16), (130, 5, -16), (160, -3, 0), (140, 4, 12), (120, -4, -12),
                (180, 5, 0), (120, -3, 0), (160, 4, 0), (140, 0, 0)],
        atajos=[3, 8, 12],
        cielo=[(74, 62, 108), (136, 94, 112), (212, 138, 92), (242, 184, 124)],
        nubes=((248, 206, 160), (176, 118, 96)), sol=(480, 72, 24, (255, 224, 150), (240, 138, 70)),
        niebla=(216, 162, 116), reflejo_asfalto=0.25,
        mont=dict(cols=((134, 72, 48), (88, 44, 36), (184, 108, 62)), h=84, plano=False, nieve=False),
        copas=((196, 86, 36), (146, 56, 28), (102, 38, 24)), pared=(88, 38, 24),
        suelo=((128, 74, 38), [((176, 96, 36), 4), ((220, 156, 48), 3), ((96, 54, 28), 3)]),
        camino=((108, 102, 116), [((92, 86, 100), 4), ((124, 118, 132), 3), ((78, 74, 88), 2)]),
        borde=((230, 126, 36), (248, 222, 160)),
        tierra=((114, 72, 42), [((92, 56, 32), 3), ((140, 92, 54), 3)]),
        polvo=[(210, 120, 40), (170, 70, 30)],
        deco=[("arbol_o", .15, 1.7, 4.8, .62, "solid", .30), ("arbol_o2", .10, 1.5, 4.2, .54, "solid", .30),
              ("arbusto", .07, 1.25, 2.8, .38, "deco", 0)],
    ),
    "desierto": dict(
        nombre="DESIERTO SOLAR", semilla=23, laps_km="3.9", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (120, 3, 0), (100, -3, 0), (140, 5, 10), (100, 0, -10), (160, -4, 0),
                (120, 0, 24), (140, 4, 0), (100, 0, -24), (180, -5, 16), (100, 0, -16), (160, 5, 0),
                (120, -3, 0), (140, 0, 20), (120, 6, -20), (100, 0, 0), (180, -4, 12), (120, 3, -12),
                (160, 5, 0), (100, 0, 30), (140, -5, 0), (120, 0, -30), (200, 4, 0), (110, 0, 0),
                (150, -3, 0), (140, 4, 0), (150, 0, 0)],
        atajos=[5, 11, 18, 22],
        cielo=[(62, 34, 124), (150, 50, 140), (228, 84, 110), (250, 140, 70), (255, 208, 115)],
        nubes=((255, 190, 130), (180, 80, 110)), sol=(472, 80, 34, (255, 232, 130), (255, 170, 70)),
        niebla=(245, 168, 96), reflejo_asfalto=0.28,
        mont=dict(cols=((196, 88, 62), (120, 44, 56), (240, 142, 92)), h=80, plano=True, nieve=False),
        copas=((176, 98, 56), (146, 74, 50), (118, 56, 48)), pared=(122, 58, 54),
        suelo=((216, 152, 84), [((196, 128, 66), 4), ((236, 180, 108), 3), ((176, 108, 56), 2), ((248, 204, 140), 1)]),
        camino=((136, 120, 132), [((120, 104, 120), 4), ((152, 136, 148), 3), ((104, 90, 106), 2), ((170, 152, 162), 1)]),
        borde=((220, 64, 44), (246, 236, 228)),
        tierra=((176, 120, 70), [((150, 96, 56), 3), ((204, 150, 96), 3), ((124, 78, 46), 1)]),
        polvo=[(236, 190, 120), (210, 150, 84)],
        deco=[("cactus", .09, 1.5, 5.0, .28, "solid", .5), ("cactus2", .05, 1.4, 4.5, .20, "solid", .5),
              ("roca", .07, 1.3, 4.0, .42, "solid", .6), ("seco", .12, 1.2, 3.0, .30, "deco", 0)],
    ),
    "canion": dict(
        nombre="GRAN CANON", semilla=91, laps_km="4.0", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (150, 5, 18), (120, -4, -18), (170, 6, 0), (110, 0, 22), (140, -5, -22),
                (160, 4, 0), (100, 0, 0), (180, -6, 14), (120, 5, -14), (160, -4, 0), (140, 4, 0), (150, 0, 0)],
        atajos=[3, 7, 10],
        cielo=[(44, 114, 212), (92, 156, 234), (168, 206, 246), (234, 216, 184)],
        nubes=((255, 248, 238), (206, 186, 172)), sol=(140, 48, 22, (255, 246, 200), (255, 196, 110)),
        niebla=(224, 164, 126), reflejo_asfalto=0.20,
        mont=dict(cols=((186, 76, 44), (124, 42, 30), (230, 118, 72)), h=94, plano=True, nieve=False),
        copas=((164, 68, 42), (128, 50, 34), (96, 38, 28)), pared=(104, 44, 30),
        suelo=((192, 104, 62), [((164, 82, 46), 4), ((218, 134, 84), 4), ((140, 66, 38), 2)]),
        camino=((124, 112, 118), [((108, 96, 104), 4), ((142, 128, 136), 3), ((94, 82, 90), 2)]),
        borde=((232, 168, 54), (248, 240, 228)),
        tierra=((168, 96, 56), [((140, 74, 42), 3), ((194, 120, 76), 3)]),
        polvo=[(218, 134, 84), (192, 104, 62)],
        deco=[("roca", .14, 1.4, 4.5, .52, "solid", .65), ("cactus", .06, 1.5, 4.2, .26, "solid", .5),
              ("seco", .12, 1.2, 3.0, .28, "deco", 0)],
    ),
    "nieve": dict(
        nombre="MONTANA NEVADA", semilla=37, laps_km="3.7", nocturno=False, clima="nieve",
        tramos=[(100, 0, 0), (100, 4, 0), (80, -5, 0), (120, 6, 0), (100, 0, -10), (140, -4, 20),
                (100, 0, 0), (120, 6, -20), (100, -6, 0), (130, 0, 30), (100, 5, 0), (120, 0, -30),
                (160, -5, 0), (90, 4, 0), (120, 0, 16), (140, 6, -16), (100, 0, 0), (160, -4, 0),
                (110, 5, 0), (120, 0, 20), (140, -6, -20), (100, 4, 0), (160, 0, 0), (120, 5, 0),
                (150, -3, 0), (150, 0, 0)],
        atajos=[3, 12, 20, 23],
        cielo=[(74, 116, 186), (118, 158, 214), (166, 194, 230), (206, 222, 245)],
        nubes=((230, 238, 250), (165, 185, 212)), sol=None,
        niebla=(186, 208, 236), reflejo_asfalto=0.58,
        mont=dict(cols=((186, 204, 232), (104, 126, 182), (242, 248, 255)), h=96, plano=False, nieve=True),
        copas=((44, 100, 88), (30, 72, 74), (22, 54, 62)), pared=(22, 56, 64),
        suelo=((212, 226, 246), [((184, 202, 232), 4), ((245, 250, 255), 4), ((160, 184, 222), 2)]),
        camino=((104, 118, 152), [((90, 104, 138), 4), ((126, 140, 174), 3), ((78, 90, 124), 2), ((170, 186, 216), 1)]),
        borde=((60, 120, 220), (244, 250, 255)),
        tierra=((150, 120, 96), [((126, 98, 76), 3), ((176, 146, 120), 3), ((104, 80, 62), 1)]),
        polvo=[(255, 255, 255), (210, 226, 246)],
        deco=[("pino", .16, 1.8, 5.0, .55, "solid", .25), ("pino2", .08, 1.5, 4.0, .38, "solid", .25),
              ("muneco", .014, 1.4, 2.5, .22, "solid", .6), ("hielo", .05, 1.3, 3.0, .25, "deco", 0),
              ("nieve_b", .08, 1.2, 2.8, .34, "deco", 0)],
    ),
    "neon": dict(
        nombre="CIUDAD NEON", semilla=86, laps_km="4.1", nocturno=True, clima=None,
        tramos=[(100, 0, 0), (140, -3, 0), (120, 4, 8), (100, 0, -8), (160, -5, 0), (120, 0, 16),
                (140, 5, -16), (120, -2, 0), (180, 0, 22), (100, -4, -22), (160, 4, 0), (120, 0, 0),
                (180, -6, 12), (120, 0, -12), (160, 5, 0), (100, -3, 0), (180, 3, 18), (120, 0, -18),
                (160, -4, 0), (140, 4, 0), (150, 0, 0)],
        atajos=[4, 10, 16],
        cielo=[(14, 10, 42), (28, 18, 76), (58, 26, 124), (112, 38, 152)],
        nubes=None, sol=(320, 58, 28, (255, 90, 190), (140, 30, 160)),
        niebla=(44, 22, 88), reflejo_asfalto=0.45,
        mont=dict(skyline=True, h=94),
        copas=((28, 20, 68), (20, 16, 52), (16, 12, 42)), pared=(16, 12, 38),
        suelo=((24, 20, 54), [((34, 28, 74), 4), ((240, 46, 150), 0.4), ((40, 236, 208), 0.4), ((18, 14, 42), 3)]),
        camino=((78, 84, 124), [((66, 72, 110), 4), ((98, 106, 152), 3), ((54, 58, 92), 2), ((142, 154, 210), 1)]),
        borde=(PINK, CYAN),
        tierra=((68, 58, 102), [((52, 44, 82), 3), ((88, 76, 126), 3)]),
        polvo=[CYAN, PINK],
        deco=[("farola_c", .11, 1.35, 1.45, .24, "solid", .35), ("farola_p", .11, 1.35, 1.45, .24, "solid", .35),
              ("cartel_n", .04, 1.9, 3.2, .48, "solid", .5), ("pilar", .03, 2.2, 4.4, .18, "solid", .8)],
    ),
    "lluvia": dict(
        nombre="AUTOPISTA TORMENTA", semilla=104, laps_km="4.2", nocturno=True, clima="lluvia",
        tramos=[(100, 0, 0), (150, 4, 0), (130, -5, 12), (110, 0, -12), (180, 5, 0), (120, -4, 0),
                (160, 0, 20), (140, 6, -20), (150, -5, 0), (120, 4, 0), (180, -4, 10), (140, 3, -10), (160, 0, 0)],
        atajos=[4, 8, 11],
        cielo=[(12, 18, 38), (22, 32, 62), (38, 52, 88), (58, 76, 114)],
        nubes=((52, 64, 96), (24, 30, 52)), sol=None,
        niebla=(34, 46, 76), reflejo_asfalto=0.72,
        mont=dict(skyline=True, h=82),
        copas=((24, 30, 52), (18, 22, 40), (14, 18, 34)), pared=(14, 18, 34),
        suelo=((24, 30, 48), [((34, 42, 64), 4), ((54, 72, 104), 2), ((18, 22, 36), 3)]),
        camino=((62, 74, 102), [((52, 62, 88), 4), ((78, 92, 126), 3), ((118, 140, 184), 1.5)]),
        borde=((40, 170, 255), (220, 236, 255)),
        tierra=((48, 52, 72), [((38, 40, 58), 3), ((62, 68, 92), 3)]),
        polvo=[(150, 190, 235), (90, 120, 165)],
        deco=[("farola_c", .12, 1.35, 1.5, .24, "solid", .35), ("cartel_n", .04, 1.9, 3.0, .48, "solid", .5),
              ("pilar", .04, 2.0, 4.0, .18, "solid", .8)],
    ),
    "volcan": dict(
        nombre="CANON VOLCANICO", semilla=66, laps_km="4.4", nocturno=True, clima="ceniza",
        tramos=[(100, 0, 0), (140, -5, 16), (120, 6, -16), (160, -6, 0), (120, 5, 22), (140, -5, -22),
                (170, 6, 0), (110, -4, 0), (180, 5, 14), (130, -6, -14), (160, 5, 0), (140, 0, 0)],
        atajos=[3, 6, 9],
        cielo=[(28, 10, 16), (78, 18, 22), (148, 38, 22), (224, 92, 30)],
        nubes=((140, 46, 30), (70, 22, 20)), sol=(340, 96, 32, (255, 200, 70), (240, 70, 20)),
        niebla=(110, 34, 24), reflejo_asfalto=0.38,
        mont=dict(cols=((58, 28, 32), (32, 16, 20), (132, 46, 32)), h=92, plano=False, nieve=False),
        copas=((46, 22, 24), (32, 16, 18), (22, 12, 14)), pared=(24, 12, 14),
        suelo=((48, 28, 28), [((32, 18, 20), 4), ((236, 86, 24), 1.0), ((255, 158, 40), 0.5)]),
        camino=((64, 58, 66), [((52, 46, 54), 4), ((82, 74, 84), 3), ((42, 38, 44), 2)]),
        borde=((255, 96, 24), (255, 210, 70)),
        tierra=((72, 42, 34), [((52, 30, 24), 3), ((112, 54, 34), 3)]),
        polvo=[(255, 110, 30), (90, 60, 56)],
        deco=[("roca_lava", .14, 1.4, 4.4, .54, "solid", .65), ("pilar", .04, 1.8, 3.8, .18, "solid", .8)],
    ),
    "circuito": dict(
        nombre="CIRCUITO PRO GP", semilla=99, laps_km="4.5", nocturno=False, clima=None,
        tramos=[(120, 0, 0), (160, 4, 0), (140, -5, 0), (180, 6, 8), (120, 0, -8), (160, -6, 0),
                (140, 5, 0), (160, -4, 0), (180, 6, 0), (120, -5, 0), (160, 4, 0), (160, 0, 0)],
        atajos=[3, 6, 9],
        cielo=[(30, 56, 124), (62, 102, 180), (124, 158, 218), (216, 188, 174)],
        nubes=((250, 236, 224), (178, 170, 192)), sol=(500, 60, 22, (255, 242, 196), (255, 182, 110)),
        niebla=(156, 172, 204), reflejo_asfalto=0.25,
        mont=dict(estadio=True, h=76),
        copas=((44, 52, 82), (34, 40, 64), (26, 30, 50)), pared=(28, 34, 56),
        suelo=((48, 128, 56), [((38, 108, 46), 4), ((64, 150, 72), 3)]),
        camino=((76, 80, 92), [((66, 70, 82), 4), ((92, 96, 110), 3), ((56, 60, 72), 2)]),
        borde=((226, 34, 44), (248, 248, 252)),
        tierra=((120, 112, 104), [((96, 90, 82), 3), ((144, 136, 126), 3)]),
        polvo=[(180, 180, 190), (80, 140, 80)],
        deco=[("grada", .08, 2.0, 4.0, 1.05, "solid", .5), ("farola_c", .10, 1.35, 1.45, .24, "solid", .35),
              ("cartel_n", .05, 1.7, 2.8, .48, "solid", .5)],
    ),
    "tokio": dict(
        nombre="TOKIO NOCTURNO", semilla=112, laps_km="4.3", nocturno=True, clima=None,
        tramos=[(100, 0, 0), (140, 5, 0), (120, -6, 10), (160, 4, -10), (140, -5, 0), (180, 6, 14),
                (110, 0, -14), (150, -4, 0), (160, 5, 0), (120, 0, 0)],
        atajos=[2, 5, 8],
        cielo=[(10, 8, 34), (24, 16, 64), (48, 22, 104), (96, 34, 138)],
        nubes=None, sol=None, niebla=(38, 20, 80), reflejo_asfalto=0.55,
        mont=dict(skyline=True, h=96),
        copas=((26, 20, 62), (18, 14, 48), (14, 10, 36)), pared=(14, 10, 34),
        suelo=((20, 18, 48), [((30, 26, 68), 4), ((40, 236, 208), 0.5), ((240, 46, 150), 0.5)]),
        camino=((68, 74, 114), [((56, 62, 98), 4), ((88, 96, 142), 3), ((132, 144, 198), 1)]),
        borde=(YELLOW, CYAN),
        tierra=((58, 50, 92), [((44, 38, 72), 3), ((76, 66, 114), 3)]),
        polvo=[CYAN, YELLOW],
        deco=[("farola_p", .13, 1.35, 1.45, .24, "solid", .35), ("cartel_n", .07, 1.7, 3.0, .50, "solid", .5)],
    ),
    "alpes": dict(
        nombre="ALPES SUIZOS", semilla=124, laps_km="4.1", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (150, 4, 18), (120, -5, -18), (170, 5, 12), (130, -4, -12), (160, 6, 0),
                (140, -5, 16), (120, 4, -16), (160, 0, 0)],
        atajos=[2, 5, 7],
        cielo=[(38, 108, 220), (88, 156, 240), (156, 204, 250), (218, 238, 255)],
        nubes=((255, 255, 255), (195, 215, 245)), sol=(520, 48, 20, (255, 252, 218), (255, 230, 150)),
        niebla=(168, 206, 244), reflejo_asfalto=0.22,
        mont=dict(cols=((120, 148, 186), (74, 96, 142), (178, 204, 236)), h=96, plano=False, nieve=True),
        copas=((34, 116, 64), (24, 86, 50), (18, 66, 40)), pared=(18, 62, 42),
        suelo=((64, 144, 62), [((48, 122, 48), 4), ((88, 168, 78), 4), ((244, 244, 248), 0.5)]),
        camino=((118, 124, 140), [((102, 108, 124), 4), ((136, 142, 158), 3)]),
        borde=((226, 48, 48), (248, 248, 252)),
        tierra=((134, 102, 68), [((110, 82, 54), 3), ((162, 126, 86), 3)]),
        polvo=[(88, 168, 78), (200, 200, 210)],
        deco=[("pino_v", .16, 1.6, 4.8, .54, "solid", .25), ("arbusto", .08, 1.25, 2.8, .38, "deco", 0)],
    ),
    "sahara": dict(
        nombre="DUNAS DEL SAHARA", semilla=137, laps_km="4.2", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (160, -4, 16), (120, 5, -16), (170, -5, 14), (130, 4, -14), (160, -3, 0),
                (140, 6, 12), (120, -4, -12), (150, 0, 0)],
        atajos=[2, 4, 6],
        cielo=[(44, 122, 214), (112, 174, 236), (222, 212, 166), (248, 224, 152)],
        nubes=((255, 248, 225), (220, 198, 166)), sol=(460, 56, 26, (255, 248, 190), (255, 200, 96)),
        niebla=(240, 210, 148), reflejo_asfalto=0.30,
        mont=dict(cols=((224, 168, 86), (182, 126, 56), (246, 204, 124)), h=72, plano=False, nieve=False),
        copas=((204, 148, 72), (172, 118, 56), (142, 96, 48)), pared=(148, 102, 52),
        suelo=((236, 188, 102), [((218, 166, 82), 4), ((248, 210, 132), 4)]),
        camino=((128, 116, 120), [((112, 100, 106), 4), ((148, 134, 140), 3)]),
        borde=((230, 150, 40), (250, 240, 215)),
        tierra=((196, 144, 78), [((170, 120, 62), 3), ((220, 170, 100), 3)]),
        polvo=[(248, 210, 132), (218, 166, 82)],
        deco=[("roca", .10, 1.4, 4.4, .48, "solid", .6), ("seco", .12, 1.2, 3.0, .30, "deco", 0)],
    ),
    "selva": dict(
        nombre="SELVA MAYA", semilla=149, laps_km="4.0", nocturno=False, clima="lluvia",
        tramos=[(100, 0, 0), (130, 5, 10), (110, -6, -10), (150, 5, 0), (120, -4, 14), (140, 6, -14),
                (160, -5, 0), (120, 4, 0), (140, 0, 0)],
        atajos=[2, 5, 7],
        cielo=[(30, 96, 112), (56, 136, 142), (104, 174, 164), (168, 214, 194)],
        nubes=((218, 238, 228), (136, 172, 166)), sol=None,
        niebla=(132, 182, 166), reflejo_asfalto=0.52,
        mont=dict(cols=((28, 96, 62), (18, 66, 44), (48, 136, 84)), h=88, plano=False, nieve=False),
        copas=((24, 104, 46), (18, 78, 36), (12, 58, 28)), pared=(14, 56, 30),
        suelo=((34, 104, 46), [((24, 82, 34), 4), ((52, 134, 60), 4), ((216, 178, 54), 0.6)]),
        camino=((92, 98, 104), [((78, 84, 90), 4), ((110, 118, 126), 3)]),
        borde=((56, 188, 92), (236, 218, 140)),
        tierra=((102, 74, 46), [((82, 58, 34), 3), ((126, 94, 60), 3)]),
        polvo=[(52, 134, 60), (102, 74, 46)],
        deco=[("palmera", .12, 1.5, 4.4, .58, "solid", .28), ("arbol", .12, 1.8, 4.8, .62, "solid", .30),
              ("pilar", .04, 1.8, 3.6, .22, "solid", .8)],
    ),
    "glaciar": dict(
        nombre="GLACIAR AURORA", semilla=163, laps_km="4.3", nocturno=True, clima="nieve", aurora=True,
        tramos=[(100, 0, 0), (140, -5, 12), (120, 6, -12), (160, -5, 0), (120, 4, 16), (140, -6, -16),
                (160, 5, 0), (120, -4, 0), (140, 0, 0)],
        atajos=[2, 5, 7],
        cielo=[(10, 18, 44), (16, 34, 72), (24, 64, 104), (44, 108, 140)],
        nubes=None, sol=None, niebla=(48, 106, 142), reflejo_asfalto=0.72,
        mont=dict(cols=((104, 168, 214), (58, 108, 158), (174, 224, 250)), h=92, plano=False, nieve=True),
        copas=((26, 68, 96), (18, 50, 76), (14, 38, 60)), pared=(16, 42, 66),
        suelo=((166, 208, 240), [((134, 184, 224), 4), ((214, 238, 255), 4)]),
        camino=((84, 118, 158), [((68, 100, 140), 4), ((112, 148, 190), 3)]),
        borde=((40, 236, 208), (220, 246, 255)),
        tierra=((110, 140, 176), [((88, 116, 150), 3), ((140, 170, 206), 3)]),
        polvo=[(214, 238, 255), (40, 236, 208)],
        deco=[("hielo", .14, 1.3, 4.0, .38, "solid", .55), ("pino", .10, 1.7, 4.5, .52, "solid", .25)],
    ),
    "campo": dict(
        nombre="CAMPOS LAVANDA", semilla=177, laps_km="3.5", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (150, 3, 8), (120, -3, -8), (160, 4, 0), (130, -4, 10), (150, 3, -10),
                (160, -3, 0), (140, 0, 0)],
        atajos=[2, 4, 6],
        cielo=[(64, 92, 186), (118, 128, 214), (192, 168, 224), (242, 204, 196)],
        nubes=((255, 242, 248), (204, 182, 214)), sol=(490, 62, 24, (255, 244, 206), (255, 190, 140)),
        niebla=(196, 176, 218), reflejo_asfalto=0.24,
        mont=dict(cols=((122, 92, 164), (84, 58, 124), (168, 134, 204)), h=78, plano=False, nieve=False),
        copas=((94, 68, 138), (70, 50, 108), (52, 38, 86)), pared=(54, 42, 86),
        suelo=((114, 72, 158), [((148, 96, 196), 5), ((88, 56, 126), 4), ((72, 136, 68), 1.5)]),
        camino=((150, 146, 170), [((134, 130, 154), 4), ((170, 166, 190), 3)]),
        borde=((186, 110, 236), (246, 234, 250)),
        tierra=((138, 108, 96), [((116, 88, 78), 3), ((164, 132, 118), 3)]),
        polvo=[(148, 96, 196), (200, 180, 220)],
        deco=[("arbol", .10, 1.8, 4.6, .58, "solid", .30), ("flor_p", .14, 1.15, 2.8, .22, "deco", 0),
              ("arbusto", .08, 1.3, 3.0, .38, "deco", 0)],
    ),
    "puerto": dict(
        nombre="PUERTO NOCTURNO", semilla=188, laps_km="4.2", nocturno=True, clima=None,
        tramos=[(100, 0, 0), (150, -4, 0), (120, 5, 8), (160, -5, -8), (130, 4, 0), (160, -4, 10),
                (140, 5, -10), (150, 0, 0)],
        atajos=[2, 4, 6],
        cielo=[(18, 24, 48), (34, 46, 82), (62, 74, 112), (108, 96, 118)],
        nubes=((92, 94, 126), (48, 52, 82)), sol=None,
        niebla=(58, 66, 98), reflejo_asfalto=0.52,
        mont=dict(estadio=True, h=82),
        copas=((32, 38, 62), (24, 28, 48), (18, 22, 38)), pared=(18, 22, 38),
        suelo=((48, 54, 72), [((38, 42, 58), 4), ((68, 76, 98), 3)]),
        camino=((84, 88, 106), [((70, 74, 92), 4), ((102, 108, 128), 3)]),
        borde=(ORANGE, WHITE),
        tierra=((68, 66, 76), [((52, 50, 60), 3), ((86, 84, 96), 3)]),
        polvo=[ORANGE, (120, 126, 148)],
        deco=[("farola_c", .12, 1.35, 1.5, .24, "solid", .35), ("pilar", .06, 1.8, 3.6, .20, "solid", .8),
              ("cartel_n", .04, 1.9, 3.2, .48, "solid", .5)],
    ),
    "luna": dict(
        nombre="AUTOPISTA LUNAR", semilla=201, laps_km="4.6", nocturno=True, clima=None,
        tramos=[(100, 0, 0), (140, 4, 18), (120, -5, -18), (160, 6, 20), (120, -6, -20), (160, 5, 0),
                (140, -5, 14), (120, 4, -14), (150, 0, 0)],
        atajos=[2, 4, 7],
        cielo=[(4, 4, 14), (8, 10, 26), (14, 18, 44), (22, 28, 64)],
        nubes=None, sol=(140, 44, 26, (120, 210, 255), (40, 110, 220)),
        niebla=(20, 24, 52), reflejo_asfalto=0.45,
        mont=dict(cols=((84, 88, 106), (48, 52, 68), (134, 140, 162)), h=78, plano=False, nieve=False),
        copas=((42, 44, 58), (30, 32, 44), (22, 24, 34)), pared=(24, 26, 38),
        suelo=((74, 78, 96), [((56, 60, 76), 4), ((102, 108, 128), 4), ((40, 236, 208), 0.3)]),
        camino=((52, 58, 86), [((42, 48, 72), 4), ((70, 78, 114), 3)]),
        borde=(CYAN, PINK),
        tierra=((64, 66, 84), [((48, 50, 66), 3), ((88, 90, 112), 3)]),
        polvo=[(134, 140, 162), CYAN],
        deco=[("roca_s", .14, 1.4, 4.5, .44, "solid", .6), ("farola_c", .09, 1.35, 1.5, .24, "solid", .35)],
    ),
    "sakura": dict(
        nombre="PASEO SAKURA", semilla=215, laps_km="3.5", nocturno=False, clima="petalos",
        tramos=[(100, 0, 0), (150, -4, 10), (120, 4, -10), (160, -5, 0), (120, 5, 12), (140, -4, -12),
                (160, 4, 0), (140, 0, 0)],
        atajos=[2, 4, 6],
        cielo=[(92, 142, 234), (148, 182, 246), (222, 198, 228), (252, 220, 234)],
        nubes=((255, 246, 250), (228, 196, 214)), sol=(480, 54, 24, (255, 248, 230), (255, 190, 210)),
        niebla=(236, 204, 222), reflejo_asfalto=0.26,
        mont=dict(cols=((128, 118, 166), (86, 78, 122), (180, 164, 214)), h=84, plano=False, nieve=False),
        copas=((236, 134, 174), (204, 102, 146), (170, 78, 120)), pared=(140, 68, 104),
        suelo=((66, 126, 68), [((50, 106, 52), 4), ((244, 158, 192), 2.5), ((255, 206, 226), 1.5)]),
        camino=((138, 134, 152), [((122, 118, 136), 4), ((158, 154, 172), 3)]),
        borde=((240, 110, 164), (255, 244, 248)),
        tierra=((144, 104, 84), [((118, 82, 66), 3), ((172, 128, 104), 3)]),
        polvo=[(244, 158, 192), (255, 220, 234)],
        deco=[("sakura", .16, 1.7, 4.8, .62, "solid", .30), ("flor_r", .08, 1.15, 2.6, .20, "deco", 0)],
    ),
    "atardecer": dict(
        nombre="RUTA ATARDECER", semilla=229, laps_km="4.0", nocturno=False, clima=None,
        tramos=[(100, 0, 0), (160, 3, 0), (130, -4, 10), (170, 5, -10), (130, -4, 0), (160, 4, 12),
                (140, -5, -12), (160, 0, 0)],
        atajos=[2, 4, 6],
        cielo=[(48, 18, 84), (118, 28, 106), (206, 58, 96), (252, 136, 62), (255, 208, 96)],
        nubes=((255, 190, 120), (170, 54, 96)), sol=(320, 74, 34, (255, 236, 120), (255, 110, 70)),
        niebla=(230, 118, 88), reflejo_asfalto=0.45,
        mont=dict(cols=((76, 26, 78), (44, 14, 52), (126, 44, 98)), h=78, plano=True, nieve=False),
        copas=((52, 18, 62), (38, 12, 48), (26, 8, 36)), pared=(28, 10, 38),
        suelo=((82, 34, 78), [((62, 24, 60), 4), ((112, 46, 98), 3), ((240, 100, 70), 0.6)]),
        camino=((88, 76, 106), [((74, 62, 92), 4), ((108, 94, 128), 3)]),
        borde=(ORANGE, PINK),
        tierra=((98, 52, 74), [((76, 38, 56), 3), ((124, 68, 94), 3)]),
        polvo=[ORANGE, PINK],
        deco=[("palmera", .14, 1.5, 4.4, .56, "solid", .28), ("pilar", .03, 2.0, 4.0, .18, "solid", .8)],
    ),
}

ORDEN = [
    "valle", "costa", "bosque", "desierto", "canion",
    "nieve", "neon", "lluvia", "volcan", "circuito",
    "tokio", "alpes", "sahara", "selva", "glaciar",
    "campo", "puerto", "luna", "sakura", "atardecer",
]

COPAS = [
    dict(key="copa_1", nombre="NIVEL 1: COPA NOVATO", mapas=["valle", "costa", "campo", "bosque"], vueltas=2, dif=0,
         premio="TROFEO BRONCE"),
    dict(key="copa_2", nombre="NIVEL 2: COPA AVENTURA", mapas=["desierto", "sahara", "canion", "selva"], vueltas=2, dif=1,
         premio="TROFEO PLATA"),
    dict(key="copa_3", nombre="NIVEL 3: COPA CLIMA", mapas=["alpes", "nieve", "sakura", "lluvia"], vueltas=3, dif=2,
         premio="TROFEO ORO"),
    dict(key="copa_4", nombre="NIVEL 4: GP LEYENDA", mapas=["tokio", "puerto", "glaciar", "volcan", "luna", "circuito"], vueltas=3, dif=3,
         premio="COPA LEYENDA"),
]


def aplicar_reflejo_asfalto(tex, col_cielo, intensidad):
    t = tex.copy()
    w, h = t.get_size()
    overlay = S(w, h)
    a_max = int(255 * intensidad)
    for x in range(w):
        nx = abs((x - w / 2.0) / (w / 2.0))
        a = int(a_max * (0.25 + 0.75 * (nx ** 1.6)))
        overlay.fill((*col_cielo, a), (x, 0, 1, h))
    for _ in range(28):
        px = random.randrange(w)
        py = random.randrange(h)
        overlay.fill((255, 255, 255, int(a_max * 0.75)), (px, py, 2, 1))
    t.blit(overlay, (0, 0))
    return t


class Tema:
    def __init__(self, key):
        c = MAPAS[key]
        rng = random.Random(c["semilla"] * 7 + 1)
        self.nocturno = c.get("nocturno", False)
        self.clima = c.get("clima")
        self.sky = hacer_cielo_degradado(W, HORIZON, c["cielo"], c.get("nubes"),
                                         self.nocturno and self.clima != "lluvia", c.get("aurora", False), rng)
        if c["sol"]:
            sx, sy, r, c1, c2 = c["sol"]
            halo = S(r * 6, r * 6)
            for k in range(6, 0, -1):
                pygame.draw.circle(halo, (*c2, 18), (r * 3, r * 3), int(r * (1.0 + k * 0.35)))
            self.sky.blit(halo, (sx - r * 3, sy - r * 3))
            pygame.draw.circle(self.sky, c2, (sx, sy), r)
            pygame.draw.circle(self.sky, c1, (sx, sy - 4), r - 8)
            for yy in range(sy + 4, sy + r, 6):
                self.sky.fill(c["cielo"][-2], (sx - r, yy, r * 2, 2))
        self.sky = self.sky.convert()
        pygame.event.pump()
        self.niebla = c["niebla"]
        m = c["mont"]
        if m.get("skyline"):
            self.mont = hacer_skyline_neon(rng, 1280, m["h"]).convert_alpha()
        elif m.get("estadio"):
            self.mont = hacer_skyline_estadio(rng, 1280, m["h"]).convert_alpha()
        else:
            self.mont = hacer_montanas(rng, 1280, m["h"], m["cols"], m["plano"], m["nieve"]).convert_alpha()
        self.mont_y = 94 - m["h"]
        self.copas = hacer_copas(rng, 1280, 56, c["copas"], c["pared"]).convert_alpha()
        pygame.event.pump()
        self.pared = c["pared"]
        self.borde = c["borde"]
        self.polvo = c["polvo"]
        self.deco = c["deco"]
        g = tex_puntos(256, 256, c["suelo"][0], c["suelo"][1], rng, 0.85).convert()
        self.g_rows = [filas(g), filas(oscurecer(g, 0.88).convert())]
        r_base = tex_puntos(384, 256, c["camino"][0], c["camino"][1], rng, 0.8).convert()
        r = aplicar_reflejo_asfalto(r_base, c["cielo"][-1], c["reflejo_asfalto"]).convert()
        r2 = oscurecer(r, 0.90).convert()
        self.r_rows = [filas(r), filas(r2)]
        self.r_avg = [prom_color(r), prom_color(r2)]
        pygame.event.pump()
        d = tex_puntos(128, 128, c["tierra"][0], c["tierra"][1], rng, 0.8).convert()
        self.d_rows = filas(d)
        self.fog_surf = pygame.Surface((W, H)).convert()
        self.fog_surf.fill(self.niebla)
        self.spr = {}
        sp = self.spr
        needed = {d_item[0] for d_item in self.deco}
        sp["roca_s"] = spr_roca(rng, (112, 114, 132), (160, 162, 182), (78, 80, 98), 36, 24)
        if "arbol" in needed:
            sp["arbol"] = spr_arbol(rng, ((28, 88, 38), (58, 138, 42), (112, 180, 52)), (206, 34, 56))
        if "sakura" in needed:
            sp["sakura"] = spr_arbol(rng, ((210, 96, 146), (242, 148, 186), (255, 206, 226)), (255, 240, 246))
        if "arbol_o" in needed:
            sp["arbol_o"] = spr_arbol(rng, ((160, 56, 20), (216, 102, 28), (244, 164, 44)), None)
        if "arbol_o2" in needed:
            sp["arbol_o2"] = spr_arbol(rng, ((124, 28, 22), (178, 46, 34), (224, 92, 48)), None)
        if "arbusto" in needed:
            sp["arbusto"] = spr_arbusto(rng, (30, 96, 40), (70, 146, 50), [(214, 52, 84), (240, 120, 170), (240, 220, 80)])
        if "flor_r" in needed:
            sp["flor_r"] = spr_flor(rng, (224, 40, 84))
        if "flor_p" in needed:
            sp["flor_p"] = spr_flor(rng, (150, 62, 204))
        if "flor_b" in needed:
            sp["flor_b"] = spr_flor(rng, (60, 140, 236))
        if "flor_t" in needed:
            sp["flor_t"] = spr_flor(rng, (50, 186, 172))
        if "pilar" in needed:
            sp["pilar"] = spr_pilar()
        if "palmera" in needed:
            sp["palmera"] = spr_palmera(rng)
        if "sombrilla" in needed:
            sp["sombrilla"] = spr_sombrilla(rng)
        if "cactus" in needed:
            sp["cactus"] = spr_cactus()
        if "cactus2" in needed:
            sp["cactus2"] = spr_cactus(32, 60)
        if "roca" in needed:
            sp["roca"] = spr_roca(rng, (176, 92, 56), (226, 140, 90), (120, 58, 44))
        if "seco" in needed:
            sp["seco"] = spr_arbusto_seco(rng)
        if "pino" in needed:
            sp["pino"] = spr_pino(rng)
        if "pino2" in needed:
            sp["pino2"] = spr_pino(rng, 48, 80)
        if "pino_v" in needed:
            sp["pino_v"] = spr_pino(rng, 64, 110, ((22, 84, 54), (44, 134, 78)), False)
        if "muneco" in needed:
            sp["muneco"] = spr_muneco()
        if "hielo" in needed:
            sp["hielo"] = spr_hielo()
        if "nieve_b" in needed:
            sp["nieve_b"] = spr_nieve_b(rng)
        if "roca_lava" in needed:
            sp["roca_lava"] = spr_roca_lava(rng)
        if "grada" in needed:
            sp["grada"] = spr_grada()
        if "farola_c" in needed:
            sp["farola_c"] = spr_farola_neon(CYAN)
        if "farola_p" in needed:
            sp["farola_p"] = spr_farola_neon(PINK)
        if "cartel_n" in needed:
            sp["cartel_n"] = spr_cartel_neon(rng)


class Spr:
    __slots__ = ("img", "off", "wn", "kind", "alive", "dmg", "hb", "fase")

    def __init__(self, img, off, wn, kind="deco", dmg=0, hb=0.7):
        self.img = img
        self.off = off
        self.wn = wn
        self.kind = kind
        self.alive = True
        self.dmg = dmg
        self.hb = hb
        self.fase = random.random() * 6.28


class Seg:
    __slots__ = ("i", "y1", "y2", "curve", "z1", "alt", "spr", "cars", "pad", "fin", "side", "stp",
                 "blk", "ap", "x1", "Y1", "w1", "x2", "Y2", "w2", "clip", "fog", "skid")

    def __init__(self, i, y1, y2, curve):
        self.i = i
        self.y1 = y1
        self.y2 = y2
        self.curve = curve
        self.z1 = i * SEG_LEN
        self.alt = (i // 3) & 1
        self.spr = []
        self.cars = []
        self.pad = False
        self.fin = False
        self.side = 0
        self.stp = 0.0
        self.blk = 0
        self.ap = -1
        self.x1 = self.Y1 = self.w1 = self.x2 = self.Y2 = self.w2 = 0.0
        self.clip = H
        self.fog = 0.0
        self.skid = None


def ease_in(a, b, p):
    return a + (b - a) * p * p


def ease_io(a, b, p):
    return a + (b - a) * ((-math.cos(p * math.pi) / 2) + 0.5)


class Pista:
    def __init__(self, key, tema, comunes):
        self.key = key
        self.cfg = MAPAS[key]
        self.th = tema
        self.nombre = self.cfg["nombre"]
        self.img = dict(comunes)
        self.img.update(tema.spr)
        rng = random.Random(self.cfg["semilla"])
        self.segs = []
        self.tr = []
        self.par_m = 0.0
        self.par_c = 0.0
        self.cache_g = {}
        self.sc = {}
        for (n, c, h) in self.cfg["tramos"]:
            ini = len(self.segs)
            self._camino(n // 4, n // 2, n - n // 4 - n // 2, c, h)
            self.tr.append((ini, len(self.segs), c))
        self._camino(25, 25, 25, 0, -self._ult_y() / SEG_LEN)
        while len(self.segs) % 6:
            self._add(0, self._ult_y())
        self.n = len(self.segs)
        self.largo = self.n * SEG_LEN
        self.atajos = []
        self._atajos(rng)
        self._escenario(rng)
        self._items(rng)
        self._mini()
        self.lista_items = [sp for s in self.segs for sp in s.spr if sp.kind in ("obst", "coin", "nitro", "repair")]

    def _ult_y(self):
        return self.segs[-1].y2 if self.segs else 0.0

    def _add(self, curve, y):
        n = len(self.segs)
        self.segs.append(Seg(n, self._ult_y(), y, curve))

    def _camino(self, enter, hold, leave, curve, hill):
        sy = self._ult_y()
        ey = sy + hill * SEG_LEN
        tot = float(enter + hold + leave)
        for n in range(enter):
            self._add(ease_in(0, curve, n / float(max(1, enter))), ease_io(sy, ey, n / tot))
        for n in range(hold):
            self._add(curve, ease_io(sy, ey, (enter + n) / tot))
        for n in range(leave):
            self._add(ease_io(curve, 0, n / float(max(1, leave))), ease_io(sy, ey, (enter + hold + n) / tot))

    def _atajos(self, rng):
        n = len(self.segs)
        for k, ti in enumerate(self.cfg["atajos"]):
            ini, fin, curve = self.tr[ti]
            a = max(30, ini - 5)
            b = min(n - 130, max(fin + 5, a + 110))
            side = 1 if curve > 0 else -1
            self.atajos.append((a, b, side))
            for i in range(a - 30, b + 14):
                s = self.segs[i % n]
                s.blk = side
                if i <= b:
                    s.ap = k
            for i in range(a, b):
                s = self.segs[i]
                s.side = side
                s.stp = max(0.0, min(1.0, (i - a) / 10.0, (b - i) / 10.0))
            im = self.img
            self.segs[a - 30].spr.append(Spr(im["cartel_r" if side > 0 else "cartel_l"], side * 1.22, .34))
            self.segs[a - 14].spr.append(Spr(im["cartel_r" if side > 0 else "cartel_l"], side * 1.22, .34))
            self.segs[a + 6].spr.append(Spr(im["arco"], side * 1.72, 1.3))
            for i in range(a + 10, b - 6, 14):
                self.segs[i].spr.append(Spr(self.img["roca_s"], side * rng.uniform(1.3, 2.1), .22, "obst", 8, .8))

    def _escenario(self, rng):
        im = self.img
        deco = self.th.deco
        for s in self.segs:
            for lado in (-1, 1):
                for (nom, tasa, o0, o1, wn, kind, hb) in deco:
                    if rng.random() < tasa:
                        off = lado * rng.uniform(o0, o1)
                        if s.blk == lado:
                            off = lado * rng.uniform(3.3, 5.2)
                        s.spr.append(Spr(im[nom], off, wn * rng.uniform(0.85, 1.2), kind, 12 if kind == "solid" else 0, hb or 0.7))
        for (ini, fin, curve) in self.tr:
            if abs(curve) >= 4:
                lado_ext = -1 if curve > 0 else 1
                spr_c = im["chev_r" if curve > 0 else "chev_l"]
                for i in range(max(10, ini - 8), min(self.n - 10, fin), 14):
                    if self.segs[i].blk == 0:
                        self.segs[i].spr.append(Spr(spr_c, lado_ext * 1.18, 0.22, "deco"))
        for i in (0, 1):
            self.segs[i].fin = True
        self.segs[3].spr.append(Spr(im["banner"], 0.0, 2.7))

    def _items(self, rng):
        n = self.n
        im = self.img
        i = 120
        while i < n - 130:
            s = self.segs[i]
            if rng.random() < 0.042 and s.blk == 0:
                tipo = rng.choice(("cono", "cono", "barril", "roca_s"))
                dmg = {"cono": 4, "barril": 9, "roca_s": 12}[tipo]
                wn = {"cono": .13, "barril": .17, "roca_s": .22}[tipo]
                off0 = rng.uniform(-0.8, 0.8)
                for g in range(rng.choice((1, 1, 2, 3))):
                    self.segs[i + g * 2].spr.append(Spr(im[tipo], clamp(off0 + g * 0.22, -0.9, 0.9), wn, "obst", dmg, .8))
                i += 16
            i += 1
        for k in range(150, n - 150, 130):
            if self.segs[k].blk:
                continue
            lane = rng.choice((-0.55, 0.0, 0.55))
            for j in range(6):
                self.segs[k + j * 3].spr.append(Spr(im["moneda"], lane + 0.12 * math.sin(j), .13, "coin"))
        for k in range(260, n - 150, 340):
            self.segs[k].spr.append(Spr(im["nitro"], rng.uniform(-0.7, 0.7), .13, "nitro"))
        for k in range(500, n - 150, 760):
            self.segs[k].spr.append(Spr(im["reparar"], rng.uniform(-0.6, 0.6), .16, "repair"))
        for (ini, fin, c) in self.tr:
            if c == 0 and fin - ini >= 100 and ini > 60 and fin < n - 140:
                m = (ini + fin) // 2
                for j in range(4):
                    self.segs[m + j].pad = True
        for (a, b, side) in self.atajos:
            for j in range(4):
                self.segs[a - 12 + j].pad = True

    def _mini(self):
        tot = sum(s.curve for s in self.segs)
        K = (2 * math.pi / tot) if abs(tot) > 50 else 0.0
        h = x = y = 0.0
        pts = []
        for s in self.segs:
            h += s.curve * K
            x += math.cos(h)
            y += math.sin(h)
            pts.append((x, y))
        ex, ey = pts[-1]
        n = len(pts)
        pts = [(px - ex * i / n, py - ey * i / n) for i, (px, py) in enumerate(pts)]
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        mw, mh = max(xs) - min(xs), max(ys) - min(ys)
        sc = 56.0 / max(1e-6, max(mw, mh))
        ox = 34 - (min(xs) + mw / 2.0) * sc
        oy = 34 - (min(ys) + mh / 2.0) * sc
        self.mpts = [(int(px * sc + ox), int(py * sc + oy)) for px, py in pts]
        self.mini = pygame.Surface((68, 68), pygame.SRCALPHA)
        pygame.draw.rect(self.mini, (36, 26, 68, 210), (0, 0, 68, 68), border_radius=8)
        pygame.draw.rect(self.mini, (110, 96, 175, 220), (0, 0, 68, 68), 2, border_radius=8)
        for i in range(0, n, 6):
            pygame.draw.line(self.mini, (150, 134, 210), self.mpts[i], self.mpts[(i + 6) % n], 2)
        pygame.draw.circle(self.mini, (255, 255, 255), self.mpts[0], 3)

    def reiniciar(self):
        for s in self.segs:
            s.cars = []
            s.skid = None
        for sp in self.lista_items:
            sp.alive = True
        self.par_m = self.par_c = 0.0

    def scroll(self, curve, sp, dt):
        self.par_m += curve * sp * dt * 12.0
        self.par_c += curve * sp * dt * 28.0

    def seg_en(self, pos):
        return self.segs[int(pos // SEG_LEN) % self.n]

    def colocar(self, a):
        s = self.segs[int(a.pos // SEG_LEN) % self.n]
        if s is not a.seg:
            if a.seg is not None:
                try:
                    a.seg.cars.remove(a)
                except ValueError:
                    pass
            s.cars.append(a)
            a.seg = s

    def dibujar(self, cv, cam, px, t=0.0):
        th = self.th
        segs = self.segs
        n = self.n
        L = self.largo
        blit = cv.blit
        fill = cv.fill
        escala = pygame.transform.scale
        cv.fill(th.pared, (0, HORIZON, W, H - HORIZON))
        blit(th.sky, (0, 0))
        mw = th.mont.get_width()
        o = int(self.par_m) % mw
        blit(th.mont, (-o, th.mont_y))
        blit(th.mont, (mw - o, th.mont_y))
        o = int(self.par_c) % mw
        cy0 = HORIZON - th.copas.get_height()
        blit(th.copas, (-o, cy0))
        blit(th.copas, (mw - o, cy0))

        bi = int(cam // SEG_LEN) % n
        bpct = (cam % SEG_LEN) / SEG_LEN
        pz = cam + PLAYER_Z
        ps = segs[int(pz // SEG_LEN) % n]
        py = ps.y1 + (ps.y2 - ps.y1) * ((pz % SEG_LEN) / SEG_LEN)
        camy = py + CAM_H
        camx = px * ROAD_W
        x = 0.0
        dx = -(segs[bi].curve * bpct)
        maxy = H
        vis = []
        hw = W / 2.0
        hh = H / 2.0
        gc = self.cache_g
        ec_all = th.borde
        fog_col = th.niebla
        fog_surf = th.fog_surf
        for k in range(DRAW_DIST):
            idx = bi + k
            if idx >= n:
                s = segs[idx - n]
                zc = cam - L
            else:
                s = segs[idx]
                zc = cam
            z1 = s.z1 - zc
            cx1 = camx - x
            cx2 = camx - x - dx
            x += dx
            dx += s.curve
            if z1 <= CAM_DEPTH:
                continue
            z2 = z1 + SEG_LEN
            c1 = CAM_DEPTH / z1
            c2 = CAM_DEPTH / z2
            Y1 = HORIZON - c1 * (s.y1 - camy) * hh
            Y2 = HORIZON - c2 * (s.y2 - camy) * hh
            if Y2 >= Y1 or Y2 >= maxy:
                continue
            x1 = hw - c1 * cx1 * hw
            x2 = hw - c2 * cx2 * hw
            w1 = c1 * ROAD_W * hw
            w2 = c2 * ROAD_W * hw
            s.x1 = x1; s.Y1 = Y1; s.w1 = w1
            s.x2 = x2; s.Y2 = Y2; s.w2 = w2
            s.clip = maxy
            fog_f = clamp((k / float(DRAW_DIST)) ** 2.3 * 0.65, 0.0, 0.65)
            s.fog = fog_f
            vis.append(s)
            ytop = max(int(Y2), 0)
            ybot = min(int(Y1), maxy)
            if ybot > ytop:
                alt = s.alt
                grows = th.g_rows[alt]
                rrows = th.r_rows[alt]
                ravg = th.r_avg[alt]
                ec = ec_all[alt]
                fy = Y1 - Y2
                inv1 = 1.0 / z1
                inv2 = 1.0 / z2
                pad = s.pad
                fin = s.fin
                side = s.side
                stp = s.stp
                skid = s.skid
                for y in range(ytop, ybot):
                    tt = (y + 0.5 - Y2) / fy
                    cxr = x2 + (x1 - x2) * tt
                    rw = w2 + (w1 - w2) * tt
                    zw = zc + 1.0 / (inv2 + (inv1 - inv2) * tt)
                    per = int(rw * 1.18) // 40 * 40
                    if per < 320:
                        per = 320
                    elif per > 960:
                        per = 960
                    ri = int(zw * 0.0714) & 255
                    key = (alt, ri, per)
                    sr = gc.get(key)
                    if sr is None:
                        if len(gc) > 6000:
                            gc.clear()
                        sr = gc[key] = escala(grows[ri], (per, 1))
                    xx = int(cxr) % per - per
                    while xx < W:
                        blit(sr, (xx, y))
                        xx += per
                    if side and stp > 0.0:
                        ia = cxr + side * rw * 1.07
                        ib = cxr + side * rw * (1.07 + 1.4 * stp)
                        xa = int(min(ia, ib))
                        wd = int(abs(ib - ia))
                        if wd > 0 and xa < W and xa + wd > 0:
                            blit(escala(th.d_rows[int(zw * 0.08) & 127], (wd, 1)), (xa, y))
                            fill((70, 44, 28), (xa if side < 0 else xa + wd - 1, y, 2, 1))
                    xl = int(cxr - rw)
                    xr = int(cxr + rw)
                    rum = int(rw * 0.045) + 1
                    fill(ec, (xl - rum, y, rum, 1))
                    fill(ec, (xr, y, rum, 1))
                    if rw >= 20:
                        src = rrows[int(zw * 0.05) & 255]
                        if xl >= 0 and xr <= W:
                            blit(escala(src, (xr - xl, 1)), (xl, y))
                        else:
                            cl = max(xl, 0)
                            cr = min(xr, W)
                            if cr > cl:
                                wd = xr - xl
                                u0 = int((cl - xl) * 384 / wd)
                                u1 = int((cr - xl) * 384 / wd)
                                if u1 <= u0:
                                    u1 = u0 + 1
                                sub = src.subsurface((u0, 0, min(u1 - u0, 384 - u0), 1))
                                blit(escala(sub, (cr - cl, 1)), (cl, y))
                        if rw > 28:
                            lw_s = max(1, int(rw * 0.016))
                            if 0 <= xl + lw_s < W:
                                fill((235, 240, 250), (xl + lw_s, y, lw_s, 1))
                            if 0 <= xr - lw_s * 2 < W:
                                fill((235, 240, 250), (xr - lw_s * 2, y, lw_s, 1))
                        if int(zw * 0.025) & 1 == 0 and rw > 32:
                            lw = max(2, int(rw * 0.022))
                            for lane_f in (-0.34, 0.34):
                                lx = int(cxr + rw * lane_f - lw // 2)
                                if 0 <= lx < W:
                                    fill((245, 248, 255), (lx, y, lw, 1))
                        if skid is not None and rw > 28:
                            sw = max(2, int(rw * 0.035))
                            for s_off in (-0.11, 0.11):
                                sx_m = int(cxr + rw * (skid + s_off) - sw // 2)
                                if 0 <= sx_m < W:
                                    fill((18, 16, 28), (sx_m, y, sw, 1))
                    else:
                        fill(ravg, (xl, y, max(1, xr - xl), 1))
                    if pad:
                        pw = int(rw * 0.5)
                        fill((0, 224, 255) if int(zw * 0.02) % 3 == 0 else (0, 110, 200),
                             (int(cxr) - pw, y, pw * 2, 1))
                    if fin:
                        cw = (xr - xl) / 10.0
                        q = int(zw / 70)
                        for kk in range(10):
                            fill((250, 250, 250) if (kk + q) & 1 else (20, 20, 30),
                                 (xl + int(kk * cw), y, int(cw) + 1, 1))
                if fog_f > 0.03:
                    fog_surf.set_alpha(int(fog_f * 255))
                    blit(fog_surf, (0, ytop), (0, 0, W, ybot - ytop))
            maxy = min(maxy, ytop)

        sprite = self.sprite
        imgs = self.img["autos"]
        for s in reversed(vis):
            for a in s.cars:
                pct = (a.pos % SEG_LEN) / SEG_LEN
                w = s.w1 + (s.w2 - s.w1) * pct
                sx = s.x1 + (s.x2 - s.x1) * pct + a.x * w
                sy = s.Y1 + (s.Y2 - s.Y1) * pct
                sprite(cv, imgs[a.color], sx, sy, CAR_WN * w, s.clip, s.fog, fog_col)
                if th.nocturno and w > 35:
                    dw = int(CAR_WN * w)
                    dh = max(1, dw * 80 // 120)
                    ly = int(sy - dh * 0.45)
                    if ly < s.clip:
                        lw_t = max(2, dw // 6)
                        fill((255, 45, 45), (int(sx - dw * 0.36), ly, lw_t, max(1, dh // 10)))
                        fill((255, 45, 45), (int(sx + dw * 0.36 - lw_t), ly, lw_t, max(1, dh // 10)))
            for sp in s.spr:
                if not sp.alive:
                    continue
                dw = sp.wn * s.w1
                if sp.kind == "coin":
                    dw *= max(0.25, abs(math.cos(t * 5 + sp.fase)))
                sprite(cv, sp.img, s.x1 + sp.off * s.w1, s.Y1, dw, s.clip, s.fog, fog_col)

    def sprite(self, cv, img, sx, sy, dw, clip, fog=0.0, fog_col=(200, 220, 255)):
        dw = int(dw)
        if dw < 3 or dw > 1800:
            return
        iw, ih = img.get_size()
        dh = max(1, dw * ih // iw)
        x = int(sx - dw / 2)
        y = int(sy) - dh
        if x >= W or x + dw <= 0 or y >= H:
            return
        cut = y + dh - int(clip)
        if cut >= dh:
            return
        key = (id(img), dw)
        sc = self.sc.get(key)
        if sc is None:
            if len(self.sc) > MAX_SPRITES_CACHE:
                self.sc.clear()
            sc = pygame.transform.smoothscale(img, (dw, dh)) if dw > 24 else pygame.transform.scale(img, (dw, dh))
            self.sc[key] = sc
        vis_h = dh - cut if cut > 0 else dh
        cv.blit(sc, (x, y), (0, 0, dw, vis_h))
        if fog > 0.12 and vis_h > 2:
            tint = sc.subsurface((0, 0, dw, vis_h)).copy()
            tint.fill((*fog_col, int(fog * 170)), special_flags=pygame.BLEND_RGBA_MULT)
            cv.blit(tint, (x, y))


# # ENTRADA UNIFICADA: TECLADO + ESP32 + XBOX/PLAYSTATION + TOUCHSCREEN
# ==============================================================================
TOUCH_RACE_RECTS = {
    "izq": pygame.Rect(14, 274, 72, 72),
    "der": pygame.Rect(96, 274, 72, 72),
    "freno": pygame.Rect(420, 280, 64, 66),
    "nitro": pygame.Rect(492, 274, 64, 72),
    "gas": pygame.Rect(564, 266, 66, 80),
    "pausa": pygame.Rect(292, 6, 56, 26),
    "bocina": pygame.Rect(564, 224, 66, 34),
}


class Entrada:
    def __init__(self):
        self.prev = set()
        self.press = set()
        self.hold = {}
        self.steer = 0.0
        self.gas = self.freno = self.nitro = self.bocina = False
        self.joy = None
        self.joy_nombre = ""
        self.touch_btns = set()
        self.touch_prev = set()
        self.touch_press = set()
        self.reconectar_gamepad()

    def reconectar_gamepad(self):
        if ("ANDROID_ARGUMENT" in os.environ) or ("ANDROID_PRIVATE" in os.environ):
            self.joy = None
            return
        try:
            pygame.joystick.init()
            if pygame.joystick.get_count() > 0:
                j = pygame.joystick.Joystick(0)
                j.init()
                self.joy = j
                self.joy_nombre = j.get_name().upper()[:18]
            else:
                self.joy = None
                self.joy_nombre = ""
        except Exception:
            self.joy = None
            self.joy_nombre = ""

    def _leer_gamepad(self):
        j = self.joy
        if j is None:
            return 0.0, 0.0, False, False, False, False, False, False
        try:
            ax_x = j.get_axis(0) if j.get_numaxes() > 0 else 0.0
            ax_y = j.get_axis(1) if j.get_numaxes() > 1 else 0.0
            if abs(ax_x) < 0.18:
                ax_x = 0.0
            if abs(ax_y) < 0.18:
                ax_y = 0.0
            if j.get_numhats() > 0:
                hx, hy = j.get_hat(0)
                if hx != 0:
                    ax_x = float(hx)
                if hy != 0:
                    ax_y = float(-hy)

            nb = j.get_numbuttons()
            btn_a = bool(nb > 0 and j.get_button(0))   # Xbox A / PS Cross
            btn_b = bool(nb > 1 and j.get_button(1))   # Xbox B / PS Circle
            btn_x = bool(nb > 2 and j.get_button(2))   # Xbox X / PS Square
            btn_y = bool(nb > 3 and j.get_button(3))   # Xbox Y / PS Triangle
            btn_lb = bool(nb > 4 and j.get_button(4))
            btn_rb = bool(nb > 5 and j.get_button(5))
            btn_start = bool((nb > 7 and j.get_button(7)) or (nb > 6 and j.get_button(6)) or (nb > 9 and j.get_button(9)))

            # Gatillos RT / LT (ejes 4 y 5)
            rt = j.get_axis(5) if j.get_numaxes() > 5 else -1.0
            lt = j.get_axis(4) if j.get_numaxes() > 4 else -1.0
            gas_gp = btn_a or (rt > 0.25)
            freno_gp = btn_b or (lt > 0.25)
            nitro_gp = btn_x or btn_rb
            bocina_gp = btn_y or btn_lb
            return ax_x, ax_y, gas_gp, freno_gp, nitro_gp, bocina_gp, btn_a, btn_start
        except Exception:
            self.reconectar_gamepad()
            return 0.0, 0.0, False, False, False, False, False, False

    def actualizar(self, dt, puntos_touch=None, en_carrera=False):
        k = pygame.key.get_pressed()
        e = (0.0, 0.0, 0, 0, 0, 0, 0)
        jx = jy = 0.0
        b1 = b2 = b3 = b4 = sw = False
        if e:
            jx, jy, b1, b2, b3, b4, sw = e

        gx, gy, g_gas, g_freno, g_nitro, g_bocina, g_ok, g_start = self._leer_gamepad()

        # Evaluar botones touch en carrera
        t_btns = set()
        if en_carrera and puntos_touch:
            for pt in puntos_touch:
                for nm, rect in TOUCH_RACE_RECTS.items():
                    if rect.collidepoint(pt):
                        t_btns.add(nm)
        self.touch_btns = t_btns
        self.touch_press = t_btns - self.touch_prev
        self.touch_prev = set(t_btns)

        arr_k = k[pygame.K_UP] or k[pygame.K_w]
        aba_k = k[pygame.K_DOWN] or k[pygame.K_s]
        izq_k = k[pygame.K_LEFT] or k[pygame.K_a]
        der_k = k[pygame.K_RIGHT] or k[pygame.K_d]

        t_steer = (1.0 if "der" in t_btns else 0.0) - (1.0 if "izq" in t_btns else 0.0)
        self.steer = clamp(jx + gx + t_steer + (1 if der_k else 0) - (1 if izq_k else 0), -1.0, 1.0)
        self.gas = bool(b1 or g_gas or ("gas" in t_btns) or jy < -0.55 or arr_k or k[pygame.K_z]) or AUTO_ACELERAR
        self.freno = bool(b2 or g_freno or ("freno" in t_btns) or jy > 0.55 or aba_k or k[pygame.K_x])
        self.nitro = bool(b3 or g_nitro or ("nitro" in t_btns) or k[pygame.K_SPACE] or k[pygame.K_c] or k[pygame.K_LSHIFT])
        self.bocina = bool(b4 or g_bocina or ("bocina" in t_btns) or k[pygame.K_h])

        act = {
            "ok": b1 or sw or g_ok or k[pygame.K_RETURN] or k[pygame.K_SPACE],
            "pausa": sw or g_start or ("pausa" in self.touch_press) or k[pygame.K_p] or k[pygame.K_ESCAPE],
            "atras": b4 or g_freno or k[pygame.K_ESCAPE] or k[pygame.K_BACKSPACE],
            "freno": b2 or g_freno or k[pygame.K_x],
            "bocina": b4 or g_bocina or ("bocina" in self.touch_press) or k[pygame.K_h],
            "vista": b3 or g_bocina or k[pygame.K_v],
            "color": k[pygame.K_k] or k[pygame.K_TAB] or b2 or g_nitro,
            "recal": k[pygame.K_r],
            "mute": k[pygame.K_m],
            "crt": k[pygame.K_c],
            "refresh": k[pygame.K_F5],
        }
        ahora = {nm for nm, v in act.items() if v}
        self.press = ahora - self.prev
        self.prev = ahora
        if "recal" in self.press:
            self.esp.recalibrar()
        for nm, on in (("izq", izq_k or jx < -0.6 or gx < -0.55), ("der", der_k or jx > 0.6 or gx > 0.55),
                       ("arr", arr_k or jy < -0.6 or gy < -0.55), ("aba", aba_k or jy > 0.6 or gy > 0.55)):
            if on:
                t = self.hold.get(nm)
                if t is None:
                    self.hold[nm] = 0.0
                    self.press.add(nm)
                else:
                    t += dt
                    if t > 0.35:
                        self.press.add(nm)
                        t = 0.23
                    self.hold[nm] = t
            else:
                self.hold.pop(nm, None)

    def p(self, nm):
        return nm in self.press


NOTAS_HZ = {
    "R": 0.0,
    "C2": 65.41, "D2": 73.42, "Eb2": 77.78, "E2": 82.41, "F2": 87.31, "Fs2": 92.50, "G2": 98.00, "Ab2": 103.83, "A2": 110.00, "Bb2": 116.54, "B2": 123.47,
    "C3": 130.81, "Cs3": 138.59, "D3": 146.83, "Eb3": 155.56, "E3": 164.81, "F3": 174.61, "Fs3": 185.00, "G3": 196.00, "Ab3": 207.65, "A3": 220.00, "Bb3": 233.08, "B3": 246.94,
    "C4": 261.63, "Cs4": 277.18, "D4": 293.66, "Eb4": 311.13, "E4": 329.63, "F4": 349.23, "Fs4": 369.99, "G4": 392.00, "Ab4": 415.30, "A4": 440.00, "Bb4": 466.16, "B4": 493.88,
    "C5": 523.25, "Cs5": 554.37, "D5": 587.33, "Eb5": 622.25, "E5": 659.25, "F5": 698.46, "Fs5": 739.99, "G5": 783.99, "Ab5": 830.61, "A5": 880.00, "Bb5": 932.33, "B5": 987.77,
    "C6": 1046.50, "D6": 1174.66, "E6": 1318.51,
}

PISTAS_MUSICA = {
    "menu": dict(
        step_ms=170, timbre="synth_pad",
        lead=["E5", "G5", "A5", "G5", "E5", "D5", "C5", "D5", "E5", "G5", "B5", "A5", "G5", "E5", "D5", "R",
              "C5", "E5", "G5", "A5", "G5", "E5", "D5", "C5", "D5", "E5", "G5", "E5", "D5", "C5", "A4", "R"],
        pad=["C4", "E4", "G4", "E4", "A3", "C4", "E4", "C4", "F3", "A3", "C4", "A3", "G3", "B3", "D4", "B3",
             "C4", "E4", "G4", "E4", "F3", "A3", "C4", "A3", "G3", "B3", "D4", "B3", "A3", "E4", "A4", "R"],
        bass=["C3", "G2", "C3", "G2", "A2", "E2", "A2", "E2", "F2", "C3", "F2", "C3", "G2", "D3", "G2", "D3",
              "C3", "G2", "C3", "G2", "F2", "C3", "F2", "C3", "G2", "D3", "G2", "D3", "A2", "E2", "A2", "R"],
    ),
    "catalogo": dict(
        step_ms=185, timbre="bell",
        lead=["B4", "D5", "Fs5", "A5", "G5", "Fs5", "E5", "D5", "E5", "G5", "B5", "A5", "Fs5", "R", "D5", "R",
              "C5", "E5", "G5", "B5", "A5", "G5", "Fs5", "E5", "D5", "Fs5", "A5", "G5", "Fs5", "E5", "D5", "R"],
        pad=["G3", "B3", "D4", "Fs4", "E3", "G3", "B3", "D4", "C4", "E4", "G4", "B4", "D4", "Fs4", "A4", "Fs4",
             "A3", "C4", "E4", "G4", "D3", "Fs3", "A3", "C4", "G3", "B3", "D4", "Fs4", "G3", "B3", "D4", "R"],
        bass=["G2", "D3", "G2", "D3", "E2", "B2", "E2", "B2", "C3", "G2", "C3", "G2", "D3", "A2", "D3", "A2",
              "A2", "E3", "A2", "E3", "D2", "A2", "D2", "A2", "G2", "D3", "G2", "D3", "G2", "D3", "G2", "R"],
    ),
    "valle": dict(
        step_ms=145, timbre="bright",
        lead=["G5", "E5", "C5", "D5", "E5", "G5", "A5", "G5", "F5", "D5", "B4", "C5", "D5", "F5", "G5", "F5",
              "E5", "C5", "A4", "B4", "C5", "E5", "G5", "E5", "D5", "E5", "F5", "D5", "C5", "R", "C5", "R"],
        pad=["C4", "E4", "G4", "E4", "C4", "E4", "G4", "E4", "G3", "B3", "D4", "B3", "G3", "B3", "D4", "B3",
             "A3", "C4", "E4", "C4", "A3", "C4", "E4", "C4", "F3", "A3", "G3", "B3", "C4", "G3", "C4", "R"],
        bass=["C3", "G2", "C3", "G2", "C3", "G2", "C3", "G2", "G2", "D3", "G2", "D3", "G2", "D3", "G2", "D3",
              "A2", "E3", "A2", "E3", "A2", "E3", "A2", "E3", "F2", "C3", "G2", "D3", "C3", "G2", "C3", "R"],
    ),
    "costa": dict(
        step_ms=138, timbre="bell",
        lead=["C5", "E5", "G5", "C6", "B5", "A5", "G5", "E5", "F5", "A5", "G5", "F5", "E5", "D5", "C5", "R",
              "D5", "F5", "A5", "G5", "E5", "G5", "C6", "A5", "G5", "F5", "E5", "D5", "C5", "E5", "G5", "R"],
        pad=["C4", "G4", "E4", "G4", "A3", "E4", "C4", "E4", "F3", "C4", "A3", "C4", "G3", "D4", "B3", "D4",
             "D3", "A3", "F3", "A3", "C4", "G4", "E4", "G4", "G3", "D4", "B3", "D4", "C4", "G4", "E4", "R"],
        bass=["C3", "G2", "C3", "G2", "A2", "E2", "A2", "E2", "F2", "C3", "F2", "C3", "G2", "D3", "G2", "D3",
              "D2", "A2", "D2", "A2", "C3", "G2", "C3", "G2", "G2", "D3", "G2", "D3", "C3", "G2", "C3", "R"],
    ),
    "bosque": dict(
        step_ms=155, timbre="warm",
        lead=["D5", "F5", "A5", "G5", "F5", "E5", "D5", "C5", "Bb4", "D5", "F5", "E5", "D5", "C5", "A4", "R",
              "C5", "E5", "G5", "F5", "E5", "D5", "C5", "Bb4", "A4", "D5", "F5", "E5", "D5", "R", "D5", "R"],
        pad=["D4", "F4", "A4", "F4", "C4", "E4", "G4", "E4", "Bb3", "D4", "F4", "D4", "A3", "Cs4", "E4", "Cs4",
             "C4", "E4", "G4", "E4", "Bb3", "D4", "F4", "D4", "A3", "D4", "F4", "D4", "D4", "A3", "D4", "R"],
        bass=["D3", "A2", "D3", "A2", "C3", "G2", "C3", "G2", "Bb2", "F2", "Bb2", "F2", "A2", "E2", "A2", "E2",
              "C3", "G2", "C3", "G2", "Bb2", "F2", "Bb2", "F2", "A2", "E2", "A2", "E2", "D3", "A2", "D3", "R"],
    ),
    "desierto": dict(
        step_ms=140, timbre="warm",
        lead=["A4", "R", "E5", "D5", "C5", "B4", "A4", "G4", "A4", "R", "C5", "E5", "F5", "E5", "D5", "C5",
              "B4", "R", "E5", "D5", "C5", "B4", "A4", "Ab4", "A4", "B4", "C5", "B4", "A4", "R", "A4", "R"],
        pad=["A3", "C4", "E4", "C4", "A3", "C4", "E4", "C4", "F3", "A3", "C4", "A3", "F3", "A3", "C4", "A3",
             "E3", "Ab3", "B3", "Ab3", "E3", "Ab3", "B3", "Ab3", "A3", "C4", "E4", "C4", "A3", "E3", "A3", "R"],
        bass=["A2", "E2", "A2", "E2", "A2", "E2", "A2", "E2", "F2", "C3", "F2", "C3", "F2", "C3", "F2", "C3",
              "E2", "B2", "E2", "B2", "E2", "B2", "E2", "B2", "A2", "E2", "A2", "E2", "A2", "E2", "A2", "R"],
    ),
    "canion": dict(
        step_ms=134, timbre="bright",
        lead=["E5", "G5", "A5", "G5", "E5", "D5", "E5", "G5", "B5", "A5", "G5", "E5", "D5", "B4", "D5", "R",
              "E5", "G5", "B5", "D6", "B5", "A5", "G5", "E5", "G5", "A5", "G5", "E5", "D5", "E5", "E5", "R"],
        pad=["E4", "G4", "B4", "G4", "D4", "Fs4", "A4", "Fs4", "G3", "B3", "D4", "B3", "D4", "Fs4", "A4", "Fs4",
             "E4", "G4", "B4", "G4", "C4", "E4", "G4", "E4", "D4", "Fs4", "A4", "Fs4", "E4", "B3", "E4", "R"],
        bass=["E2", "B2", "E2", "B2", "D2", "A2", "D2", "A2", "G2", "D3", "G2", "D3", "D2", "A2", "D2", "A2",
              "E2", "B2", "E2", "B2", "C3", "G2", "C3", "G2", "D2", "A2", "D2", "A2", "E2", "B2", "E2", "R"],
    ),
    "nieve": dict(
        step_ms=160, timbre="bell",
        lead=["E5", "G5", "B5", "E6", "D6", "B5", "G5", "B5", "C6", "B5", "A5", "G5", "Fs5", "A5", "D6", "B5",
              "G5", "B5", "E6", "D6", "C6", "B5", "A5", "G5", "Fs5", "G5", "A5", "Fs5", "E5", "R", "E5", "R"],
        pad=["E4", "G4", "B4", "G4", "E4", "G4", "B4", "G4", "C4", "E4", "G4", "E4", "D4", "Fs4", "A4", "Fs4",
             "E4", "G4", "B4", "G4", "C4", "E4", "G4", "E4", "B3", "Eb4", "Fs4", "Eb4", "E4", "B3", "E4", "R"],
        bass=["E3", "B2", "E3", "B2", "E3", "B2", "E3", "B2", "C3", "G2", "C3", "G2", "D3", "A2", "D3", "A2",
              "E3", "B2", "E3", "B2", "C3", "G2", "C3", "G2", "B2", "Fs2", "B2", "Fs2", "E2", "B2", "E2", "R"],
    ),
    "neon": dict(
        step_ms=136, timbre="synth_pad",
        lead=["D5", "R", "F5", "A5", "G5", "R", "F5", "E5", "F5", "R", "A5", "C6", "Bb5", "R", "A5", "G5",
              "A5", "R", "D6", "C6", "Bb5", "A5", "G5", "F5", "E5", "F5", "G5", "E5", "D5", "R", "D5", "R"],
        pad=["D4", "F4", "A4", "F4", "D4", "F4", "A4", "F4", "Bb3", "D4", "F4", "D4", "C4", "E4", "G4", "E4",
             "F3", "A3", "C4", "A3", "G3", "Bb3", "D4", "Bb3", "A3", "Cs4", "E4", "Cs4", "D4", "A3", "D4", "R"],
        bass=["D2", "D3", "D2", "D3", "D2", "D3", "D2", "D3", "Bb2", "F2", "Bb2", "F2", "C3", "G2", "C3", "G2",
              "F2", "C3", "F2", "C3", "G2", "D3", "G2", "D3", "A2", "E2", "A2", "E2", "D2", "A2", "D2", "R"],
    ),
    "lluvia": dict(
        step_ms=148, timbre="synth_pad",
        lead=["C5", "Eb5", "G5", "Bb5", "Ab5", "G5", "F5", "Eb5", "D5", "F5", "Ab5", "G5", "F5", "Eb5", "D5", "R",
              "Eb5", "G5", "Bb5", "C6", "Bb5", "Ab5", "G5", "F5", "Eb5", "D5", "C5", "D5", "Eb5", "C5", "C5", "R"],
        pad=["C4", "Eb4", "G4", "Eb4", "Ab3", "C4", "Eb4", "C4", "F3", "Ab3", "C4", "Ab3", "G3", "B3", "D4", "B3",
             "C4", "Eb4", "G4", "Eb4", "Ab3", "C4", "Eb4", "C4", "G3", "B3", "D4", "B3", "C4", "G3", "C4", "R"],
        bass=["C3", "G2", "C3", "G2", "Ab2", "Eb2", "Ab2", "Eb2", "F2", "C3", "F2", "C3", "G2", "D3", "G2", "D3",
              "C3", "G2", "C3", "G2", "Ab2", "Eb2", "Ab2", "Eb2", "G2", "D3", "G2", "D3", "C3", "G2", "C3", "R"],
    ),
    "volcan": dict(
        step_ms=126, timbre="bright",
        lead=["E5", "E5", "G5", "A5", "Bb5", "A5", "G5", "E5", "D5", "E5", "G5", "E5", "D5", "B4", "D5", "R",
              "E5", "G5", "A5", "B5", "D6", "B5", "A5", "G5", "A5", "G5", "E5", "D5", "E5", "R", "E5", "R"],
        pad=["E4", "G4", "B4", "G4", "E4", "G4", "B4", "G4", "D4", "F4", "A4", "F4", "B3", "D4", "Fs4", "D4",
             "E4", "G4", "B4", "G4", "C4", "E4", "G4", "E4", "D4", "Fs4", "A4", "Fs4", "E4", "B3", "E4", "R"],
        bass=["E2", "E3", "E2", "E3", "E2", "E3", "E2", "E3", "D2", "D3", "D2", "D3", "B2", "Fs2", "B2", "Fs2",
              "E2", "E3", "E2", "E3", "C3", "G2", "C3", "G2", "D2", "A2", "D2", "A2", "E2", "B2", "E2", "R"],
    ),
    "circuito": dict(
        step_ms=124, timbre="synth_pad",
        lead=["F5", "A5", "C6", "A5", "G5", "Bb5", "D6", "Bb5", "C6", "A5", "F5", "G5", "A5", "G5", "F5", "R",
              "D5", "F5", "A5", "C6", "Bb5", "G5", "E5", "G5", "F5", "A5", "C6", "E6", "C6", "A5", "F5", "R"],
        pad=["F4", "A4", "C5", "A4", "G3", "Bb3", "D4", "Bb3", "C4", "E4", "G4", "E4", "F4", "A4", "C5", "A4",
             "D4", "F4", "A4", "F4", "G3", "Bb3", "D4", "Bb3", "C4", "E4", "G4", "E4", "F4", "C4", "F4", "R"],
        bass=["F2", "C3", "F2", "C3", "G2", "D3", "G2", "D3", "C3", "G2", "C3", "G2", "F2", "C3", "F2", "C3",
              "D2", "A2", "D2", "A2", "G2", "D3", "G2", "D3", "C3", "G2", "C3", "G2", "F2", "C3", "F2", "R"],
    ),
}
for _mk, _base in [("tokio", "neon"), ("alpes", "valle"), ("sahara", "desierto"), ("selva", "bosque"),
                   ("glaciar", "nieve"), ("campo", "costa"), ("puerto", "lluvia"), ("luna", "volcan"),
                   ("sakura", "costa"), ("atardecer", "circuito")]:
    PISTAS_MUSICA[_mk] = dict(PISTAS_MUSICA[_base], step_ms=PISTAS_MUSICA[_base]["step_ms"] - 4)


class Musica:
    def __init__(self):
        self.ok = False
        self.actual = None
        self.tempo = 1.0
        self.mute = False
        self.cache = {}
        self.sfx = {}
        self.ch_mus = None
        self.listos = {}
        self.generando = set()
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=2048)
            pygame.mixer.set_num_channels(8)
            self.ch_mus = pygame.mixer.Channel(0)
            self.ok = True
            self._construir_sfx()
        except Exception:
            self.ok = False

    def _construir_sfx(self):
        sr = 22050
        two_pi = 2.0 * math.pi

        def hacer_tono(f0, f1, dur_ms, tipo="sine", vol=0.20):
            n = int(sr * dur_ms / 1000.0)
            buf = array.array("h", [0] * n)
            ph = 0.0
            for i in range(n):
                t = i / float(max(1, n))
                f = lerp(f0, f1, t)
                ph = (ph + f / sr) % 1.0
                env = math.sin(min(1.0, t * 8.0) * math.pi * 0.5) * (1.0 - t * 0.85)
                if tipo == "noise":
                    w = random.uniform(-0.7, 0.7)
                else:
                    w = math.sin(two_pi * ph) + 0.3 * math.sin(two_pi * ph * 2.0)
                buf[i] = int(clamp(w * vol * env, -0.95, 0.95) * 32767)
            return pygame.mixer.Sound(buffer=buf.tobytes())

        self.sfx["coin"] = hacer_tono(987, 1318, 85, "sine", 0.20)
        self.sfx["nitro"] = hacer_tono(240, 780, 240, "sine", 0.22)
        self.sfx["choque"] = hacer_tono(160, 48, 220, "noise", 0.28)
        self.sfx["drift"] = hacer_tono(360, 290, 110, "noise", 0.10)
        self.sfx["turbo"] = hacer_tono(523, 1046, 190, "sine", 0.22)
        self.sfx["beep"] = hacer_tono(587, 587, 150, "sine", 0.22)
        self.sfx["go"] = hacer_tono(880, 1175, 360, "sine", 0.25)
        self.sfx["bocina"] = hacer_tono(440, 415, 160, "sine", 0.22)

    def fx(self, nombre):
        if self.ok and not self.mute and nombre in self.sfx:
            try:
                self.sfx[nombre].play()
            except Exception:
                pass

    def _generar_pista(self, key, tempo):
        ck = (key, round(tempo, 2))
        if ck in self.cache:
            return self.cache[ck]
        datos = self._calcular_pista(key, tempo)
        snd = pygame.mixer.Sound(buffer=datos)
        snd.set_volume(0.50)
        if len(self.cache) >= 6:
            self.cache.pop(next(iter(self.cache)))
        self.cache[ck] = snd
        return snd

    def _calcular_pista(self, key, tempo):
        cfg = PISTAS_MUSICA[key]
        sr = 22050
        step_sec = (cfg["step_ms"] / 1000.0) / tempo
        n_steps = len(cfg["lead"])
        total_samples = int(sr * step_sec * n_steps)
        buf = array.array("h", [0] * total_samples)
        timbre = cfg["timbre"]
        two_pi = 2.0 * math.pi
        for idx in range(n_steps):
            f_lead = NOTAS_HZ.get(cfg["lead"][idx], 0.0)
            f_pad = NOTAS_HZ.get(cfg["pad"][idx], 0.0)
            f_bass = NOTAS_HZ.get(cfg["bass"][idx], 0.0)
            s0 = int(idx * step_sec * sr)
            s1 = min(total_samples, int((idx + 1) * step_sec * sr))
            dur = max(1, s1 - s0)
            hit_kick = (idx % 4 == 0)
            hit_hat = (idx % 2 == 1)
            for i in range(dur):
                t = i / float(sr)
                rel = i / float(dur)
                atk = min(1.0, i / float(max(1, int(sr * 0.015))))
                env_l = atk * math.exp(-rel * 1.25)
                env_p = atk * (1.0 - rel * 0.30)
                env_b = atk * math.exp(-rel * 1.7)
                val = 0.0
                if f_lead > 0.0:
                    if timbre == "bell":
                        w_l = (math.sin(two_pi * f_lead * t) * 0.72 +
                               math.sin(two_pi * f_lead * 2.0 * t) * 0.22 * math.exp(-rel * 2.8))
                    elif timbre == "bright":
                        ph = (f_lead * t) % 1.0
                        w_l = 0.68 * math.sin(two_pi * f_lead * t) + 0.32 * (4.0 * abs(ph - 0.5) - 1.0)
                    elif timbre == "warm":
                        w_l = 0.76 * math.sin(two_pi * f_lead * t) + 0.24 * math.sin(two_pi * (f_lead * 0.5) * t)
                    else:
                        w_l = (0.55 * math.sin(two_pi * f_lead * t) +
                               0.30 * math.sin(two_pi * (f_lead * 1.003) * t) +
                               0.15 * math.sin(two_pi * (f_lead * 2.0) * t))
                    val += w_l * 0.23 * env_l
                if f_pad > 0.0:
                    ph_p = (f_pad * t) % 1.0
                    val += (0.65 * math.sin(two_pi * f_pad * t) + 0.35 * (4.0 * abs(ph_p - 0.5) - 1.0)) * 0.11 * env_p
                if f_bass > 0.0:
                    val += (0.82 * math.sin(two_pi * f_bass * t) + 0.18 * math.sin(two_pi * (f_bass * 2.0) * t)) * 0.24 * env_b
                if hit_kick and i < int(sr * 0.042):
                    ed = 1.0 - (i / float(sr * 0.042))
                    val += math.sin(two_pi * (90.0 * ed + 38.0) * t) * 0.14 * (ed ** 1.5)
                elif hit_hat and i < int(sr * 0.016):
                    ed = 1.0 - (i / float(sr * 0.016))
                    val += random.uniform(-1.0, 1.0) * 0.04 * (ed ** 2)
                buf[s0 + i] = int(clamp(val, -0.92, 0.92) * 32767)
        return buf.tobytes()

    def _hilo_pista(self, ck, key, tempo):
        try:
            self.listos[ck] = self._calcular_pista(key, tempo)
        except Exception:
            self.listos[ck] = None
        finally:
            self.generando.discard(ck)

    def tocar(self, key, tempo=1.0):
        if not self.ok or self.ch_mus is None:
            return
        tempo = round(round(tempo * 20.0) / 20.0, 2)
        ck = (key, round(tempo, 2))
        if ck not in self.cache:
            if ck in self.listos:
                datos = self.listos.pop(ck)
                if datos:
                    try:
                        snd = pygame.mixer.Sound(buffer=datos)
                        snd.set_volume(0.50)
                        if len(self.cache) >= 6:
                            self.cache.pop(next(iter(self.cache)))
                        self.cache[ck] = snd
                    except Exception:
                        pass
            elif ck not in self.generando and not self.mute:
                self.generando.add(ck)
                threading.Thread(target=self._hilo_pista, args=(ck, key, tempo), daemon=True).start()
            if ck not in self.cache:
                return
        if self.mute:
            self.ch_mus.stop()
            self.actual = None
            return
        if self.actual == (key, tempo) and self.ch_mus.get_busy():
            return
        try:
            snd = self._generar_pista(key, tempo)
            self.ch_mus.play(snd, loops=-1)
            self.actual = (key, tempo)
            self.tempo = tempo
        except Exception:
            pass

    def alternar_mute(self):
        self.mute = not self.mute
        if self.mute and self.ok and self.ch_mus:
            self.ch_mus.stop()
            self.actual = None

    def detener(self):
        if self.ok and self.ch_mus:
            self.ch_mus.stop()
        self.actual = None


class Sonido:
    def __init__(self, mus):
        self.mus = mus
        self.cola = []
        self.libre = 0.0
        self.prio = 0

    def tono(self, f, d, prio=1, fx_pc=None):
        if fx_pc:
            self.mus.fx(fx_pc)
        t = time.time()
        if t < self.libre and prio < self.prio:
            return
        self.libre = t + d / 1000.0
        self.prio = prio

    def melodia(self, notas, prio=3, fx_pc=None):
        if fx_pc:
            self.mus.fx(fx_pc)
        t = time.time()
        for f, d in notas:
            self.cola.append((t, f, d, prio))
            t += d / 1000.0 * 1.08

    def actualizar(self):
        t = time.time()
        while self.cola and self.cola[0][0] <= t:
            _, f, d, p = self.cola.pop(0)
            self.tono(f, d, p)


class Auto:
    def __init__(self, nombre, color, jug=False, modelo=None):
        self.nombre = nombre
        self.color = color
        self.jug = jug
        self.modelo = modelo or MODELOS_JUGADOR[0]
        self.pos = 0.0
        self.dist = 0.0
        self.x = 0.0
        self.vel = 0.0
        self.base = 0.9
        self.lane = 0.0
        self.fase = random.random() * 6.28
        self.seg = None
        self.fin = False
        self.t_fin = None
        self.plan = []
        self.giro = 0.0
        self.nitro = 50.0
        self.nitro_on = False
        self.boost = 0.0
        self.vida = 100.0
        self.rueda = 0.0
        self.en_atajo = False
        self.drift_dir = 0
        self.drift_t = 0.0
        self.rebufo = False
        self.backfire_t = 0.0


class Carrera:
    def __init__(self, g, mapa_key, vueltas, dif, auto_idx=0, modo="rapida"):
        self.g = g
        self.mapa_key = mapa_key
        self.pista = g.obtener_pista(mapa_key)
        self.vueltas = vueltas
        self.dif = dif
        self.modo = modo
        P = self.pista
        P.reiniciar()
        self.largo = P.largo
        self.meta = vueltas * self.largo
        rng = random.Random()
        lo, hi = [(0.68, 0.85), (0.78, 0.93), (0.86, 0.99), (0.92, 1.04)][dif]
        num = 1 if modo == "contrarreloj" else NUM_AUTOS
        vel = sorted([rng.uniform(lo, hi) for _ in range(max(1, num - 1))], reverse=True)
        modelo = MODELOS_JUGADOR[auto_idx]
        otros_idx = [i for i in range(len(MODELOS_JUGADOR)) if i != auto_idx]
        rng.shuffle(otros_idx)
        self.autos = []
        for i in range(num):
            if i == num - 1:
                a = Auto(g.nombre_piloto[:14] or "PILOTO", auto_idx, True, modelo)
                self.jug = a
            else:
                ia_car = otros_idx[i % len(otros_idx)]
                a = Auto(MODELOS_JUGADOR[ia_car]["nombre"][:14], ia_car)
                a.base = vel[i]
                a.lane = rng.uniform(-0.6, 0.6)
                a.plan = [rng.random() < (0.25 + 0.15 * dif) for _ in P.atajos]
            row, col = i // 2, i % 2
            a.dist = -(160 + row * 540) if num > 1 else -120.0
            a.pos = a.dist % self.largo
            a.x = (-0.4 if col == 0 else 0.4) if num > 1 else 0.0
            self.autos.append(a)
            if not a.jug:
                P.colocar(a)
        self.cam = (self.jug.pos - PLAYER_Z) % self.largo
        self.last_idx = int(self.jug.pos // SEG_LEN) % P.n
        self.estado = "cuenta"
        self.t_cuenta = 3.6
        self.t = 0.0
        self.t_carr = 0.0
        self.t_vuelta = 0.0
        self.mejor = None
        self.nuevo_record = False
        self.vuelta = 1
        self.puntos = 0.0
        self.lugar = num
        self.lugar_t = 0.0
        self.msgs = []
        self.part = []
        self.gotas = [[random.randrange(W), random.randrange(H), random.uniform(220, 420)] for _ in range(70)]
        self.flash = 0.0
        self.shake = 0.0
        self.cd_choque = 0.0
        self.cd_drift_snd = 0.0
        self.ultimo_cd = 4
        self.estado_hud = "3-2-1"
        self.atajos_usados = set()
        self.final = None
        self.t_llegada = 0.0
        self.gano_lugar = 0
        self.g.mus.tocar(self.mapa_key, 1.28 if self.vueltas == 1 else 1.0)

    def msg(self, txt, col=WHITE, ttl=1.4):
        self.msgs.append([txt, col, ttl])
        if len(self.msgs) > 3:
            self.msgs.pop(0)

    def mover(self, a, delta):
        a.pos = (a.pos + delta) % self.largo
        a.dist += delta

    def danio(self, cant):
        p = self.jug
        cant_real = cant / p.modelo["armor_mult"]
        p.vida = max(0.0, p.vida - cant_real)
        self.flash = 0.25
        self.shake = 0.25
        if p.vida <= 0 and p.rueda <= 0:
            p.rueda = 2.4
            p.vel = 0
            p.drift_dir = 0
            p.drift_t = 0.0
            self.msg("DESTRUIDO!", RED, 2.0)
            self.g.snd.melodia([(300, 150), (220, 150), (150, 320)], 3, "choque")

    def actualizar(self, dt, ent):
        g = self.g
        P = self.pista
        self.t += dt
        for m in self.msgs:
            m[2] -= dt
        self.msgs = [m for m in self.msgs if m[2] > 0]
        self.flash = max(0.0, self.flash - dt)
        self.shake = max(0.0, self.shake - dt)
        self.cd_choque = max(0.0, self.cd_choque - dt)
        self.cd_drift_snd = max(0.0, self.cd_drift_snd - dt)
        for q in self.part:
            q[0] += q[2] * dt
            q[1] += q[3] * dt
            q[3] += 180 * dt
            q[4] -= dt
        self.part = [q for q in self.part if q[4] > 0]

        if P.th.clima:
            dx_c = -120 if P.th.clima == "lluvia" else -45 if P.th.clima in ("nieve", "petalos") else 35
            dy_c = 1.0 if P.th.clima == "lluvia" else 0.35 if P.th.clima == "nieve" else -0.25 if P.th.clima == "ceniza" else 0.26
            for gt in self.gotas:
                gt[0] = (gt[0] + dx_c * dt) % W
                gt[1] = (gt[1] + gt[2] * dy_c * dt) % H

        ultima = (self.vuelta == self.vueltas)
        g.mus.tocar(self.mapa_key, 1.28 if ultima else 1.0)

        if self.estado == "cuenta":
            self.t_cuenta -= dt
            n = int(math.ceil(self.t_cuenta))
            if n != self.ultimo_cd and 1 <= n <= 3:
                self.ultimo_cd = n
                g.snd.tono(660, 170, 3, "beep")
            if self.t_cuenta <= 0.6 and self.ultimo_cd != 0:
                self.ultimo_cd = 0
                g.snd.tono(1320, 450, 3, "go")
                self.estado = "correr"
                self.estado_hud = "CARRERA"
                self.msg("GO!", GREEN, 1.0)
            self.cam = (self.jug.pos - PLAYER_Z) % self.largo
            return
        libre = self.estado == "correr" and self.jug.rueda <= 0
        self.t_carr += dt if self.estado == "correr" else 0
        self.t_vuelta += dt if self.estado == "correr" else 0
        self.mover_jugador(dt, ent, libre)
        for a in self.autos:
            if not a.jug:
                self.ia(a, dt)
                P.colocar(a)
        self.colisiones(dt)
        orden = sorted(self.autos, key=lambda a: -a.dist)
        lug = orden.index(self.jug) + 1
        self.lugar_t -= dt
        if lug != self.lugar:
            if lug < self.lugar and self.lugar_t <= 0 and self.estado == "correr":
                self.msg("+%d POSICION" % (self.lugar - lug), CYAN, 1.2)
                self.puntos += 50 * (self.lugar - lug)
                g.snd.tono(1175, 70, 1)
            self.lugar = lug
            self.lugar_t = 1.0
        p = self.jug
        v = min(self.vueltas, max(1, int(p.dist // self.largo) + 1))
        if v != self.vuelta and p.dist > 0:
            lt = self.t_vuelta
            self.mejor = lt if self.mejor is None else min(self.mejor, lt)
            self.t_vuelta = 0.0
            self.vuelta = v
            self.msg("ULTIMA VUELTA!" if v == self.vueltas else "VUELTA %d" % v, YELLOW, 1.8)
            g.snd.melodia([(880, 100), (1175, 170)], 2)
        for a in self.autos:
            if not a.fin and a.dist >= self.meta:
                a.fin = True
                a.t_fin = self.t_carr - (a.dist - self.meta) / max(a.vel, 1000.0)
        if self.estado == "correr" and p.dist >= self.meta:
            self.estado = "llegada"
            self.estado_hud = "META"
            self.t_llegada = 0.0
            lugar = 1 + sum(1 for a in self.autos if a is not p and (a.dist > p.dist))
            self.gano_lugar = lugar
            self.puntos += (len(self.autos) + 1 - lugar) * 500
            if guardar_record(self.mapa_key, self.t_carr, g.nombre_piloto):
                self.nuevo_record = True
                self.msg("NUEVO RECORD!", CYAN, 3.0)
            else:
                self.msg("META! %s" % ordinal(lugar), YELLOW, 3.0)
            if lugar <= 3:
                g.snd.melodia([(523, 120), (659, 120), (784, 120), (1047, 240), (784, 120), (1047, 400)], 3)
            else:
                g.snd.melodia([(523, 200), (440, 200), (392, 360)], 3)
        if self.estado == "llegada":
            self.t_llegada += dt
            if self.t_llegada > 3.0:
                self.calcular_final()
                self.estado = "fin"
        self.cam = (self.jug.pos - PLAYER_Z) % self.largo
        seg = P.seg_en(self.jug.pos)
        P.scroll(seg.curve, self.jug.vel / MAX_SPEED, dt)

    def calcular_final(self):
        res = []
        for a in self.autos:
            t = a.t_fin if a.fin else self.t_carr + (self.meta - a.dist) / max(a.vel, 3500.0)
            res.append((t, a))
        res.sort(key=lambda r: r[0])
        self.final = res

    def mover_jugador(self, dt, ent, libre):
        g = self.g
        p = self.jug
        P = self.pista
        n = P.n
        mod = p.modelo
        max_sp = MAX_SPEED * mod["vel_mult"]
        seg = P.segs[int(p.pos // SEG_LEN) % n]
        sp = p.vel / max_sp
        p.en_atajo = seg.side != 0 and p.x * seg.side > 1.12 and abs(p.x) < 2.8
        fuera = abs(p.x) > 1.1 and not p.en_atajo
        p.backfire_t = max(0.0, p.backfire_t - dt)

        if p.rueda > 0:
            p.rueda -= dt
            p.vel = max(0.0, p.vel - FRENO * dt)
            p.x += (0.0 - p.x) * min(1.0, dt * 2)
            if p.rueda <= 0:
                p.vida = 45.0
                p.x = 0.0
        elif self.estado == "llegada":
            p.vel = max(0.0, p.vel - DECEL * 1.6 * dt)
            p.x += (0.0 - p.x) * min(1.0, dt * 1.5)

        gas = ent.gas and libre
        freno = ent.freno and libre
        if not gas and sp > 0.72 and p.backfire_t <= 0 and random.random() < 0.08:
            p.backfire_t = 0.14

        was_on = p.nitro_on
        p.nitro_on = bool(libre and ent.nitro and p.nitro > 0 and p.vel > 1000)
        if p.nitro_on:
            p.nitro = max(0.0, p.nitro - (26.0 / mod["nitro_mult"]) * dt)
            if not was_on:
                g.snd.tono(900, 120, 1, "nitro")
        p.boost = max(0.0, p.boost - dt)

        p.rebufo = False
        if libre and sp > 0.55:
            for a in self.autos:
                if a is p:
                    continue
                dz = (a.pos - p.pos) % self.largo
                if 180 < dz < SEG_LEN * 10 and abs(a.x - p.x) < 0.24:
                    p.rebufo = True
                    break

        if libre and freno and abs(ent.steer) > 0.45 and sp > 0.55 and not fuera:
            if p.drift_dir == 0:
                p.drift_dir = 1 if ent.steer > 0 else -1
            p.drift_t += dt
            seg.skid = p.x
            if self.cd_drift_snd <= 0:
                g.mus.fx("drift")
                self.cd_drift_snd = 0.14
            if random.random() < 0.85:
                col_humo = (100, 210, 255) if p.drift_t > 0.7 else (235, 235, 245)
                for sx in (-26, 26):
                    self.part.append([W // 2 + sx, 306.0, random.uniform(-25, 25),
                                      random.uniform(-45, -10), 0.32, col_humo])
        else:
            if p.drift_dir != 0:
                if p.drift_t >= 0.75 and libre and not fuera:
                    p.boost = max(p.boost, 0.85)
                    p.nitro = min(100.0, p.nitro + 8.0)
                    self.puntos += 75
                    self.msg("DRIFT TURBO!", CYAN, 0.9)
                    g.snd.tono(1350, 90, 1, "turbo")
                p.drift_dir = 0
                p.drift_t = 0.0

        tope = max_sp * (1 + (0.28 if p.nitro_on else 0.0) + (0.15 if p.boost > 0 else 0.0) + (0.12 if p.rebufo else 0.0))
        if libre:
            ac = ACCEL * (2.2 if p.nitro_on else 1.0) * (1.7 if p.boost > 0 else 1.0) * (1.22 if p.rebufo else 1.0)
            if p.drift_dir != 0:
                p.vel = max(max_sp * 0.52, p.vel - FRENO * 0.28 * dt)
            elif gas:
                p.vel += ac * dt
            elif freno:
                p.vel -= FRENO * dt
            else:
                p.vel -= DECEL * dt
            if fuera and p.vel > FUERA_LIM:
                p.vel -= FUERA_DECEL * dt
            if p.vel > tope:
                p.vel = max(tope, p.vel - DECEL * 3 * dt)
        p.vel = max(0.0, p.vel)

        ctrl = min(1.0, p.vel / (max_sp * 0.10))
        giro = ent.steer if libre else 0.0
        if p.drift_dir != 0:
            giro = clamp(giro * 1.25 + p.drift_dir * 0.35, -1.35, 1.35)
        p.giro += (giro - p.giro) * min(1.0, dt * 10)
        if libre:
            p.x += giro * dt * 2.45 * mod["giro_mult"] * ctrl * (0.5 + 0.5 * min(1.3, sp))
            cent_mult = 0.65 if p.drift_dir != 0 else 1.0
            p.x -= dt * 2 * min(1.3, sp) ** 2 * seg.curve * CENTRIF * cent_mult
        p.x = clamp(p.x, -3.0, 3.0)

        eff = p.vel * (1 + ATAJO_BONUS) if p.en_atajo else p.vel
        self.mover(p, eff * dt)
        self.puntos += eff * dt / 150.0

        if p.en_atajo:
            idx = seg.ap
            if idx >= 0 and (idx, self.vuelta) not in self.atajos_usados:
                self.atajos_usados.add((idx, self.vuelta))
                self.msg("ATAJO!", YELLOW, 1.4)
                self.puntos += 200
                g.snd.melodia([(700, 60), (900, 60), (1200, 110)], 2)
            self.estado_hud = "ATAJO"
        elif p.drift_dir != 0:
            self.estado_hud = "DRIFT"
        elif p.nitro_on:
            self.estado_hud = "NITRO"
        elif p.rebufo:
            self.estado_hud = "REBUFO"
        elif fuera and p.vel > 1200:
            self.estado_hud = "FUERA"
        elif self.estado == "correr" and self.cd_choque <= 0:
            self.estado_hud = "CARRERA"

        if libre and ent.bocina and "bocina" in ent.press:
            g.snd.tono(420, 150, 1, "bocina")
        if fuera and p.vel > 1800 and random.random() < 0.7:
            for sd in (-1, 1):
                self.part.append([W / 2 + sd * 32, 304.0, random.uniform(-50, 50) + sd * 30,
                                  random.uniform(-90, -30), random.uniform(0.25, 0.55),
                                  random.choice(self.pista.th.polvo)])
        idx_now = int(p.pos // SEG_LEN) % n
        i = self.last_idx
        pasos = 0
        while i != idx_now and pasos < 6:
            i = (i + 1) % n
            pasos += 1
            self.revisar(P.segs[i])
        self.last_idx = idx_now

    def revisar(self, seg):
        g = self.g
        p = self.jug
        if seg.pad and abs(p.x) < 0.55 and p.boost <= 0.5:
            p.boost = 1.5
            p.vel = min(p.vel + MAX_SPEED * 0.12, MAX_SPEED * 1.22)
            g.snd.tono(1500, 90, 1, "turbo")
            self.msg("TURBO!", CYAN, 0.8)
        for sp in seg.spr:
            if not sp.alive or sp.kind == "deco":
                continue
            if abs(p.x - sp.off) >= (PW + sp.wn * sp.hb) / 2:
                continue
            if sp.kind == "coin":
                sp.alive = False
                self.puntos += 100
                g.snd.tono(1568, 50, 1, "coin")
                for _ in range(6):
                    self.part.append([W / 2 + sp.off * 120, 275.0, random.uniform(-60, 60),
                                      random.uniform(-120, -40), 0.35, YELLOW])
            elif sp.kind == "nitro":
                sp.alive = False
                p.nitro = min(100.0, p.nitro + 35 * p.modelo["nitro_mult"])
                self.msg("+NITRO", (80, 160, 255), 1.0)
                g.snd.melodia([(988, 60), (1319, 90)], 2, "coin")
            elif sp.kind == "repair":
                sp.alive = False
                p.vida = min(100.0, p.vida + 25)
                self.msg("+VIDA", GREEN, 1.0)
                g.snd.melodia([(784, 80), (1046, 80), (1318, 120)], 2, "coin")
            elif sp.kind == "obst":
                sp.alive = False
                p.vel = min(p.vel, MAX_SPEED * (0.8 if sp.dmg < 5 else 0.5))
                self.danio(sp.dmg)
                self.estado_hud = "CHOQUE"
                self.cd_choque = 1.0
                g.snd.tono(220, 110, 2, "choque")
                for _ in range(12):
                    self.part.append([W / 2 + random.uniform(-28, 28), 270.0, random.uniform(-100, 100),
                                      random.uniform(-180, -60), random.uniform(0.3, 0.6), (255, 150, 40)])
            elif sp.kind == "solid":
                p.vel = min(p.vel, MAX_SPEED * 0.28)
                self.danio(sp.dmg)
                self.estado_hud = "CHOQUE"
                self.cd_choque = 1.0
                p.x += -0.3 if p.x > 0 else 0.3
                g.snd.tono(160, 160, 2, "choque")

    def colisiones(self, dt):
        p = self.jug
        L = self.largo
        for a in self.autos:
            if a is p:
                continue
            dz = (a.pos - p.pos + L / 2) % L - L / 2
            if -150 < dz < 330 and abs(a.x - p.x) < 0.30 and self.cd_choque <= 0 and p.rueda <= 0:
                if dz > 0:
                    self.mover(p, (a.pos - 340) - p.pos if abs(a.pos - 340 - p.pos) < L / 2 else -150)
                p.vel = min(p.vel, a.vel * 0.88)
                a.vel *= 1.03
                p.x += (0.22 if p.x >= a.x else -0.22)
                self.cd_choque = 0.6
                self.estado_hud = "CHOQUE"
                self.danio(5)
                self.g.snd.tono(180, 120, 2, "choque")
                for _ in range(8):
                    self.part.append([W / 2 + random.uniform(-32, 32), 282.0, random.uniform(-90, 90),
                                      random.uniform(-140, -40), 0.3, YELLOW])

    def ia(self, a, dt):
        P = self.pista
        segs = P.segs
        n = P.n
        L = self.largo
        p = self.jug
        si = int(a.pos // SEG_LEN) % n
        seg = segs[si]
        sp = a.vel / MAX_SPEED
        if self.estado == "cuenta":
            return
        pen = max(min(abs(seg.curve) * 0.045, 0.26), min(abs(segs[(si + 12) % n].curve) * 0.04, 0.22))
        tgt = MAX_SPEED * a.base * (1 - pen)
        brecha = p.dist - a.dist
        if brecha > 4500:
            tgt *= 1 + min(0.10, (brecha - 4500) / 140000.0)
        elif brecha < -4500:
            tgt *= 1 - min(0.14, (-brecha - 4500) / 110000.0)
        dirx = 0
        for k in range(1, 15):
            s2 = segs[(si + k) % n]
            for o in s2.cars:
                if o is not a and abs(o.x - a.x) < 0.36:
                    dirx = 1 if a.x >= o.x else -1
                    if k < 7:
                        tgt = min(tgt, max(o.vel, MAX_SPEED * 0.4) * 1.02)
                    break
            if dirx:
                break
            for q in s2.spr:
                if q.alive and q.kind in ("obst", "solid") and abs(q.off - a.x) < 0.3 + q.wn * 0.4 and abs(q.off) < 1.2:
                    dirx = 1 if a.x >= q.off else -1
                    break
            if dirx:
                break
        dzp = (p.pos - a.pos + L / 2) % L - L / 2
        if 0 < dzp < SEG_LEN * 12 and abs(p.x - a.x) < 0.36 and not dirx:
            dirx = 1 if a.x >= p.x else -1
            tgt = min(tgt, max(p.vel, MAX_SPEED * 0.4) * 1.03)
        if dirx:
            if abs(a.x + dirx * 0.5) > 0.95:
                dirx = -dirx
            tx = clamp(a.x + dirx * 0.55, -0.92, 0.92)
        else:
            tx = clamp(a.lane + 0.2 * math.sin(self.t * 0.4 + a.fase), -0.85, 0.85)
        en_atajo = False
        if seg.ap >= 0 and a.plan[seg.ap] and abs(a.x) < 2.0:
            lado = P.atajos[seg.ap][2]
            tx = lado * 1.6
        if seg.side and a.x * seg.side > 1.12:
            en_atajo = True
        if a.vel < tgt:
            a.vel = min(tgt, a.vel + ACCEL * 0.9 * dt)
        else:
            a.vel = max(tgt, a.vel - FRENO * 0.5 * dt)
        m = dt * (0.5 + 1.3 * sp)
        a.x += clamp(tx - a.x, -m, m)
        eff = a.vel * (1 + ATAJO_BONUS) if en_atajo else a.vel
        self.mover(a, eff * dt)

    def _dibujar_controles_touch(self, cv):
        activos = self.g.ent.touch_btns
        specs = [
            ("izq", "<", (36, 48, 104), CYAN),
            ("der", ">", (36, 48, 104), CYAN),
            ("freno", "FRN", (140, 30, 44), RED),
            ("nitro", "N2O", (30, 90, 190), CYAN),
            ("gas", "GAS", (28, 130, 62), GREEN),
            ("pausa", "||", (40, 36, 82), WHITE),
            ("bocina", "CLX", (120, 88, 28), YELLOW),
        ]
        for nm, lbl, col_bg, col_bd in specs:
            r = TOUCH_RACE_RECTS[nm]
            surf = S(r.w, r.h)
            pressed = nm in activos
            al = 210 if pressed else 135
            pygame.draw.rect(surf, (*col_bg, al), (0, 0, r.w, r.h), border_radius=10)
            pygame.draw.rect(surf, (*(YELLOW if pressed else col_bd), 230), (0, 0, r.w, r.h), 2, border_radius=10)
            sc = 3 if nm in ("izq", "der") else 2
            text(surf, lbl, r.w // 2, r.h // 2 - (7 if sc == 3 else 5), WHITE, sc, DK, "c")
            cv.blit(surf, r.topleft)

    def dibujar(self, cv):
        P = self.pista
        p = self.jug
        P.dibujar(cv, self.cam, p.x, self.t)

        if P.th.nocturno and p.vel > 100:
            cv.blit(self.g.faros_surf, (0, HORIZON))

        self.dib_jugador(cv)

        for q in self.part:
            cv.fill(q[5], (int(q[0]), int(q[1]), 4, 4))

        if P.th.clima == "lluvia":
            for gx, gy, _ in self.gotas:
                pygame.draw.line(cv, (140, 190, 255), (int(gx), int(gy)), (int(gx - 4), int(gy + 10)), 1)
        elif P.th.clima == "nieve":
            for gx, gy, _ in self.gotas:
                cv.fill((235, 244, 255), (int(gx), int(gy), 3, 3))
        elif P.th.clima == "hojas":
            for i, (gx, gy, _) in enumerate(self.gotas):
                cv.fill(ORANGE if i % 2 == 0 else YELLOW, (int(gx), int(gy), 3, 2))
        elif P.th.clima == "petalos":
            for i, (gx, gy, _) in enumerate(self.gotas):
                cv.fill((255, 180, 214) if i % 2 == 0 else (255, 224, 238), (int(gx), int(gy), 3, 2))
        elif P.th.clima == "ceniza":
            for i, (gx, gy, _) in enumerate(self.gotas):
                cv.fill((255, 130, 40) if i % 3 == 0 else (255, 210, 90), (int(gx), int(gy), 2, 2))

        if p.nitro_on or p.boost > 0 or p.en_atajo or p.rebufo:
            col_l = CYAN if p.rebufo else WHITE
            for _ in range(16):
                x = random.randrange(W)
                y = random.randrange(HORIZON, H)
                cv.fill(col_l, (x, y, 2, 3 + abs(x - W // 2) // 50))

        if self.shake > 0:
            cv.scroll(random.randint(-4, 4), random.randint(-4, 4))
        if self.flash > 0:
            f = self.g.flash_surf
            f.set_alpha(int(110 * self.flash / 0.25))
            cv.blit(f, (0, 0))
        self.hud(cv)

        # Mostrar controles táctiles en pantalla SOLO al jugar si el touch fue detectado
        if self.g.touch_activo and self.estado in ("cuenta", "correr", "llegada"):
            self._dibujar_controles_touch(cv)

        for i, (txt, col, _) in enumerate(self.msgs):
            text(cv, txt, W // 2, 72 + i * 26, col, 4, DK, "c")
        if self.estado == "cuenta":
            n = int(math.ceil(self.t_cuenta - 0.6))
            if n >= 1:
                text(cv, str(min(3, n)), W // 2, 100, YELLOW, 16, DK, "c")
        elif self.estado == "pausa":
            self.g.oscurecer(cv)
            self.g.touch_zonas = []
            text(cv, "PAUSA", W // 2, 86, WHITE, 10, PINK, "c")
            self.g._add_zona(190, 176, 260, 32, "pausa_cont")
            panel(cv, 190, 176, 450, 208, 6, NAVY, CYAN)
            text(cv, "CONTINUAR", W // 2, 185, WHITE, 2, DK, "c")
            self.g._add_zona(190, 216, 260, 32, "pausa_rein")
            panel(cv, 190, 216, 450, 248, 6, NAVY, YELLOW)
            text(cv, "REINICIAR", W // 2, 225, YELLOW, 2, DK, "c")
            self.g._add_zona(190, 256, 260, 32, "pausa_salir")
            panel(cv, 190, 256, 450, 288, 6, NAVY, PINK)
            text(cv, "SALIR AL MENU", W // 2, 265, PINK, 2, DK, "c")

    def dib_jugador(self, cv):
        p = self.jug
        sp = p.vel / MAX_SPEED
        if p.rueda > 0 and int(self.t * 10) % 2 == 0:
            return
        sprites_auto = self.pista.img["jug_sprites"][p.color]
        im = sprites_auto[0 if p.giro < -0.35 else 2 if p.giro > 0.35 else 1]
        bob = int(math.sin(self.t * 28) * 2.0) if sp > 0.05 else 0
        if abs(p.x) > 1.1 and not p.en_atajo and sp > 0.1:
            bob += random.randint(-2, 2)
        x = W // 2 - im.get_width() // 2
        y = 314 - im.get_height() + bob
        sh = S(im.get_width() + 20, 26)
        pygame.draw.ellipse(sh, (8, 4, 20, 175), (0, 2, sh.get_width(), 22))
        cv.blit(sh, (x - 10, 296))
        cv.blit(im, (x, y))

        if (self.g.ent.freno or p.drift_dir != 0) and sp > 0.05:
            for lx in (x + 14, x + im.get_width() - 48):
                pygame.draw.rect(cv, (255, 30, 30), (lx, y + 38, 34, 8))
                pygame.draw.rect(cv, (255, 190, 190), (lx + 4, y + 40, 26, 3))

        if p.backfire_t > 0:
            for sx in (-30, 30):
                pygame.draw.circle(cv, (255, 180, 40), (W // 2 + sx, y + 65), random.randint(4, 8))
                pygame.draw.circle(cv, (255, 250, 190), (W // 2 + sx, y + 65), 3)

        if p.nitro_on or p.boost > 0:
            c_ext = (60, 160, 255) if p.boost > 0 and not p.nitro_on else (255, 120, 30)
            for sx in (-30, 30):
                h = random.randint(16, 32)
                pygame.draw.polygon(cv, c_ext, [(W // 2 + sx - 6, 300), (W // 2 + sx + 6, 300), (W // 2 + sx, 300 + h)])
                pygame.draw.polygon(cv, (190, 235, 255), [(W // 2 + sx - 2, 300), (W // 2 + sx + 2, 300), (W // 2 + sx, 300 + h // 2)])

    def hud(self, cv):
        p = self.jug
        text(cv, "TOTAL TIME", 10, 8, PINK, 2, DK)
        text(cv, fmt_t(self.t_carr), 124, 8, WHITE, 2, DK)
        text(cv, "LAP TIME", 10, 26, PINK, 2, DK)
        text(cv, fmt_t(self.t_vuelta), 124, 26, WHITE, 2, DK)
        text(cv, "VIDA", 10, 46, PINK, 2, DK)
        vc = GREEN if p.vida > 60 else ORANGE if p.vida > 30 else RED
        barra(cv, 60, 46, 88, 10, p.vida / 100.0, vc)
        text(cv, "NITRO", 10, 62, PINK, 2, DK)
        barra(cv, 60, 62, 88, 10, p.nitro / 100.0, (60, 150, 255))
        text(cv, "PTS %d" % self.puntos, 10, 78, YELLOW, 2, DK)
        text(cv, "%s | %s" % (self.g.nombre_piloto, p.modelo["nombre"]), 10, 96, CYAN, 2, DK)

        if p.drift_dir != 0:
            col_d = CYAN if p.drift_t >= 0.75 else ORANGE
            text(cv, "DRIFT!", W // 2, 46, col_d, 3, DK, "c")
        elif p.rebufo:
            text(cv, "REBUFO +", W // 2, 46, CYAN, 2, DK, "c")

        panel(cv, 524, 8, 630, 62, 12, NAVY, NAVY2)
        text(cv, ordinal(self.lugar) if self.modo != "contrarreloj" else "SOLO", 578, 16, WHITE, 4, DK, "c")
        text(cv, "LAP", 540, 44, CYAN, 2, DK)
        text(cv, "%d/%d" % (self.vuelta, self.vueltas), 576, 44, WHITE, 2, DK)
        eff = p.vel * (1 + ATAJO_BONUS) if p.en_atajo else p.vel
        kmh = int(min(999, eff / MAX_SPEED * 210))
        marcha = min(5, max(1, kmh // 44 + 1))
        if not self.g.touch_activo:
            panel(cv, 474, 292, 632, 354, 12, NAVY, NAVY2)
            text(cv, "M%d" % marcha, 486, 304, YELLOW, 2, DK)
            text(cv, "%d" % kmh, 584, 302, CYAN, 4, (10, 60, 70), "r")
            text(cv, "KMH", 590, 320, WHITE, 2, DK)
            nseg = 20
            lleno = int(nseg * min(1.0, kmh / 260.0))
            for i in range(nseg):
                col = (60, 40, 100)
                if i < lleno:
                    col = CYAN if i < 16 else (236, 40, 170)
                cv.fill(col, (486 + i * 7, 334, 5, 10))
            cv.blit(self.pista.mini, (14, 278))
            pts = self.pista.mpts
            n = self.pista.n
            for a in self.autos:
                if a is p:
                    continue
                mx, my = pts[int(a.pos // SEG_LEN) % n]
                cv.fill((255, 90, 90), (14 + mx - 1, 278 + my - 1, 3, 3))
            mx, my = pts[int(p.pos // SEG_LEN) % n]
            cv.fill((255, 60, 170), (14 + mx - 2, 278 + my - 2, 5, 5))
        else:
            # Con touch activo, mover velocímetro y minimapa arriba para no tapar los botones táctiles
            text(cv, "M%d  %d KMH" % (marcha, kmh), W // 2, 36, CYAN, 2, DK, "c")
            cv.blit(self.pista.mini, (558, 70))
            pts = self.pista.mpts
            n = self.pista.n
            mx, my = pts[int(p.pos // SEG_LEN) % n]
            cv.fill((255, 60, 170), (558 + mx - 2, 70 + my - 2, 5, 5))


class Juego:
    def __init__(self):
        try:
            pygame.mixer.pre_init(22050, -16, 1, 2048)
        except Exception:
            pass
        pygame.init()
        pygame.display.set_caption("PIXEL RUSH GP")
        en_android = ("ANDROID_ARGUMENT" in os.environ) or ("ANDROID_PRIVATE" in os.environ)
        if en_android:
            try:
                self.win = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
            except Exception:
                self.win = pygame.display.set_mode((0, 0))
            self.win.fill((10, 8, 24))
            pygame.display.flip()
            pygame.event.pump()
        else:
            self.win = pygame.display.set_mode((960, 540), pygame.RESIZABLE)
        self.cv = pygame.Surface((W, H))
        self._scaled_buf = None
        self._scaled_size = (0, 0)
        self.clock = pygame.time.Clock()

        self.mus = Musica()
        self.snd = Sonido(self.mus)
        self.ent = Entrada()
        self.flash_surf = pygame.Surface((W, H))
        self.flash_surf.fill((255, 30, 30))
        self.sombra = pygame.Surface((W, H))
        self.sombra.fill((8, 4, 24))
        self.sombra.set_alpha(150)

        self.faros_surf = S(W, H - HORIZON)
        pygame.draw.polygon(self.faros_surf, (255, 248, 200, 26), [(W // 2 - 42, H - HORIZON), (W // 2 - 190, 20), (W // 2 - 10, 20)])
        pygame.draw.polygon(self.faros_surf, (255, 248, 200, 26), [(W // 2 + 42, H - HORIZON), (W // 2 + 10, 20), (W // 2 + 190, 20)])

        self.crt_on = not EN_ANDROID
        self.en_fondo = False
        self.trailer_rot = 0
        self.crt_surf = S(W, H)
        for y in range(0, H, 2):
            self.crt_surf.fill((0, 0, 0, 34), (0, y, W, 1))

        # Estado Touch / Mouse
        self.touch_activo = True
        self.dedos = {}
        self.mouse_down = False
        self.mouse_pos = (0, 0)
        self.taps_cola = []
        self.touch_zonas = []

        self.pistas = {}
        self.cm = None
        self.cargar()
        self.estado = "titulo"
        self.t = 0.0
        self.sel = 0
        self.mapa = 0
        self.auto_idx = 0
        self.marca_idx = 0
        self.modelo_sub_idx = 0
        self.cat_foco = 0
        self.color_agencia_idx = [0] * len(MODELOS_JUGADOR)
        self.vista_catalogo = "ambas"
        self.modo = "rapida"
        self.copa_idx = 0
        self.copa_ronda = 0
        self.copa_pts = 0
        self.vueltas = 3
        self.dif = 1
        self.cam = 0.0
        self.carrera = None
        self.hud_t = 0.0
        self.hud_last = ""

        self.nombre_piloto = cargar_nombre_piloto()
        self.nombre_buf = self.nombre_piloto or "PILOTO"
        self.teclado_idx = 0

        self.trailer_mapa_idx = 0
        self.trailer_timer = 0.0
        self.trailer_autos = []
        self._init_trailer_autos()

    def _win_a_canvas(self, pos, normalizado=False):
        ww, wh = self.win.get_size()
        if normalizado:
            wx, wy = pos[0] * ww, pos[1] * wh
        else:
            wx, wy = pos
        sc = min(ww / float(W), wh / float(H))
        dw, dh = max(1, int(W * sc)), max(1, int(H * sc))
        ox = (ww - dw) // 2
        oy = (wh - dh) // 2
        cx = int((wx - ox) / max(1.0, dw) * W)
        cy = int((wy - oy) / max(1.0, dh) * H)
        return (clamp(cx, 0, W - 1), clamp(cy, 0, H - 1))

    def _add_zona(self, x, y, w, h, tag):
        self.touch_zonas.append((pygame.Rect(x, y, w, h), tag))

    def _consumir_tap(self):
        if not self.taps_cola:
            return None
        pt = self.taps_cola.pop(0)
        for rect, tag in reversed(self.touch_zonas):
            if rect.collidepoint(pt):
                return tag, pt, rect
        return None

    def _aplicar_color_agencia(self, car_idx):
        c_ag_idx = self.color_agencia_idx[car_idx]
        _, pal_k = COLORES_AGENCIA[c_ag_idx]
        car = MODELOS_JUGADOR[car_idx]
        rear = hacer_auto_detallado(car, "trasera", pal_k)
        front = hacer_auto_detallado(car, "frontal", pal_k)
        self.cm["autos"][car_idx] = rear
        self.cm["autos_front"][car_idx] = front
        self.cm["jug_sprites"][car_idx] = [inclinar(rear, -8), rear, inclinar(rear, 8)]
        for p in self.pistas.values():
            p.img["autos"] = self.cm["autos"]
            p.img["jug_sprites"] = self.cm["jug_sprites"]

    def _init_trailer_autos(self):
        rng = random.Random(42)
        self.trailer_autos = []
        indices = list(range(len(MODELOS_JUGADOR)))
        rng.shuffle(indices)
        for i in range(10):
            c_idx = indices[i]
            a = Auto(MODELOS_JUGADOR[c_idx]["nombre"], c_idx)
            a.pos = i * 420.0
            a.x = rng.uniform(-0.7, 0.7)
            a.vel = rng.uniform(5200.0, 7400.0)
            a.lane = a.x
            self.trailer_autos.append(a)

    def cargar(self):
        def _prog_autos(i, tot, nom):
            self.cv.fill((10, 8, 24))
            text(self.cv, "CARGANDO 45 AUTOS", W // 2, 130, WHITE, 5, PINK, "c")
            text(self.cv, "%d/%d %s" % (i, tot, nom[:22]), W // 2, 194, CYAN, 2, None, "c")
            barra(self.cv, 160, 236, 320, 12, i / float(tot), CYAN)
            self.flip()
            pygame.event.pump()
        self.cm = construir_comunes(_prog_autos)
        self.cv.fill((10, 8, 24))
        text(self.cv, "CARGANDO PISTA INICIAL", W // 2, 130, WHITE, 4, PINK, "c")
        text(self.cv, MAPAS[ORDEN[0]]["nombre"], W // 2, 194, CYAN, 2, None, "c")
        self.flip()
        pygame.event.pump()
        self.obtener_pista(ORDEN[0])

    def obtener_pista(self, key):
        if key not in self.pistas:
            while len(self.pistas) >= MAX_PISTAS_CACHE:
                oldest = next(iter(self.pistas))
                del self.pistas[oldest]
                _gc.collect()
            self.cv.fill((10, 8, 24))
            text(self.cv, "CARGANDO MAPA...", W // 2, 148, WHITE, 4, PINK, "c")
            text(self.cv, MAPAS[key]["nombre"], W // 2, 196, CYAN, 2, None, "c")
            self.flip()
            pygame.event.pump()
            self.pistas[key] = Pista(key, Tema(key), self.cm)
        return self.pistas[key]

    def oscurecer(self, cv):
        cv.blit(self.sombra, (0, 0))

    def flip(self):
        if self.crt_on:
            self.cv.blit(self.crt_surf, (0, 0))
        ww, wh = self.win.get_size()
        sc = min(ww / float(W), wh / float(H))
        dw, dh = max(1, int(W * sc)), max(1, int(H * sc))
        self.win.fill((0, 0, 0))
        ox, oy = (ww - dw) // 2, (wh - dh) // 2
        try:
            if self._scaled_buf is None or self._scaled_size != (dw, dh):
                self._scaled_buf = pygame.Surface((dw, dh))
                self._scaled_size = (dw, dh)
            pygame.transform.scale(self.cv, (dw, dh), self._scaled_buf)
            self.win.blit(self._scaled_buf, (ox, oy))
        except Exception:
            try:
                self.win.blit(pygame.transform.scale(self.cv, (dw, dh)), (ox, oy))
            except Exception:
                self.win.blit(self.cv, (0, 0))
        pygame.display.flip()

    def enviar_hud(self, puntos, vida, extra, estado, forzar=False):
        ahora = time.time()
        msg = "HUD,%d,%d,%s,%s" % (int(puntos), int(vida), extra.replace(",", " "), estado.replace(",", " "))
        if not forzar:
            if ahora - self.hud_t < 0.25:
                return
            if msg == self.hud_last and ahora - self.hud_t < 1.5:
                return
        self.hud_t = ahora
        self.hud_last = msg

    def iniciar_carrera(self):
        if self.modo == "campeonato":
            copa = COPAS[self.copa_idx]
            mk = copa["mapas"][self.copa_ronda]
            v = copa["vueltas"]
            d = copa["dif"]
        else:
            mk = ORDEN[self.mapa]
            v = self.vueltas
            d = self.dif
        self.carrera = Carrera(self, mk, v, d, self.auto_idx, self.modo)
        self.estado = "carrera"
        self.snd.melodia([(440, 90), (554, 90), (659, 160)], 3)
        self.enviar_hud(0, 100, "P10/10 V1/%d" % v, "3-2-1", True)

    def _fondo_demo(self, dt):
        P = self.obtener_pista(ORDEN[self.mapa])
        self.cam = (self.cam + 4800 * dt) % P.largo
        seg = P.seg_en(self.cam + PLAYER_Z)
        P.scroll(seg.curve, 0.55, dt)
        P.dibujar(self.cv, self.cam, 0.35 * math.sin(self.t * 0.7), self.t)

    def _actualizar_trailer(self, dt):
        self.trailer_timer += dt
        if self.trailer_timer >= 4.2:
            self.trailer_timer = 0.0
            for a in self.trailer_autos:
                if a.seg is not None:
                    try:
                        a.seg.cars.remove(a)
                    except ValueError:
                        pass
                    a.seg = None
            self.trailer_rot += 1
            if not EN_ANDROID:
                self.trailer_mapa_idx = (self.trailer_mapa_idx + 1) % len(ORDEN)
            self.cam = 0.0
            base_off = (self.trailer_rot * 4) % len(MODELOS_JUGADOR)
            for i, a in enumerate(self.trailer_autos):
                a.color = (base_off + i * 4) % len(MODELOS_JUGADOR)
                a.nombre = MODELOS_JUGADOR[a.color]["nombre"]

        P = self.obtener_pista(ORDEN[self.trailer_mapa_idx])
        self.cam = (self.cam + 5600 * dt) % P.largo
        for i, a in enumerate(self.trailer_autos):
            rel = (a.pos - self.cam) % P.largo
            if rel > DRAW_DIST * SEG_LEN * 0.85 or rel < PLAYER_Z:
                a.pos = (self.cam + PLAYER_Z + 400 + i * 380) % P.largo
            a.pos = (a.pos + a.vel * dt) % P.largo
            a.x = clamp(a.lane + 0.35 * math.sin(self.t * 1.4 + i), -0.85, 0.85)
            P.colocar(a)
        seg = P.seg_en(self.cam + PLAYER_Z)
        P.scroll(seg.curve, 0.65, dt)
        P.dibujar(self.cv, self.cam, 0.28 * math.sin(self.t * 0.8), self.t)
        col_hero = (int(self.t * 0.5) * 3) % len(MODELOS_JUGADOR)
        im_hero = P.img["jug_sprites"][col_hero][1]
        bob = int(math.sin(self.t * 24) * 2)
        hx = W // 2 - im_hero.get_width() // 2 + int(math.sin(self.t * 1.3) * 40)
        self.cv.blit(im_hero, (hx, 232 + bob))
        for sx in (-28, 28):
            h_f = random.randint(10, 22)
            pygame.draw.polygon(self.cv, CYAN, [(hx + 60 + sx - 4, 294 + bob), (hx + 60 + sx + 4, 294 + bob),
                                                (hx + 60 + sx, 294 + bob + h_f)])

    def paso_titulo(self, dt):
        self.mus.tocar("menu", 1.0)
        e = self.ent

        tap = self._consumir_tap()
        if tap:
            tag, _, _ = tap
            if tag == "jugar":
                self.snd.melodia([(523, 100), (659, 100), (784, 160)], 3)
                if not self.nombre_piloto:
                    self.nombre_buf = "PILOTO"
                    self.estado = "nombre"
                else:
                    self.estado = "seleccion"
                return

        self._actualizar_trailer(dt)
        cv = self.cv
        self.touch_zonas = []
        top_bar = S(W, 118)
        top_bar.fill((10, 6, 28, 165))
        cv.blit(top_bar, (0, 0))

        text(cv, "PIXEL RUSH GP", W // 2, 16, PINK, 7, (70, 10, 90), "c")
        text(cv, "GRAND PRIX EDITION", W // 2, 66, CYAN, 3, (10, 50, 70), "c")

        mk = ORDEN[self.trailer_mapa_idx]
        text(cv, "TRAILER: %s (%d/20)" % (MAPAS[mk]["nombre"], self.trailer_mapa_idx + 1),
             W // 2, 96, YELLOW, 2, DK, "c")

        self._add_zona(0, 0, W, H, "jugar")
        panel(cv, 150, 240, 490, 292, 10, (20, 24, 62), CYAN)
        if int(self.t * 2.5) % 2 == 0:
            text(cv, "TOCA LA PANTALLA PARA JUGAR", W // 2, 258, WHITE, 2, DK, "c")
        else:
            text(cv, "TOCA LA PANTALLA PARA JUGAR", W // 2, 258, YELLOW, 2, DK, "c")

        text(cv, "MODO TACTIL  |  45 AUTOS  |  9 MARCAS  |  20 MAPAS", W // 2, 316, (190, 200, 240), 2, DK, "c")
        self.enviar_hud(0, 100, "LISTO", "MENU")
        if e.p("ok"):
            self.snd.melodia([(523, 100), (659, 100), (784, 160)], 3)
            if not self.nombre_piloto:
                self.nombre_buf = "PILOTO"
                self.estado = "nombre"
            else:
                self.estado = "seleccion"

    def paso_nombre(self, dt):
        self.mus.tocar("menu", 1.0)
        e = self.ent
        letras = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_- "

        tap = self._consumir_tap()
        if tap:
            tag, _, _ = tap
            if tag.startswith("key_"):
                idx_k = int(tag[4:])
                self.teclado_idx = idx_k
                if idx_k == len(letras):
                    self.nombre_buf = self.nombre_buf[:-1]
                    self.snd.tono(700, 30, 1, "coin")
                elif idx_k == len(letras) + 1:
                    self.nombre_piloto = self.nombre_buf.strip() or "PILOTO"
                    guardar_nombre_piloto(self.nombre_piloto)
                    self.estado = "seleccion"
                    self.snd.melodia([(523, 80), (784, 140)], 2)
                    return
                elif len(self.nombre_buf) < 12:
                    self.nombre_buf += letras[idx_k]
                    self.snd.tono(1150, 25, 1, "coin")

        if e.p("izq"):
            self.teclado_idx = (self.teclado_idx - 1) % (len(letras) + 2)
            self.snd.tono(950, 20, 1, "coin")
        if e.p("der"):
            self.teclado_idx = (self.teclado_idx + 1) % (len(letras) + 2)
            self.snd.tono(950, 20, 1, "coin")
        if e.p("arr"):
            self.teclado_idx = (self.teclado_idx - 10) % (len(letras) + 2)
            self.snd.tono(950, 20, 1, "coin")
        if e.p("aba"):
            self.teclado_idx = (self.teclado_idx + 10) % (len(letras) + 2)
            self.snd.tono(950, 20, 1, "coin")

        if e.p("ok"):
            if self.teclado_idx == len(letras):
                self.nombre_buf = self.nombre_buf[:-1]
                self.snd.tono(700, 30, 1, "coin")
            elif self.teclado_idx == len(letras) + 1:
                self.nombre_piloto = self.nombre_buf.strip() or "PILOTO"
                guardar_nombre_piloto(self.nombre_piloto)
                self.estado = "seleccion"
                self.snd.melodia([(523, 80), (784, 140)], 2)
                return
            elif len(self.nombre_buf) < 12:
                self.nombre_buf += letras[self.teclado_idx]
                self.snd.tono(1150, 25, 1, "coin")

        if e.p("atras"):
            self.nombre_piloto = self.nombre_buf.strip() or "PILOTO"
            guardar_nombre_piloto(self.nombre_piloto)
            self.estado = "seleccion"
            return

        self._fondo_demo(dt)
        cv = self.cv
        self.oscurecer(cv)
        self.touch_zonas = []
        text(cv, "NOMBRE DEL PILOTO", W // 2, 22, PINK, 5, DK, "c")

        panel(cv, 140, 74, 500, 118, 8, NAVY, CYAN)
        cur = "_" if int(self.t * 3) % 2 == 0 else " "
        text(cv, self.nombre_buf + cur, W // 2, 88, YELLOW, 4, DK, "c")

        panel(cv, 60, 134, 580, 290, 8, NAVY, NAVY2)
        for i in range(len(letras) + 2):
            col = i % 10
            row = i // 10
            bx = 76 + col * 49
            by = 148 + row * 34
            self._add_zona(bx - 4, by - 4, 42, 26, "key_%d" % i)
            sel_k = (i == self.teclado_idx)
            lbl = "BOR" if i == len(letras) else ("OK!" if i == len(letras) + 1 else letras[i])
            if sel_k:
                cv.fill(PINK, (bx - 4, by - 4, 42, 26))
                pygame.draw.rect(cv, CYAN, (bx - 4, by - 4, 42, 26), 2)
            text(cv, lbl, bx + 16, by + 2, WHITE if not sel_k else YELLOW, 2, DK, "c")

        text(cv, "TOCA LAS LETRAS O ESCRIBE CON TECLADO / CONTROL", W // 2, 312, CYAN, 2, DK, "c")
        text(cv, "PRESIONA OK! PARA GUARDAR", W // 2, 334, (200, 200, 230), 2, DK, "c")

    def paso_seleccion(self, dt):
        self.mus.tocar("menu", 1.0)
        e = self.ent
        modos = ["rapida", "campeonato", "contrarreloj"]

        tap = self._consumir_tap()
        if tap:
            tag, pt, rect = tap
            if tag.startswith("dec_") or tag.startswith("inc_") or tag.startswith("row_"):
                d_tap = -1 if tag.startswith("dec_") else 1
                row_i = int(tag[4:])
                self.sel = row_i
                if row_i == 0:
                    mi = (modos.index(self.modo) + d_tap) % len(modos)
                    self.modo = modos[mi]
                elif row_i == 1:
                    if self.modo == "campeonato":
                        self.copa_idx = (self.copa_idx + d_tap) % len(COPAS)
                        self.mapa = ORDEN.index(COPAS[self.copa_idx]["mapas"][0])
                    else:
                        self.estado = "mapas"
                        self.snd.melodia([(659, 80), (880, 120)], 2)
                        return
                elif row_i == 2:
                    car = MODELOS_JUGADOR[self.auto_idx]
                    self.marca_idx = MARCAS_ORDEN.index(car["marca"])
                    self.modelo_sub_idx = CATALOGO_MARCAS[car["marca"]].index(self.auto_idx)
                    self.cat_foco = 0
                    self.estado = "catalogo"
                    self.snd.melodia([(659, 80), (880, 120)], 2)
                    return
                elif row_i == 3:
                    self.nombre_buf = self.nombre_piloto or "PILOTO"
                    self.estado = "nombre"
                    return
                elif row_i == 4:
                    self.vueltas = ((self.vueltas - 1 + d_tap) % 5) + 1
                elif row_i == 5:
                    self.dif = (self.dif + d_tap) % 4
                elif row_i == 6:
                    self.copa_ronda = 0
                    self.copa_pts = 0
                    self.iniciar_carrera()
                    return
                self.snd.tono(1150, 25, 1, "coin")
            elif tag == "volver_tit":
                self.estado = "titulo"
                return

        if e.p("arr"):
            self.sel = (self.sel - 1) % 7
            self.snd.tono(900, 25, 1, "coin")
        if e.p("aba"):
            self.sel = (self.sel + 1) % 7
            self.snd.tono(900, 25, 1, "coin")
        d = (1 if e.p("der") else 0) - (1 if e.p("izq") else 0)
        if d:
            self.snd.tono(1200, 30, 1, "coin")
            if self.sel == 0:
                mi = (modos.index(self.modo) + d) % len(modos)
                self.modo = modos[mi]
            elif self.sel == 1:
                if self.modo == "campeonato":
                    self.copa_idx = (self.copa_idx + d) % len(COPAS)
                    self.mapa = ORDEN.index(COPAS[self.copa_idx]["mapas"][0])
                else:
                    self.estado = "mapas"
                    return
            elif self.sel == 2:
                car = MODELOS_JUGADOR[self.auto_idx]
                self.marca_idx = MARCAS_ORDEN.index(car["marca"])
                self.modelo_sub_idx = CATALOGO_MARCAS[car["marca"]].index(self.auto_idx)
                self.cat_foco = 0
                self.estado = "catalogo"
                return
            elif self.sel == 4:
                self.vueltas = int(clamp(self.vueltas + d, 1, 5))
            elif self.sel == 5:
                self.dif = int(clamp(self.dif + d, 0, 3))

        if e.p("atras"):
            self.estado = "titulo"
            return
        if e.p("ok"):
            if self.sel == 1 and self.modo != "campeonato":
                self.estado = "mapas"
                self.snd.melodia([(659, 80), (880, 120)], 2)
                return
            elif self.sel == 2:
                car = MODELOS_JUGADOR[self.auto_idx]
                self.marca_idx = MARCAS_ORDEN.index(car["marca"])
                self.modelo_sub_idx = CATALOGO_MARCAS[car["marca"]].index(self.auto_idx)
                self.cat_foco = 0
                self.estado = "catalogo"
                self.snd.melodia([(659, 80), (880, 120)], 2)
                return
            elif self.sel == 3:
                self.nombre_buf = self.nombre_piloto or "PILOTO"
                self.estado = "nombre"
                self.snd.tono(1100, 40, 1, "coin")
                return
            else:
                self.copa_ronda = 0
                self.copa_pts = 0
                self.iniciar_carrera()
                return

        self._fondo_demo(dt)
        cv = self.cv
        self.oscurecer(cv)
        self.touch_zonas = []
        P = self.obtener_pista(ORDEN[self.mapa])
        mod = MODELOS_JUGADOR[self.auto_idx]
        recs = cargar_records()
        rec_t = recs.get(ORDEN[self.mapa])

        text(cv, "PIXEL RUSH GP - MENU", W // 2, 10, PINK, 4, (70, 10, 90), "c")
        modo_lbl = {"rapida": "CARRERA RAPIDA", "campeonato": "CAMPEONATO (NIVELES)", "contrarreloj": "CONTRARRELOJ"}[self.modo]
        mapa_lbl = COPAS[self.copa_idx]["nombre"] if self.modo == "campeonato" else ("%d/20 %s" % (self.mapa + 1, P.nombre))
        vueltas_lbl = str(COPAS[self.copa_idx]["vueltas"]) if self.modo == "campeonato" else str(self.vueltas)
        dif_lbl = ["FACIL", "NORMAL", "DIFICIL", "EXTREMO"][COPAS[self.copa_idx]["dif"] if self.modo == "campeonato" else self.dif]

        items = [
            ("MODO", modo_lbl),
            ("NIVEL" if self.modo == "campeonato" else "MAPAS", mapa_lbl),
            ("AUTO Y COLOR", mod["nombre"]),
            ("PILOTO", self.nombre_piloto or "PILOTO"),
            ("VUELTAS", vueltas_lbl),
            ("DIFICULTAD", dif_lbl),
            ("", "CORRER!"),
        ]
        for i, (a, b) in enumerate(items):
            y = 48 + i * 31
            self._add_zona(20, y - 4, 386, 25, "row_%d" % i)
            if i == self.sel:
                cv.fill((70, 40, 130), (20, y - 4, 386, 25))
                pygame.draw.rect(cv, CYAN, (20, y - 4, 386, 25), 2)
            if i < 6:
                text(cv, a, 30, y, PINK if i == self.sel else (200, 150, 220), 2, DK)
                es_ciclo = (i == 0) or (i == 1 and self.modo == "campeonato") or (i in (4, 5) and self.modo != "campeonato")
                if i in (2, 3) and i == self.sel:
                    txt_b = "%s [ABRIR]" % b
                    text(cv, txt_b, 398, y, WHITE, 2, DK, "r")
                elif i == 1 and self.modo != "campeonato" and i == self.sel:
                    txt_b = "%s [VER 20]" % b
                    text(cv, txt_b, 398, y, WHITE, 2, DK, "r")
                elif es_ciclo:
                    txt_b = "< %s >" % b
                    text(cv, txt_b, 398, y, WHITE, 2, DK, "r")
                    val_w = len(txt_b) * 8
                    x_izq = max(140, 398 - val_w - 8)
                    self._add_zona(x_izq, y - 4, 34, 25, "dec_%d" % i)
                    self._add_zona(374, y - 4, 32, 25, "inc_%d" % i)
                else:
                    text(cv, b, 398, y, WHITE, 2, DK, "r")
            else:
                text(cv, b, 213, y - 2, YELLOW if i == self.sel else (200, 200, 120), 3, DK, "c")

        panel(cv, 418, 46, 622, 258, 10, NAVY, NAVY2)
        logo = self.cm["logos"][mod["marca"]]
        cv.blit(logo, (426, 52))
        text(cv, mod["marca"], 486, 56, GOLD, 2, DK)
        c_ag_nom = COLORES_AGENCIA[self.color_agencia_idx[self.auto_idx]][0]
        c_lbl = mod["color_txt"] if c_ag_nom == "ORIGINAL" else c_ag_nom
        text(cv, c_lbl[:14], 486, 72, (180, 190, 225), 2, DK)

        im_auto = self.cm["autos"][self.auto_idx]
        cv.blit(im_auto, (520 - im_auto.get_width() // 2, 92))
        st_names = ["VEL", "GIRO", "NITRO", "BLIND"]
        for idx_s, s_nm in enumerate(st_names):
            sy = 178 + idx_s * 18
            text(cv, s_nm, 432, sy, CYAN, 2, DK)
            barra(cv, 504, sy, 102, 8, mod["stats"][idx_s] / 10.0, PINK)

        if self.modo == "campeonato":
            copa = COPAS[self.copa_idx]
            trof = recs.get("_trofeos", {}).get(copa["key"])
            tr_txt = "MEJOR: %s" % ordinal(trof) if trof else "SIN TROFEO"
            text(cv, "PISTAS: %s  |  %s" % ("-".join(m[:3].upper() for m in copa["mapas"]), tr_txt),
                 W // 2, 276, GOLD, 2, DK, "c")
        else:
            text(cv, "ATAJOS: %d  LARGO: %s KM  RECORD: %s" % (len(P.atajos), P.cfg["laps_km"], fmt_t(rec_t)),
                 W // 2, 276, CYAN, 2, DK, "c")
        self._add_zona(14, 314, 110, 26, "volver_tit")
        text(cv, "< TITULO", 20, 318, ORANGE, 2, DK)
        text(cv, "TOCA UNA OPCION PARA CAMBIAR O ABRIR", 380, 318, (200, 200, 230), 2, DK, "c")
        self.enviar_hud(0, 100, "MAPA %d/20" % (self.mapa + 1), "MENU")

    def paso_mapas(self, dt):
        self.mus.tocar("menu", 1.0)
        e = self.ent

        tap = self._consumir_tap()
        if tap:
            tag, _, _ = tap
            if tag.startswith("map_"):
                self.mapa = int(tag[4:])
                self.cam = 0.0
                self.snd.tono(1050, 25, 1, "coin")
            elif tag == "cargar_mapa":
                self.estado = "seleccion"
                self.snd.melodia([(523, 80), (784, 120)], 2)
                return
            elif tag == "volver":
                self.estado = "seleccion"
                return

        if e.p("izq"):
            self.mapa = (self.mapa - 1) % len(ORDEN)
            self.cam = 0.0
            self.snd.tono(1050, 25, 1, "coin")
        if e.p("der"):
            self.mapa = (self.mapa + 1) % len(ORDEN)
            self.cam = 0.0
            self.snd.tono(1050, 25, 1, "coin")
        if e.p("arr"):
            self.mapa = (self.mapa - 4) % len(ORDEN)
            self.cam = 0.0
            self.snd.tono(1050, 25, 1, "coin")
        if e.p("aba"):
            self.mapa = (self.mapa + 4) % len(ORDEN)
            self.cam = 0.0
            self.snd.tono(1050, 25, 1, "coin")

        if e.p("ok"):
            self.estado = "seleccion"
            self.snd.melodia([(523, 80), (784, 120)], 2)
            return
        if e.p("atras"):
            self.estado = "seleccion"
            return

        self._fondo_demo(dt)
        cv = self.cv
        self.oscurecer(cv)
        self.touch_zonas = []
        text(cv, "SELECCIONAR MAPA (20 PISTAS)", W // 2, 8, PINK, 3, DK, "c")

        for idx, mk in enumerate(ORDEN):
            col = idx % 4
            row = idx // 4
            bx = 14 + col * 102
            by = 34 + row * 54
            self._add_zona(bx, by, 96, 48, "map_%d" % idx)
            sel_m = (idx == self.mapa)
            cfg_m = MAPAS[mk]
            panel(cv, bx, by, bx + 96, by + 48, 4, (54, 34, 104) if sel_m else NAVY, CYAN if sel_m else NAVY2)
            cv.fill(cfg_m["cielo"][-1], (bx + 4, by + 4, 88, 6))
            cv.fill(cfg_m["suelo"][0], (bx + 4, by + 10, 88, 4))
            nom_corto = cfg_m["nombre"][:10]
            text(cv, "%02d %s" % (idx + 1, nom_corto[:7]), bx + 48, by + 20, YELLOW if sel_m else WHITE, 1, DK, "c")
            tag = "NOCHE" if cfg_m["nocturno"] else (cfg_m["clima"] or "DIA").upper()
            text(cv, tag[:6], bx + 48, by + 34, CYAN if sel_m else (150, 165, 205), 1, DK, "c")

        mk_sel = ORDEN[self.mapa]
        P = self.obtener_pista(mk_sel)
        recs = cargar_records()
        rec_t = recs.get(mk_sel)
        panel(cv, 428, 34, 626, 298, 8, NAVY, NAVY2)
        text(cv, P.nombre, 527, 44, YELLOW, 2, DK, "c")
        cv.blit(P.mini, (527 - 34, 68))
        text(cv, "LARGO: %s KM" % P.cfg["laps_km"], 527, 148, CYAN, 2, DK, "c")
        text(cv, "ATAJOS: %d" % len(P.atajos), 527, 168, WHITE, 2, DK, "c")
        clima_txt = (P.th.clima or ("NOCTURNO" if P.th.nocturno else "SOLEADO")).upper()
        text(cv, "CLIMA: %s" % clima_txt, 527, 188, GOLD, 2, DK, "c")
        text(cv, "RECORD:", 527, 214, PINK, 2, DK, "c")
        text(cv, fmt_t(rec_t), 527, 234, WHITE, 2, DK, "c")
        self._add_zona(438, 258, 178, 32, "cargar_mapa")
        panel(cv, 438, 258, 616, 290, 4, (24, 96, 56), GREEN)
        text(cv, "CARGAR MAPA", 527, 268, WHITE, 2, DK, "c")

        self._add_zona(14, 314, 110, 26, "volver")
        text(cv, "< VOLVER", 20, 320, ORANGE, 2, DK)
        text(cv, "TOCA UN MAPA Y PULSA CARGAR MAPA", 380, 320, WHITE, 2, DK, "c")

    def paso_catalogo(self, dt):
        self.mus.tocar("catalogo", 1.0)
        e = self.ent
        marca = MARCAS_ORDEN[self.marca_idx]
        lista_autos = CATALOGO_MARCAS[marca]
        car_idx = lista_autos[self.modelo_sub_idx]

        tap = self._consumir_tap()
        if tap:
            tag, _, _ = tap
            if tag.startswith("brand_"):
                self.marca_idx = int(tag[6:])
                self.modelo_sub_idx = 0
                self.cat_foco = 0
                self.snd.tono(950, 25, 1, "coin")
            elif tag.startswith("model_"):
                self.modelo_sub_idx = int(tag[6:])
                self.cat_foco = 1
                self.snd.tono(1150, 25, 1, "coin")
            elif tag.startswith("swatch_"):
                self.color_agencia_idx[car_idx] = int(tag[7:])
                self._aplicar_color_agencia(car_idx)
                self.cat_foco = 2
                self.snd.tono(1400, 30, 1, "coin")
            elif tag == "vista_btn":
                vistas = ["ambas", "frontal", "trasera"]
                self.vista_catalogo = vistas[(vistas.index(self.vista_catalogo) + 1) % 3]
                self.snd.tono(1300, 25, 1, "coin")
            elif tag == "elegir_btn":
                self.auto_idx = car_idx
                self.estado = "seleccion"
                self.snd.melodia([(523, 80), (784, 120)], 2)
                return
            elif tag == "volver":
                self.estado = "seleccion"
                return

        if e.p("vista"):
            vistas = ["ambas", "frontal", "trasera"]
            self.vista_catalogo = vistas[(vistas.index(self.vista_catalogo) + 1) % 3]
            self.snd.tono(1300, 25, 1, "coin")

        if e.p("arr"):
            if self.cat_foco == 1 and self.modelo_sub_idx > 0:
                self.modelo_sub_idx -= 1
            else:
                self.cat_foco = (self.cat_foco - 1) % 3
            self.snd.tono(1050, 25, 1, "coin")
        if e.p("aba"):
            if self.cat_foco == 1 and self.modelo_sub_idx < len(lista_autos) - 1:
                self.modelo_sub_idx += 1
            else:
                self.cat_foco = (self.cat_foco + 1) % 3
            self.snd.tono(1050, 25, 1, "coin")

        d = (1 if e.p("der") else 0) - (1 if e.p("izq") else 0)
        if d:
            if self.cat_foco == 0:
                self.marca_idx = (self.marca_idx + d) % len(MARCAS_ORDEN)
                self.modelo_sub_idx = 0
                self.snd.tono(950, 25, 1, "coin")
            elif self.cat_foco == 1:
                self.modelo_sub_idx = (self.modelo_sub_idx + d) % len(lista_autos)
                self.snd.tono(1150, 25, 1, "coin")
            else:
                self.color_agencia_idx[car_idx] = (self.color_agencia_idx[car_idx] + d) % len(COLORES_AGENCIA)
                self._aplicar_color_agencia(car_idx)
                self.snd.tono(1400, 30, 1, "coin")

        if e.p("color"):
            self.color_agencia_idx[car_idx] = (self.color_agencia_idx[car_idx] + 1) % len(COLORES_AGENCIA)
            self._aplicar_color_agencia(car_idx)
            self.snd.tono(1400, 30, 1, "coin")

        marca = MARCAS_ORDEN[self.marca_idx]
        lista_autos = CATALOGO_MARCAS[marca]
        car_idx = lista_autos[self.modelo_sub_idx]
        car = MODELOS_JUGADOR[car_idx]

        if e.p("ok"):
            self.auto_idx = car_idx
            self.estado = "seleccion"
            self.snd.melodia([(523, 80), (784, 120)], 2)
            return
        if e.p("atras"):
            self.estado = "seleccion"
            return

        self._fondo_demo(dt)
        cv = self.cv
        self.oscurecer(cv)
        self.touch_zonas = []

        text(cv, "CATALOGO: MARCA, MODELO Y COLOR DE AGENCIA", W // 2, 6, PINK, 2, DK, "c")

        bw_m = 66
        start_x = (W - len(MARCAS_ORDEN) * (bw_m + 3)) // 2
        for idx_m, m_nm in enumerate(MARCAS_ORDEN):
            bx = start_x + idx_m * (bw_m + 3)
            by = 24
            self._add_zona(bx, by, bw_m, 50, "brand_%d" % idx_m)
            sel_m = (idx_m == self.marca_idx)
            borde_c = YELLOW if (sel_m and self.cat_foco == 0) else (CYAN if sel_m else NAVY2)
            panel(cv, bx, by, bx + bw_m, by + 50, 4, (54, 34, 104) if sel_m else NAVY, borde_c)
            lg = self.cm["logos"][m_nm]
            cv.blit(lg, (bx + bw_m // 2 - lg.get_width() // 2, by + 2))
            text(cv, m_nm[:6], bx + bw_m // 2, by + 38, YELLOW if sel_m else WHITE, 1, DK, "c")

        panel(cv, 14, 82, 248, 256, 8, NAVY, YELLOW if self.cat_foco == 1 else NAVY2)
        text(cv, "%s (5)" % marca, 24, 88, GOLD, 2, DK)
        for j, ci in enumerate(lista_autos):
            c_item = MODELOS_JUGADOR[ci]
            yy = 110 + j * 28
            self._add_zona(20, yy - 3, 222, 23, "model_%d" % j)
            if j == self.modelo_sub_idx:
                cv.fill((70, 40, 130), (20, yy - 3, 222, 23))
                pygame.draw.rect(cv, YELLOW if self.cat_foco == 1 else CYAN, (20, yy - 3, 222, 23), 2)
            short_nm = c_item["nombre"].replace(marca + " ", "").replace("CHEVY ", "").replace("VW ", "")
            text(cv, short_nm, 28, yy, WHITE if j == self.modelo_sub_idx else (180, 185, 220), 2, DK)
            text(cv, c_item["gen"][:4], 236, yy, CYAN, 2, DK, "r")

        ag_idx = self.color_agencia_idx[car_idx]
        ag_nom, _ = COLORES_AGENCIA[ag_idx]
        c_show = car["color_txt"] if ag_nom == "ORIGINAL" else ag_nom
        panel(cv, 14, 262, 626, 306, 6, (54, 34, 104) if self.cat_foco == 2 else NAVY,
              YELLOW if self.cat_foco == 2 else CYAN)
        text(cv, "COLOR DE AGENCIA:", 26, 276, GOLD, 2, DK)
        text(cv, "< %s >" % c_show, 230, 276, WHITE, 2, DK)
        for ci_sw, (_, pk) in enumerate(COLORES_AGENCIA):
            sx = 412 + ci_sw * 17
            self._add_zona(sx - 2, 268, 17, 28, "swatch_%d" % ci_sw)
            col_sw = car["colores"][0] if pk is None else PAL[pk][0]
            pygame.draw.rect(cv, col_sw, (sx, 272, 13, 20), border_radius=2)
            if ci_sw == ag_idx:
                pygame.draw.rect(cv, YELLOW, (sx - 2, 270, 17, 24), 2)

        panel(cv, 258, 82, 626, 256, 8, NAVY, NAVY2)
        text(cv, car["nombre"], 442, 88, YELLOW, 3, DK, "c")
        text(cv, "%s  |  PINTURA: %s" % (car["gen"], c_show), 442, 108, CYAN, 2, DK, "c")

        if self.cm["autos_front"][car_idx] is None:
            c_ag_idx = self.color_agencia_idx[car_idx]
            _, pal_k = COLORES_AGENCIA[c_ag_idx]
            self.cm["autos_front"][car_idx] = hacer_auto_detallado(MODELOS_JUGADOR[car_idx], "frontal", pal_k)
        spr_f = self.cm["autos_front"][car_idx]
        spr_r = self.cm["autos"][car_idx]
        self._add_zona(270, 120, 340, 92, "vista_btn")
        if self.vista_catalogo == "ambas":
            cv.blit(spr_f, (354 - spr_f.get_width() // 2, 124))
            text(cv, "FRENTE", 354, 206, (180, 200, 240), 1, DK, "c")
            cv.blit(spr_r, (530 - spr_r.get_width() // 2, 124))
            text(cv, "ATRAS", 530, 206, (180, 200, 240), 1, DK, "c")
        elif self.vista_catalogo == "frontal":
            big = pygame.transform.smoothscale(spr_f, (135, 90))
            cv.blit(big, (442 - 67, 120))
            text(cv, "FRENTE", 442, 208, GOLD, 1, DK, "c")
        else:
            big = pygame.transform.smoothscale(spr_r, (135, 90))
            cv.blit(big, (442 - 67, 120))
            text(cv, "ATRAS", 442, 208, GOLD, 1, DK, "c")

        st_names = ["VEL", "GIRO", "NITRO", "BLIND"]
        for idx_s, s_nm in enumerate(st_names):
            col_x = 276 if idx_s < 2 else 454
            row_y = 220 + (idx_s % 2) * 16
            text(cv, s_nm, col_x, row_y, PINK, 2, DK)
            barra(cv, col_x + 56, row_y, 84, 8, car["stats"][idx_s] / 10.0, CYAN)

        self._add_zona(14, 314, 110, 32, "volver")
        panel(cv, 14, 314, 124, 344, 4, NAVY, ORANGE)
        text(cv, "VOLVER", 69, 324, ORANGE, 2, DK, "c")
        self._add_zona(480, 314, 146, 32, "elegir_btn")
        panel(cv, 480, 314, 626, 344, 4, (24, 96, 56), GREEN)
        text(cv, "ELEGIR AUTO", 553, 324, WHITE, 2, DK, "c")
        text(cv, "TOCA MARCA, AUTO O COLOR", 302, 324, WHITE, 2, DK, "c")

    def paso_carrera(self, dt):
        c = self.carrera
        e = self.ent
        if c.estado == "pausa":
            tap = self._consumir_tap()
            if tap:
                tag, _, _ = tap
                if tag == "pausa_cont":
                    c.estado = c.estado_prev
                elif tag == "pausa_rein":
                    self.iniciar_carrera()
                    return
                elif tag == "pausa_salir":
                    self.estado = "seleccion"
                    return
            if e.p("ok"):
                c.estado = c.estado_prev
            elif e.p("freno"):
                self.iniciar_carrera()
                return
            elif e.p("atras") and not e.p("pausa"):
                self.estado = "titulo"
                return
            elif "atras" in e.press and "pausa" not in e.press:
                self.estado = "titulo"
                return
        else:
            if e.p("pausa") and c.estado in ("correr", "cuenta"):
                c.estado_prev = c.estado
                c.estado = "pausa"
                self.enviar_hud(c.puntos, c.jug.vida, "PAUSA", "PAUSA", True)
            else:
                c.actualizar(dt, e)
        c.dibujar(self.cv)
        if c.estado == "fin":
            if self.modo == "campeonato":
                pts_ronda = max(0, (NUM_AUTOS + 1 - c.gano_lugar) * 10)
                self.copa_pts += pts_ronda
                copa = COPAS[self.copa_idx]
                if self.copa_ronda + 1 >= len(copa["mapas"]):
                    guardar_trofeo(copa["key"], c.gano_lugar)
            self.estado = "resultados"
            self.enviar_hud(c.puntos, c.jug.vida, "P%d/%d META" % (c.gano_lugar, len(c.autos)), "META", True)
            return
        if c.estado != "pausa":
            self.enviar_hud(c.puntos, c.jug.vida, "P%d/%d V%d/%d" % (c.lugar, len(c.autos), c.vuelta, c.vueltas),
                            c.estado_hud)

    def paso_resultados(self, dt):
        self.mus.tocar("menu", 1.0)
        c = self.carrera
        e = self.ent

        tap = self._consumir_tap()
        if tap:
            tag, _, _ = tap
            if tag == "res_menu":
                if self.modo == "campeonato" and self.copa_ronda + 1 < len(COPAS[self.copa_idx]["mapas"]):
                    self.copa_ronda += 1
                    self.iniciar_carrera()
                else:
                    self.estado = "seleccion"
                return
            elif tag == "res_rep":
                self.iniciar_carrera()
                return

        c.dibujar(self.cv)
        self.oscurecer(self.cv)
        self.touch_zonas = []
        cv = self.cv
        lug = c.gano_lugar
        titulo = "NUEVO RECORD!" if c.nuevo_record else ("VICTORIA!" if lug == 1 else "PODIO!" if lug <= 3 else "FIN DE CARRERA")
        text(cv, titulo, W // 2, 12, CYAN if c.nuevo_record else (YELLOW if lug <= 3 else WHITE), 5, PINK, "c")
        text(cv, "POS  PILOTO / AUTO    TIEMPO", 70, 50, CYAN, 2, DK)
        for i, (t, a) in enumerate(c.final):
            y = 70 + i * 21
            col = YELLOW if a.jug else WHITE
            if a.jug:
                cv.fill((70, 40, 130), (64, y - 3, W - 128, 19))
            text(cv, "%2d" % (i + 1), 70, y, col, 2, DK)
            text(cv, a.nombre[:16], 116, y, col, 2, DK)
            text(cv, fmt_t(t) + ("" if a.fin else "*"), 390, y, col, 2, DK)

        if self.modo == "campeonato":
            copa = COPAS[self.copa_idx]
            hay_sig = self.copa_ronda + 1 < len(copa["mapas"])
            text(cv, "COPA PTS: %d  |  RONDA %d/%d" % (self.copa_pts, self.copa_ronda + 1, len(copa["mapas"])),
                 W // 2, 294, GOLD, 2, DK, "c")
            self._add_zona(160, 316, 320, 34, "res_menu")
            panel(cv, 160, 316, 480, 350, 4, NAVY, CYAN)
            text(cv, "SIGUIENTE PISTA" if hay_sig else "MENU (COPA COMPLETA!)",
                 W // 2, 327, WHITE, 2, DK, "c")
            if e.p("ok"):
                if hay_sig:
                    self.copa_ronda += 1
                    self.iniciar_carrera()
                else:
                    self.estado = "seleccion"
        else:
            text(cv, "PUNTOS %d   MEJOR VUELTA %s" % (c.puntos, fmt_t(c.mejor)), W // 2, 294, CYAN, 2, DK, "c")
            self._add_zona(140, 316, 160, 34, "res_menu")
            panel(cv, 140, 316, 300, 350, 4, NAVY, CYAN)
            text(cv, "MENU", 220, 327, WHITE, 2, DK, "c")
            self._add_zona(340, 316, 160, 34, "res_rep")
            panel(cv, 340, 316, 500, 350, 4, NAVY, YELLOW)
            text(cv, "REPETIR", 420, 327, YELLOW, 2, DK, "c")
            if e.p("ok"):
                self.estado = "seleccion"
            elif e.p("freno"):
                self.iniciar_carrera()

    def run(self):
        pasos = {"titulo": self.paso_titulo, "nombre": self.paso_nombre,
                 "seleccion": self.paso_seleccion, "mapas": self.paso_mapas,
                 "catalogo": self.paso_catalogo, "carrera": self.paso_carrera,
                 "resultados": self.paso_resultados}
        try:
            while True:
                dt = min(0.05, self.clock.tick(FPS) / 1000.0)
                self.t += dt
                for ev in pygame.event.get():
                    if ev.type == pygame.QUIT or ev.type == getattr(pygame, "APP_TERMINATING", -1):
                        return
                    elif ev.type == getattr(pygame, "APP_WILLENTERBACKGROUND", -2):
                        self.en_fondo = True
                        try:
                            self.mus.detener()
                            pygame.mixer.pause()
                        except Exception:
                            pass
                        c_ = self.carrera
                        if self.estado == "carrera" and c_ is not None and c_.estado in ("correr", "cuenta"):
                            c_.estado_prev = c_.estado
                            c_.estado = "pausa"
                    elif ev.type == getattr(pygame, "APP_DIDENTERFOREGROUND", -3):
                        self.en_fondo = False
                        try:
                            pygame.mixer.unpause()
                        except Exception:
                            pass
                        self.mus.actual = None
                        self.dedos.clear()
                        self.mouse_down = False
                    elif ev.type in (pygame.JOYDEVICEADDED, pygame.JOYDEVICEREMOVED):
                        self.ent.reconectar_gamepad()
                    elif ev.type == pygame.FINGERDOWN:
                        self.touch_activo = True
                        pt = self._win_a_canvas((ev.x, ev.y), True)
                        self.dedos[ev.finger_id] = pt
                        self.taps_cola.append(pt)
                    elif ev.type == pygame.FINGERMOTION:
                        if ev.finger_id in self.dedos:
                            self.dedos[ev.finger_id] = self._win_a_canvas((ev.x, ev.y), True)
                    elif ev.type == pygame.FINGERUP:
                        self.dedos.pop(ev.finger_id, None)
                    elif ev.type == pygame.MOUSEBUTTONDOWN and ev.button == 1:
                        self.touch_activo = True
                        self.mouse_down = True
                        pt = self._win_a_canvas(ev.pos, False)
                        self.mouse_pos = pt
                        self.taps_cola.append(pt)
                    elif ev.type == pygame.MOUSEMOTION and self.mouse_down:
                        self.mouse_pos = self._win_a_canvas(ev.pos, False)
                    elif ev.type == pygame.MOUSEBUTTONUP and ev.button == 1:
                        self.mouse_down = False
                    elif ev.type == pygame.KEYDOWN:
                        if ev.key == pygame.K_F11:
                            pygame.display.toggle_fullscreen()
                        elif self.estado == "nombre":
                            if ev.key == pygame.K_BACKSPACE:
                                self.nombre_buf = self.nombre_buf[:-1]
                            elif ev.unicode and ev.unicode.upper() in FONT and len(self.nombre_buf) < 12 and ev.key not in (pygame.K_RETURN, pygame.K_ESCAPE):
                                self.nombre_buf += ev.unicode.upper()

                if self.en_fondo:
                    pygame.time.wait(100)
                    continue
                pts_touch = list(self.dedos.values())
                if self.mouse_down:
                    pts_touch.append(self.mouse_pos)
                en_carr = (self.estado == "carrera" and self.carrera is not None and self.carrera.estado != "pausa")
                self.ent.actualizar(dt, pts_touch, en_carr)

                if self.ent.p("mute"):
                    self.mus.alternar_mute()
                if self.ent.p("crt") and self.estado not in ("carrera", "catalogo", "nombre"):
                    self.crt_on = not self.crt_on
                self.snd.actualizar()
                pasos[self.estado](dt)
                self.taps_cola.clear()
                self.flip()
        finally:
            self.mus.detener()
            pygame.quit()


def main():
    try:
        Juego().run()
    except Exception as ex:
        import traceback
        err_txt = traceback.format_exc()
        print(err_txt)
        try:
            with open(ARCHIVO_LOG, "a") as f_:
                f_.write(time.strftime("%Y-%m-%d %H:%M:%S") + "\n" + err_txt + "\n")
        except Exception:
            pass
        try:
            surf = pygame.display.get_surface()
            if surf:
                surf.fill((40, 0, 0))
                fnt = pygame.font.Font(None, 22)
                for idx_l, ln in enumerate(err_txt.splitlines()[-14:]):
                    img = fnt.render(ln[:70], True, (255, 255, 255))
                    surf.blit(img, (16, 20 + idx_l * 24))
                pygame.display.flip()
                t_fin = time.time() + 12
                while time.time() < t_fin:
                    pygame.event.pump()
                    time.sleep(0.1)
        except Exception:
            pass


if __name__ == "__main__":
    main()