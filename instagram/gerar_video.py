#!/usr/bin/env python3
"""Gera os reels do NOVATERRA Orienta a partir de calendario.json.

Uso:
    python3 gerar_video.py --data 2026-11-29     # gera o episódio dessa data
    python3 gerar_video.py --proximo             # 1º pendente com data <= hoje
    python3 gerar_video.py --data 2026-12-01 --previa   # só PNGs das cenas

Saída: videos/AAAA-MM-DD_epNN.mp4 e videos/AAAA-MM-DD_epNN.txt (legenda)
"""
import argparse
import datetime as dt
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from musica import gerar_trilha  # noqa: E402

W, H, FPS = 1080, 1920, 30
MX = 90
LARG = W - 2 * MX
ZONA_TOPO, ZONA_FIM = 330, 1470  # área livre da interface do Instagram

# Identidade visual NovaTerra (amostrada do banner oficial em marca/)
COR = {
    "fundo1": (2, 40, 50), "fundo2": (0, 22, 30), "verde": (9, 143, 133),   # verde = teal "Terra"
    "claro": (4, 161, 145), "amarelo": (240, 167, 51), "branco": (251, 251, 251),  # amarelo = sol
    "escuro": (1, 38, 48), "cinza": (251, 229, 191), "campo": (1, 84, 95),        # cinza = creme do sol
}
WHATSAPP = "(43) 99987-6962"
SLOGAN = "Cuidando de pessoas. Protegendo futuros."
MARCA = "NovaTerra"


# ---------------------------------------------------------------- utilidades
def fonte(peso, tam):
    return ImageFont.truetype(str(BASE / "fontes" / f"Montserrat-{peso}.ttf"), tam)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(x):
    return 1 - (1 - x) ** 3


def ease_back(x):
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * (x - 1) ** 3 + c1 * (x - 1) ** 2


def colar(dst, src, x, y):
    """alpha_composite tolerante a bordas."""
    x, y = int(round(x)), int(round(y))
    sx, sy = max(0, -x), max(0, -y)
    dx, dy = max(0, x), max(0, y)
    w = min(src.width - sx, dst.width - dx)
    h = min(src.height - sy, dst.height - dy)
    if w <= 0 or h <= 0:
        return
    dst.alpha_composite(src, (dx, dy), (sx, sy, sx + w, sy + h))


def com_alpha(img, a):
    if a >= 0.999:
        return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * a)))
    return out


def sombra(img, raio=18, desloc=10, opac=120):
    """Devolve (imagem_com_sombra, margem)."""
    from PIL import ImageFilter

    m = raio * 2
    base = Image.new("RGBA", (img.width + 2 * m, img.height + 2 * m), (0, 0, 0, 0))
    alfa = img.getchannel("A").point(lambda v: int(v * opac / 255))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 255))
    sh.putalpha(alfa)
    base.alpha_composite(sh, (m, m + desloc))
    base = base.filter(ImageFilter.GaussianBlur(raio))
    base.alpha_composite(img, (m, m))
    return base, m


# -------------------------------------------------------------- texto rico
def palavras(txt):
    """'Tem *empregado rural*?' -> [[('Tem',False)], [('empregado',True)], [('rural',True),('?',False)]]"""
    out, hl, prev_esp = [], False, True
    for parte in txt.split("*"):
        if parte:
            cola = (not prev_esp) and (not parte[0].isspace()) and out
            for j, p in enumerate(parte.split()):
                if j == 0 and cola:
                    out[-1].append((p, hl))
                else:
                    out.append([(p, hl)])
            prev_esp = parte[-1].isspace()
        hl = not hl
    return out


