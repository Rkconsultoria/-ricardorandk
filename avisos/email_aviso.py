#!/usr/bin/env python3
"""Gera assunto, HTML e texto do e-mail de aviso a partir de um item de `fila.py`.

Uso como módulo:  from email_aviso import montar_email; montar_email(aviso)
Uso para prévia:  python3 avisos/email_aviso.py fila.json saida_dir/
"""
import html
import json
import sys
from pathlib import Path
from urllib.parse import quote

WHATSAPP_NOVATERRA = "5543984776628"           # WhatsApp Business Operacional NovaTerra
WHATSAPP_EXIBIDO = "(43) 98477-6628"
ENDERECO = "R. Santos Dumont, 690 – Centro – Rolândia/PR"
SITE = "novaterraseg.com.br"
SLOGAN = "Cuidando de pessoas. Protegendo futuros."

NOME_DOC = {
    "PGR": "Programa de Gerenciamento de Riscos (NR‑1)",
    "PGRTR": "Programa de Gerenciamento de Riscos no Trabalho Rural (NR‑31)",
    "PGRCC": "PGR da Construção Civil (NR‑18)",
    "PGRMIN": "PGR da Mineração (NR‑22)",
    "PCMSO": "Programa de Controle Médico de Saúde Ocupacional (NR‑7)",
    "LTCAT": "Laudo Técnico das Condições Ambientais do Trabalho",
    "LTI": "Laudo Técnico de Insalubridade (NR‑15)",
    "LTP": "Laudo Técnico de Periculosidade (NR‑16)",
    "PCA": "Programa de Conservação Auditiva",
}

C = {"escuro": "#012630", "verde": "#098F85", "claro": "#04A191",
     "amarelo": "#F0A733", "creme": "#FBF4E6", "texto": "#1F2D33",
     "cinza": "#5B6B70", "linha": "#E3E8E9", "vermelho": "#B83227"}


def _lista(itens):
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def _selo(d):
    if d["dias"] < 0:
        return C["vermelho"], "#FFFFFF", "VENCIDO"
    if d["dias"] <= 30:
        return C["amarelo"], C["escuro"], "VENCE EM BREVE"
    return C["claro"], "#FFFFFF", "A VENCER"


def montar_email(a):
    tipos = [d["tipo"] for d in a["documentos"]]
    vencido = any(d["dias"] < 0 for d in a["documentos"])
    assunto = (f"{'Documento vencido' if vencido else 'Aviso de vencimento'}: "
               f"{_lista(tipos)} – {a['empresa']}")
    msg_wa = f"Olá! Quero agendar a revisão do {_lista(tipos)} da {a['empresa']}."
    link_wa = f"https://wa.me/{WHATSAPP_NOVATERRA}?text={quote(msg_wa)}"
    e = html.escape

    linhas = []
    for d in a["documentos"]:
        fundo, cor, rotulo = _selo(d)
        linhas.append(f"""
        <tr>
          <td style="padding:14px 0;border-bottom:1px solid {C['linha']};">
            <span style="font-size:17px;font-weight:700;color:{C['texto']};">{e(d['tipo'])}</span>&nbsp;
            <span style="display:inline-block;vertical-align:2px;background:{fundo};color:{cor};font-size:11px;font-weight:700;letter-spacing:.5px;padding:3px 10px;border-radius:12px;">{rotulo}</span>
            <div style="font-size:13px;color:{C['cinza']};padding-top:3px;">{e(NOME_DOC.get(d['tipo'], ''))}</div>
            <div style="font-size:14px;font-weight:600;color:{C['vermelho'] if d['dias'] < 0 else C['texto']};padding-top:5px;">{e(d['situacao']).capitalize()}</div>
          </td>
        </tr>""")

    corpo = f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{e(assunto)}</title></head>
