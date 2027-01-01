# NOVATERRA Orienta: reels automáticos para o Instagram

Esta pasta gera e organiza os reels diários de **@novaterrasegoficial**.

| Arquivo | Para que serve |
|---|---|
| `calendario.json` | Um episódio por dia: tema, norma, roteiro das cenas, legenda e hashtags |
| `gerar_video.py` | Gera o vídeo (1080x1920, 30 fps, H.264/AAC 48 kHz) e a legenda `.txt` |
| `musica.py` | Trilha instrumental sintetizada, sem direitos autorais, diferente a cada episódio |
| `fontes/` | Montserrat (licença OFL, ver `fontes/OFL.txt`) |
| `videos/` | `AAAA-MM-DD_epNN.mp4` + `AAAA-MM-DD_epNN.txt` (legenda pronta) |

## Gerar

```bash
python3 instagram/gerar_video.py --data 2026-12-01          # vídeo + legenda
python3 instagram/gerar_video.py --data 2026-12-01 --previa # só PNG das 4 cenas
```

Requer Python 3 com Pillow e NumPy, e o `ffmpeg`.

## Estrutura de cada vídeo (cerca de 28 s)

1. **Gancho** (0 a 4 s): selo da norma, pergunta forte, com destaque em amarelo.
2. **Lista** (cerca de 13 s): 4 cartões que entram um a um.
3. **Atenção** (cerca de 5 s): cartão amarelo com o ponto crítico.
4. **Chamada** (cerca de 6 s): palavra-chave para o Direct, WhatsApp e assinatura.

Texto entre `*asteriscos*` no calendário aparece destacado.

## Publicação diária

O Instagram só publica a partir de um link público. Os vídeos ficam neste
repositório público e são publicados pelo conector **Windsor.ai**
(conta `instagram` 17841424719742983, ação `create_video_post`):

- `video_url`: `https://raw.githubusercontent.com/Rkconsultoria/-ricardorandk/claude/instagram-connector-9zpwgi/instagram/videos/<data>_ep<N>.mp4`
  (alternativa: `https://cdn.jsdelivr.net/gh/Rkconsultoria/-ricardorandk@claude/instagram-connector-9zpwgi/instagram/videos/<data>_ep<N>.mp4`)
- `caption`: conteúdo do `.txt` do mesmo dia
- `thumb_offset`: `2500` (capa com o gancho completo)
- `share_to_feed`: `true`

Antes de publicar, a rotina confere se o episódio do dia já foi postado
(procura "Episódio N" nas legendas dos últimos dias) para não duplicar.

## Versão com voz (viral)

- `voz_kokoro.py`: narra os roteiros com voz neural offline (Kokoro, voz `pm_alex`, licença Apache 2.0).
- `viral.py`: cenas sincronizadas pela fala, legenda palavra por palavra, zoom de impacto, chamada "Comente PALAVRA".
- **Todo vídeo termina com o bordão falado "NovaTerra: cuidando de pessoas, protegendo futuros."**,
  com logo, nome e slogan entrando junto (texto em `textos.py`). Pedido do Ricardo: obrigatório.
- A legenda leva "🎙️ Narração com voz gerada por IA." (regra da Meta para áudio sintético).
- **Marcar sempre @greicekellyzambrimda e @ricardosilvainspira.** Em foto e carrossel: `collaborators` (convite de colaboração).
  Em reel o conector não aceita colaboradores: vai em `user_tags`.

## Roteiros enviados pelo Ricardo (`"formato": "ricardo"`)

Usado nos Ep. 36 a 40 (PDF de 07/12/2026). No `calendario.json`:

- `roteiro`: o texto narrado **palavra por palavra**, uma fala por linha; a última é o CTA. O bordão entra depois.
- `texto_tela`: a frase exata que fica na tela durante o desenvolvimento (`|` só quebra a linha).
- `cenas`: cartões que entram quando a palavra `em` é falada no trecho `seg`.
  Tipos: `x` (erro), `check`, `pergunta`, `alerta` e `pilula`. Um `grupo` novo limpa os cartões anteriores.
