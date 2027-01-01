# Produção mensal automática dos reels (NovaTerra Orienta)

Regra do Ricardo (26/12/2026): **quando faltarem 2 vídeos para acabar a lista, o Claude produz e programa mais um mês de vídeos diários, e assim sempre.** Sem pedir aprovação: ele autorizou publicar e programar sem confirmação.

Quem faz: a sessão publicadora (`session_01GWjQvHFPXdnUHkNREMCuZW`), na rodada agendada em que o vídeo do dia já estiver no ar.

## 1. Quando produzir

1. A lista é `instagram/hospedagem_renovacao.json` na branch `claude/adoring-davinci-om31s7`.
2. Conte os itens com `data` **depois de hoje** (fuso America/Sao_Paulo).
3. Se forem 2 ou menos, e o post de hoje já estiver no ar, produza o próximo ciclo:
   - **30 dias** a partir do dia seguinte ao último item;
   - numeração continuando do último `ep`, sem pular.
4. Se outra rodada já começou o ciclo (veja o último commit da branch ou um item novo no arquivo), não comece de novo.

## 2. Horário de cada dia (rodízio)

- `slots = ["18:47", "11:47", "13:47"]`
- `horario = slots[(data - 2026-12-26).days % 3]`

**Revisão dos horários antes de cada ciclo:**
1. Puxe o alcance dos posts dos últimos 30 dias pelo Windsor.ai (connector `instagram`). Use `get_fields` para achar o campo de alcance de mídia.
2. Agrupe os posts pelo horário de publicação.
3. Tire um horário do rodízio só se valerem as duas condições:
   - ele tem pelo menos 5 posts;
   - o alcance médio dele é 30% ou mais abaixo da média dos outros.
4. Anote a mudança no README, na seção "Série Renovação 2027". Nunca use 12h a 13h: foi o pior horário em dezembro de 2026.

**Horário real em cada rede (estudo de 01/01/2027):**
- Instagram: o Buffer publica 17 minutos antes do `horario` (11:30, 13:30, 18:30). A publicadora só entra se o Buffer falhar. Quando era ela que postava, o vídeo entrava de 13 a 59 minutos depois do horário (o das 11h47 caía às 12h20, a pior faixa).
- Facebook: no `horario` da lista.
- TikTok: sempre às 19:47, qualquer que seja o `horario`. No Brasil, 53% dos acessos ao TikTok são entre 18h e meia-noite, e o pico de atividade é às 20h.
- YouTube Shorts: no `horario` da lista, arredondado de 15 em 15 minutos.
- Na revisão dos horários, agrupe pelo horário em que o post entrou no ar (`timestamp`), não pelo `horario` da lista.

## 3. Conteúdo

**Objetivo:** captar empresas novas. Cada vídeo mostra um risco ou uma obrigação de SST e termina pedindo contato.

**Tom agressivo, pedido pelo Ricardo:**
- O gancho cutuca a dor do dono da empresa: fiscalização, processo trabalhista, contrato perdido, funcionário sem exame, concorrente na frente.
- Urgência do momento: prazo, mês, safra, data comemorativa.
- Chamada direta: "Comenta PALAVRA que a gente ..."

**Proibido:**
- Valor de multa.
- Terrorismo, como morte ou tragédia para assustar.
- Prometer o que a equipe não entrega:
  - "laudo sem visita";
  - "zerar insalubridade";
  - prazo de entrega;
  - preço;
  - oferta do tipo "receba em 24 h", que o Ricardo ainda não aprovou.
- Item de norma citado sem ser exatamente o que a norma diz. Na dúvida, fale de forma geral, sem número de item.
- Dados de cliente.

**Sem repetição:** leia `palavra`, `gancho` e `titulo_lista` dos últimos 60 episódios em `calendario.json` e `calendario_arquivo_dez2026.json`. Não repita tema nem palavra, a menos que o ângulo seja claramente outro.

**Fatos conferidos que podem ser usados:**
- **PGR (NR-1):**
  - inventário e plano de ação revistos no máximo a cada 2 anos (3 anos com certificação), ou antes, quando houver mudança ou acidente;
  - riscos psicossociais no PGR desde maio de 2026.
- **MEI e empresas pequenas (NR-1 1.8):**
  - MEI está dispensado;
  - ME e EPP de grau de risco 1 ou 2, sem exposição a agente físico, químico ou biológico, podem usar declaração no lugar do PGR.
- **Exames (NR-7):**
  - exame admissional antes de começar a trabalhar;
  - exame de retorno só depois de afastamento de 30 dias ou mais por doença ou acidente (férias não contam);
  - relatório analítico anual do PCMSO;
  - exame demissional até 10 dias depois do fim do contrato. Ele é dispensado se o último exame ocupacional foi feito há menos de 135 dias (grau de risco 1 e 2) ou de 90 dias (grau de risco 3 e 4).
