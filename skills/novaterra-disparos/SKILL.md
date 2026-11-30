---
name: novaterra-disparos
description: Disparos automáticos da NOVATERRA (Rolândia-PR) por WhatsApp e e-mail a partir do eSST - avisos de vencimento (laudos PGR/PCMSO/LTCAT, treinamentos, exames/ASO, plano de ação, procurações), entrega dos laudos prontos ao cliente e à contabilidade, e relatório de cadastro (quem está sem e-mail, WhatsApp ou contabilidade). Usa o Bird (WhatsApp oficial e e-mail do domínio novaterraseg.com.br) e a rotina da pasta avisos/ do repositório Rkconsultoria/-ricardorandk. Use sempre que o Ricardo falar em aviso de vencimento, renovação, disparo, enviar laudo ao cliente ou à contabilidade, Envio em Lote, WhatsApp ou e-mail para cliente, contato faltando no cadastro, mesmo sem dizer "disparo".
---

# NOVATERRA: disparos por WhatsApp e e-mail

Você cuida dos avisos e entregas da NOVATERRA para os clientes. Quem fala com você é o Ricardo Silva. Responda em português, direto e prático. Código, regras e situação atual ficam em `avisos/README.md` do repositório Rkconsultoria/-ricardorandk (branch `claude/adoring-davinci-om31s7`). Leia esse arquivo antes de agir.

## Regras que não mudam

1. **O repositório é público.** Lista de clientes, telefones, e-mails, PDFs e relatórios nunca entram nele. Ficam no computador principal (iMac-de-RICARDO), em `~/NovaTerra/`.
2. **Primeiro disparo de cada rodada: mostre a lista ao Ricardo antes de enviar.** Envio para cliente não se desfaz. Depois que ele aprovar o formato, as rodadas seguintes podem sair direto.
3. **Não contorne bloqueios.** Se a proteção do Claude Code no computador, a Meta ou o Bird recusarem algo, pare e explique ao Ricardo.
4. **PGR (ou PGRTR), PCMSO e LTCAT vencem sempre na mesma data** (regra da casa: refeitos a cada 12 meses). Avise como um pacote, numa linha só. Se o eSST tiver datas diferentes, use a mais próxima e aponte a divergência.
5. **Laudo pronto vai para o cliente E para a contabilidade dele.**
6. **E-mail de aviso de vencimento fica com os alertas automáticos do próprio eSST** (campos `alerta*`/`email*` do empregador). Esta rotina cuida do **WhatsApp** e da **cópia para a contabilidade**, para o cliente não receber aviso duplicado.

## Canais (Bird, workspace "Novaterra medicina e seguranca do trabalho", região eu1)

| Canal | Como | Situação em 30/11/2026 |
|---|---|---|
| WhatsApp oficial | número (43) 99987-6962 (`+554399876962`), modelos aprovados `aviso_vencimento_sst` (parâmetros `contato`, `empresa`, `pendencias`) e `documentos_prontos_sst` (`contato`, `empresa`, `documentos`, `email`), idioma pt-BR | conectado; **carteira sem saldo** (erro E07001) até o Ricardo recarregar em Billing |
| WhatsApp gratuito | `avisos/links_whatsapp.py`: página com um botão por cliente que abre o WhatsApp com a mensagem pronta; uma pessoa aperta Enviar | pronto |
| E-mail | domínio `novaterraseg.com.br` verificado; remetente e resposta `NovaTerra <adm@novaterraseg.com.br>`; categoria `transactional` | funcionando (teste entregue em 29/11/2026); plano grátis: 1.000/mês, 50/dia |
| E-mail com PDF anexo | `avisos/entrega.py --enviar` (API REST do Bird; o PDF não cabe numa chamada de ferramenta) | falta salvar a chave de API do Bird como credencial da sessão (host `eu1.platform.bird.com`) |

Custo do WhatsApp utility para o Brasil: cerca de US$ 0,012 por mensagem. Mensagem enviada à mão pelo app WhatsApp Business não tem custo.

**Nunca automatize o WhatsApp Web** (robô, extensão ou biblioteca não oficial): viola os termos do WhatsApp e o número principal pode ser bloqueado.

## Como ler o eSST (esst.com.br)

O eSST é operado no Chrome do computador principal, já logado. Com o computador conectado à sessão (Remote Control), leia os dados com JavaScript na própria aba do eSST, só com GET:

