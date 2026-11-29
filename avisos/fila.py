#!/usr/bin/env python3
"""Monta a fila de avisos de vencimento de documentos de SST (WhatsApp e e-mail).

Entrada (fora do repositório, porque tem dado de cliente):
  --clientes  JSON com a carteira lida do eSST (formato no README)
  --enviados  JSON com os marcos já avisados (lidos do Bird); opcional
  --hoje      data da rodada (AAAA-MM-DD); padrão = hoje

Saída (stdout, JSON):
  avisos             um item por cliente com documento em marco novo
  corrigir_cadastro  clientes sem celular ou e-mail válido
  sem_pendencia      quantidade de clientes em dia

Este repositório é público: não grave aqui entrada nem saída com dados de cliente.
"""
import argparse
import json
import math
import re
import sys
from datetime import date, timedelta

# Validade padrão em meses. Regra da casa: PGR e PGRTR refeitos a cada 12 meses.
VALIDADE_MESES = {
    "PGR": 12, "PGRTR": 12, "PGRCC": 12, "PGRMIN": 12,
    "PCMSO": 12, "LTCAT": 12, "LTI": 12, "LTP": 12, "PCA": 12,
}
JANELA = 60                 # começa a avisar 60 dias antes
MARCOS_ANTES = (60, 30, 7, 0)
SEMANAS_VENCIDO = 3         # depois de vencer: 1 aviso por semana nas 3 primeiras
MENSAL_DEPOIS = 30          # depois disso: 1 aviso a cada 30 dias enquanto pendente

UF_POR_DDD = {}
for _uf, _ddds in {
    "SP": "11 12 13 14 15 16 17 18 19", "RJ": "21 22 24", "ES": "27 28",
    "MG": "31 32 33 34 35 37 38", "PR": "41 42 43 44 45 46", "SC": "47 48 49",
    "RS": "51 53 54 55", "DF": "61", "GO": "61 62 64", "TO": "63", "MT": "65 66",
    "MS": "67", "AC": "68", "RO": "69", "BA": "71 73 74 75 77", "SE": "79",
    "PE": "81 87", "AL": "82", "PB": "83", "RN": "84", "CE": "85 88", "PI": "86 89",
    "PA": "91 93 94", "AM": "92 97", "RR": "95", "AP": "96", "MA": "98 99",
}.items():
    for _d in _ddds.split():
        UF_POR_DDD.setdefault(_d, set()).add(_uf)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-z]{2,}$", re.I)


