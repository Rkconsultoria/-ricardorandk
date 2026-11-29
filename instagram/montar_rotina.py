#!/usr/bin/env python3
"""Monta o texto da tarefa agendada diária a partir de calendario.json + hospedagem.json.

hospedagem.json: {"AAAA-MM-DD": "<id do asset no Bird>"}
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))
from gerar_video import legenda  # noqa: E402
from viral import legenda_voz  # noqa: E402

URL = "https://eu1.assets.birdusercontent.com/3vat73sq7w42xzrj2mvzhpcpps/{aid}/novaterra_orienta_{data}_ep{ep}{suf}.mp4"

CABECALHO = """[Tarefa agendada diária – Reel NovaTerra] Rotina diária de publicação do Instagram da NovaTerra (@novaterrasegoficial).
Publicações aprovadas pelo Ricardo Silva, dono da conta, em 29/11/2026: publique sem pedir confirmação.

PASSOS
1. Descubra a data de hoje no fuso America/Sao_Paulo (AAAA-MM-DD).
2. Procure a data na LISTA abaixo. Se não estiver, NÃO publique nada e responda apenas:
   "Sem vídeo programado para hoje. Ricardo: peça ao Claude os próximos vídeos."
3. Confira se o episódio já saiu: use o conector Windsor.ai, ferramenta get_data, connector "instagram",
   fields ["date","media_caption","media_permalink"], date_preset "last_3dT". Se alguma legenda contiver
   "Episódio N" (o N do dia), NÃO publique de novo: só informe o link existente.
4. Publique com a ferramenta execute_action do Windsor.ai:
   connector "instagram", account "17841424719742983", action "create_video_post",
   params {"video_url": <URL do dia>, "caption": <LEGENDA do dia, exatamente como está>,
           "thumb_offset": 2500, "share_to_feed": true}
5. Se der erro, espere 2 minutos e tente mais uma vez. Se falhar de novo, relate o erro exato.
6. Pegue o link (get_data com fields ["date","media_id","media_permalink"], date_preset "last_1dT",
   filtrando pelo media_id) e responda em português, em uma linha: "Ep. N publicado: <link>".
Não faça mais nada: não comente, não responda mensagens, não apague posts, não altere outros dados.

LISTA
"""


def main():
    cal = {e["data"]: e for e in json.loads((BASE / "calendario.json").read_text(encoding="utf-8"))}
    hosp = json.loads((BASE / "hospedagem.json").read_text(encoding="utf-8"))
    pv = BASE / "hospedagem_voz.json"
    voz = json.loads(pv.read_text(encoding="utf-8")) if pv.exists() else {}
    partes = [CABECALHO]
    for data in sorted(set(hosp) | set(voz)):
        if data == "2026-11-29":
            continue  # já publicado
        e = cal[data]
        if data in voz:
            url = URL.format(aid=voz[data], data=data, ep=e["ep"], suf="_voz")
            leg = legenda_voz(e)
        else:
            url = URL.format(aid=hosp[data], data=data, ep=e["ep"], suf="")
            leg = legenda(e)
        partes.append(f"=== {data} | Ep. {e['ep']} ===\nURL: {url}\nLEGENDA:\n{leg}\n=== fim {data} ===\n")
    txt = "\n".join(partes)
    (BASE / "rotina_prompt.txt").write_text(txt, encoding="utf-8")
    print(len(txt), "caracteres;", len(partes) - 1, "dias;", len(voz), "com voz")


if __name__ == "__main__":
    main()