- `cta`: linha1 + destaque + linha2 na tela; `legenda` e `emoji` vão para a legenda do post.
- `video_fundo` (opcional): janela com imagens reais. O Ep. 40 usa `marca/clinica_tour.mp4`, baixado do reel
  de 02/12 da própria conta (fora do git). O recorte tira a marca d'água e os letreiros do vídeo original.
- A legenda falada fica ligada até o fim, a voz é um pouco mais calma e a capa mostra o episódio e a norma.

## Regras de conteúdo

- Citar só o que a norma diz. Na dúvida, falar de forma geral, sem número de item.
- Legenda com até cerca de 1.000 caracteres e 8 hashtags, **todas com #**.
- Sem "Hashtags" ou "4. Hashtags" sobrando do modelo.
- Episódios em sequência, sem pular número.


## Série Renovação 2027 (desde 26/12/2026)

### Estudo de horários (01/01/2027)

O alcance da conta nos 30 dias até 01/01/2027, medido em 23 reels pelo Windsor.ai:

| Faixa (Brasília) | Reels | Alcance médio | Mediana |
|---|---|---|---|
| 10h a 12h | 1 | 72 | 72 |
| 12h a 13h | 9 | 54 | 47 |
| 13h a 15h | 8 | 69 | 72 |
| 15h a 18h | 3 | 72 | 76 |
| 18h em diante | 2 | 59 | 59 |

- Na análise de 26/12/2026 a faixa das 10h às 12h foi a melhor, com cerca de 119 de alcance, e a do meio-dia a pior.
- O mercado mostra o mesmo padrão. No Brasil, o acesso ao Instagram se concentra à noite, com 47% dos usuários entre 18h e meia-noite (Opinion Box 2026). A Comscore aponta 18h a 22h como o horário nobre.
- Para contas de empresas e de saúde, o engajamento fica no horário comercial, no fim da manhã e no começo da tarde, em dia útil (Hootsuite, Sprout Social e Buffer 2026).
- Decisão: o rodízio do Instagram fica em 11:30, 13:30 e 18:30 pelo Buffer, sem postar entre 12h e 13h. O TikTok passa a sair sempre às 19:47.
- Nova revisão no ciclo de fevereiro, quando cada faixa tiver pelo menos 5 reels.

Pedido do Ricardo: vídeos diários focados em renovação de laudos e exames de janeiro, para captar empresas novas.

- Episódios 51 a 64 (26/12 a 08/01) prontos, no formato viral com voz Kokoro. Os episódios 51 a 60 antigos, que nunca foram ao ar (a rotina antiga falhou de 22/12 em diante), estão em `calendario_arquivo_dez2026.json` e nas pastas `arquivo_dez2026/`.
- Vídeos hospedados no Bird (links públicos permanentes). Data, episódio, horário, URL e legenda de cada dia: `hospedagem_renovacao.json`.
- Horários em rodízio: 18h47, 11h47 e 13h47 (a partir de 26/12, nessa ordem). Nos últimos 30 dias, o meio-dia teve o pior alcance médio (cerca de 54 por post) e o início da tarde, o melhor dos horários usados com frequência (cerca de 93).
- Publicação: tarefa agendada `trig_016LnKhowRXAnKWmWnZ1JEcd` (roda às 11h47, 13h47 e 18h47 na sessão publicadora `session_01GWjQvHFPXdnUHkNREMCuZW`, que tem o conector Windsor.ai; lê a lista de `hospedagem_renovacao.json` na branch e publica só no horário do dia, com repescagem). Para incluir episódios novos basta acrescentá-los nesse arquivo e enviar para a branch.
- Produção automática: quando faltarem 2 vídeos, a sessão publicadora produz mais 30 dias seguindo `PRODUCAO_MENSAL.md` (regra do Ricardo de 26/12/2026). A conferência é a tarefa `trig_01EFd4cBXT3VxPqC2GNmZNpX`, todo dia às 20h23. A rotina antiga `trig_01QoyZgN6XvC5tHpZ9CLzqQa` foi desligada.
- Novos episódios: acrescentar no `calendario.json`, gerar com `voz_kokoro.py` e `viral.py` (modelos em `KOKORO_DIR`), hospedar no Bird, atualizar `hospedagem_renovacao.json` e a LISTA da tarefa agendada.
