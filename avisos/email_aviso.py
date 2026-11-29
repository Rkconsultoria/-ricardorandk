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

WHATSAPP_NOVATERRA = "5543999876962"   # número conectado no Bird ("Operacional NovaTerra", +554399876962)
WHATSAPP_EXIBIDO = "(43) 99987-6962"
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


def botao_whatsapp(link, rotulo):
    e = html.escape
    return f"""
    <tr><td align="center" style="padding:8px 28px 6px;">
      <a href="{e(link)}" style="display:inline-block;background:{C['verde']};color:#FFFFFF;text-decoration:none;font-weight:700;font-size:15px;padding:14px 28px;border-radius:28px;">{e(rotulo)}</a>
    </td></tr>
    <tr><td align="center" style="padding:6px 28px 26px;color:{C['cinza']};font-size:13px;">ou responda este e-mail que a nossa equipe retorna.</td></tr>"""


def pagina(assunto, miolo, nota):
    """Moldura NovaTerra (cabeçalho, rodapé e nota final) em volta das linhas `miolo`."""
    e = html.escape
    return f"""<!doctype html>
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
    <tr><td style="height:4px;background:{C['amarelo']};font-size:0;line-height:0;">&nbsp;</td></tr>{miolo}
    <tr><td style="background:{C['escuro']};padding:18px 28px;color:#BFD6D8;font-size:12px;line-height:1.6;">
      <strong style="color:#FFFFFF;">NOVATERRA Segurança e Medicina do Trabalho</strong><br>
      {ENDERECO}<br>WhatsApp {WHATSAPP_EXIBIDO} · <a href="https://www.{SITE}" style="color:#BFD6D8;">{SITE}</a><br>
      <span style="color:{C['amarelo']};">{SLOGAN}</span>
    </td></tr>
  </table>
  <div style="max-width:600px;color:{C['cinza']};font-size:11px;line-height:1.5;padding:14px 8px 0;">{e(nota)}</div>
</td></tr></table>
</body></html>"""


def _lista(itens):
    return itens[0] if len(itens) == 1 else ", ".join(itens[:-1]) + " e " + itens[-1]


def _selo(l):
    acao = l["categoria"] == "acao"
    if l["dias"] < 0:
        return C["vermelho"], "#FFFFFF", "ATRASADA" if acao else "VENCIDO"
    if l["dias"] <= 30:
        return C["amarelo"], C["escuro"], "PRAZO PRÓXIMO" if acao else "VENCE EM BREVE"
    return C["claro"], "#FFFFFF", "NO PRAZO" if acao else "A VENCER"


def _detalhe(l):
    if l["pessoas"]:
        p = l["pessoas"]
        return _lista(p if len(p) <= 8 else p[:8] + [f"mais {len(p) - 8}"])
    if l["categoria"] == "documento" and l["item"] in NOME_DOC:
        return NOME_DOC[l["item"]]
    if l["categoria"] == "documento" and " e " in l["item"]:
        return "Emitidos juntos, vencem na mesma data"
    return ""


def montar_email(a):
    linhas_aviso = a["linhas"]
    vencido = any(l["dias"] < 0 for l in linhas_aviso)
    if {l["categoria"] for l in linhas_aviso} == {"documento"}:
        assunto = (f"{'Documento vencido' if vencido else 'Aviso de vencimento'}: "
                   f"{_lista([l['item'] for l in linhas_aviso])} – {a['empresa']}")
    else:
        assunto = (f"{'Itens de SST vencidos' if vencido else 'Pendências de SST a vencer'}"
                   f" – {a['empresa']}")
    msg_wa = f"Olá! Quero agendar as pendências de SST da {a['empresa']}."
    link_wa = f"https://wa.me/{WHATSAPP_NOVATERRA}?text={quote(msg_wa)}"
    e = html.escape

    linhas = []
    cat_atual = None
    for l in linhas_aviso:
        if l["categoria"] != cat_atual:
            cat_atual = l["categoria"]
            linhas.append(f"""
        <tr><td style="padding:18px 0 2px;font-size:12px;font-weight:700;letter-spacing:.8px;color:{C['verde']};">{e(l['titulo_categoria'].upper())}</td></tr>""")
        fundo, cor, rotulo = _selo(l)
        det = _detalhe(l)
        linhas.append(f"""
        <tr>
          <td style="padding:10px 0 12px;border-bottom:1px solid {C['linha']};">
            <span style="font-size:16px;font-weight:700;color:{C['texto']};">{e(l['item'])}</span>&nbsp;
            <span style="display:inline-block;vertical-align:2px;background:{fundo};color:{cor};font-size:11px;font-weight:700;letter-spacing:.5px;padding:3px 10px;border-radius:12px;">{rotulo}</span>
            {f'<div style="font-size:13px;color:{C["cinza"]};padding-top:3px;">{e(det)}</div>' if det else ''}
            <div style="font-size:14px;font-weight:600;color:{C['vermelho'] if l['dias'] < 0 else C['texto']};padding-top:5px;">{e(l['situacao'][0].upper() + l['situacao'][1:])}</div>
          </td>
        </tr>""")

    miolo = f"""
    <tr><td style="padding:28px 28px 8px;color:{C['texto']};font-size:15px;line-height:1.55;">
      <p style="margin:0 0 14px;">Olá, {e(a['contato'])}.</p>
      <p style="margin:0 0 6px;">Este é um aviso da NOVATERRA sobre as pendências de Segurança e Saúde no Trabalho da empresa <strong>{e(a['empresa'])}</strong>:</p>
    </td></tr>
    <tr><td style="padding:0 28px;">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0">{''.join(linhas)}
      </table>
    </td></tr>
    <tr><td style="padding:20px 28px 4px;color:{C['texto']};font-size:15px;line-height:1.55;">
      <p style="margin:0 0 14px;">Laudo, treinamento, exame ou ação fora do prazo deixa a empresa exposta a autuação na fiscalização do trabalho e com informações desatualizadas no eSocial. Vamos agendar?</p>
    </td></tr>
    {botao_whatsapp(link_wa, "Agendar pelo WhatsApp")}"""
    corpo = pagina(assunto, miolo, f"Você recebe este aviso porque a {a['empresa']} é cliente da "
                                   "NOVATERRA. Para não receber mais, responda com a palavra SAIR.")

    texto_linhas, cat_atual = [], None
    for l in linhas_aviso:
        if l["categoria"] != cat_atual:
            cat_atual = l["categoria"]
            texto_linhas += ["", l["titulo_categoria"].upper()]
        det = _detalhe(l)
        texto_linhas.append(f"- {l['item']}{f' ({det})' if det else ''}: {l['situacao']}")
    texto = "\n".join([
        f"Olá, {a['contato']}.", "",
        f"Este é um aviso da NOVATERRA sobre as pendências de Segurança e Saúde no Trabalho da empresa {a['empresa']}:",
        *texto_linhas, "",
        "Laudo, treinamento, exame ou ação fora do prazo deixa a empresa exposta a autuação na "
        "fiscalização do trabalho e com informações desatualizadas no eSocial. Vamos agendar?", "",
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
