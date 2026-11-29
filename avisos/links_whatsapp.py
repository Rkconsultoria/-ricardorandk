#!/usr/bin/env python3
"""Gera uma página com um botão por cliente para enviar o aviso pelo WhatsApp sem custo.

Cada botão abre o WhatsApp (Web ou app) já na conversa do cliente, com a mensagem
pronta. A pessoa confere e aperta Enviar. Mensagem enviada à mão pelo WhatsApp
Business não tem custo; o envio automático pela API custa cerca de US$ 0,012.

Uso:  python3 avisos/links_whatsapp.py fila.json saida.html

A página tem dado de cliente: abrir só no computador da NOVATERRA, nunca publicar
nem gravar neste repositório público.
"""
import html
import json
import sys
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent))
from email_aviso import C, _detalhe  # noqa: E402
from datetime import date  # noqa: E402


def mensagem(a):
    linhas, cat = [], None
    for l in a["linhas"]:
        if l["categoria"] != cat:
            cat = l["categoria"]
            linhas += ["", f"*{l['titulo_categoria']}*"]
        det = _detalhe(l)
        linhas.append(f"• {l['item']}{f' ({det})' if det else ''}: {l['situacao']}")
    return "\n".join([
        f"Olá, {a['contato']}. Aqui é a NOVATERRA Segurança e Medicina do Trabalho.", "",
        f"Pendências de SST da empresa *{a['empresa']}*:", *linhas, "",
        "Para manter a empresa em dia com as NRs e o eSocial, precisamos agendar. "
        "Responda esta mensagem para combinarmos.", "",
        "_Responda SAIR para não receber estes avisos._",
    ])


def pagina(fila):
    e = html.escape
    hoje = date.fromisoformat(fila['hoje']).strftime('%d/%m/%Y')
    itens = []
    for a in fila["avisos"]:
        if not a.get("whatsapp"):
            continue
        num = a["whatsapp"].lstrip("+")
        link = f"https://api.whatsapp.com/send?phone={num}&text={quote(mensagem(a))}"
        resumo = "<br>".join(e(f"{l['item']}: {l['situacao']}") for l in a["linhas"])
        itens.append(f"""
  <li class="item" data-id="{e(a['cliente_id'])}">
    <div class="info"><strong>{e(a['empresa'])}</strong>
      <span class="contato">{e(a['contato'])} · {e(a['whatsapp'])}</span>
      <span class="resumo">{resumo}</span></div>
    <a class="btn" href="{e(link)}" target="_blank" rel="noopener">Enviar no WhatsApp</a>
  </li>""")
    sem = [a for a in fila["avisos"] if not a.get("whatsapp")]
    sem_html = "".join(f"<li>{e(a['empresa'])}</li>" for a in sem)
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Avisos WhatsApp – {hoje}</title>
<style>
 :root {{ --escuro:{C['escuro']}; --verde:{C['verde']}; --creme:{C['creme']}; --texto:{C['texto']}; --cinza:{C['cinza']}; --linha:{C['linha']}; }}
 body {{ margin:0; background:var(--creme); color:var(--texto); font-family:Montserrat,Segoe UI,Arial,sans-serif; }}
 header {{ background:var(--escuro); color:#fff; padding:18px 16px; }}
 header h1 {{ margin:0; font-size:20px; }} header p {{ margin:4px 0 0; color:#BFD6D8; font-size:13px; }}
 main {{ max-width:760px; margin:0 auto; padding:16px; }}
 ul {{ list-style:none; padding:0; margin:0; }}
 .item {{ background:#fff; border-radius:12px; padding:14px 16px; margin-bottom:10px; display:flex; gap:12px; align-items:center; justify-content:space-between; flex-wrap:wrap; }}
 .info {{ display:flex; flex-direction:column; gap:3px; min-width:0; flex:1 1 320px; }}
 .contato {{ color:var(--cinza); font-size:13px; }} .resumo {{ font-size:13px; }}
 .btn {{ background:var(--verde); color:#fff; text-decoration:none; font-weight:700; padding:10px 16px; border-radius:22px; white-space:nowrap; }}
 .item.feito {{ opacity:.55; }} .item.feito .btn {{ background:var(--cinza); }}
 .item.feito .btn::after {{ content:" ✓"; }}
 .aviso {{ font-size:13px; color:var(--cinza); margin:14px 0; }}
</style></head>
<body>
<header><h1>Avisos de vencimento – WhatsApp</h1>
<p>Rodada de {hoje} · {len(itens)} cliente(s). Clique, confira a mensagem e aperte Enviar.</p></header>
<main>
<ul>{''.join(itens) or '<li class="item">Nenhum aviso por WhatsApp nesta rodada.</li>'}</ul>
{f'<p class="aviso">Sem celular válido (vão só por e-mail): </p><ul class="aviso">{sem_html}</ul>' if sem else ''}
<p class="aviso">Esta página tem dados de clientes. Não encaminhe nem publique.</p>
</main>
<script>
 document.querySelectorAll('.item .btn').forEach(function(b){{
   b.addEventListener('click', function(){{ b.closest('.item').classList.add('feito'); }});
 }});
</script>
</body></html>"""


if __name__ == "__main__":
    fila = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    Path(sys.argv[2]).write_text(pagina(fila), encoding="utf-8")
    print("ok:", sys.argv[2])
