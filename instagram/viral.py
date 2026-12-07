#!/usr/bin/env python3
"""Reels virais com narração (voz clonada do Ricardo) e legenda palavra por palavra.

Entrada por episódio (pasta vozes/):
    AAAA-MM-DD_epNN.mp3   narração
    AAAA-MM-DD_epNN.json  alinhamento por caractere (formato ElevenLabs "with-timestamps")

Uso:
    python3 viral.py --data 2026-12-01              # usa vozes/ (precisa existir)
    python3 viral.py --data 2026-12-01 --teste      # voz sintética só para testar sincronia
    python3 viral.py --data 2026-12-01 --previa     # PNGs das cenas
"""
import argparse
import json
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import gerar_video as G  # noqa: E402
from musica import gerar_trilha  # noqa: E402
from textos import BORDAO, BORDAO_TELA  # noqa: E402

VOZES = BASE / "vozes"
ZONA_FIM_VOZ = 1270      # conteúdo acima; faixa da legenda abaixo
LEG_Y = 1395             # centro vertical da legenda falada
AVISO_IA = "🎙️ Narração com voz gerada por IA."


# ------------------------------------------------------------ alinhamento
def alinhar(linhas, alin):
    """Converte alinhamento por caractere em palavras (texto, ini, fim, segmento) e inícios de segmento."""
    texto = " ".join(linhas)
    chars = alin["characters"]
    st, en = alin["character_start_times_seconds"], alin["character_end_times_seconds"]
    if "".join(chars) != texto:  # alinhamento de texto normalizado: mapeia proporcionalmente
        n = len(chars)
        def idx(i):
            return min(n - 1, int(round(i * (n - 1) / max(1, len(texto) - 1))))
    else:
        def idx(i):
            return i
    palavras, inicios, pos = [], [], 0
    for s, ln in enumerate(linhas):
        primeira = True
        for w in ln.split():
            j = texto.index(w, pos)
            k = j + len(w) - 1
            a, b = st[idx(j)], en[idx(k)]
            if primeira:
                inicios.append(a)
                primeira = False
            palavras.append((w, a, b, s))
            pos = k + 1
    return palavras, inicios


def alinhamento_sintetico(linhas, cps=15.0, pausa=0.30):
    texto = " ".join(linhas)
    st, en, t = [], [], 0.12
    for s, ln in enumerate(linhas):
        for ch in ln:
            st.append(t)
            t += 1 / cps
            en.append(t)
            if ch in ".?!":
                t += 0.16
            elif ch in ",:":
                t += 0.07
        if s < len(linhas) - 1:
            st.append(t)
            t += pausa
            en.append(t)
    return {"characters": list(texto), "character_start_times_seconds": st,
            "character_end_times_seconds": en}, t + 0.15


