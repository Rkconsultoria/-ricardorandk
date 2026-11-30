#!/usr/bin/env python3
"""Monta a fila de avisos de vencimento de SST (WhatsApp e e-mail).

Cobre laudos e programas, treinamentos, exames (ASO), plano de ação e procurações.

Entrada (fora do repositório, porque tem dado de cliente):
  --clientes  JSON com a carteira lida do eSST (formato no README)
  --enviados  JSON com os marcos já avisados (lidos do Bird); opcional
  --hoje      data da rodada (AAAA-MM-DD); padrão = hoje

Saída (stdout, JSON):
  avisos             um item por cliente com pelo menos uma pendência em marco novo
  corrigir_cadastro  contato inválido ou dado incoerente no eSST
  sem_pendencia      quantidade de clientes em dia

Este repositório é público: não grave aqui entrada nem saída com dados de cliente.
"""
import argparse
import json
import math
import re
import sys
from collections import OrderedDict
from datetime import date

# Categorias, na ordem em que aparecem na mensagem.
CATEGORIAS = OrderedDict([
    ("documento",   {"titulo": "Laudos e programas", "marcos": (60, 30, 7, 0), "fem": False}),
    ("treinamento", {"titulo": "Treinamentos",       "marcos": (60, 30, 7, 0), "fem": False}),
    ("exame",       {"titulo": "Exames (ASO)",       "marcos": (30, 7, 0),     "fem": False}),
    ("acao",        {"titulo": "Plano de ação",      "marcos": (30, 7, 0),     "fem": True}),
    ("procuracao",  {"titulo": "Procurações",        "marcos": (60, 30, 7, 0), "fem": True}),
])

# Regra da casa: PGR (ou PGRTR), PCMSO e LTCAT são emitidos juntos e vencem na mesma data.
PACOTE = ("PGR", "PGRTR", "PGRCC", "PGRMIN", "PCMSO", "LTCAT")
ORDEM_DOC = PACOTE + ("LTI", "LTP", "PCA")

# Validade padrão em meses, usada só quando o eSST não traz o vencimento.
VALIDADE_MESES = {
    "documento": 12,                      # regra da casa: refeitos a cada 12 meses
    "treinamento": 12,
    "NR-10": 24, "NR-35": 24,             # reciclagem bienal (10.8.8.2 e 35.3.3.1)
    "NR-33": 12,                          # capacitação periódica anual
    "exame": 12, "procuracao": 12,
}
SEMANAS_VENCIDO = 3         # depois de vencer: 1 aviso por semana nas 3 primeiras
MENSAL_DEPOIS = 30          # depois disso: 1 aviso a cada 30 dias enquanto pendente
LIMITE_RESUMO = 700         # o corpo do modelo de WhatsApp aceita até 1.024 caracteres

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


# ---------------------------------------------------------------- utilidades
def somar_meses(d, meses):
    m = d.month - 1 + meses
    a, m = d.year + m // 12, m % 12 + 1
    dias_mes = [31, 29 if a % 4 == 0 and (a % 100 or a % 400 == 0) else 28,
                31, 30, 31, 30, 31, 31, 30, 31, 30, 31][m - 1]
    return date(a, m, min(d.day, dias_mes))


def br(d):
    return d.strftime("%d/%m/%Y")


def lista(itens, limite=None):
    itens = list(itens)
    if limite and len(itens) > limite:
        itens = itens[:limite] + [f"mais {len(itens) - limite}"]
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


FIXO = "telefone fixo: recebe só se tiver WhatsApp Business (confirmar no 1º envio)"


def celular(telefone, uf):
    """Número para WhatsApp.

    Devolve (+55..., None) para celular válido; (+55..., aviso) para telefone fixo,
    que pode ter WhatsApp Business e é tentado; (None, motivo) quando não dá para usar.
    """
    if not telefone:
        return None, "sem telefone"
    n = re.sub(r"\D", "", str(telefone))
    if n.startswith("55") and len(n) in (12, 13):
        n = n[2:]
    n = n.lstrip("0")
    ddd, problemas = n[:2], []
    # Celular no formato antigo (8 dígitos começando com 6-9): todo celular do Brasil
    # ganhou o 9 na frente (no PR, em 2016). Acrescenta o 9 em vez de descartar.
    if len(n) == 10 and n[2] in "6789":
        n = ddd + "9" + n[2:]
    fixo = len(n) == 10 and n[2] in "2345"
    if len(n) == 10 and not fixo:
        problemas.append("telefone inválido")
    elif len(n) != 10 and (len(n) != 11 or n[2] != "9"):
        problemas.append("telefone incompleto ou inválido")
    if len(n) >= 10:
        if ddd not in UF_POR_DDD:
            problemas.append(f"DDD {ddd} não existe")
        elif uf and uf.upper() not in UF_POR_DDD[ddd]:
            problemas.append(f"DDD {ddd} é de {'/'.join(sorted(UF_POR_DDD[ddd]))}, "
                             f"cliente é de {uf.upper()}")
    if problemas:
        return None, "; ".join(problemas) + f" ({telefone})"
    if fixo:
        return "+55" + n, f"{FIXO} ({telefone})"
    return "+55" + n, None


