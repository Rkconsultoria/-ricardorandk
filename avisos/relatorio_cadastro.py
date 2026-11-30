#!/usr/bin/env python3
"""Relatório de contatos faltando ou inválidos no cadastro de empregadores do eSST.

Lê a lista de empregadores exportada do eSST (CSV ou XLSX) e aponta, por empresa:
e-mail, telefone e WhatsApp do empregador, e telefone e e-mail da contabilidade.
Gera uma planilha para cobrar os dados das empresas, com a mensagem de pedido pronta.

Uso:  python3 avisos/relatorio_cadastro.py empregadores.xlsx relatorio.xlsx

Os nomes das colunas são reconhecidos por aproximação (Razão Social, CNPJ/CPF/CAEPF,
Cidade, UF, Telefone, Celular, E-mail, Contabilidade...). A planilha tem dado de
cliente: fica fora deste repositório público.
"""
import re
import sys
import unicodedata
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fila import EMAIL_RE, celular  # noqa: E402

UF_SIGLAS = set("AC AL AP AM BA CE DF ES GO MA MT MS MG PA PB PR PE PI RJ RN RS RO RR SC SP SE TO".split())


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def achar(colunas, *padroes, excluir=()):
    """Primeira coluna cujo nome normalizado contém um dos padrões (e nenhum excluído)."""
    for p in padroes:
        for c in colunas:
            n = norm(c)
            if p in n and not any(x in n for x in excluir):
                return c
    return None


def mapear(df):
    cols = list(df.columns)
    cont = ("contab", "contador", "escritorio")
    m = {
        "empresa": achar(cols, "razao social", "nome fantasia", "empregador", "nome", "empresa"),
        "documento": achar(cols, "cnpj", "cpf", "caepf", "inscricao", "documento"),
        "cidade": achar(cols, "cidade", "municipio"),
        "uf": achar(cols, "uf", "estado"),
        "contato": achar(cols, "responsavel", "contato", excluir=cont),
        "email": achar(cols, "e mail", "email", excluir=cont),
        "celular": achar(cols, "celular", "whatsapp", "whats", excluir=cont),
        "telefone": achar(cols, "telefone", "fone", excluir=cont + ("celular",)),
        "cont_nome": achar(cols, "contabilidade", "contador", "escritorio"),
        "cont_email": None, "cont_tel": None,
    }
    for c in cols:
        n = norm(c)
        if any(x in n for x in cont):
            if ("mail" in n) and not m["cont_email"]:
                m["cont_email"] = c
            elif any(x in n for x in ("fone", "telefone", "celular", "whats")) and not m["cont_tel"]:
                m["cont_tel"] = c
    if m["cont_nome"] in (m["cont_email"], m["cont_tel"]):
        m["cont_nome"] = None
    return m


def val(row, col):
    if not col:
        return ""
    v = row.get(col)
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return ""
    return str(v).strip()


def checar_email(v):
    if not v:
        return "falta"
    return "ok" if EMAIL_RE.match(v) else f"inválido ({v})"


def checar_whatsapp(numeros, uf):
    """Primeiro celular válido; senão um fixo (pode ter WhatsApp Business); senão o motivo."""
    motivos, fixo = [], None
    for n in numeros:
        if not n:
            continue
        for parte in re.split(r"[/;,]| e ", n):
            parte = parte.strip()
            if not parte:
                continue
            ok, motivo = celular(parte, uf)
            if ok and not motivo:
                return "ok", ok
            if ok and not fixo:
                fixo = ok
            elif not ok:
                motivos.append(motivo)
    if fixo:
        return "fixo: confirmar WhatsApp no 1º envio", fixo
    return (motivos[0] if motivos else "falta"), ""