def texto_rico(txt, peso, tam, larg, cor, cor_hl=None, entrelinha=1.16, alinhar="left"):
    f = fonte(peso, tam)
    cor_hl = cor_hl or cor
    esp = f.getlength(" ")
    ws = palavras(txt)

    def wl(w):
        return sum(f.getlength(t) for t, _ in w)

    linhas, atual, la = [], [], 0.0
    for w in ws:
        lw = wl(w)
        if atual and la + esp + lw > larg:
            linhas.append(atual)
            atual, la = [w], lw
        else:
            la += (esp if atual else 0) + lw
            atual.append(w)
    if atual:
        linhas.append(atual)
    asc, desc = f.getmetrics()
    lh = int(tam * entrelinha)
    alt = lh * (len(linhas) - 1) + asc + desc
    img = Image.new("RGBA", (int(larg), alt + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, linha in enumerate(linhas):
        total = sum(wl(w) for w in linha) + esp * (len(linha) - 1)
        x = 0 if alinhar == "left" else (larg - total) / 2
        for w in linha:
            for t, hl in w:
                d.text((x, i * lh), t, font=f, fill=cor_hl if hl else cor)
                x += f.getlength(t)
            x += esp
    return img, len(linhas)


def ajustar(txt, peso, tam, larg, cor, cor_hl=None, max_linhas=4, minimo=40, **kw):
    while True:
        img, n = texto_rico(txt, peso, tam, larg, cor, cor_hl, **kw)
        if n <= max_linhas or tam <= minimo:
            return img
        tam -= 4


# -------------------------------------------------------------- componentes
_EMBLEMA = None


def emblema(tam):
    global _EMBLEMA
    if _EMBLEMA is None:
        _EMBLEMA = Image.open(BASE / "marca" / "logo_emblema.png").convert("RGBA")
    return _EMBLEMA.resize((tam, tam), Image.LANCZOS)


def logotipo(tam):
    """'Nova' branco + 'Terra' teal, como no logotipo."""
    img, _ = texto_rico("Nova*Terra*", "Bold", tam, LARG, COR["branco"], COR["verde"], alinhar="center")
    return img


def cabecalho(ep):
    img = Image.new("RGBA", (LARG, 70), (0, 0, 0, 0))
    img.alpha_composite(emblema(60), (0, 5))
    d = ImageDraw.Draw(img)
    f = fonte("Bold", 36)
    x = 74
    d.text((x, 13), "Nova", font=f, fill=COR["branco"])
    x += f.getlength("Nova")
    d.text((x, 13), "Terra", font=f, fill=COR["claro"])
    x += f.getlength("Terra ")
    d.text((x, 13), "Orienta", font=fonte("SemiBold", 36), fill=COR["amarelo"])
    rot = f"EP. {ep}"
    f3 = fonte("ExtraBold", 30)
    wl = f3.getlength(rot) + 40
    d.rounded_rectangle((LARG - wl, 8, LARG, 62), radius=27, fill=COR["amarelo"])
    d.text((LARG - wl + 20, 18), rot, font=f3, fill=COR["escuro"])
    return img


def selo(texto):
    f = fonte("ExtraBold", 46)
    w = int(f.getlength(texto) + 64)
    img = Image.new("RGBA", (w, 84), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, 83), radius=42, fill=COR["verde"])
    d.text((32, 15), texto, font=f, fill=COR["branco"])
    return img


def divisor(larg=330):
    """Traço triplo teal-sol-teal, como abaixo do slogan no banner."""
    img = Image.new("RGBA", (larg, 6), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    seg = larg / 3
    for i, c in enumerate((COR["verde"], COR["amarelo"], COR["verde"])):
        d.rounded_rectangle((i * seg + 8, 0, (i + 1) * seg - 8, 5), radius=2, fill=c)
    return img


def icone_check(tam=80):
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse((0, 0, tam - 1, tam - 1), fill=COR["verde"])
    c = tam / 2
    d.line([(c - tam * 0.22, c + tam * 0.02), (c - tam * 0.06, c + tam * 0.18), (c + tam * 0.24, c - tam * 0.16)],
           fill=COR["branco"], width=max(6, tam // 9), joint="curve")
    return img


def icone_alerta(tam=110):
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, tam - 1, tam - 1), radius=tam // 4, fill=COR["escuro"])
    m = tam * 0.18
    d.polygon([(tam / 2, m), (tam - m, tam - m * 1.05), (m, tam - m * 1.05)], fill=COR["amarelo"])
    # (ponto de exclamação desenhado abaixo em cor escura)
    d.rounded_rectangle((tam / 2 - 5, tam * 0.40, tam / 2 + 5, tam * 0.66), radius=4, fill=COR["escuro"])
    d.ellipse((tam / 2 - 6, tam * 0.70, tam / 2 + 6, tam * 0.80), fill=COR["escuro"])
    return img


def card_item(txt, tam):
    pad, ic, gap = 34, 80, 28
    timg, _ = texto_rico(txt, "Bold", tam, LARG - 2 * pad - ic - gap, COR["escuro"], COR["verde"], 1.18)
    h = max(ic, timg.height) + 2 * pad
    card = Image.new("RGBA", (LARG, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, LARG - 1, h - 1), radius=30, fill=(255, 255, 255, 246))
    card.alpha_composite(icone_check(ic), (pad, (h - ic) // 2))
    card.alpha_composite(timg, (pad + ic + gap, (h - timg.height) // 2 + 2))
    return card


def card_alerta(txt):
    pad = 48
    ic = icone_alerta(110)
    tit = fonte("ExtraBold", 44)
    timg, _ = texto_rico(txt, "ExtraBold", 54, LARG - 2 * pad, COR["escuro"], COR["campo"], 1.18)
    h = pad + 110 + 30 + timg.height + pad
    card = Image.new("RGBA", (LARG, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, LARG - 1, h - 1), radius=36, fill=COR["amarelo"])
    card.alpha_composite(ic, (pad, pad))
    d.text((pad + 140, pad + 30), "ATENÇÃO", font=tit, fill=COR["escuro"])
    card.alpha_composite(timg, (pad, pad + 110 + 30))
    return card


def pilula(txt, tam=42, fundo=None, cor=None):
    f = fonte("Bold", tam)
    w = int(f.getlength(txt) + 70)
    hh = int(tam * 2)
    img = Image.new("RGBA", (w, hh), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, w - 1, hh - 1), radius=hh // 2, fill=fundo or COR["claro"])
    asc, desc = f.getmetrics()
    d.text((35, (hh - asc - desc) / 2 + 2), txt, font=f, fill=cor or COR["escuro"])
    return img


# -------------------------------------------------------------- fundo
def _bezier(p0, p1, p2, p3, n=200):
    t = np.linspace(0, 1, n)[:, None]
    p0, p1, p2, p3 = (np.array(p, float) for p in (p0, p1, p2, p3))
    return ((1 - t) ** 3 * p0 + 3 * (1 - t) ** 2 * t * p1 + 3 * (1 - t) * t ** 2 * p2 + t ** 3 * p3)


def fundo_base():
    """Azul-petróleo do banner, brilho central, curvas finas e onda teal no rodapé."""
    y = np.linspace(0, 1, H)[:, None]
    x = np.linspace(0, 1, W)[None, :]
    g = np.clip(y, 0, 1)[..., None]
    c1, c2 = np.array(COR["fundo1"]), np.array(COR["fundo2"])
    rgb = c1 * (1 - g) + c2 * g
    brilho = np.exp(-(((x - 0.5) / 0.55) ** 2 + ((y - 0.42) / 0.38) ** 2))[..., None]
    rgb = rgb + brilho * np.array([6, 30, 34])
    img = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")

    # curvas finas (teal e dourado), desenhadas em 2x para suavizar
    S = 2
    cv = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(cv)
    curvas = [
        ((-80, 520), (260, 300), (520, 120), (900, -40), COR["amarelo"], 120),
        ((-80, 600), (300, 380), (600, 160), (1000, -20), COR["verde"], 110),
        ((-80, 700), (240, 520), (460, 260), (760, -60), COR["claro"], 70),
        ((1160, 980), (900, 760), (1000, 420), (1160, 180), COR["verde"], 80),
        ((1160, 1100), (860, 900), (960, 520), (1160, 300), COR["amarelo"], 60),
    ]
    for p0, p1, p2, p3, cor, a in curvas:
        pts = [tuple(v * S) for v in _bezier(p0, p1, p2, p3)]
        d.line(pts, fill=cor + (a,), width=2 * S, joint="curve")

    # onda teal no rodapé (como no banner), com filete dourado
    xs = np.linspace(0, W, 120)
    crista = 1740 + 70 * np.sin(xs / W * np.pi * 1.2 + 0.4) - 60 * (xs / W)
    poly = [(0, H)] + [(float(a) * S, float(b) * S) for a, b in zip(xs, crista)] + [(W * S, H * S)]
    poly[0] = (0, H * S)
    onda = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    ImageDraw.Draw(onda).polygon(poly, fill=COR["campo"] + (235,))
    cv.alpha_composite(onda)
    d.line([(float(a) * S, float(b) * S) for a, b in zip(xs, crista)], fill=COR["verde"] + (255,), width=5 * S)
    d.line([(float(a) * S, float(b - 14) * S) for a, b in zip(xs, crista)], fill=COR["amarelo"] + (110,), width=2 * S)
    cv = cv.resize((W, H), Image.LANCZOS)
    # curvas mais apagadas atrás do cabeçalho
    yy = np.arange(H)[:, None]
    fator = np.where((yy > 130) & (yy < 330), 0.2, 1.0) * np.ones((1, W))
    a = np.asarray(cv.getchannel("A")).astype(float) * fator
    a[1600:] = np.asarray(cv.getchannel("A")).astype(float)[1600:]
    cv.putalpha(Image.fromarray(a.astype(np.uint8), "L"))
    img.alpha_composite(cv)

    # emblema grande e apagado no canto inferior direito
    em = com_alpha(emblema(620), 0.05)
    colar(img, em, W - 400, 1180)
    return img


def bolha(r, cor, alfa):
    yy, xx = np.mgrid[-r:r, -r:r]
    dist = np.sqrt(xx ** 2 + yy ** 2) / r
    a = np.clip(1 - dist, 0, 1) ** 2 * alfa
    arr = np.zeros((2 * r, 2 * r, 4), np.uint8)
    arr[..., :3] = cor
    arr[..., 3] = a.astype(np.uint8)
    return Image.fromarray(arr, "RGBA")


# -------------------------------------------------------------- roteiro
class Elem:
    def __init__(self, img, x, y, t_in, t_out, anim="sobe"):
        self.img, self.x, self.y, self.t_in, self.t_out, self.anim = img, x, y, t_in, t_out, anim

    def desenhar(self, frame, t):
        if t < self.t_in or t >= self.t_out:
            return
        p = clamp((t - self.t_in) / 0.5)
        q = clamp((self.t_out - t) / 0.3)
        a = ease_out(p) * q
        dy = (1 - ease_out(p)) * 70 - (1 - q) * 40
        img, x, y = self.img, self.x, self.y + dy
        if self.anim == "pop" and p < 1:
            s = 0.7 + 0.3 * ease_back(p)
            nw, nh = max(1, int(img.width * s)), max(1, int(img.height * s))
            x += (img.width - nw) / 2
            y = self.y + (img.height - nh) / 2 - (1 - q) * 40
            img = img.resize((nw, nh), Image.BILINEAR)
        colar(frame, com_alpha(img, a), x, y)


def montar(e):
    els = []
    n = len(e["itens"])
    T1 = 4.4
    passo = 2.75
    T2 = T1 + 0.6 + n * passo + 1.6
    T3 = T2 + 4.8
    T4 = T3 + 5.6

    # CENA 1 — gancho
    sel = selo(e["norma"])
    gimg = ajustar(e["gancho"], "ExtraBold", 96, LARG, COR["branco"], COR["amarelo"], max_linhas=5, minimo=72,
                   entrelinha=1.12)
    gimg, mg = sombra(gimg, 16, 8, 140)
    simg = ajustar(e["subgancho"], "SemiBold", 46, LARG, COR["cinza"], COR["amarelo"], max_linhas=3, minimo=36)
    alt = sel.height + 40 + (gimg.height - 2 * mg) + 44 + simg.height
    y0 = ZONA_TOPO + (ZONA_FIM - ZONA_TOPO - alt) / 2 - 30
    els.append(Elem(sel, MX, y0, 0.10, T1))
    els.append(Elem(gimg, MX - mg, y0 + sel.height + 40 - mg, 0.30, T1, "pop"))
    els.append(Elem(simg, MX, y0 + sel.height + 40 + gimg.height - 2 * mg + 44, 1.30, T1))

    # CENA 2 — lista
    tit = ajustar(e["titulo_lista"], "ExtraBold", 62, LARG, COR["branco"], COR["amarelo"], max_linhas=2, minimo=48)
    y_tit = ZONA_TOPO + 20
    y_cards = y_tit + tit.height + 40
    for tam in (48, 44, 40, 36):
        cards = [card_item(i, tam) for i in e["itens"]]
        total = sum(c.height for c in cards) + 26 * (n - 1)
        if y_cards + total <= ZONA_FIM:
            break
    els.append(Elem(tit, MX, y_tit, T1 + 0.15, T2))
    y = y_cards
    for i, c in enumerate(cards):
        cs, m = sombra(c, 14, 8, 90)
        els.append(Elem(cs, MX - m, y - m, T1 + 0.6 + i * passo, T2))
        y += c.height + 26

    # CENA 3 — alerta
    al = card_alerta(e["alerta"])
    als, m = sombra(al, 18, 10, 110)
    ya = ZONA_TOPO + (ZONA_FIM - ZONA_TOPO - al.height) / 2 - 40
    els.append(Elem(als, MX - m, ya - m, T2 + 0.1, T3, "pop"))

    # CENA 4 — chamada
    cta = e.get("cta") or {}
    l1 = cta.get("linha1", "Envie a palavra")
    kw = cta.get("destaque", e["palavra"])
    l2 = cta.get("linha2", "no nosso Direct")
    i1, _ = texto_rico(l1, "SemiBold", 58, LARG, COR["branco"], alinhar="center")
    tam = 150
    while fonte("ExtraBold", tam).getlength(kw) > LARG and tam > 60:
        tam -= 6
    ik, _ = texto_rico(kw, "ExtraBold", tam, LARG, COR["amarelo"], alinhar="center")
    ik, mk = sombra(ik, 16, 8, 150)
    i2, _ = texto_rico(l2, "SemiBold", 58, LARG, COR["branco"], alinhar="center")
    pz = pilula(f"WhatsApp {WHATSAPP}", 42, fundo=COR["verde"], cor=COR["branco"])
    em = emblema(190)
    marca = logotipo(78)
    slog, _ = texto_rico(SLOGAN, "Medium", 36, LARG, COR["branco"], alinhar="center")
    dv = divisor(330)
    blocos = [(i1, 0), (ik, -mk), (i2, 0), (pz, 0), (em, 0), (marca, 0), (slog, 0), (dv, 0)]
    gaps = [6, 6, 44, 70, 18, 8, 22]
    alt = sum(b.height + 2 * m for b, m in blocos) + sum(gaps)
    y = ZONA_TOPO + (ZONA_FIM - ZONA_TOPO - alt) / 2 - 30
    tins = [T3 + 0.1, T3 + 0.35, T3 + 0.6, T3 + 1.1, T3 + 1.6, T3 + 1.85, T3 + 2.05, T3 + 2.25]
    for k, (img, m) in enumerate(blocos):
        x = (W - img.width) / 2
        els.append(Elem(img, x, y + m, tins[k], T4 + 1, "pop" if k in (1, 4) else "sobe"))
        y += img.height + 2 * m + (gaps[k] if k < len(gaps) else 0)

    return els, T4, [T1, T2, T3]


def renderizar(e, saida, previa=False):
    els, dur, trocas = montar(e)
    base = fundo_base()
    bolhas = [
        (bolha(420, COR["claro"], 30), 620, 260, 0.21, 0.0),
        (bolha(360, COR["amarelo"], 22), -160, 1080, 0.17, 2.0),
        (bolha(480, COR["verde"], 22), 420, 1200, 0.13, 4.0),
    ]
    cab = cabecalho(e["ep"])

    def frame_em(t):
        fr = base.copy()
        for img, bx, by, v, ph in bolhas:
            colar(fr, img, bx + 60 * math.sin(t * v * 2 + ph), by + 80 * math.cos(t * v * 1.6 + ph))
        colar(fr, cab, MX, 214)
        d = ImageDraw.Draw(fr)
        d.rounded_rectangle((MX, 180, W - MX, 188), radius=4, fill=(255, 255, 255, 60))
        d.rounded_rectangle((MX, 180, MX + max(8, (W - 2 * MX) * t / dur), 188), radius=4, fill=COR["amarelo"])
        for el in els:
            el.desenhar(fr, t)
        return fr.convert("RGB")

    if previa:
        saida.parent.mkdir(parents=True, exist_ok=True)
        for k, t in enumerate([2.6, trocas[0] + 0.6 + len(e["itens"]) * 2.75 + 0.5, trocas[1] + 2.0, dur - 0.8]):
            frame_em(t).save(saida.with_name(f"{saida.stem}_cena{k + 1}.png"))
        return dur

    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "trilha.wav"
        gerar_trilha(dur, ep=e["ep"], whooshes=trocas, caminho=wav)
        cmd = ["ffmpeg", "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", str(wav),
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-profile:v", "high", "-level", "4.1", "-g", str(FPS * 2),
               "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
               "-shortest", "-movflags", "+faststart", str(saida)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(dur * FPS)):
            p.stdin.write(frame_em(i / FPS).tobytes())
        p.stdin.close()
        if p.wait() != 0:
            raise SystemExit("ffmpeg falhou")
    return dur


# -------------------------------------------------------------- legenda
def legenda(e):
    def limpo(s):
        return s.replace("*", "")

    gancho = limpo(e["gancho"]).upper()
    partes = [f"{e.get('emoji', '🚨')} {gancho}", limpo(e["intro"]),
              "\n".join(f"✅ {limpo(i)}" for i in e["itens"]), f"⚠️ {limpo(e['alerta'])}"]
    if e.get("cta", {}).get("legenda"):
        partes.append(f"{e['cta'].get('emoji', '📲')} {e['cta']['legenda']}")
    else:
        partes.append(f"📲 Envie a palavra {e['palavra']} no nosso Direct ou chame no WhatsApp: {WHATSAPP}")
    partes.append(f"💬 {e['pergunta']}")
    partes.append(f"{MARCA} — {SLOGAN}\n📍 Rolândia – PR | 🎬 {MARCA} Orienta – Episódio {e['ep']}")
    partes.append(" ".join(e["hashtags"]))
    txt = "\n\n".join(partes)
    if len(txt) > 2200:
        raise SystemExit(f"Legenda com {len(txt)} caracteres (máx. 2200)")
    if any(not h.startswith("#") for h in e["hashtags"]):
        raise SystemExit("Hashtag sem #")
    return txt


def nome_base(e):
    return f"{e['data']}_ep{e['ep']}"


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--data")
    g.add_argument("--proximo", action="store_true")
    ap.add_argument("--previa", action="store_true")
    a = ap.parse_args()

    cal = json.loads((BASE / "calendario.json").read_text(encoding="utf-8"))
    if a.data:
        e = next((x for x in cal if x["data"] == a.data), None)
    else:
        hoje = dt.date.today().isoformat()
        e = next((x for x in cal if x.get("status") != "publicado" and x["data"] <= hoje), None)
    if not e:
        raise SystemExit("Nenhum episódio encontrado")

    pasta = BASE / ("previas" if a.previa else "videos")
    pasta.mkdir(exist_ok=True)
    saida = pasta / f"{nome_base(e)}.mp4"
    txt = legenda(e)
    dur = renderizar(e, saida, previa=a.previa)
    if not a.previa:
        (pasta / f"{nome_base(e)}.txt").write_text(txt, encoding="utf-8")
    print(json.dumps({"data": e["data"], "ep": e["ep"], "video": str(saida.relative_to(BASE.parent)),
                      "duracao_s": round(dur, 1), "legenda_chars": len(txt)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
