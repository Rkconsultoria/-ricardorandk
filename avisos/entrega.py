#!/usr/bin/env python3
"""Entrega os documentos prontos (PDF assinado) ao cliente e à contabilidade.

E-mail: PDFs anexados, para o contato do cliente com cópia para a contabilidade.
WhatsApp: aviso de que os documentos foram entregues (o PDF não vai pelo WhatsApp,
porque a API só manda arquivo a partir de link público, e laudo tem dado de trabalhador).

Uso:
  python3 avisos/entrega.py entrega.json             # prévia: destinatários, anexos, tamanho
  python3 avisos/entrega.py entrega.json --enviar    # envia o e-mail pelo Bird

Formato de entrega.json no README. Este repositório é público: o JSON e os PDFs
ficam fora dele.
"""
import argparse
import base64
import html
import json
import os
import re
import ssl
import sys
import urllib.request
from datetime import date
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from email_aviso import C, NOME_DOC, WHATSAPP_NOVATERRA, _lista, botao_whatsapp, pagina  # noqa: E402
from fila import EMAIL_RE, ORDEM_DOC, br, celular  # noqa: E402

API = "https://eu1.platform.bird.com/v1/email/messages"   # região do workspace: eu1
REMETENTE_PADRAO = os.environ.get("NOVATERRA_REMETENTE", "NovaTerra <adm@novaterraseg.com.br>")
LIMITE_ANEXOS = 14 * 1024 * 1024    # bytes brutos por e-mail (o Bird aceita 20 MB já em base64)


def _nome_arquivo(tipo, empresa, venc):
    base = re.sub(r"[^\w\s.-]", "", f"{tipo} - {empresa} - validade {venc.strftime('%m-%Y')}")
    return re.sub(r"\s+", " ", base).strip() + ".pdf"


def preparar(dados):
    c, docs = dados["cliente"], dados["documentos"]
    cont = c.get("contabilidade") or {}
    problemas = []

    email_cli = (c.get("email") or "").strip()
    if not EMAIL_RE.match(email_cli):
        problemas.append(f"cliente sem e-mail válido ({email_cli or 'vazio'})")
        email_cli = ""
    email_cont = (cont.get("email") or "").strip()
    if not EMAIL_RE.match(email_cont):
        problemas.append(f"contabilidade sem e-mail válido ({email_cont or 'vazio'})")
        email_cont = ""

    docs = sorted(docs, key=lambda d: ORDEM_DOC.index(d["tipo"].upper())
                  if d["tipo"].upper() in ORDEM_DOC else 99)
    anexos = []
    for d in docs:
        tipo = d["tipo"].upper()
        venc = date.fromisoformat(d["vencimento"])
        arq = Path(d["arquivo"])
        if not arq.is_file():
            problemas.append(f"{tipo}: arquivo não encontrado ({arq})")
            continue
        if arq.read_bytes()[:5] != b"%PDF-":
            problemas.append(f"{tipo}: o arquivo não é PDF ({arq.name})")
            continue
        anexos.append({"tipo": tipo, "vencimento": venc, "arquivo": arq,
                       "tamanho": arq.stat().st_size,
                       "nome": _nome_arquivo(tipo, c["empresa"], venc)})

    # divide em partes que caibam no limite do e-mail
    partes, atual, soma = [], [], 0
    for a in anexos:
        if atual and soma + a["tamanho"] > LIMITE_ANEXOS:
            partes.append(atual)
            atual, soma = [], 0
        atual.append(a)
        soma += a["tamanho"]
    if atual:
        partes.append(atual)

    tipos = [a["tipo"] for a in anexos]
    vencs = sorted({a["vencimento"] for a in anexos})
    validade = (f"válidos até {br(vencs[0])}" if len(vencs) == 1 and len(tipos) > 1
                else f"válido até {br(vencs[0])}" if len(vencs) == 1
                else "com as validades indicadas no e-mail") if vencs else ""

    emails = []
    destino = email_cli or email_cont
    if destino and partes:
        for n, parte in enumerate(partes, 1):
            emails.append(montar_email(c, cont, parte, n, len(partes),
                                       to=destino, cc=email_cont if email_cli else ""))

    whatsapp = []
    resumo_docs = f"{_lista(tipos)}, {validade}" if tipos else ""
    destinos_email = _lista([x for x in (email_cli, email_cont) if x]) if (email_cli or email_cont) else ""
    for quem, nome, tel in (("cliente", c.get("contato") or f"equipe da {c['empresa']}", c.get("telefone")),
                            ("contabilidade", cont.get("contato") or cont.get("nome") or "", cont.get("telefone"))):
        if quem == "contabilidade" and not cont:
            continue
        numero, motivo = celular(tel, c.get("uf") if quem == "cliente" else cont.get("uf"))
        if motivo:
            problemas.append(f"WhatsApp {quem}: {motivo}")
        if not numero:
            continue
        whatsapp.append({"para": quem, "to": numero, "template": "documentos_prontos_sst",
                         "parameters": {"contato": nome, "empresa": c["empresa"],
                                        "documentos": resumo_docs, "email": destinos_email},
                         "reference": f"entrega-sst-{c['id']}"})

    return {"cliente_id": str(c["id"]), "empresa": c["empresa"], "problemas": problemas,
            "emails": emails, "whatsapp": whatsapp}