def voz_sintetica(palavras, dur, caminho):
    """Bipes por palavra, só para conferir a sincronia visual."""
    sr = 48000
    y = np.zeros(int(dur * sr))
    for w, a, b, _ in palavras:
        i, j = int(a * sr), int(b * sr)
        tt = np.arange(j - i) / sr
        env = np.minimum(1, tt / 0.01) * np.minimum(1, (b - a - tt) / 0.03)
        y[i:j] += 0.25 * np.sin(2 * np.pi * 190 * tt) * env
    pcm = (np.clip(y, -1, 1) * 32767).astype(np.int16)
    with wave.open(str(caminho), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes(pcm.tobytes())


# ------------------------------------------------------------ legenda falada
def blocos_legenda(palavras):
    blocos, atual = [], []
    for p in palavras:
        w, _, _, s = p
        if atual and (len(atual) >= 3 or sum(len(x[0]) for x in atual) + len(w) > 16 or s != atual[-1][3]):
            blocos.append(atual)
            atual = []
        atual.append(p)
        if w[-1] in ".?!:":
            blocos.append(atual)
            atual = []
    if atual:
        blocos.append(atual)
    return blocos


_CACHE = {}


def img_legenda(bloco, ativo):
    chave = (tuple(p[0] for p in bloco), ativo)
    if chave in _CACHE:
        return _CACHE[chave]
    tam = 84
    while True:
        f = G.fonte("ExtraBold", tam)
        esp = f.getlength(" ")
        larg = sum(f.getlength(p[0]) for p in bloco) + esp * (len(bloco) - 1)
        if larg <= 960 or tam <= 56:
            break
        tam -= 4
    asc, desc = f.getmetrics()
    img = Image.new("RGBA", (int(larg) + 40, asc + desc + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x = 20
    for i, p in enumerate(bloco):
        cor = G.COR["amarelo"] if i == ativo else G.COR["branco"]
        d.text((x, 20), p[0], font=f, fill=cor, stroke_width=8, stroke_fill=G.COR["escuro"])
        x += f.getlength(p[0]) + esp
    _CACHE[chave] = img
    return img


def desenhar_legenda(frame, t, blocos, t_fim):
    for bi, bl in enumerate(blocos):
        ini = bl[0][1]
        fim = blocos[bi + 1][0][1] if bi + 1 < len(blocos) else bl[-1][2] + 0.35
        if ini <= t < min(fim, t_fim):
            ativo = 0
            for k, p in enumerate(bl):
                if t >= p[1]:
                    ativo = k
            img = img_legenda(bl, ativo)
            s = 0.88 + 0.12 * G.ease_back(G.clamp((t - ini) / 0.14))
            if s < 0.999:
                img = img.resize((max(1, int(img.width * s)), max(1, int(img.height * s))), Image.BILINEAR)
            G.colar(frame, img, (G.W - img.width) / 2, LEG_Y - img.height / 2)
            return


# ------------------------------------------------------------ cenas
class ElemV(G.Elem):
    """Elemento com entrada rápida; se t_in == 0 já aparece pronto no 1º quadro (capa)."""

    def desenhar(self, frame, t):
        if t < self.t_in or t >= self.t_out:
            return
        p = 1.0 if self.t_in == 0 else G.clamp((t - self.t_in) / 0.28)
        q = G.clamp((self.t_out - t) / 0.22)
        a = G.ease_out(p) * q
        img, x, y = self.img, self.x, self.y + (1 - G.ease_out(p)) * 60 - (1 - q) * 30
        if self.anim == "pop" and p < 1:
            s = 0.72 + 0.28 * G.ease_back(p)
            nw, nh = max(1, int(img.width * s)), max(1, int(img.height * s))
            x += (img.width - nw) / 2
            y = self.y + (img.height - nh) / 2
            img = img.resize((nw, nh), Image.BILINEAR)
        G.colar(frame, G.com_alpha(img, a), x, y)


def montar_voz(e, seg, fim_voz):
    C, MX, LARG = G.COR, G.MX, G.LARG
    dur = fim_voz + 1.1
    els = []
    T = seg  # 8 inícios: gancho, 4 itens, alerta, chamada, bordão

    # gancho (visível já no 1º quadro: é a capa e o "pare de rolar")
    sel = G.selo(e["norma"])
    gimg = G.ajustar(e["gancho"], "ExtraBold", 104, LARG, C["branco"], C["amarelo"], max_linhas=5, minimo=76,
                     entrelinha=1.1)
    gimg, mg = G.sombra(gimg, 16, 8, 150)
    alt = sel.height + 40 + gimg.height - 2 * mg
    y0 = G.ZONA_TOPO + (ZONA_FIM_VOZ - G.ZONA_TOPO - alt) / 2
    els.append(ElemV(sel, MX, y0, 0.0, T[1]))
    els.append(ElemV(gimg, MX - mg, y0 + sel.height + 40 - mg, 0.0, T[1], "pop"))

    # lista: cada cartão entra quando o item é falado
    tit = G.ajustar(e["titulo_lista"], "ExtraBold", 62, LARG, C["branco"], C["amarelo"], max_linhas=2, minimo=48)
    y_tit = G.ZONA_TOPO + 10
    y_cards = y_tit + tit.height + 34
    for tam in (46, 42, 38, 34):
        cards = [G.card_item(i, tam) for i in e["itens"]]
        if y_cards + sum(c.height for c in cards) + 22 * (len(cards) - 1) <= ZONA_FIM_VOZ:
            break
    els.append(ElemV(tit, MX, y_tit, T[1], T[5]))
    y = y_cards
    for i, c in enumerate(cards):
        cs, m = G.sombra(c, 14, 8, 90)
        els.append(ElemV(cs, MX - m, y - m, T[1 + i], T[5], "pop"))
        y += c.height + 22

    # alerta
    al = G.card_alerta(e["alerta"])
    als, m = G.sombra(al, 18, 10, 110)
    ya = G.ZONA_TOPO + (ZONA_FIM_VOZ - G.ZONA_TOPO - al.height) / 2
    els.append(ElemV(als, MX - m, ya - m, T[5], T[6], "pop"))

    # chamada (sem legenda falada por cima)
    cta = e.get("cta") or {}
    l1 = cta.get("linha1", "Comente")
    kw = cta.get("destaque", e["palavra"])
    l2 = cta.get("linha2", "aqui embaixo")
    i1, _ = G.texto_rico(l1, "SemiBold", 60, LARG, C["branco"], alinhar="center")
    tam = 156
    while G.fonte("ExtraBold", tam).getlength(kw) > LARG and tam > 60:
        tam -= 6
    ik, _ = G.texto_rico(kw, "ExtraBold", tam, LARG, C["amarelo"], alinhar="center")
    ik, mk = G.sombra(ik, 16, 8, 150)
    i2, _ = G.texto_rico(l2, "SemiBold", 60, LARG, C["branco"], alinhar="center")
    pz = G.pilula(f"WhatsApp {G.WHATSAPP}", 42, fundo=C["verde"], cor=C["branco"])
    em = G.emblema(180)
    marca = G.logotipo(76)
    slog, _ = G.texto_rico(G.SLOGAN, "Medium", 36, LARG, C["branco"], alinhar="center")
    dv = G.divisor(330)
    blocos = [(i1, 0), (ik, -mk), (i2, 0), (pz, 0), (em, 0), (marca, 0), (slog, 0), (dv, 0)]
    gaps = [6, 6, 40, 64, 16, 8, 22]
    alt = sum(b.height + 2 * mm for b, mm in blocos) + sum(gaps)
    y = G.ZONA_TOPO + (G.ZONA_FIM - G.ZONA_TOPO - alt) / 2 - 20
    for k, (img, mm) in enumerate(blocos):
        # chamada entra com a fala da chamada; logo, nome e slogan entram com o bordão
        t_in = T[6] + [0.0, 0.15, 0.3, 0.7][k] if k < 4 else T[7] + [0.0, 0.12, 0.45, 0.7][k - 4]
        els.append(ElemV(img, (G.W - img.width) / 2, y + mm, t_in, dur + 1, "pop" if k in (1, 4) else "sobe"))
        y += img.height + 2 * mm + (gaps[k] if k < len(gaps) else 0)

    return els, dur, [T[1], T[5], T[6]], [T[2], T[3], T[4]]


# ------------------------------------------------------------ formato "ricardo" (roteiros enviados pelo Ricardo)
# Texto narrado palavra por palavra; frase fixa "texto na tela"; cartões entram na palavra falada;
# legenda falada ligada até o fim; CTA falado e escrito no final; bordão + logo fecham o vídeo.
VERMELHO = (214, 64, 52)
FIM_EXTRA = 2.5  # segura logo e slogan depois do bordão


def _norm(w):
    import unicodedata
    w = unicodedata.normalize("NFD", w.lower())
    return "".join(c for c in w if c.isalnum() and unicodedata.category(c) != "Mn")


def _icone(tipo, tam):
    img = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c, r = tam / 2, tam * 0.2
    if tipo == "x":
        d.ellipse((0, 0, tam - 1, tam - 1), fill=VERMELHO)
        lw = max(6, tam // 9)
        d.line([(c - r, c - r), (c + r, c + r)], fill=G.COR["branco"], width=lw)
        d.line([(c - r, c + r), (c + r, c - r)], fill=G.COR["branco"], width=lw)
        return img
    if tipo == "pergunta":
        d.ellipse((0, 0, tam - 1, tam - 1), fill=G.COR["amarelo"])
        f = G.fonte("ExtraBold", int(tam * 0.62))
        asc, desc = f.getmetrics()
        d.text((c - f.getlength("?") / 2, c - (asc + desc) / 2 + 2), "?", font=f, fill=G.COR["escuro"])
        return img
    return G.icone_check(tam)


TAMANHOS = [(58, 34, 80), (54, 32, 78), (50, 30, 74), (46, 26, 70), (42, 22, 64), (38, 20, 58), (34, 18, 52)]


def card_tipo(tipo, txt, tam, pad=34, ic=80):
    gap = 28
    hl = VERMELHO if tipo == "x" else (G.COR["verde"] if tipo == "check" else G.COR["campo"])
    timg, _ = G.texto_rico(txt, "Bold", tam, G.LARG - 2 * pad - ic - gap, G.COR["escuro"], hl, 1.18)
    h = max(ic, timg.height) + 2 * pad
    card = Image.new("RGBA", (G.LARG, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((0, 0, G.LARG - 1, h - 1), radius=30, fill=(255, 255, 255, 246))
    card.alpha_composite(_icone(tipo, ic), (pad, (h - ic) // 2))
    card.alpha_composite(timg, (pad + ic + gap, (h - timg.height) // 2 + 2))
    return card


def texto_em_linhas(txt, tam_max=100, tam_min=60):
    """Frase do 'texto na tela'; '|' força quebra de linha (o texto em si não muda)."""
    partes = [x.strip() for x in txt.split("|")]
    if len(partes) == 1:
        return G.ajustar(txt, "ExtraBold", 96, G.LARG, G.COR["branco"], G.COR["amarelo"], max_linhas=3,
                         minimo=64, entrelinha=1.06)
    tam = tam_max
    while tam > tam_min and any(G.texto_rico(x, "ExtraBold", tam, G.LARG, G.COR["branco"])[1] > 1 for x in partes):
        tam -= 4
    imgs = [G.texto_rico(x, "ExtraBold", tam, G.LARG, G.COR["branco"], G.COR["amarelo"])[0] for x in partes]
    lh = int(tam * 1.06)
    out = Image.new("RGBA", (G.LARG, lh * (len(imgs) - 1) + imgs[-1].height), (0, 0, 0, 0))
    for i, im in enumerate(imgs):
        out.alpha_composite(im, (0, i * lh))
    return out


def _gatilhos(e, palavras):
    """Momento de entrada de cada cartão: quando a palavra 'em' é falada no segmento 'seg'."""
    usados, tempos = set(), []
    for c in e["cenas"]:
        alvo = _norm(c["em"])
        achou = None
        for k, (w, a, b, sg) in enumerate(palavras):
            if sg == c["seg"] and k not in usados and _norm(w).startswith(alvo):
                achou = k
                break
        if achou is None:
            raise SystemExit(f"Ep. {e['ep']}: palavra '{c['em']}' não encontrada no trecho {c['seg']}")
        usados.add(achou)
        tempos.append(max(0.0, palavras[achou][1] - 0.06))
    return tempos


class ElemVideo:
    """Janela com imagens reais (ex.: tour da clínica), quadros JPEG pré-extraídos."""

    def __init__(self, quadros, x, y, w, h, t_in, t_out, fps=30):
        self.q, self.x, self.y, self.w, self.h = quadros, x, y, w, h
        self.t_in, self.t_out, self.fps = t_in, t_out, fps
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, w - 1, h - 1), radius=34, fill=255)
        self.mask = m
        grad = Image.new("L", (1, h), 0)
        for yy in range(h):
            grad.putpixel((0, yy), int(170 * G.clamp((yy - h * 0.45) / (h * 0.55)) ** 1.4))
        self.sombra_baixo = Image.merge("RGBA", [Image.new("L", (w, h), c) for c in G.COR["escuro"]] +
                                        [grad.resize((w, h))])
        self.borda = Image.new("RGBA", (w + 12, h + 12), (0, 0, 0, 0))
        ImageDraw.Draw(self.borda).rounded_rectangle((0, 0, w + 11, h + 11), radius=40, fill=G.COR["amarelo"])
        self._cache = (None, None)

    def quadro(self, i):
        i = max(0, min(len(self.q) - 1, i))
        if self._cache[0] != i:
            im = Image.open(self.q[i]).convert("RGBA")
            im.alpha_composite(self.sombra_baixo)
            im.putalpha(self.mask)
            self._cache = (i, im)
        return self._cache[1]

    def desenhar(self, frame, t):
        if t < self.t_in or t >= self.t_out:
            return
        p = G.clamp((t - self.t_in) / 0.32)
        q = G.clamp((self.t_out - t) / 0.22)
        a = G.ease_out(p) * q
        s = 0.86 + 0.14 * G.ease_back(p)
        im = self.quadro(int((t - self.t_in) * self.fps))
        bo = self.borda
        if s < 0.999:
            im = im.resize((max(1, int(self.w * s)), max(1, int(self.h * s))), Image.BILINEAR)
            bo = bo.resize((max(1, int(bo.width * s)), max(1, int(bo.height * s))), Image.BILINEAR)
        cx, cy = self.x + self.w / 2, self.y + self.h / 2
        G.colar(frame, G.com_alpha(bo, a), cx - bo.width / 2, cy - bo.height / 2)
        G.colar(frame, G.com_alpha(im, a), cx - im.width / 2, cy - im.height / 2)


def chip(tipo, txt, tam=40):
    ic = int(tam * 1.2)
    if tipo == "pilula":
        return G.pilula(txt.replace("*", ""), tam, fundo=G.COR["amarelo"], cor=G.COR["escuro"])
    timg, _ = G.texto_rico(txt, "Bold", tam, G.LARG, G.COR["escuro"], G.COR["verde"])
    larg = int(max(G.fonte("Bold", tam).getlength(txt.replace("*", "")), 10)) + ic + 22 + 52
    h = ic + 28
    img = Image.new("RGBA", (larg, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, larg - 1, h - 1), radius=h // 2, fill=(255, 255, 255, 248))
    img.alpha_composite(_icone(tipo, ic), (14, 14))
    img.alpha_composite(timg.crop((0, 0, larg - ic - 36, timg.height)), (14 + ic + 16, (h - timg.height) // 2 + 2))
    return img


def extrair_quadros(cfg, dur, w, h, pasta):
    """Recorta a faixa central do vídeo (sem marca d'água nem letreiros) no tamanho da janela."""
    x, y, cw, ch = cfg["recorte"]
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(cfg.get("ini", 0)), "-t", f"{dur:.2f}",
                    "-i", str(BASE / cfg["arquivo"]),
                    "-vf", f"crop={cw}:{ch}:{x}:{y},scale={w}:{h}:flags=lanczos,fps=30,eq=saturation=1.08",
                    "-q:v", "3", str(Path(pasta) / "q%04d.jpg")], check=True)
    return sorted(str(p) for p in Path(pasta).glob("q*.jpg"))


def montar_ricardo(e, seg, fim_voz, palavras):
    C, MX, LARG = G.COR, G.MX, G.LARG
    T = seg
    i_cta, i_bord = len(T) - 2, len(T) - 1
    dur = fim_voz + FIM_EXTRA
    els = []

    # capa: selo (episódio + norma) e gancho, já prontos no 1º quadro
    sel = G.selo(e["norma"])
    gimg = G.ajustar(e["gancho"], "ExtraBold", 104, LARG, C["branco"], C["amarelo"], max_linhas=5, minimo=76,
                     entrelinha=1.1)
    gimg, mg = G.sombra(gimg, 16, 8, 150)
    alt = sel.height + 40 + gimg.height - 2 * mg
    y0 = G.ZONA_TOPO + (ZONA_FIM_VOZ - G.ZONA_TOPO - alt) / 2
    els.append(ElemV(sel, MX, y0, 0.0, T[1]))
    els.append(ElemV(gimg, MX - mg, y0 + sel.height + 40 - mg, 0.0, T[1], "pop"))

    # texto na tela: frase exata do roteiro, fixa durante o desenvolvimento
    tt = texto_em_linhas(e["texto_tela"])
    tts, mt = G.sombra(tt, 16, 8, 160)
    y_tt = G.ZONA_TOPO + 6
    els.append(ElemV(tts, MX - mt, y_tt - mt, T[1], T[i_cta], "pop"))
    palco0 = y_tt + tt.height + 44

    janela = None
    if e.get("video_fundo"):
        wv, hv = LARG, int(ZONA_FIM_VOZ - 24 - palco0)
        cfg = e["video_fundo"]
        pasta = Path(tempfile.mkdtemp(prefix="quadros_"))
        import atexit
        import shutil
        atexit.register(shutil.rmtree, pasta, True)
        quadros = extrair_quadros(cfg, T[i_cta] - T[1] + 0.6, wv, hv, pasta)
        janela = (MX, palco0, wv, hv)
        els.append(ElemVideo(quadros, MX, palco0, wv, hv, T[1], T[i_cta]))

    # cartões por grupo; um grupo novo limpa o anterior
    tempos = _gatilhos(e, palavras)
    cenas = [dict(c, t=t) for c, t in zip(e["cenas"], tempos)]
    grupos = {}
    for c in cenas:
        grupos.setdefault(c.get("grupo", 1), []).append(c)
    ordem = sorted(grupos, key=lambda g: grupos[g][0]["t"])
    for gi, g in enumerate(ordem):
        cs = grupos[g]
        fim_g = grupos[ordem[gi + 1]][0]["t"] if gi + 1 < len(ordem) else T[i_cta]
        if janela:  # sobre as imagens: chips empilhados no canto de baixo da janela
            jx, jy, jw, jh = janela
            imgs = [chip(c["tipo"], c["texto"]) for c in cs]
            y = jy + jh - 26 - sum(i.height for i in imgs) - 12 * (len(imgs) - 1)
            for c, img in zip(cs, imgs):
                im, m = G.sombra(img, 12, 6, 110)
                els.append(ElemV(im, jx + 26 - m, y - m, c["t"], fim_g, "pop"))
                y += img.height + 12
            continue
        limite = ZONA_FIM_VOZ - 24
        for tam, pad, ic in TAMANHOS:
            gap_c = 22 if pad >= 30 else 16
            imgs = []
            for c in cs:
                if c["tipo"] == "alerta":
                    imgs.append(G.card_alerta(c["texto"]))
                elif c["tipo"] == "pilula":
                    imgs.append(G.pilula(c["texto"].replace("*", ""), 40, fundo=C["amarelo"], cor=C["escuro"]))
                else:
                    imgs.append(card_tipo(c["tipo"], c["texto"], tam, pad, ic))
            total = sum(i.height for i in imgs) + gap_c * (len(imgs) - 1)
            if palco0 + total <= limite:
                break
        else:
            raise SystemExit(f"Ep. {e['ep']}: cartões do grupo {g} não cabem na tela")
        y = palco0 + max(0, (limite - palco0 - total) / 2) * 0.35
        for c, img in zip(cs, imgs):
            im, m = G.sombra(img, 14, 8, 90)
            x = (G.W - img.width) / 2 if c["tipo"] == "pilula" else MX
            els.append(ElemV(im, x - m, y - m, c["t"], fim_g, "pop"))
            y += img.height + gap_c

    # CTA (falado e escrito) + bordão com logo; tudo acima da faixa da legenda falada
    cta = e["cta"]
    i1, _ = G.texto_rico(cta["linha1"], "SemiBold", 60, LARG, C["branco"], alinhar="center")
    kw = cta["destaque"]
    tam = 170
    while G.fonte("ExtraBold", tam).getlength(kw) > LARG and tam > 60:
        tam -= 6
    ik, _ = G.texto_rico(kw, "ExtraBold", tam, LARG, C["amarelo"], alinhar="center")
    ik, mk = G.sombra(ik, 16, 8, 150)
    i2, _ = G.texto_rico(cta["linha2"], "SemiBold", 52, LARG, C["branco"], alinhar="center")
    pz = G.pilula(f"WhatsApp {G.WHATSAPP}", 38, fundo=C["verde"], cor=C["branco"])
    em = G.emblema(150)
    marca = G.logotipo(70)
    slog, _ = G.texto_rico(G.SLOGAN, "Medium", 34, LARG, C["branco"], alinhar="center")
    blocos = [(i1, 0), (ik, -mk), (i2, 0), (pz, 0), (em, 0), (marca, 0), (slog, 0)]
    gaps = [0, 0, 30, 46, 12, 8]
    alt = sum(b.height + 2 * mm for b, mm in blocos) + sum(gaps)
    y = G.ZONA_TOPO + (ZONA_FIM_VOZ - G.ZONA_TOPO - alt) / 2
    for k, (img, mm) in enumerate(blocos):
        t_in = T[i_cta] + [0.0, 0.15, 0.3, 0.7][k] if k < 4 else T[i_bord] + [0.0, 0.12, 0.45][k - 4]
        els.append(ElemV(img, (G.W - img.width) / 2, y + mm, t_in, dur + 1, "pop" if k in (1, 4) else "sobe"))
        y += img.height + 2 * mm + (gaps[k] if k < len(gaps) else 0)

    trocas = [T[1], T[i_cta], T[i_bord]]
    pops = [c["t"] for c in cenas]
    return els, dur, trocas, pops


def renderizar_voz(e, saida, palavras, seg, fim_voz, audio_voz, previa=False):
    ricardo = e.get("formato") == "ricardo"
    if ricardo:
        els, dur, trocas, pops = montar_ricardo(e, seg, fim_voz, palavras)
        fim_leg = dur  # legenda ligada durante todo o vídeo
    else:
        els, dur, trocas, pops = montar_voz(e, seg, fim_voz)
        fim_leg = seg[6]
    blocos = blocos_legenda(palavras)
    base = G.fundo_base()
    bolhas = [
        (G.bolha(420, G.COR["claro"], 30), 620, 260, 0.21, 0.0),
        (G.bolha(360, G.COR["amarelo"], 22), -160, 1080, 0.17, 2.0),
        (G.bolha(480, G.COR["verde"], 22), 420, 1200, 0.13, 4.0),
    ]
    cab = G.cabecalho(e["ep"])
    batidas = seg[1:]

    def frame_em(t):
        fr = base.copy()
        for img, bx, by, v, ph in bolhas:
            G.colar(fr, img, bx + 60 * math.sin(t * v * 2 + ph), by + 80 * math.cos(t * v * 1.6 + ph))
        G.colar(fr, cab, G.MX, 214)
        d = ImageDraw.Draw(fr)
        d.rounded_rectangle((G.MX, 180, G.W - G.MX, 188), radius=4, fill=(255, 255, 255, 60))
        d.rounded_rectangle((G.MX, 180, G.MX + max(8, (G.W - 2 * G.MX) * t / dur), 188), radius=4,
                            fill=G.COR["amarelo"])
        for el in els:
            el.desenhar(fr, t)
        desenhar_legenda(fr, t, blocos, fim_leg)
        # zoom de impacto a cada troca de fala
        for b in batidas:
            if b <= t < b + 0.22:
                s = 1 + 0.035 * (1 - (t - b) / 0.22)
                cw, ch = int(G.W / s), int(G.H / s)
                x0, y0 = (G.W - cw) // 2, (G.H - ch) // 2
                fr = fr.crop((x0, y0, x0 + cw, y0 + ch)).resize((G.W, G.H), Image.BILINEAR)
                break
        return fr.convert("RGB")

    if previa:
        saida.parent.mkdir(parents=True, exist_ok=True)
        if ricardo:
            ts = [0.0] + [min(dur - 0.1, seg[i + 1] - 0.15) for i in range(1, len(seg) - 1)] + [dur - 0.5]
        else:
            ts = [0.0, (seg[1] + seg[2]) / 2, seg[4] + 0.8, seg[5] + 0.8, dur - 0.5]
        for k, t in enumerate(ts):
            frame_em(t).save(saida.with_name(f"{saida.stem}_v{k + 1}.png"))
        return dur

    with tempfile.TemporaryDirectory() as tmp:
        trilha = Path(tmp) / "trilha.wav"
        gerar_trilha(dur, ep=e["ep"], whooshes=trocas, pops=pops, caminho=trilha)
        # Voz tratada num passo separado e estendida com silêncio até o fim do vídeo.
        # (Com o loudnorm dentro da mixagem, a voz caía ~10 dB nos últimos 3 s e o bordão quase sumia.)
        voz = Path(tmp) / "voz.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(audio_voz), "-af",
                        "aresample=48000,highpass=f=70,equalizer=f=160:t=q:w=1:g=2,"
                        "equalizer=f=3200:t=q:w=1.2:g=2.5,"
                        "acompressor=threshold=-18dB:ratio=2.5:attack=5:release=120,"
                        f"loudnorm=I=-15:TP=-1.5:LRA=9,apad=whole_dur={dur + 0.5:.2f}",
                        "-ar", "48000", "-ac", "1", str(voz)], check=True)
        filtro = ("[2:a]volume=0.20[m];"
                  "[1:a][m]amix=inputs=2:duration=longest:normalize=0,alimiter=limit=0.95[a]")
        cmd = ["ffmpeg", "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{G.W}x{G.H}", "-r", str(G.FPS), "-i", "-",
               "-i", str(voz), "-i", str(trilha),
               "-filter_complex", filtro, "-map", "0:v", "-map", "[a]",
               "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
               "-profile:v", "high", "-level", "4.1", "-g", str(G.FPS * 2),
               "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2",
               "-t", f"{dur:.2f}", "-movflags", "+faststart", str(saida)]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        for i in range(int(dur * G.FPS)):
            p.stdin.write(frame_em(i / G.FPS).tobytes())
        p.stdin.close()
        if p.wait() != 0:
            raise SystemExit("ffmpeg falhou")
    return dur


# ------------------------------------------------------------ legenda do post
def legenda_voz(e):
    txt = G.legenda(e)
    if not e.get("cta", {}).get("legenda"):
        antigo = f"📲 Envie a palavra {e['palavra']} no nosso Direct ou chame no WhatsApp: {G.WHATSAPP}"
        novo = (f"💬 Comente {e['palavra']} aqui embaixo que a nossa equipe te responde. "
                f"Ou chame no WhatsApp: {G.WHATSAPP}")
        txt = txt.replace(antigo, novo)
    txt = txt.replace(f"💬 {e['pergunta']}", f"👉 {e['pergunta']}")
    assinatura = f"{G.MARCA} — {G.SLOGAN}"
    txt = txt.replace(assinatura, f"{AVISO_IA}\n\n{assinatura}")
    if len(txt) > 2200:
        raise SystemExit(f"Legenda com {len(txt)} caracteres")
    return txt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--teste", action="store_true", help="voz sintética para testar a sincronia")
    ap.add_argument("--previa", action="store_true")
    a = ap.parse_args()

    cal = json.loads((BASE / "calendario.json").read_text(encoding="utf-8"))
    e = next(x for x in cal if x["data"] == a.data)
    linhas = e["roteiro"] + [BORDAO_TELA if e.get("formato") == "ricardo" else BORDAO]
    nome = G.nome_base(e)
    pasta = BASE / ("previas" if a.previa or a.teste else "videos_voz")
    pasta.mkdir(exist_ok=True)
    saida = pasta / f"{nome}{'_teste' if a.teste else ''}.mp4"

    with tempfile.TemporaryDirectory() as tmp:
        if a.teste:
            alin, fim = alinhamento_sintetico(linhas)
            palavras, seg = alinhar(linhas, alin)
            audio = Path(tmp) / "voz.wav"
            voz_sintetica(palavras, fim + 1.5, audio)
        else:
            alin = json.loads((VOZES / f"{nome}.json").read_text(encoding="utf-8"))
            palavras, seg = alinhar(linhas, alin)
            fim = palavras[-1][2]
            audio = VOZES / f"{nome}.mp3"
            if not audio.exists():
                audio = VOZES / f"{nome}.wav"
        dur = renderizar_voz(e, saida, palavras, seg, fim, audio, previa=a.previa)

    if not (a.previa or a.teste):
        (pasta / f"{nome}.txt").write_text(legenda_voz(e), encoding="utf-8")
    print(json.dumps({"data": e["data"], "ep": e["ep"], "saida": str(saida.relative_to(BASE.parent)),
                      "duracao_s": round(dur, 1)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
