#!/usr/bin/env python3
"""Narração dos roteiros com Kokoro (voz neural offline, licença Apache 2.0).

Gera vozes/<data>_epNN.wav + vozes/<data>_epNN.json (alinhamento por caractere, mesmo
formato usado pelo viral.py). Cada fala é sintetizada separadamente e emendada com
pausas curtas, para o ritmo ficar ágil e o início de cada cena ser exato.

Modelos (não vão para o git): defina KOKORO_DIR com kokoro-v1.0.onnx e voices-v1.0.bin
(github.com/thewh1teagle/kokoro-onnx, release model-files-v1.0).

Uso:
    python voz_kokoro.py 2026-12-01
    python voz_kokoro.py todos
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

sys.path.insert(0, str(Path(__file__).resolve().parent))
from textos import BORDAO, BORDAO_TELA  # noqa: E402

BASE = Path(__file__).resolve().parent
VOZES = BASE / "vozes"
KDIR = Path(os.environ.get("KOKORO_DIR", BASE / "modelos"))
VOZ = os.environ.get("KOKORO_VOZ", "pm_alex")
VELOC = float(os.environ.get("KOKORO_VELOC", "1.08"))
PAUSA = 0.16          # entre falas
PAUSA_GANCHO = 0.28   # depois do gancho, para respirar
PAUSA_BORDAO = 0.42   # antes do bordão final
VELOC_BORDAO = 0.98   # bordão um pouco mais pausado


def aparar(a, sr, limiar=0.012, margem=0.03):
    env = np.abs(a)
    idx = np.where(env > limiar * env.max())[0]
    if len(idx) == 0:
        return a
    i = max(0, idx[0] - int(margem * sr))
    j = min(len(a), idx[-1] + int(margem * sr))
    return a[i:j]


def peso(ch):
    if ch.isspace():
        return 0.55
    if ch in ".?!":
        return 2.2
    if ch in ",:;":
        return 1.4
    if ch.isdigit():
        return 2.6   # números viram várias sílabas faladas
    return 1.0


# Roteiros do Ricardo (formato "ricardo"): "narração clara, ritmo firme, sem pressa".
RITMO_RICARDO = {"veloc": 0.96, "pausa": 0.40, "pausa_gancho": 0.50, "pausa_bordao": 0.60}


def narrar(k, e):
    sr = None
    partes, chars, st, en = [], [], [], []
    t = 0.0
    ricardo = e.get("formato") == "ricardo"
    r = dict(veloc=VELOC, pausa=PAUSA, pausa_gancho=PAUSA_GANCHO, pausa_bordao=PAUSA_BORDAO)
    if ricardo:
        r.update(RITMO_RICARDO)
    r.update(e.get("ritmo", {}))
    linhas = e["roteiro"] + [BORDAO]
    for i, ln in enumerate(linhas):
        ultima = i == len(linhas) - 1
        vel = VELOC_BORDAO if ultima else r["veloc"]
        a, sr = k.create(ln, voice=VOZ, speed=vel, lang="pt-br")
        a = aparar(np.asarray(a, dtype=np.float32), sr)
        d = len(a) / sr
        tela = BORDAO_TELA if (ultima and ricardo) else ln  # texto mostrado na legenda falada
        pesos = np.array([peso(c) for c in tela], dtype=float)
        cum = np.concatenate([[0], np.cumsum(pesos)]) / pesos.sum() * d
        for j, c in enumerate(tela):
            chars.append(c)
            st.append(t + cum[j])
            en.append(t + cum[j + 1])
        partes.append(a)
        t += d
        if i < len(linhas) - 1:
            gap = r["pausa_gancho"] if i == 0 else (r["pausa_bordao"] if i == len(linhas) - 2 else r["pausa"])
            partes.append(np.zeros(int(gap * sr), dtype=np.float32))
            chars.append(" ")
            st.append(t)
            en.append(t + gap)
            t += gap
    audio = np.concatenate(partes)
    nome = f"{e['data']}_ep{e['ep']}"
    VOZES.mkdir(exist_ok=True)
    sf.write(VOZES / f"{nome}.wav", audio, sr)
    (VOZES / f"{nome}.json").write_text(json.dumps(
        {"characters": chars, "character_start_times_seconds": st, "character_end_times_seconds": en,
         "voz": VOZ, "velocidade": r["veloc"]}, ensure_ascii=False))
    print(f"Ep. {e['ep']}: {t:.1f} s")


def main():
    alvo = sys.argv[1] if len(sys.argv) > 1 else None
    if not alvo:
        raise SystemExit(__doc__)
    k = Kokoro(str(KDIR / "kokoro-v1.0.onnx"), str(KDIR / "voices-v1.0.bin"))
    cal = json.loads((BASE / "calendario.json").read_text(encoding="utf-8"))
    for e in cal:
        if e.get("roteiro") and (alvo == "todos" or e["data"] in alvo.split(",")):
            narrar(k, e)


if __name__ == "__main__":
    main()