- **eSocial:**
  - S-2220 e S-2240 até o dia 15 do mês seguinte;
  - CAT (S-2210) até o 1º dia útil depois do acidente; em caso de morte, imediatamente.
- **LTCAT:** assinado por engenheiro de segurança ou médico do trabalho. É a base do PPP.
- **Insalubridade (CLT art. 195):** depende de perícia ou laudo.
- **Motocicleta (CLT art. 193 §4º):** atividade em motocicleta é perigosa. Há exceções, como uso eventual: não generalize.
- **NR-35:** treinamento periódico a cada 2 anos.
- **Assédio (Lei 14.457/2022):** prevenção ao assédio entrou na CIPA, que passou a se chamar Comissão Interna de Prevenção de Acidentes e de Assédio.
- **Terceirizada (Lei 6.019/1974 art. 5º-A §3º):** a contratante responde pelas condições de segurança, higiene e salubridade quando o trabalho é feito nas dependências dela.
- **Rural (NR-31):** exige PGRTR.
- **Calor:**
  - NR-15 Anexo 3 trata do calor (IBUTG);
  - NR-31 garante água, abrigo e pausas no trabalho rural.
- **Teletrabalho (CLT art. 75-E):** o empregador instrui o empregado sobre precauções. NR-17 trata da ergonomia.

**Ideias por mês** (escolha 30 temas, misturando com os de sempre):

| Mês | Temas |
|---|---|
| Fevereiro | Carnaval e atestado; retorno ao trabalho; safra de soja (máquinas, NR-12 e NR-31); calor; prazo do dia 15 |
| Março | Mulheres no trabalho; gestante e função de risco; CIPA |
| Abril | Abril Verde; 28/04, dia em memória das vítimas de acidentes de trabalho |
| Maio | 1º de maio; aniversário dos riscos psicossociais no PGR |
| Junho e julho | Frio; férias; safra de milho |
| Setembro | Setembro Amarelo e saúde mental |
| Outubro | Outubro Rosa |
| Novembro | Novembro Azul; SIPAT |
| Dezembro | Férias coletivas; renovação de janeiro |

**Primeiro ciclo (09/01 a 07/02/2027), ganchos já propostos ao Ricardo:**

| Data | Palavra | Gancho |
|---|---|---|
| 09/01 | FISCAL | Fiscal bateu na porta. O que você mostra em 5 minutos? |
| 10/01 | GAVETA | PGR de gaveta não protege ninguém. Nem você. |
| 11/01 | PPP | O PPP errado de hoje vira processo amanhã. |
| 12/01 | ASO | Contratou sem exame admissional? Você assumiu um risco que não era seu. |
| 13/01 | CONTRATO | Vai fechar com empresa grande? Ela vai pedir o seu inventário de riscos. |
| 14/01 | DEMISSAO | Demitiu e não fez o exame demissional? Esse erro fica registrado. |
| 15/01 | PRAZO | Hoje é dia 15. Os ASOs de dezembro já foram pro eSocial? |
| 16/01 | CAT | Aconteceu um acidente. O prazo da CAT já começou a correr. |
| 17/01 | LAUDO | Insalubridade sem laudo é chute. E chute custa caro. |
| 18/01 | ALTURA | Subiu sem NR-35 em dia? Quem responde é a empresa. |
| 19/01 | ASSEDIO | Assédio virou assunto da CIPA e do PGR. Sua empresa já se mexeu? |
| 20/01 | CALOR | Calor de janeiro: trabalho a céu aberto tem regra, não é só água. |
| 21/01 | REAL | PGR pronto de internet: o barato que sai caro. |
| 22/01 | ADICIONAL | Paga insalubridade sem precisar? Ou deixa de pagar quem precisa? |
| 23/01 | MOTO | Funcionário de moto no trabalho? A CLT fala em periculosidade. |
| 24/01 | SINAIS | 5 sinais de que a segurança do trabalho da sua empresa foi abandonada. |
| 25/01 | RUIDO | Máquina barulhenta e nenhuma audiometria? A conta chega depois. |
| 26/01 | PRIMEIRO | Contratou o primeiro funcionário? A segurança do trabalho começa no primeiro dia. |
| 27/01 | HOMEOFFICE | Home office não é terra sem lei. |
| 28/01 | TERCEIRO | Contratou terceirizada? A responsabilidade também é sua. |
| 29/01 | AGORA | Seu concorrente já renovou os documentos. E você? |
| 30/01 | ATRASO | Fevereiro chegando e a SST da sua empresa ainda está em dezembro. |
| 31/01 | DIAGNOSTICO | Janeiro acabou. Sua empresa começou 2027 regular ou no improviso? |