def marco(dias, marcos):
    """Marco do aviso para um item que vence em `dias` (negativo = vencido)."""
    if dias > marcos[0]:
        return None
    if dias >= 0:
        return f"antes-{min(m for m in marcos if dias <= m)}"
    atraso = -dias
    if atraso <= 7 * SEMANAS_VENCIDO:
        return f"vencido-s{math.ceil(atraso / 7)}"
    return f"vencido-m{math.ceil((atraso - 7 * SEMANAS_VENCIDO) / MENSAL_DEPOIS)}"


def situacao(dias, venc, cat, plural=False):
    if cat == "acao":
        if dias > 1:
            return f"prazo até {br(venc)} ({dias} dias)"
        if dias == 1:
            return f"prazo até amanhã, {br(venc)}"
        if dias == 0:
            return f"prazo termina hoje, {br(venc)}"
        return f"{'atrasadas' if plural else 'atrasada'} desde {br(venc)} ({-dias} {'dia' if dias == -1 else 'dias'})"
    v = "vencem" if plural else "vence"
    if dias > 1:
        return f"{v} em {br(venc)} ({dias} dias)"
    if dias == 1:
        return f"{v} amanhã, {br(venc)}"
    if dias == 0:
        return f"{v} hoje, {br(venc)}"
    part = ("vencidas" if plural else "vencida") if CATEGORIAS[cat]["fem"] else \
           ("vencidos" if plural else "vencido")
    return f"{part} desde {br(venc)} ({-dias} {'dia' if dias == -1 else 'dias'})"


# ---------------------------------------------------------------- itens
def ler_itens(c, avisos_cadastro):
    """Normaliza os itens do cliente e aplica a regra do pacote PGR/PCMSO/LTCAT."""
    itens = []
    for it in c.get("itens", []):
        cat = it.get("categoria", "documento")
        if cat not in CATEGORIAS:
            raise ValueError(f"categoria desconhecida: {cat}")
        desc = (it.get("descricao") or it.get("tipo") or "").strip()
        if cat == "documento":
            desc = desc.upper()
        if it.get("vencimento"):
            venc = date.fromisoformat(it["vencimento"])
        else:
            base = it.get("emissao") or it.get("realizacao")
            if not base:
                avisos_cadastro.append(f"{desc}: sem vencimento nem data de emissão no eSST")
                continue
            norma = re.search(r"\bNR[-\s]?0*(\d+)", desc.upper())
            chave_norma = f"NR-{norma.group(1)}" if norma else None
            meses = (it.get("validade_meses") or VALIDADE_MESES.get(chave_norma)
                     or VALIDADE_MESES[cat])
            venc = somar_meses(date.fromisoformat(base), meses)
        itens.append({"categoria": cat, "descricao": desc,
                      "pessoa": (it.get("pessoa") or "").strip(), "vencimento": venc})

    pacote = [i for i in itens if i["categoria"] == "documento" and i["descricao"] in PACOTE]
    datas = {i["vencimento"] for i in pacote}
    if len(datas) > 1:
        avisos_cadastro.append(
            "PGR/PCMSO/LTCAT com datas diferentes no eSST ("
            + ", ".join(f"{i['descricao']} {br(i['vencimento'])}" for i in pacote)
            + f"); usei a mais próxima, {br(min(datas))}")
        for i in pacote:
            i["vencimento"] = min(datas)
    return itens


