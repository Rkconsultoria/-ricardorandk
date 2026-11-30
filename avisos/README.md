# Avisos de SST e entrega de documentos (WhatsApp e e-mail)

Duas rotinas para a carteira da NOVATERRA:

1. **Avisos de vencimento**: avisa o contato do cliente, cadastrado no eSST, sobre o que vai vencer ou já venceu: laudos e programas, treinamentos, exames (ASO), plano de ação e procurações.
2. **Entrega de documentos prontos**: quando o documento é assinado e arquivado no eSST, envia o PDF ao cliente com cópia para a contabilidade, e avisa pelo WhatsApp.

> **Este repositório é público.** Lista de clientes, telefones, e-mails, PDFs e
> relatórios de envio nunca entram aqui. Ficam só na sessão (scratchpad) e no Bird.

## Caminho escolhido

- **Envio: Bird**, WhatsApp oficial da Meta e e-mail no domínio `novaterraseg.com.br`, workspace "Novaterra medicina e seguranca do trabalho", região eu1.
- **Dados: eSST**, a fonte da carteira, dos vencimentos e dos PDFs assinados.

Motivos:
- WhatsApp pela API oficial não corre risco de bloqueio do número. Disparo por WhatsApp Web ou QR code costuma ser bloqueado pela Meta.
- O Bird dá comprovante de entrega e leitura por mensagem, guarda quem pediu SAIR e permite juntar tudo num envio só por cliente.
- O e-mail sai com o domínio da NOVATERRA autenticado (DKIM e DMARC), e as respostas caem na caixa da Hostinger.

## Situação da configuração

| Item | Situação |
|---|---|
| WhatsApp Business "Operacional NovaTerra" (43) 99987-6962 no Bird (`+554399876962`, WABA 1801573967911524) | **conectado** em 29/11/2026 (coexistência, o app continua funcionando) |
| Modelos de WhatsApp `aviso_vencimento_sst` e `documentos_prontos_sst` (utility, pt-BR) | **aprovados pela Meta** em 29/11/2026, prontos para envio |
| Domínio `novaterraseg.com.br` no Bird (`dom_01m8m68etee72vygp9dxzf7nz2`) | **verificado** em 29/11/2026 (DKIM, `send` e `_dmarc`). Primeiro e-mail de teste enviado para adm@ em 29/11/2026. Não publicar os MX do Bird (tirariam o e-mail da Hostinger) nem o CNAME `links` (rastreio desligado) |
| Remetente e resposta dos e-mails | `NovaTerra <adm@novaterraseg.com.br>` (caixa da Hostinger; as respostas caem nela) |
| Saldo da carteira do Bird (WhatsApp é pago por mensagem) | **pendente**: recarregar em Billing; sem saldo o WhatsApp é recusado (erro E07001) |
| Chave de API do Bird para o `entrega.py` (anexos) | **pendente**: salvar como credencial da sessão para `eu1.platform.bird.com` |
| E-mail da contabilidade de cada cliente | **pendente**: cadastrar no eSST ou informar |
| Acesso ao eSST | **pendente**: Remote Control do app Claude no computador, ou planilha exportada |

## 1. Avisos de vencimento (`fila.py` + `email_aviso.py`)

### Regras

| Categoria | Começa a avisar | Depois de vencer |
|---|---|---|
| Laudos e programas (PGR/PGRTR, PCMSO, LTCAT, LTI, LTP, PCA) | 60, 30 e 7 dias antes e no dia | 1 por semana nas 3 primeiras semanas, depois 1 a cada 30 dias |
| Treinamentos (NR-35, NR-10, NR-33, CIPA etc.) | 60, 30 e 7 dias antes e no dia | igual |
| Procurações (eSocial/e-CAC etc.) | 60, 30 e 7 dias antes e no dia | igual |
| Exames (ASO periódico) | 30 e 7 dias antes e no dia | igual |
| Plano de ação (prazo da ação) | 30 e 7 dias antes e no dia | igual ("atrasada") |

- **PGR (ou PGRTR), PCMSO e LTCAT vencem sempre na mesma data** (regra da casa). Saem numa linha só ("PGR, PCMSO e LTCAT vencem em…"). Se o eSST tiver datas diferentes, vale a mais próxima e o cliente entra no corrigir cadastro.
- Uma mensagem por cliente, com tudo junto, separado por categoria. Só dispara se algum item entrou num marco ainda não avisado.
- Treinamento e exame: as pessoas da mesma turma ou da mesma data aparecem juntas.
- Validade usada só quando o eSST não traz o vencimento: documentos 12 meses (regra da casa); NR-10 e NR-35, 24 meses; NR-33, 12 meses; demais, 12 meses. O vencimento informado pelo eSST sempre prevalece.
- Rodada: segunda-feira de manhã. No primeiro disparo, a lista é conferida antes de sair.

