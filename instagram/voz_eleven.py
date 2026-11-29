#!/usr/bin/env python3
"""Clonagem da voz do Ricardo e narração dos roteiros via ElevenLabs.

A chave fica salva no ambiente (formulário seguro) e o proxy a injeta no cabeçalho
xi-api-key; por isso aqui vai um valor fictício.

Uso:
    python3 voz_eleven.py clonar caminho/amostra.m4a     # cria a voz e guarda o voice_id
    python3 voz_eleven.py narrar 2026-12-01              # gera vozes/<data>_epNN.mp3 + .json
    python3 voz_eleven.py narrar todos                   # todos os episódios com roteiro
"""
import base64
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
import gerar_video as G  # noqa: E402

API = "https://api.elevenlabs.io/v1"
VOZES = BASE / "vozes"
CFG = VOZES / "voz.json"
CHAVE_FICTICIA = "chave-injetada-pelo-proxy"
MODELO = "eleven_multilingual_v2"
AJUSTES = {"stability": 0.42, "similarity_boost": 0.85, "style": 0.35, "use_speaker_boost": True, "speed": 1.06}


def curl(args):
    r = subprocess.run(["curl", "-sS", "--max-time", "240", "-H", f"xi-api-key: {CHAVE_FICTICIA}"] + args,
                       capture_output=True)
    if r.returncode != 0:
        raise SystemExit(r.stderr.decode(errors="replace"))
    return r.stdout


def clonar(amostra):
    VOZES.mkdir(exist_ok=True)
    out = curl(["-X", "POST", f"{API}/voices/add",
                "-F", "name=Ricardo NovaTerra",
                "-F", "description=Voz do Ricardo Silva (NovaTerra) para os reels NovaTerra Orienta",
                "-F", "remove_background_noise=true",
                "-F", f"files=@{amostra}"])
    resp = json.loads(out)
    if "voice_id" not in resp:
        raise SystemExit(f"Falha ao clonar: {resp}")
    CFG.write_text(json.dumps({"voice_id": resp["voice_id"], "modelo": MODELO, "ajustes": AJUSTES}, indent=2))
    print("voz criada:", resp["voice_id"])


def narrar(e):
    cfg = json.loads(CFG.read_text())
    texto = " ".join(e["roteiro"])
    corpo = {"text": texto, "model_id": cfg.get("modelo", MODELO), "voice_settings": cfg.get("ajustes", AJUSTES)}
    out = curl(["-X", "POST", f"{API}/text-to-speech/{cfg['voice_id']}/with-timestamps?output_format=mp3_44100_128",
                "-H", "Content-Type: application/json", "--data-binary", json.dumps(corpo, ensure_ascii=False)])
    resp = json.loads(out)
    if "audio_base64" not in resp:
        raise SystemExit(f"Falha ao narrar ep {e['ep']}: {str(resp)[:400]}")
    nome = G.nome_base(e)
    (VOZES / f"{nome}.mp3").write_bytes(base64.b64decode(resp["audio_base64"]))
    alin = resp.get("alignment") or resp.get("normalized_alignment")
    (VOZES / f"{nome}.json").write_text(json.dumps(alin, ensure_ascii=False))
    fim = alin["character_end_times_seconds"][-1]
    print(f"Ep. {e['ep']} narrado: {fim:.1f} s, {len(texto)} caracteres")


def main():
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == "clonar":
        clonar(arg)
    elif cmd == "narrar":
        cal = json.loads((BASE / "calendario.json").read_text(encoding="utf-8"))
        alvo = [x for x in cal if x.get("roteiro") and (arg == "todos" or x["data"] == arg)]
        for e in alvo:
            narrar(e)
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