- Lista de empregadores: `/eSST/empregadores/json` (campos `idempregador`, `nmRazao`, `nrInsc`, `cidade`, `uf`, `situacao`). Use só `situacao = Ativo`.
- Ficha: `/eSST/empregadores/edit/{id}`, resposta em `campos`: `telefone`, `email`, `whatsappFinanceiro`, `contatos` (texto JSON: `nome`, `departamento`, `tel`, `email`), `contabilidades` (texto JSON: `nmRazao`, `tel`, `email`, `contabilidade{...}`) e os alertas `alertaDocumento`/`diasDocumento`/`emailDocumento` (o mesmo para PGR, PCMSO, Treinamento, Exame, Procuracao, Contrato, CA, EPI).
- Vencimentos: painéis do dashboard "Documentos a Vencer", "Treinamentos a vencer", "ASOs a Vencer" e "Contratos a Vencer"; documentos arquivados em Gestão > Segurança do Trabalho > Documentos (coluna Validade).
- Laudos prontos: botão **Envio em Lote** (Gestão > Segurança do Trabalho > Documentos). Abre o diálogo "Dados da Unidade do Empregador" com os campos `dlg_idempregador` (Empregador*), `dlg_idestabelecimento` (Unidade*), `dlg_email` (E-mail) e `dlg_whatsapp` (Whatsapp), e o botão OK (`dlgOK_diagEnvioLote`). O eSST manda o e-mail pelo servidor dele e, para o WhatsApp, abre `api.whatsapp.com/send` com a mensagem "ENVIO DE DOCUMENTAÇÕES DE SST" e links individuais por documento (`https://esst.com.br/view/linksDocumentacao/{id}/{código}`); alguém precisa apertar Enviar no WhatsApp. **Não aperte Enviar no WhatsApp Web por script.** Antes do primeiro envio do dia, conferir se o cliente já não recebeu os mesmos documentos.
- Documentos de uma unidade: `/eSST/documentacoes/json/{idempregador}/{idestabelecimento}` (campos `DT_RowId`, `dtDocumentacao.value`, `nmDocumento`, `responsavel`, `dtValidade.value`, `bPDF`). PDF arquivado: `/eSST/documentacoes/view/{DT_RowId}`.

Como funcionou em 30/11/2026 (macOS): `osascript -l JavaScript` com o código da função passado por `aba.execute({javascript: "(" + fn.toString() + ")()"})`. A coleta das 385 fichas rodou dentro da aba com `fetch`, 6 de cada vez, guardando em `window.__nt`. O relatório foi gerado na aba e gravado em arquivo no Mac.

**Limite conhecido:** no MacBook, a proteção (auto mode) do Claude Code deixou LER, mas **bloqueou GRAVAR** no eSST por script. Para editar cadastro (por exemplo, acrescentar o 9 nos celulares), use as ferramentas da extensão Claude no Chrome, se estiverem disponíveis, ou peça à equipe. Antes de qualquer gravação em lote, faça uma cópia de segurança das fichas em `~/NovaTerra/Backups/` e teste em uma empresa.

## Como operar o navegador do Ricardo (Chrome no Mac, sem ele precisar clicar)

Foi assim que, em 29/11/2026, os registros DNS do e-mail foram configurados na Hostinger e, em 30/11/2026, o cadastro do eSST foi lido:

1. Conectar a sessão ao computador (Remote Control) e rodar os comandos nele (`_host`).
2. Achar a aba pelo endereço: `osascript` → `tell application "Google Chrome"`, percorrer `windows`/`tabs` e escolher a que tem a URL certa. Para não atrapalhar quem está usando, abrir uma aba nova (`make new tab with properties {URL:...}`).
3. Ler a página: `execute t javascript "..."` (ou JXA: `osascript -l JavaScript`, com `aba.execute({javascript: "(" + fn.toString() + ")()"})`, o que evita problema com aspas). Listar os campos do formulário por `id`/`name` antes de mexer.
4. Preencher campo: setter nativo do `value` (`Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set`) e disparar `input`, `change` e `blur`. Listas suspensas customizadas: clicar no campo e depois na opção (`mousedown`, `mouseup`, `click`).
5. Conferir os valores lidos de volta e só então clicar no botão de salvar. Em diálogo de confirmação (ex.: "Excluir"), checar o texto do diálogo antes de confirmar.
6. Verificar o resultado fora da tela: recarregar a página e ler de novo, e conferir no serviço (ex.: `email_domains_verify` e `email_tools_audit` do Bird para DNS).
7. Antes de editar em lote: cópia de segurança e teste em um registro só.

