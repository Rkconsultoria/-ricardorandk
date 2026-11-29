# Avisos de vencimento de documentos de SST (WhatsApp e e-mail)

Avisa o contato salvo no cadastro do cliente, no eSST, quando um documento
(PGR, PGRTR, PCMSO, LTCAT, LTI, LTP, PCA) vai vencer ou já venceu.
Os dois canais saem pelo **Bird** (workspace "Novaterra medicina e seguranca do trabalho").

> **Este repositório é público.** Lista de clientes, telefones, e-mails e
> relatórios de envio nunca entram aqui. Ficam só na sessão (scratchpad) e no Bird.

## Situação da configuração

| Item | Situação |
|---|---|
| WhatsApp Business "Operacional NovaTerra" +55 43 98477-6628 no Bird | **pendente**: conectar no painel do Bird (coexistência, o app continua funcionando) |
| Modelo de WhatsApp `aviso_vencimento_sst` (utility, pt-BR) | depende do número conectado, depois vai para aprovação da Meta |
| Domínio de e-mail `novaterraseg.com.br` no Bird (`dom_01m8m68etee72vygp9dxzf7nz2`) | cadastrado em 29/11/2026; **pendente**: publicar DKIM, `send` (CNAME) e `_dmarc` no DNS da Hostinger. Não publicar os MX do Bird (tirariam o e-mail da Hostinger) nem o CNAME `links` (rastreio desligado) |
| Remetente e resposta dos e-mails | **pendente**: definir a caixa da Hostinger (ex.: contato@novaterraseg.com.br) |
| Acesso ao eSST | **pendente**: Remote Control do app Claude no computador, ou planilha exportada |

## Quando avisa

| Situação do documento | Aviso |
|---|---|
| Faltam 60, 30 ou 7 dias, ou vence hoje | 1 aviso em cada marco |
| Vencido há até 3 semanas | 1 aviso por semana |
| Vencido há mais tempo | 1 aviso a cada 30 dias enquanto estiver pendente |

- Uma mensagem por cliente, com todos os documentos pendentes juntos. Só dispara se pelo menos um documento entrou num marco que ainda não foi avisado.
- Validade padrão de 12 meses (regra da casa para PGR e PGRTR; anual para os demais). Dá para mudar por documento com `validade_meses`.
- Rodada sugerida: segunda-feira de manhã. No primeiro disparo, a lista passa por conferência antes de sair.

## Conferência do contato antes de enviar

- WhatsApp só para **celular**: +55, DDD e 9 dígitos começando com 9, com DDD da mesma UF do cliente.
- Telefone fixo, sem o 9, incompleto ou com DDD de outro estado: o aviso não sai por WhatsApp e o cliente entra na lista **corrigir cadastro**. Se tiver e-mail válido, o e-mail sai.
- Cliente sem nenhum canal válido: só entra no corrigir cadastro.

## Arquivos

| Arquivo | Para que serve |
|---|---|
| `fila.py` | Lê a carteira e os avisos já enviados e monta a fila da rodada e a lista de corrigir cadastro |
| `email_aviso.py` | Gera assunto, HTML e texto do e-mail (identidade NovaTerra) a partir de cada item da fila |

```bash
python3 avisos/fila.py --clientes clientes.json --enviados enviados.json --hoje 2026-12-07 > fila.json
python3 avisos/email_aviso.py fila.json previa/      # prévias HTML dos e-mails
```

### Formato de `clientes.json` (montado a partir do eSST)

```json
[{
  "id": "idempregador do eSST",
  "empresa": "RAZÃO SOCIAL",
  "contato": "Nome do contato",
  "telefone": "(43) 99999-0000",
  "email": "contato@cliente.com.br",
  "uf": "PR",
  "documentos": [
    {"tipo": "PGR", "emissao": "2025-12-20"},
    {"tipo": "PCMSO", "vencimento": "2026-12-31"},
    {"tipo": "LTCAT", "emissao": "2026-01-10", "validade_meses": 12}
  ]
}]
```

`enviados.json` tem uma linha por marco já avisado:
`{"cliente_id": "...", "tipo": "PGR", "vencimento": "2026-12-20", "marco": "antes-30"}`.
Ele é montado a partir do Bird: cada envio leva `reference = aviso-sst-{id}` e,
em `metadata.marcos`, a lista de marcos daquele aviso.

## Envio (cada rodada)

1. Ler a carteira no eSST: empregadores ativos, contato, telefone, e-mail, UF e documentos arquivados em Gestão > Segurança do Trabalho > Documentos. Gravar `clientes.json` no scratchpad.
2. Ler no Bird os avisos já enviados (`whatsapp_list` e `email_list` com `reference` aviso-sst-*) e gravar `enviados.json`.
3. Rodar `fila.py`.
4. Para cada aviso:
   - **WhatsApp**: `whatsapp_send` com `from` +5543984776628, modelo `aviso_vencimento_sst` em pt-BR, parâmetros `contato`, `empresa` e `documentos` (= campo `resumo`), mais `reference`, `metadata.marcos` e `tags.tipo = aviso_vencimento`.
   - **E-mail**: `email_send`, categoria `transactional`, remetente e `reply_to` na caixa da Hostinger em `novaterraseg.com.br`, assunto, HTML e texto vindos de `email_aviso.py`, e os mesmos `reference`, `metadata` e `tags`.
5. Relatório da rodada: quantos avisos saíram por canal, falhas de entrega e a lista corrigir cadastro.
6. Quem responder **SAIR** vai para a lista de bloqueio do Bird (`whatsapp_suppressions_add` / `email_suppressions_add`).

## Modelo de WhatsApp (`aviso_vencimento_sst`, categoria utility, pt-BR)

- **Cabeçalho**: Aviso de vencimento – SST
- **Corpo**:
  > Olá, {{contato}}. Aqui é a NOVATERRA Segurança e Medicina do Trabalho.
  >
  > Documentos de SST da empresa {{empresa}} que precisam de atenção:
  > {{documentos}}
  >
  > Para manter a empresa em dia com as NRs e o eSocial, precisamos agendar a revisão. Toque em "Agendar revisão" ou responda esta mensagem.
- **Rodapé**: Responda SAIR para não receber estes avisos.
- **Botões** (resposta rápida): Agendar revisão · Falar com a equipe
- Exemplo para a Meta: contato "Maria", empresa "EMPRESA EXEMPLO LTDA", documentos "PGR vence em 20/12/2026 (20 dias); PCMSO vencido desde 20/11/2026 (10 dias)".
- Parâmetro de modelo não aceita quebra de linha, por isso os documentos vão numa linha só, separados por ponto e vírgula.

## Custo (tabela pública do Bird, nov/2026)

- WhatsApp utility para o Brasil: cerca de US$ 0,012 por mensagem (Bird US$ 0,005 + Meta US$ 0,0068). Se a Meta reclassificar o modelo como marketing: cerca de US$ 0,068.
- E-mail: plano gratuito do Bird com 1.000 e-mails por mês e no máximo 50 por dia.