def montar_email(c, cont, anexos, parte, total, to, cc):
    e = html.escape
    tipos = [a["tipo"] for a in anexos]
    sufixo = f" (parte {parte} de {total})" if total > 1 else ""
    assunto = f"Documentos de SST assinados: {_lista(tipos)} – {c['empresa']}{sufixo}"
    link_wa = (f"https://wa.me/{WHATSAPP_NOVATERRA}?text="
               + quote(f"Olá! Recebi os documentos de SST da {c['empresa']} e tenho uma dúvida."))
    contato = c.get("contato") or f"equipe da {c['empresa']}"
    nome_cont = cont.get("nome") or "contabilidade"

    itens = "".join(f"""
        <tr><td style="padding:12px 0;border-bottom:1px solid {C['linha']};">
          <div style="font-size:16px;font-weight:700;color:{C['texto']};">{e(a['tipo'])}</div>
          <div style="font-size:13px;color:{C['cinza']};padding-top:2px;">{e(NOME_DOC.get(a['tipo'], ''))}</div>
          <div style="font-size:14px;font-weight:600;color:{C['verde']};padding-top:4px;">Válido até {br(a['vencimento'])} · anexo PDF</div>
        </td></tr>""" for a in anexos)

    copia = (f"<p style=\"margin:0 0 14px;\">Enviamos cópia para a contabilidade (<strong>{e(nome_cont)}</strong>), "
             "para os registros do eSocial (S‑2240) e o arquivo da empresa.</p>") if cc else ""
    miolo = f"""
    <tr><td style="padding:28px 28px 8px;color:{C['texto']};font-size:15px;line-height:1.55;">
      <p style="margin:0 0 14px;">Olá, {e(contato)}.</p>
      <p style="margin:0 0 6px;">Seguem, assinados digitalmente, os documentos de Segurança e Saúde no Trabalho da empresa <strong>{e(c['empresa'])}</strong>:</p>
    </td></tr>
    <tr><td style="padding:0 28px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0">{itens}
      </table>
    </td></tr>
    <tr><td style="padding:20px 28px 4px;color:{C['texto']};font-size:15px;line-height:1.55;">
      {copia}
      <p style="margin:0 0 14px;">Guarde os arquivos: o PGR e o PCMSO precisam ficar à disposição dos trabalhadores e da fiscalização. Vamos avisar antes do próximo vencimento.</p>
    </td></tr>
    {botao_whatsapp(link_wa, "Falar com a NOVATERRA")}"""
    nota = (f"Mensagem enviada à {c['empresa']}{' e à contabilidade responsável' if cc else ''}. "
            "Os anexos contêm dados dos trabalhadores: compartilhe só com quem precisa (LGPD).")
    corpo = pagina(assunto, miolo, nota)
    texto = "\n".join([
        f"Olá, {contato}.", "",
        f"Seguem, assinados digitalmente, os documentos de Segurança e Saúde no Trabalho da empresa {c['empresa']}:",
        *[f"- {a['tipo']} ({NOME_DOC.get(a['tipo'], '')}): válido até {br(a['vencimento'])}" for a in anexos], "",
        *([f"Enviamos cópia para a contabilidade ({nome_cont}), para os registros do eSocial (S-2240) "
           "e o arquivo da empresa.", ""] if cc else []),
        "Guarde os arquivos: o PGR e o PCMSO precisam ficar à disposição dos trabalhadores e da fiscalização.", "",
        f"Dúvidas pelo WhatsApp: {link_wa}", "", nota,
    ])
    return {"to": to, "cc": cc, "assunto": assunto, "html": corpo, "texto": texto, "anexos": anexos,
            "idempotency_key": f"entrega-sst/{c['id']}/{'-'.join(tipos)}/"
                               f"{anexos[0]['vencimento'].isoformat()}/{parte}"}