### Conferência do contato

- WhatsApp só para **celular**: +55, DDD e 9 dígitos começando com 9, com DDD da mesma UF do cliente.
- Telefone fixo, sem o 9, incompleto ou com DDD de outro estado: não sai WhatsApp e o cliente entra no **corrigir cadastro**. Se tiver e-mail válido, o e-mail sai.

### Formato de `clientes.json`

```json
[{
  "id": "idempregador do eSST",
  "empresa": "RAZÃO SOCIAL",
  "contato": "Nome do contato",
  "telefone": "(43) 99999-0000",
  "email": "contato@cliente.com.br",
  "uf": "PR",
  "itens": [
    {"categoria": "documento",   "tipo": "PGR",   "emissao": "2025-12-20"},
    {"categoria": "documento",   "tipo": "PCMSO", "emissao": "2025-12-20"},
    {"categoria": "documento",   "tipo": "LTCAT", "emissao": "2025-12-20"},
    {"categoria": "treinamento", "descricao": "NR-35 Trabalho em Altura", "pessoa": "João", "realizacao": "2025-01-10"},
    {"categoria": "exame",       "descricao": "ASO periódico", "pessoa": "Ana", "vencimento": "2026-12-05"},
    {"categoria": "acao",        "descricao": "Instalar guarda-corpo no mezanino", "vencimento": "2026-12-10"},
    {"categoria": "procuracao",  "descricao": "Procuração eletrônica eSocial (e-CAC)", "vencimento": "2027-01-15"}
  ]
}]
```

Cada item aceita `vencimento`, ou `emissao`/`realizacao` com `validade_meses` opcional.

`enviados.json` tem uma linha por marco já avisado (vem do Bird: `reference = aviso-sst-{id}`, `metadata.marcos`):
`{"cliente_id": "...", "categoria": "documento", "descricao": "PGR", "pessoa": "", "vencimento": "2026-12-20", "marco": "antes-30"}`

```bash
python3 avisos/fila.py --clientes clientes.json --enviados enviados.json > fila.json
python3 avisos/email_aviso.py fila.json previa/      # prévias HTML dos e-mails
```

### Envio de cada aviso

**WhatsApp sem custo (manual):** `python3 avisos/links_whatsapp.py fila.json avisos.html` gera uma página com um botão por cliente. Cada botão abre o WhatsApp Web ou o app na conversa do cliente, com a mensagem pronta; a pessoa confere e aperta Enviar. Mensagem enviada à mão pelo WhatsApp Business não tem custo. **Não** automatizar o WhatsApp Web (robô, extensão ou biblioteca não oficial): viola os termos do WhatsApp e o número pode ser bloqueado.

**WhatsApp automático (pago, cerca de US$ 0,012 por mensagem):**

- **WhatsApp**: `whatsapp_send`, `from` +554399876962, modelo `aviso_vencimento_sst` em pt-BR, parâmetros `contato`, `empresa` e `pendencias` (= campo `resumo`), com `reference`, `metadata.marcos` e `tags.tipo = aviso_vencimento`.
- **E-mail**: `email_send`, categoria `transactional`, remetente e `reply_to` `NovaTerra <adm@novaterraseg.com.br>`, assunto, HTML e texto de `email_aviso.py`, com o mesmo `reference`, `metadata` e `tags`.
- Quem responder **SAIR** vai para a lista de bloqueio do Bird (`whatsapp_suppressions_add` / `email_suppressions_add`).

## 2. Entrega de documentos prontos (`entrega.py`)

Depois do "Gerar e Arquivar" no eSST, baixar os PDFs assinados (`/eSST/documentacoes/view/{id}`) para o scratchpad e montar `entrega.json`:

```json
{
  "cliente": {
    "id": "...", "empresa": "RAZÃO SOCIAL", "contato": "Nome", "telefone": "(43) 99999-0000",
    "email": "contato@cliente.com.br", "uf": "PR",
    "contabilidade": {"nome": "Escritório X", "contato": "Paulo", "email": "paulo@escritorio.com.br",
                      "telefone": "(43) 99999-2222", "uf": "PR"}
  },
  "documentos": [
    {"tipo": "PGR",   "arquivo": "/caminho/PGR.pdf",   "vencimento": "2027-12-01"},
    {"tipo": "PCMSO", "arquivo": "/caminho/PCMSO.pdf", "vencimento": "2027-12-01"},
    {"tipo": "LTCAT", "arquivo": "/caminho/LTCAT.pdf", "vencimento": "2027-12-01"}
  ],
  "remetente": "NovaTerra <adm@novaterraseg.com.br>"
}
```