<body style="margin:0;padding:0;background:{C['creme']};font-family:Montserrat,Segoe UI,Arial,sans-serif;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{C['creme']};padding:24px 12px;">
<tr><td align="center">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:600px;background:#FFFFFF;border-radius:14px;overflow:hidden;">
    <tr><td style="background:{C['escuro']};padding:22px 28px;">
      <div style="font-size:26px;font-weight:800;color:#FFFFFF;letter-spacing:-.5px;">Nova<span style="color:{C['claro']};">Terra</span></div>
      <div style="font-size:12px;color:#BFD6D8;padding-top:2px;letter-spacing:.4px;">SEGURANÇA E MEDICINA DO TRABALHO</div>
    </td></tr>
    <tr><td style="height:4px;background:{C['amarelo']};font-size:0;line-height:0;">&nbsp;</td></tr>
    <tr><td style="padding:28px 28px 8px;color:{C['texto']};font-size:15px;line-height:1.55;">
      <p style="margin:0 0 14px;">Olá, {e(a['contato'])}.</p>
      <p style="margin:0 0 6px;">Este é um aviso da NOVATERRA sobre os documentos de Segurança e Saúde no Trabalho da empresa <strong>{e(a['empresa'])}</strong>:</p>
    </td></tr>
    <tr><td style="padding:0 28px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0">{''.join(linhas)}
      </table>
    </td></tr>
    <tr><td style="padding:20px 28px 4px;color:{C['texto']};font-size:15px;line-height:1.55;">
      <p style="margin:0 0 14px;">Documento fora da validade deixa a empresa exposta a autuação na fiscalização do trabalho e com informações desatualizadas no eSocial (S‑2240). Vamos agendar a revisão?</p>
    </td></tr>
    <tr><td align="center" style="padding:8px 28px 6px;">
      <a href="{e(link_wa)}" style="display:inline-block;background:{C['verde']};color:#FFFFFF;text-decoration:none;font-weight:700;font-size:15px;padding:14px 28px;border-radius:28px;">Agendar pelo WhatsApp</a>
    </td></tr>
    <tr><td align="center" style="padding:6px 28px 26px;color:{C['cinza']};font-size:13px;">ou responda este e-mail que a nossa equipe retorna.</td></tr>
    <tr><td style="background:{C['escuro']};padding:18px 28px;color:#BFD6D8;font-size:12px;line-height:1.6;">
      <strong style="color:#FFFFFF;">NOVATERRA Segurança e Medicina do Trabalho</strong><br>
      {ENDERECO}<br>WhatsApp {WHATSAPP_EXIBIDO} · <a href="https://www.{SITE}" style="color:#BFD6D8;">{SITE}</a><br>
      <span style="color:{C['amarelo']};">{SLOGAN}</span>
    </td></tr>
  </table>
  <div style="max-width:600px;color:{C['cinza']};font-size:11px;line-height:1.5;padding:14px 8px 0;">
    Você recebe este aviso porque a {e(a['empresa'])} é cliente da NOVATERRA. Para não receber mais, responda com a palavra SAIR.
  </div>
</td></tr></table>
</body></html>"""

    texto = "\n".join([
        f"Olá, {a['contato']}.", "",
        f"Este é um aviso da NOVATERRA sobre os documentos de Segurança e Saúde no Trabalho da empresa {a['empresa']}:", "",
        *[f"- {d['tipo']} ({NOME_DOC.get(d['tipo'], '')}): {d['situacao']}" for d in a["documentos"]], "",
        "Documento fora da validade deixa a empresa exposta a autuação na fiscalização do trabalho "
        "e com informações desatualizadas no eSocial (S‑2240). Vamos agendar a revisão?", "",
        f"Agende pelo WhatsApp: {link_wa}", "ou responda este e-mail que a nossa equipe retorna.", "",
        "NOVATERRA Segurança e Medicina do Trabalho", ENDERECO, f"WhatsApp {WHATSAPP_EXIBIDO} · {SITE}", SLOGAN, "",
        f"Você recebe este aviso porque a {a['empresa']} é cliente da NOVATERRA. "
        "Para não receber mais, responda com a palavra SAIR.",
    ])
    return {"assunto": assunto, "html": corpo, "texto": texto}


if __name__ == "__main__":
    fila = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    saida = Path(sys.argv[2])
    saida.mkdir(parents=True, exist_ok=True)
    for a in fila["avisos"]:
        if a.get("email"):
            m = montar_email(a)
            (saida / f"aviso_{a['cliente_id']}.html").write_text(m["html"], encoding="utf-8")
            print(a["cliente_id"], "|", m["assunto"])