def somar_meses(d, meses):
    m = d.month - 1 + meses
    a, m = d.year + m // 12, m % 12 + 1
    dias_mes = [31, 29 if a % 4 == 0 and (a % 100 or a % 400 == 0) else 28,
                31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return date(a, m, min(d.day, dias_mes))


def celular(telefone, uf):
    """Devolve (+55..., None) se for celular válido, ou (None, motivo)."""
    if not telefone:
        return None, "sem telefone"
    n = re.sub(r"\D", "", str(telefone))
    if n.startswith("55") and len(n) in (12, 13):
        n = n[2:]
    n = n.lstrip("0")
    ddd, problemas = n[:2], []
    if len(n) == 10:
        problemas.append("celular sem o 9 na frente" if n[2] in "6789"
                         else "telefone fixo, sem WhatsApp")
    elif len(n) != 11 or n[2] != "9":
        problemas.append("telefone incompleto ou inválido")
    if len(n) >= 10:
        if ddd not in UF_POR_DDD:
            problemas.append(f"DDD {ddd} não existe")
        elif uf and uf.upper() not in UF_POR_DDD[ddd]:
            problemas.append(f"DDD {ddd} é de {'/'.join(sorted(UF_POR_DDD[ddd]))}, "
                             f"cliente é de {uf.upper()}")
    if problemas:
        return None, "; ".join(problemas) + f" ({telefone})"
    return "+55" + n, None


def marco(dias):
    """Marco do aviso para um documento que vence em `dias` (negativo = vencido)."""
    if dias > JANELA:
        return None
    if dias >= 0:
        return f"antes-{min(m for m in MARCOS_ANTES if dias <= m)}"
    atraso = -dias
    if atraso <= 7 * SEMANAS_VENCIDO:
        return f"vencido-s{math.ceil(atraso / 7)}"
    return f"vencido-m{math.ceil((atraso - 7 * SEMANAS_VENCIDO) / MENSAL_DEPOIS)}"


def br(d):
    return d.strftime("%d/%m/%Y")


def situacao(dias, venc):
    if dias > 1:
        return f"vence em {br(venc)} ({dias} dias)"
    if dias == 1:
        return f"vence amanhã, {br(venc)}"
    if dias == 0:
        return f"vence hoje, {br(venc)}"
    return f"vencido desde {br(venc)} ({-dias} {'dia' if dias == -1 else 'dias'})"


def montar(clientes, enviados, hoje):
    ja = {(str(e["cliente_id"]), e["tipo"].upper(), e["vencimento"], e["marco"]) for e in enviados}
    avisos, corrigir, em_dia = [], [], 0

    for c in clientes:
        cid = str(c["id"])
        docs = []
        for d in c.get("documentos", []):
            tipo = d["tipo"].upper()
            if d.get("vencimento"):
                venc = date.fromisoformat(d["vencimento"])
            else:
                venc = somar_meses(date.fromisoformat(d["emissao"]),
                                   d.get("validade_meses") or VALIDADE_MESES.get(tipo, 12))
            dias = (venc - hoje).days
            m = marco(dias)
            if m is None:
                continue
            docs.append({
                "tipo": tipo, "vencimento": venc.isoformat(), "dias": dias,
                "situacao": situacao(dias, venc), "marco": m,
                "novo": (cid, tipo, venc.isoformat(), m) not in ja,
            })
        if not docs:
            em_dia += 1
            continue
        if not any(d["novo"] for d in docs):
            continue                      # tudo já avisado neste marco

        docs.sort(key=lambda d: d["dias"])
        wa, motivo_wa = celular(c.get("telefone"), c.get("uf"))
        email = (c.get("email") or "").strip()
        motivo_email = None
        if not email:
            motivo_email = "sem e-mail"
        elif not EMAIL_RE.match(email):
            motivo_email, email = f"e-mail inválido ({email})", ""

        if motivo_wa or motivo_email:
            corrigir.append({"cliente_id": cid, "empresa": c["empresa"],
                             "whatsapp": motivo_wa, "email": motivo_email})
        if not wa and not email:
            continue                      # sem canal: só entra no corrigir

        avisos.append({
            "cliente_id": cid,
            "empresa": c["empresa"],
            "contato": (c.get("contato") or "").strip() or f"equipe da {c['empresa']}",
            "whatsapp": wa,
            "email": email or None,
            "documentos": docs,
            # Uma linha só: parâmetro de modelo do WhatsApp não aceita quebra de linha.
            "resumo": "; ".join(f"{d['tipo']} {d['situacao']}" for d in docs),
            "reference": f"aviso-sst-{cid}",
            "marcos": [{"tipo": d["tipo"], "vencimento": d["vencimento"], "marco": d["marco"]}
                       for d in docs if d["novo"]],
        })

    return {"hoje": hoje.isoformat(), "avisos": avisos,
            "corrigir_cadastro": corrigir, "sem_pendencia": em_dia}


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--clientes", required=True)
    ap.add_argument("--enviados")
    ap.add_argument("--hoje", default=date.today().isoformat())
    a = ap.parse_args()
    with open(a.clientes, encoding="utf-8") as f:
        clientes = json.load(f)
    enviados = []
    if a.enviados:
        with open(a.enviados, encoding="utf-8") as f:
            enviados = json.load(f)
    saida = montar(clientes, enviados, date.fromisoformat(a.hoje))
    json.dump(saida, sys.stdout, ensure_ascii=False, indent=2)
    print()


if __name__ == "__main__":
    main()