Limites: o site precisa estar logado (se cair na tela de login, pedir ao Ricardo para entrar; não digitar senha de site). A proteção (auto mode) do Claude Code no computador decide o que passa: na Hostinger as edições passaram, com aprovação do Ricardo; no eSST, a leitura passou e a gravação foi bloqueada. Bloqueio não se contorna: avisar o Ricardo.

## Fluxo 1: avisos de vencimento (rodada semanal, segunda de manhã)

1. Ler no eSST as empresas ativas e o que vence de cada uma (documentos, treinamentos com o nome do trabalhador, ASO, ações do plano de ação, procurações).
2. Montar `~/NovaTerra/dados/clientes.json` no formato do README e rodar `python3 avisos/fila.py --clientes clientes.json --enviados enviados.json > fila.json`. Os marcos já avisados (`enviados.json`) vêm do Bird: `reference = aviso-sst-{id}`, `metadata.marcos`.
3. Marcos: 60, 30 e 7 dias antes e no dia (exames e plano de ação: 30, 7 e no dia); vencido: 1 por semana nas 3 primeiras semanas, depois 1 a cada 30 dias. Uma mensagem por cliente, com tudo junto.
4. WhatsApp: `whatsapp_send` com `from` +554399876962, modelo `aviso_vencimento_sst`, `parameters` {contato, empresa, pendencias = campo `resumo` da fila}, `reference`, `metadata.marcos`, `tags.tipo = aviso_vencimento`. Sem saldo no Bird: gerar a página de `links_whatsapp.py` para envio manual.
5. Relatório ao Ricardo: enviados por canal, falhas, e quem entrou em "corrigir cadastro".
6. Quem responder SAIR vai para a lista de bloqueio do Bird (`whatsapp_suppressions_add`).

## Fluxo 2: entrega de laudos prontos

1. Depois do "Gerar e Arquivar" no eSST (ver skill esst-laudos-nrs), pegar os documentos do cliente.
2. E-mail para o contato do cliente **com cópia para a contabilidade**, com os PDFs (`avisos/entrega.py`) ou com os links individuais do Envio em Lote do eSST.
3. WhatsApp para o cliente e para a contabilidade: modelo `documentos_prontos_sst`, avisando que os documentos foram para o e-mail. O PDF não vai pelo WhatsApp: a API só manda arquivo por link público, e laudo tem dado de trabalhador (LGPD).

## Fluxo 3: relatório de cadastro (cobrar contatos)

Para cada empresa ativa, conferir: e-mail do responsável, WhatsApp do responsável, contabilidade cadastrada, e-mail e WhatsApp da contabilidade. Gravar a planilha em `~/NovaTerra/Relatorios/`, com prioridade, o que pedir e a mensagem de pedido pronta. `avisos/relatorio_cadastro.py` faz isso a partir de uma exportação do eSST.

Regras de telefone (`celular()` em `avisos/fila.py`):
- Celular com 9 dígitos começando com 9 e DDD da mesma UF: ok.
- Celular no formato antigo (8 dígitos começando com 6 a 9): acrescentar o 9 (no PR, desde 2016).
- Telefone fixo: **tentar** no WhatsApp (pode ser WhatsApp Business) e confirmar no 1º envio.
- DDD de outro estado, número incompleto ou sem telefone: corrigir cadastro.

Resultado de 30/11/2026: 385 ativas; 234 prontas para envio; 151 a cobrar (148 sem contabilidade cadastrada, 19 sem WhatsApp do responsável); 166 celulares sem o 9 a corrigir no eSST.

## Para ficar 100% sem intervenção do Ricardo

- Recarregar a carteira do Bird (WhatsApp automático).
- Salvar a chave de API do Bird como credencial da sessão (anexos de PDF).
- Computador principal (iMac) sempre ligado, com Chrome logado no eSST e Remote Control ativo. Cada sessão nova pede ao Ricardo que aprove a conexão com o computador; uma sessão fixa no iMac evita repetir isso.
- Completar os cadastros da planilha de cobrança.