def analisar(df):
    m = mapear(df)
    linhas = []
    for _, r in df.iterrows():
        empresa = val(r, m["empresa"])
        if not empresa:
            continue
        uf = val(r, m["uf"]).upper()
        uf = uf if uf in UF_SIGLAS else ""
        tel, cel = val(r, m["telefone"]), val(r, m["celular"])
        st_wa, wa = checar_whatsapp([cel, tel], uf)
        st_tel = "ok" if (tel or cel) else "falta"
        st_email = checar_email(val(r, m["email"]))
        cont_tel = val(r, m["cont_tel"])
        st_cont_wa, _ = checar_whatsapp([cont_tel], uf) if cont_tel else ("falta", "")
        st_cont_email = checar_email(val(r, m["cont_email"])) if m["cont_email"] else "sem campo no export"

        # Fixo conta como WhatsApp a confirmar (pode ser WhatsApp Business): não se cobra.
        wa_ok = st_wa == "ok" or st_wa.startswith("fixo")
        cont_wa_ok = st_cont_wa == "ok" or st_cont_wa.startswith("fixo")
        pedir = []
        if st_email != "ok":
            pedir.append("e-mail do responsável")
        if not wa_ok:
            pedir.append("celular com WhatsApp do responsável")
        if not cont_wa_ok and st_cont_email != "ok":
            pedir.append("telefone/WhatsApp e e-mail da contabilidade")
        elif not cont_wa_ok:
            pedir.append("celular com WhatsApp da contabilidade")
        elif st_cont_email not in ("ok", "sem campo no export"):
            pedir.append("e-mail da contabilidade")

        linhas.append({
            "Empresa": empresa, "CNPJ/CPF/CAEPF": val(r, m["documento"]),
            "Cidade/UF": " / ".join(x for x in (val(r, m["cidade"]), uf) if x),
            "Telefone cadastrado": " | ".join(x for x in (tel, cel) if x),
            "Telefone": st_tel, "WhatsApp": st_wa, "WhatsApp válido": wa,
            "E-mail": st_email, "Contabilidade": val(r, m["cont_nome"]),
            "Contab. WhatsApp": st_cont_wa, "Contab. e-mail": st_cont_email,
            "O que pedir": "; ".join(pedir) or "—",
            "Mensagem de pedido": mensagem_pedido(empresa, pedir) if pedir else "",
            "_completo": not pedir,
        })
    return linhas, m


def mensagem_pedido(empresa, pedir):
    return (f"Olá! Aqui é a NOVATERRA Segurança e Medicina do Trabalho. Para enviarmos automaticamente "
            f"os avisos de vencimento e os documentos de SST da {empresa}, precisamos atualizar o cadastro. "
            f"Pode nos passar: {', '.join(pedir)}? Obrigado!")


def gravar(linhas, saida):
    wb = Workbook()
    cab = [k for k in linhas[0] if not k.startswith("_")] if linhas else []
    verde, escuro = "098F85", "012630"
    for nome, filtro in (("Cobrar dados", lambda l: not l["_completo"]), ("Completos", lambda l: l["_completo"])):
        ws = wb.active if nome == "Cobrar dados" else wb.create_sheet(nome)
        ws.title = nome
        ws.append(cab)
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=escuro)
            c.alignment = Alignment(vertical="center", wrap_text=True)
        for l in filter(filtro, linhas):
            ws.append([l[k] for k in cab])
        for row in ws.iter_rows(min_row=2):
            for c in row:
                c.alignment = Alignment(vertical="top", wrap_text=True)
                if c.value == "ok":
                    c.font = Font(color=verde, bold=True)
                elif isinstance(c.value, str) and (c.value == "falta" or c.value.startswith(("inválido", "telefone", "celular", "DDD"))):
                    c.font = Font(color="B83227", bold=True)
        larg = {"Empresa": 38, "Mensagem de pedido": 70, "O que pedir": 40, "WhatsApp": 34, "Telefone cadastrado": 26}
        for i, k in enumerate(cab, 1):
            ws.column_dimensions[get_column_letter(i)].width = larg.get(k, 18)
        ws.freeze_panes = "B2"
        ws.auto_filter.ref = ws.dimensions
    wb.save(saida)


def main():
    ent, saida = Path(sys.argv[1]), Path(sys.argv[2])
    df = pd.read_csv(ent, sep=None, engine="python", dtype=str) if ent.suffix.lower() in (".csv", ".txt") \
        else pd.read_excel(ent, dtype=str)
    linhas, m = analisar(df)
    print("Colunas reconhecidas:", {k: v for k, v in m.items() if v})
    falt = [k for k in ("email", "celular", "telefone", "cont_tel", "cont_email") if not m[k]]
    if falt:
        print("ATENÇÃO: não achei coluna para", falt)
    gravar(linhas, saida)
    n_falta = sum(not l["_completo"] for l in linhas)
    print(f"{len(linhas)} empresas | completas: {len(linhas) - n_falta} | com dado faltando: {n_falta}")
    for campo in ("E-mail", "WhatsApp", "Contab. WhatsApp", "Contab. e-mail"):
        print(f"  {campo} sem ok: {sum(l[campo] != 'ok' for l in linhas)}")


if __name__ == "__main__":
    main()