def enviar(m, remetente, cliente_id):
    corpo = {
        "from": remetente, "to": [m["to"]], "subject": m["assunto"],
        "html": m["html"], "text": m["texto"], "category": "transactional",
        "reply_to": [remetente], "reference": f"entrega-sst-{cliente_id}",
        "tags": [{"name": "tipo", "value": "entrega_documentos"}],
        "metadata": {"documentos": [a["tipo"] for a in m["anexos"]],
                     "vencimento": m["anexos"][0]["vencimento"].isoformat()},
        "track_opens": False, "track_clicks": False,
        "attachments": [{"filename": a["nome"], "content_type": "application/pdf",
                         "content": base64.b64encode(a["arquivo"].read_bytes()).decode()}
                        for a in m["anexos"]],
    }
    if m["cc"]:
        corpo["cc"] = [m["cc"]]
    req = urllib.request.Request(API, data=json.dumps(corpo).encode(), method="POST", headers={
        "Content-Type": "application/json", "Idempotency-Key": m["idempotency_key"],
        # A chave real é posta pelo proxy da sessão (credencial salva para este host).
        "Authorization": "Bearer " + os.environ.get("BIRD_API_KEY", "bk_eu1_injetada_pelo_proxy"),
    })
    cafile = os.environ.get("SSL_CERT_FILE") or os.environ.get("REQUESTS_CA_BUNDLE")
    ctx = ssl.create_default_context(cafile=cafile) if cafile else ssl.create_default_context()
    with urllib.request.urlopen(req, context=ctx, timeout=60) as r:
        return json.loads(r.read() or b"{}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("entrega")
    ap.add_argument("--enviar", action="store_true", help="envia de verdade (sem isso, só prévia)")
    ap.add_argument("--previa-html", help="pasta para gravar o HTML dos e-mails")
    a = ap.parse_args()
    dados = json.loads(Path(a.entrega).read_text(encoding="utf-8"))
    r = preparar(dados)

    print(f"{r['empresa']} (id {r['cliente_id']})")
    for p in r["problemas"]:
        print("  ATENÇÃO:", p)
    for m in r["emails"]:
        mb = sum(x["tamanho"] for x in m["anexos"]) / 1048576
        print(f"  E-MAIL para {m['to']}{' cc ' + m['cc'] if m['cc'] else ''}: {m['assunto']}")
        print(f"    anexos ({mb:.1f} MB): " + "; ".join(x["nome"] for x in m["anexos"]))
        if a.previa_html:
            Path(a.previa_html).mkdir(parents=True, exist_ok=True)
            Path(a.previa_html, f"entrega_{r['cliente_id']}_{m['idempotency_key'][-1]}.html").write_text(
                m["html"], encoding="utf-8")
    for w in r["whatsapp"]:
        print(f"  WHATSAPP ({w['para']}) {w['to']}: {json.dumps(w['parameters'], ensure_ascii=False)}")
    if not r["emails"]:
        print("  Nenhum e-mail a enviar.")

    if a.enviar:
        remetente = dados.get("remetente") or REMETENTE_PADRAO
        if not remetente:
            sys.exit("Defina o remetente (campo 'remetente' ou NOVATERRA_REMETENTE).")
        for m in r["emails"]:
            res = enviar(m, remetente, r["cliente_id"])
            print("  enviado:", res.get("id"), res.get("status", ""))
    print(json.dumps({"whatsapp": r["whatsapp"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
