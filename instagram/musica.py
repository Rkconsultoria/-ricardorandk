"""Trilha instrumental sintetizada (sem direitos autorais) para os reels NOVATERRA.

Gera um WAV estéreo 48 kHz com pad, baixo, arpejo e batida leve.
A tonalidade, o andamento e a progressão variam pelo número do episódio,
para que cada vídeo tenha uma trilha diferente.
"""
import wave

import numpy as np

SR = 48000

# progressões em graus (classes de altura relativas a Dó maior)
ACORDES = {
    "C": (0, 4, 7), "Dm": (2, 5, 9), "Em": (4, 7, 11), "F": (5, 9, 0),
    "G": (7, 11, 2), "Am": (9, 0, 4),
}
PROGRESSOES = [
    ["C", "G", "Am", "F"],
    ["Am", "F", "C", "G"],
    ["F", "G", "Em", "Am"],
    ["C", "Am", "F", "G"],
    ["F", "C", "G", "Am"],
]


def _hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _voicing(pcs, baixo=55, topo=67):
    notas = []
    for pc in pcs:
        n = pc
        while n < baixo:
            n += 12
        while n >= topo:
            n -= 12
        notas.append(n)
    return sorted(notas)


def _ruido(n, rng):
    return rng.standard_normal(n)


def _passa_alta(x):
    y = np.empty_like(x)
    y[0] = x[0]
    y[1:] = x[1:] - x[:-1]
    return y


def _media_movel(x, janela):
    k = np.ones(janela) / janela
    return np.convolve(x, k, mode="same")


def gerar_trilha(duracao, ep=1, whooshes=(), pops=(), caminho="trilha.wav"):
    rng = np.random.default_rng(1000 + ep)
    bpm = [92, 96, 100, 94, 98][ep % 5]
    transp = [0, -3, 2, -1, -5, 3][ep % 6]
    prog = PROGRESSOES[ep % len(PROGRESSOES)]

    beat = 60.0 / bpm
    compasso = 4 * beat
    n = int(duracao * SR) + SR
    L = np.zeros(n)
    R = np.zeros(n)
    t_all = np.arange(n) / SR

    def soma(sinal, inicio, ganho_l=1.0, ganho_r=1.0):
        i = int(inicio * SR)
        if i >= n:
            return
        fim = min(n, i + len(sinal))
        L[i:fim] += sinal[: fim - i] * ganho_l
        R[i:fim] += sinal[: fim - i] * ganho_r

    n_comp = int(np.ceil(duracao / compasso)) + 1
    for c in range(n_comp):
        t0 = c * compasso
        acorde = ACORDES[prog[c % len(prog)]]
        pcs = [(p + transp) % 12 for p in acorde]
        voz = _voicing(pcs)

        # PAD
        dur = compasso + 0.45
        tt = np.arange(int(dur * SR)) / SR
        env = np.minimum(1, tt / 0.35) * np.minimum(1, np.maximum(0, (dur - tt) / 0.45))
        trem = 1 + 0.08 * np.sin(2 * np.pi * 0.25 * tt)
        for k, m in enumerate(voz):
            f = _hz(m)
            for lado, det in ((0, 0.9975), (1, 1.0025)):
                fd = f * det
                s = (np.sin(2 * np.pi * fd * tt) + 0.30 * np.sin(4 * np.pi * fd * tt)
                     + 0.10 * np.sin(6 * np.pi * fd * tt))
                s *= env * trem * 0.045
                soma(s, t0, 1.0 if lado == 0 else 0.0, 0.0 if lado == 0 else 1.0)

        # BAIXO (raiz na oitava 2)
        raiz = 36 + pcs[0]
        if raiz > 45:
            raiz -= 12
        fb = _hz(raiz)
        for pos, d in ((0, 1.5 * beat), (2.5 * beat, 1.5 * beat)):
            tt = np.arange(int(d * SR)) / SR
            env = np.minimum(1, tt / 0.008) * np.exp(-tt / 0.55) * np.minimum(1, (d - tt) / 0.05)
            s = np.tanh(1.6 * np.sin(2 * np.pi * fb * tt)) * env * 0.20
            soma(s, t0 + pos)

        # ARPEJO (a partir do 2º compasso)
        if c >= 1:
            arp = [voz[0], voz[1], voz[2], voz[0] + 12, voz[2], voz[1], voz[0] + 12, voz[1]]
            for i, m in enumerate(arp):
                f = _hz(m + 12)
                tt = np.arange(int(0.5 * SR)) / SR
                env = np.exp(-tt / 0.16) * np.minimum(1, tt / 0.004)
                s = (np.sin(2 * np.pi * f * tt) + 0.45 * np.sin(4 * np.pi * f * tt)) * env * 0.035
                pan = 0.5 + 0.35 * np.sin(i * 0.9)
                soma(s, t0 + i * beat / 2, 1 - pan, pan)
                # eco
                soma(s * 0.35, t0 + i * beat / 2 + 0.75 * beat, pan, 1 - pan)

        # BATERIA (a partir do 2º compasso)
        if c >= 1:
            for b in (0, 2):
                tt = np.arange(int(0.35 * SR)) / SR
                fase = 2 * np.pi * np.cumsum(48 + 75 * np.exp(-tt / 0.028)) / SR
                s = np.sin(fase) * np.exp(-tt / 0.16) * 0.50
                soma(s, t0 + b * beat)
            for b in range(8):
                if b % 2 == 1:
                    tt = np.arange(int(0.08 * SR)) / SR
                    s = _passa_alta(_ruido(len(tt), rng)) * np.exp(-tt / 0.018) * 0.018
                    soma(s, t0 + b * beat / 2, 0.8, 1.0)
        if c >= 2:
            for b in (1, 3):
                tt = np.arange(int(0.25 * SR)) / SR
                s = _passa_alta(_ruido(len(tt), rng)) * np.exp(-tt / 0.055) * 0.05
                s += np.sin(2 * np.pi * 190 * tt) * np.exp(-tt / 0.04) * 0.05
                soma(s, t0 + b * beat)

    # WHOOSH nas trocas de cena
    for tw in whooshes:
        d = 0.75
        tt = np.arange(int(d * SR)) / SR
        rz = _ruido(len(tt), rng)
        banda = _media_movel(rz, 6) - _media_movel(rz, 60)
        pico = 0.5
        env = np.where(tt < pico, (tt / pico) ** 2, np.exp(-(tt - pico) / 0.09))
        s = banda * env * 0.33
        pan = tt / d
        soma(s * (1 - pan), tw - pico, 1, 0)
        soma(s * pan, tw - pico, 0, 1)

    # POP (entrada de cartão)
    for tp in pops:
        tt = np.arange(int(0.09 * SR)) / SR
        f = 900 * np.exp(-tt / 0.03) + 220
        fase = 2 * np.pi * np.cumsum(f) / SR
        s = np.sin(fase) * np.exp(-tt / 0.025) * 0.30
        soma(s, tp)

    # MASTER
    n_final = int(duracao * SR)
    L, R = L[:n_final], R[:n_final]
    t_all = t_all[:n_final]
    fade = np.minimum(1, t_all / 0.3) * np.minimum(1, (duracao - t_all) / 1.8)
    est = np.stack([L, R], axis=1) * fade[:, None]
    est = np.tanh(est * 1.3) / np.tanh(1.3)
    pico = np.max(np.abs(est)) or 1
    est = est / pico * 0.89
    pcm = (est * 32767).astype(np.int16)
    with wave.open(str(caminho), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return caminho