```bash
python3 avisos/entrega.py entrega.json --previa-html previa/   # confere destinatários, anexos e tamanho
python3 avisos/entrega.py entrega.json --enviar                # envia o e-mail com os PDFs
```

- **E-mail**: para o contato do cliente, com cópia para a contabilidade, com os PDFs anexados (nome do arquivo: `PGR - EMPRESA - validade MM-AAAA.pdf`). Acima de 14 MB em anexos, divide em partes.
- **WhatsApp**: modelo `documentos_prontos_sst` para o cliente e, se tiver celular, para a contabilidade. **O PDF não vai pelo WhatsApp**: a API só envia arquivo a partir de link público, e laudo tem dado de trabalhador (LGPD). A mensagem avisa que os PDFs foram para o e-mail.
- O envio com anexo vai pela API REST do Bird (`POST https://eu1.platform.bird.com/v1/email/messages`), porque o PDF não cabe numa chamada de ferramenta. A chave fica salva como credencial da sessão e o proxy a injeta, sem aparecer no código.
- O que falta (e-mail ou telefone da contabilidade, PDF ausente ou inválido) sai como ATENÇÃO na prévia.

## Modelos de WhatsApp (categoria utility, pt-BR)

### `aviso_vencimento_sst`
- **Cabeçalho**: Aviso de vencimento – SST
- **Corpo**:
  > Olá, {{contato}}. Aqui é a NOVATERRA Segurança e Medicina do Trabalho.
  >
  > Pendências de SST da empresa {{empresa}}:
  > {{pendencias}}
  >
  > Para manter a empresa em dia com as NRs e o eSocial, precisamos agendar. Toque em "Agendar" ou responda esta mensagem.
- **Rodapé**: Responda SAIR para não receber estes avisos.
- **Botões** (resposta rápida): Agendar · Falar com a equipe
- Exemplo para a Meta: `pendencias` = "Laudos e programas: PGR, PCMSO e LTCAT – vencem em 20/12/2026 (20 dias). Treinamentos: NR-35 Trabalho em Altura (João Pereira) – vence em 10/01/2027 (41 dias)."

### `documentos_prontos_sst`
- **Corpo**:
  > Olá, {{contato}}. Aqui é a NOVATERRA Segurança e Medicina do Trabalho.
  >
  > Os documentos de SST da empresa {{empresa}} estão prontos e assinados: {{documentos}}.
  >
  > Enviamos os PDFs para {{email}}. Qualquer dúvida, responda esta mensagem.
- **Rodapé**: NOVATERRA · Cuidando de pessoas. Protegendo futuros.
- **Botões** (resposta rápida): Recebi · Tenho uma dúvida

Parâmetro de modelo não aceita quebra de linha, por isso as listas vão numa linha só.

## Custo (tabela pública do Bird, nov/2026)

- WhatsApp utility para o Brasil: cerca de US$ 0,012 por mensagem (Bird US$ 0,005 + Meta US$ 0,0068). Se a Meta reclassificar o modelo como marketing: cerca de US$ 0,068.
- E-mail: plano gratuito do Bird com 1.000 e-mails por mês e no máximo 50 por dia. Se a carteira passar disso, o plano Startup custa US$ 15 por mês.

## Decisões de 30/11/2026

- **Avisos de vencimento por e-mail ficam com os alertas automáticos do próprio eSST** (ligados em 286 das 385 empresas ativas). A rotina daqui cuida do **WhatsApp** e da **cópia para a contabilidade**, para o cliente não receber aviso duplicado.
- **Computador principal: iMac de RICARDO.** Relatórios e cópias de segurança ficam em `~/NovaTerra/` no computador principal, nunca neste repositório público.
- **Celular sem o 9** (formato antigo): a rotina acrescenta o 9. **Telefone fixo** é tentado no WhatsApp (pode ser WhatsApp Business) e confirmado no primeiro envio.
- Levantamento de 30/11/2026 no eSST (Cadastros > Empregadores, só ativas): 385 empresas; 234 prontas para envio; 151 a cobrar, sendo 148 sem contabilidade cadastrada e 19 sem WhatsApp do responsável; 166 celulares sem o 9 a corrigir no cadastro.
- Fonte dos contatos no eSST: `/eSST/empregadores/json` (lista) e `/eSST/empregadores/edit/{id}` (ficha: `telefone`, `email`, `contatos[]`, `contabilidades[]`, `whatsappFinanceiro`, campos `alerta*`/`email*`).