def agrupar(itens, hoje, ja, cid):
    """Junta itens da mesma categoria e data em linhas de mensagem."""
    linhas, marcos_novos = [], []
    for cat, cfg in CATEGORIAS.items():
        grupos = OrderedDict()
        for i in sorted((i for i in itens if i["categoria"] == cat),
                        key=lambda i: (i["vencimento"],
                                       ORDEM_DOC.index(i["descricao"]) if i["descricao"] in ORDEM_DOC else 99,
                                       i["descricao"], i["pessoa"])):
            dias = (i["vencimento"] - hoje).days
            m = marco(dias, cfg["marcos"])
            if m is None:
                continue
            chave_item = (cid, cat, i["descricao"], i["pessoa"], i["vencimento"].isoformat(), m)
            novo = chave_item not in ja
            if novo:
                marcos_novos.append({"categoria": cat, "descricao": i["descricao"],
                                     "pessoa": i["pessoa"],
                                     "vencimento": i["vencimento"].isoformat(), "marco": m})
            # laudos da mesma data viram uma linha; nos demais, uma linha por item
            # (descrição), com as pessoas juntas
            g = (i["vencimento"],) if cat == "documento" else (i["vencimento"], i["descricao"])
            grupos.setdefault(g, {"descricoes": [], "pessoas": [], "dias": dias, "novo": False})
            gr = grupos[g]
            if i["descricao"] not in gr["descricoes"]:
                gr["descricoes"].append(i["descricao"])
            if i["pessoa"] and i["pessoa"] not in gr["pessoas"]:
                gr["pessoas"].append(i["pessoa"])
            gr["novo"] |= novo
        for (venc, *_), gr in grupos.items():
            plural = len(gr["descricoes"]) > 1 or (cat != "acao" and len(gr["pessoas"]) > 1)
            linhas.append({
                "categoria": cat, "titulo_categoria": cfg["titulo"],
                "item": lista(gr["descricoes"]), "pessoas": gr["pessoas"],
                "vencimento": venc.isoformat(), "dias": gr["dias"],
                "situacao": situacao(gr["dias"], venc, cat, plural), "novo": gr["novo"],
            })
    return linhas, marcos_novos


def resumo_whatsapp(linhas):
    """Uma linha só (o modelo de WhatsApp não aceita quebra de linha em parâmetro)."""
    partes = []
    for cat, cfg in CATEGORIAS.items():
        ls = [l for l in linhas if l["categoria"] == cat]
        if not ls:
            continue
        txt = "; ".join(
            l["item"] + (f" ({lista(l['pessoas'], 3)})" if l["pessoas"] else "") + " – " + l["situacao"]
            for l in ls)
        partes.append(f"{cfg['titulo']}: {txt}")
    resumo = ". ".join(partes) + "."
    if len(resumo) > LIMITE_RESUMO:
        corte = resumo[:LIMITE_RESUMO].rsplit(";", 1)[0].rsplit(".", 1)[0]
        resumo = corte + ". Há mais pendências; a lista completa segue por e-mail ou com a nossa equipe."
    return resumo


# ---------------------------------------------------------------- fila
def montar(clientes, enviados, hoje):
    ja = {(str(e["cliente_id"]), e["categoria"], e["descricao"], e.get("pessoa", ""),
           e["vencimento"], e["marco"]) for e in enviados}
    avisos, corrigir, em_dia = [], [], 0

    for c in clientes:
        cid = str(c["id"])
        obs = []
        itens = ler_itens(c, obs)
        linhas, marcos_novos = agrupar(itens, hoje, ja, cid)

        wa, motivo_wa = celular(c.get("telefone"), c.get("uf"))
        email = (c.get("email") or "").strip()
        motivo_email = None
        if not email:
            motivo_email = "sem e-mail"
        elif not EMAIL_RE.match(email):
            motivo_email, email = f"e-mail inválido ({email})", ""

        vai_avisar = bool(marcos_novos) and (wa or email)
        if obs or (marcos_novos and (motivo_wa or motivo_email)):
            corrigir.append({"cliente_id": cid, "empresa": c["empresa"],
                             "whatsapp": motivo_wa if marcos_novos else None,
                             "email": motivo_email if marcos_novos else None,
                             "observacoes": obs})
        if not linhas:
            em_dia += 1
        if not vai_avisar:
            continue

        avisos.append({
            "cliente_id": cid,
            "empresa": c["empresa"],
            "contato": (c.get("contato") or "").strip() or f"equipe da {c['empresa']}",
            "whatsapp": wa,
            "email": email or None,
            "linhas": linhas,
            "resumo": resumo_whatsapp(linhas),
            "reference": f"aviso-sst-{cid}",
            "marcos": marcos_novos,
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