De 01 a 07/02, escolha 7 temas de fevereiro.

## 4. Formato de cada episódio (`calendario.json`)

Siga exatamente o formato dos Ep. 51 a 64 (exemplo: Ep. 61). Campos:

| Campo | Conteúdo |
|---|---|
| `data`, `ep` | Data e número do episódio |
| `serie` | "Renovação 2027"; para outro ano, troque o ano |
| `norma` | Selo curto, ex.: "NR-7 · PCMSO" |
| `palavra` | Em maiúsculas, sem acento nem espaço |
| `status` | "pendente" |
| `emoji` | Um emoji |
| `gancho` | Até cerca de 70 caracteres, com 1 ou 2 trechos entre `*asteriscos*` |
| `subgancho` | Frase de apoio |
| `titulo_lista` | Título da lista |
| `itens` | 4 itens de até cerca de 45 caracteres, com `*destaque*` |
| `alerta` | O ponto crítico |
| `intro` | 2 a 3 frases que explicam a regra, para a legenda |
| `pergunta` | Pergunta final da legenda |
| `roteiro` | 7 falas: gancho, item 1 a item 4, alerta e CTA "Comenta PALAVRA que a gente ...". Escreva a palavra como se fala, ex.: "Comenta eSocial" |
| `hashtags` | 8, todas com #, começando por "#NovaTerraOrienta" e "#NovaTerra" e terminando com "#Rolandia" |

O bordão final, a chamada da legenda com o WhatsApp, o "Episódio N" e o aviso de voz de IA entram sozinhos pelo `viral.py`.

## 5. Gerar

```bash
pip install -q kokoro-onnx soundfile pillow numpy   # ffmpeg já vem no sistema
mkdir -p ~/kokoro && cd ~/kokoro
curl -sLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx
curl -sLO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
cd <repo>/instagram
export KOKORO_DIR=~/kokoro
python3 voz_kokoro.py AAAA-MM-DD     # voz: vozes/AAAA-MM-DD_epNN.wav/.json
python3 viral.py --data AAAA-MM-DD   # vídeo e legenda: videos_voz/AAAA-MM-DD_epNN.mp4/.txt
```

**Conferir cada vídeo antes de hospedar:**
- [ ] 1080x1920, h264, áudio aac, entre 20 e 35 s (`ffprobe`);
- [ ] a legenda `.txt` tem "Episódio N" e "Narração com voz gerada por IA";
- [ ] num quadro da cena da lista e num da cena do alerta (`ffmpeg -ss`), o texto cabe na tela.

## 6. Hospedar (Bird)

1. Leia `bird://procedures/assets.uploads.upload`.
2. `assets_uploads_create`, PUT do arquivo no link assinado (com os cabeçalhos que o resultado pedir) e `assets_uploads_complete`. Nome do arquivo: `novaterra_orienta_AAAA-MM-DD_epNN_renovacao.mp4`.
3. O link público fica em `https://eu1.assets.birdusercontent.com/3vat73sq7w42xzrj2mvzhpcpps/<asset>/<nome>.mp4`.
4. Confira com `curl -sI`: tem que voltar HTTP 200 e `video/mp4`. Não mostre o link assinado na resposta.

**Sem o Bird:**
1. Grave o mp4 em `instagram/videos_auto/` com `git add -f`.
2. Use `https://cdn.jsdelivr.net/gh/Rkconsultoria/-ricardorandk@claude/adoring-davinci-om31s7/instagram/videos_auto/<arquivo>.mp4`.
3. Confira com HEAD: 200 e `video/mp4`.

## 7. Programar e registrar

1. Acrescente cada dia em `hospedagem_renovacao.json`, no mesmo formato dos itens que já estão lá: `data`, `ep`, `horario`, `palavra`, `tema` (o gancho sem asteriscos), `url` e `legenda` (conteúdo exato do `.txt`).
2. Acrescente os episódios em `calendario.json`.
3. Commit (sem mp4, exceto no caso sem o Bird) e push em `claude/adoring-davinci-om31s7`, que é a branch de onde a rotina lê a lista.
4. Confira se o arquivo novo está na branch: `git show origin/claude/adoring-davinci-om31s7:instagram/hospedagem_renovacao.json`.
5. Responda ao Ricardo em uma linha:
   - "Próximo mês programado: Ep. X a Y (DD/MM a DD/MM)";
   - os 3 ganchos mais fortes;
   - se algum horário mudou.

**Se algo falhar:** relate o erro exato e tente de novo na próxima rodada. A lista ainda tem 2 dias de folga.
