# TODO — versões futuras

Pendências do dashboard de Radioterapia (GHC), reunidas em 06/11/2026 a partir do `README.md`,
do `CLAUDE.md`, de `docs/plano-dashboard.md` e das conversas do projeto. Nada aqui está em andamento.

## 1. Assistente de IA local (chatbot de ajuda)

Objetivo: ajudar quem é novo na radioterapia ou está perdido no painel a entender os dados e a navegação,
sem enviar nada para fora do computador.

- **Ferramenta:** Ollama no Windows com modelo pequeno quantizado, bom em português
  (Qwen 2.5/3 de 3–4B ou Gemma 3 4B). Cerca de 4–6 GB de RAM e 2–3 GB de disco; só CPU gera
  ~5–15 palavras/s. Com GPU de 6–8 GB, modelos de 7–8B respondem melhor.
- **Privacidade:** tudo local (`localhost`). O modelo recebe só agregados e textos de ajuda,
  nunca linhas de pacientes.
- [ ] **Nível 1 — guia do painel (~2 dias, fazer primeiro).** Responder com base nos textos do "?"
  (`app/ajuda.py`), na aba Sobre, nas definições (ciclo, espera, atraso, tipo de fluxo) e nas metas.
  O corpus é pequeno, então não precisa de banco vetorial. Indicar a aba onde está a resposta.
  - [ ] Painel lateral (offcanvas) no Dash com histórico em `dcc.Store`; chamada ao Ollama em
    callback em segundo plano para não travar a tela.
  - [ ] Instrução de sistema: responder só com o contexto fornecido e dizer "não sei" quando faltar.
  - [ ] Aviso amigável quando o Ollama não estiver rodando; `Lançar Dashboard.bat` inicia o Ollama.
  - [ ] Modelo e endereço do Ollama em `config/settings.yaml`.
  - [ ] Testes com um conjunto fixo de perguntas e respostas esperadas.
- **Configuração-alvo (06/11):** modelos < 9B, pesos Q4_K_M, KV cache Q4 (ou K em q8_0 e V em q4_0
  no llama.cpp), contexto de 32k, raciocínio ("thinking") desligado e respostas em JSON validado por schema.
  - Escolha do Romulo (06/11): **LiquidAI LFM3-1.7B**, arquivo `LFM3-1.7B-QAD-Q4_0.gguf` (1,28 GB; português
    suportado; feito para tool calling e saída estruturada). Temperatura 0.1, top_k 50, repetition_penalty 1.1.
    Comparar com Qwen3.5-4B nas mesmas perguntas. Conferir a licença LFM Open License v1.0.
  - Rodar com `llama-server` (b11960 ou mais novo): `-c 32768 -fa on -ctk q8_0 -ctv q8_0 --json-schema ...`,
    ou importar o GGUF no Ollama via Modelfile. O "thinking" vem ligado: desligar e testar se obedece.
  - Ollama: `OLLAMA_FLASH_ATTENTION=1`, `OLLAMA_KV_CACHE_TYPE=q4_0`, `OLLAMA_CONTEXT_LENGTH=32768`;
    parâmetro `format` com o JSON Schema da resposta e `think: false`.
  - Prompt de sistema fixo no início para reaproveitar o cache; enviar só os trechos de ajuda relevantes.
- [ ] **Nível 2 — perguntas sobre os dados (+2–3 dias).** O modelo escolhe um indicador já registrado
  com `@indicator` e os filtros (ex.: "atraso médio de Urgência em agosto"); o Python calcula.
- [ ] **Nível 3 — perguntas por áudio (+2–3 dias).** Modelo avaliado: **LiquidAI LFM3-Omni-2B**
  (`Q4_K_M`, 1,1 GB, mais o `mmproj-LFM3-Omni-2B-Q8_0.gguf`). Ele aceita áudio de 16 kHz, faz ASR em
  português, tem tool calling e não usa thinking (`--reasoning off`, temperatura 0). Contexto de 32k.
  - Opção A (mais simples): usar só o Omni para áudio e texto. Opção B: o Omni transcreve e o LFM3-1.7B responde.
  - [ ] Botão de microfone no painel do chat: MediaRecorder em `assets/`, convertido para WAV 16 kHz mono no
    navegador e enviado ao callback. O microfone só funciona em `localhost`/`127.0.0.1` ou com HTTPS.
  - [ ] Não usar a Web Speech API do Chrome: ela envia o áudio para servidores do Google.
  - [ ] Não gravar o áudio em disco; mostrar a transcrição antes de responder, para o usuário corrigir.
  - [ ] Confirmar se o `llama-server` aceita `input_audio` na API; senão, usar `/v1/realtime` ou o `llama cli`.
  - [ ] Opcional: resposta falada (TTS em português) como recurso de acessibilidade.
- **Não fazer:** deixar o modelo gerar e executar código pandas livre (erros frequentes em modelos
  pequenos e risco de segurança).
- Alternativa sem IA, de esforço quase zero: aba ou seção "Como usar" com perguntas frequentes.

## 2. Dados que faltam

- [ ] Faltas (absenteísmo) no acelerador linear: sem fonte.
- [ ] CID por paciente: sem fonte.
- [ ] Exportação com as atividades de tomografia por sítio (ex.: "Tomografia Pelve") para estimar a
  ocupação do tomógrafo; hoje o proxy é `Importar TC e Fusao`.
- [ ] Ciclos que só têm a recepção (sem importação) aparecem como "Sem tipo": definir tratamento.

## 3. Metas a definir com a gestão

- [x] `metas.pct_no_prazo` (≥ 90%) e `metas.lead_time_mediana_dias` (abaixo de 10 dias) definidas em 06/11.
- [ ] Tolerâncias de cada meta no scorecard de KPIs.

## 4. Interface e acessibilidade

- [ ] Escolher a barra de filtros entre as 3 alternativas (A compacta, B lateral, C linha do tempo;
  capturas `filtros-alt-*.png`).
- [ ] Cores abaixo de 3:1 contra o branco (WCAG 1.4.11): Sem tipo 1,74, Retomografado 2,14,
  Prioridade 2,28, Dia `#04BABA` 2,40, Neutro 2,54. Eletivo e No prazo quase iguais (1,06:1).
- [ ] Decidir se o modo alto contraste deve ser o padrão na apresentação (banca).

## 5. Segmentações (pedido do Romulo em 27/11/2026)

Cada segmentação deve virar um filtro geral (barra de filtros das telas e menu lateral do clássico)
e, quando fizer sentido, uma quebra nos gráficos (cores ou pequenos múltiplos).

- [ ] **Segmentar pacientes por idade.** Faixas sugeridas: 0–17, 18–39, 40–59, 60–74, 75+.
  Fonte: as exportações atuais do Aria não trazem data de nascimento; pedir a coluna (ou a idade
  já calculada na data da TC) numa nova exportação. Guardar só a faixa, nunca a data de nascimento.
- [ ] **Segmentar pacientes por sexo.** Fonte: não vem nas exportações atuais; pedir a coluna no
  relatório do Aria (ou cruzar pelo ID do paciente com o cadastro do hospital).
- [ ] **Segmentar pacientes por sítio e/ou CID.** Sítio já existe nas sessões do AL (coluna
  `Atividade`, ex.: "Mama") e pode ser levado ao ciclo pelo paciente; CID continua sem fonte (ver
  seção 2). Agrupar CID por capítulo/topografia (C50 mama, C61 próstata, C53 colo...) e manter um
  mapa CID → sítio em `config/` para os dois conversarem.
- [ ] **Segmentar atividades por grupo profissional** (secretaria/recepção, médicos, físicos;
  talvez também técnicos/dosimetristas e enfermagem). Duas formas, que podem coexistir:
  - pela atividade: nova coluna `grupo` em `config/categorias_atividades.csv` (quem normalmente
    executa cada atividade);
  - por quem executou: a coluna `Concluído por` das tarefas traz o login de rede (`ad\...`); um
    arquivo `config/usuarios_grupos.csv` (login → grupo, fora do Git se tiver nomes) mostra quem
    realmente fechou a tarefa. Exibir só o grupo, nunca o indivíduo.
- [ ] **Segmentar atividades por etapa do fluxo de tratamento** (registro, planejamento, tratamento).
  Mapear as categorias que já existem em `config/categorias_atividades.csv`:
  Registro = 2 - Recepção; Planejamento = 3 - Simulação + 4 - Planejamento; Tratamento =
  5 - Pré-tratamento + sessões do AL. Decidir onde ficam G - Gestão, 8 - Controle de Qualidade e
  V - Revisão (sugestão: etapa "Apoio"). Nova coluna `etapa` no mesmo CSV.

## 6. Sugestões de novos dados (sugestão, não pedido; avaliar com a gestão)

O que as planilhas atuais têm: tarefas concluídas com vencimento, conclusão e login de quem concluiu
(sem início, status ou categoria); sessões do AL com sítio, agendamento, check-in, início e término
(sem início/alta do curso, internados ou CQ). As sugestões abaixo vêm em ordem de ganho para o painel.

- [ ] **Reexportar as tarefas com Hora de Início, Status e Categoria** (como no relatório antigo
  "Tarefas RT Anonimizado"). Devolve a duração real de cada atividade e permite contar canceladas
  e pendentes, que hoje somem (só há concluídas).
- [ ] **Tarefas abertas/pendentes no dia da exportação.** Mostra a fila atual (backlog) por etapa e
  grupo, não só o que já foi feito.
- [ ] **Curso de tratamento: início, fim, alta, dose prescrita, número de frações planejadas e
  entregues.** Acaba com a estimativa do início (hoje 98%) e permite medir interrupções (frações
  faltantes, dias parados) e abandono.
- [ ] **Técnica e intenção do tratamento** (3D, IMRT, VMAT, SBRT, eletrons; curativo × paliativo).
  Explica tempos de planejamento diferentes e prioriza a leitura de atrasos.
- [ ] **Data do diagnóstico, da consulta de 1ª vez e do encaminhamento.** Permite acompanhar a
  Lei dos 60 dias (Lei 12.732/2012: até 60 dias do diagnóstico ao 1º tratamento no SUS) e o tempo
  total da jornada antes da radioterapia.
- [ ] **Internado × ambulatorial** (já existia na exportação antiga do AL). Pacientes internados
  ocupam vagas e costumam ser urgências.
- [ ] **Faltas e remarcações no AL e na TC** (agendado e não compareceu, motivo). Junta-se ao item de
  absenteísmo da seção 2; dá para cruzar com dia da semana e horário.
- [ ] **Paradas do acelerador e do tomógrafo** (manutenção preventiva/corretiva, controle de
  qualidade). Separa ocupação baixa por falta de paciente de ocupação baixa por máquina parada.
- [ ] **Agenda da tomografia** (vagas, encaixes, atividades "Tomografia <sítio>"). Substitui o proxy
  `Importar TC e Fusao` na ocupação do tomógrafo.
- [ ] **Município de residência / região de saúde** (agregado). Mostra de onde vêm os pacientes e
  ajuda a explicar faltas (deslocamento, transporte da prefeitura).
- [ ] **Médico, físico e equipe responsáveis** (codificados, sem nome). Carga de trabalho por pessoa
  e por grupo, ligado à segmentação por grupo da seção 5.
- [ ] **Retomografias e replanejamentos com motivo** (mudança anatômica, erro, perda de peso...).
  Complementa a tela de retomografia, que hoje só conta.
- [ ] **Toxicidade aguda / intercorrências registradas** (se houver formulário no Aria). Ligaria o
  fluxo a desfechos, mas tem exigência maior de privacidade; só agregado.
- [ ] Cuidados: toda coluna nova de pessoa (nascimento, município, profissionais) entra só agregada
  ou codificada, e arquivos não anonimizados vão para o `.gitignore`, como as exportações de 2025/2026.

## 7. Funil do tratamento (pedido do Romulo em 27/11/2026)

- [ ] **Pensar em um funil que mostre quantos pacientes são tomografados, planejados, aprovados,
  iniciam e finalizam o tratamento.**
  - Ponto de partida: já existe `metrics/telas.funil_planejamento` (tela Planejamento), com
    tomografaram, retomografias, plano aprovado, iniciaram e não trataram. Faltam as etapas
    **planejados** e **finalizaram**.
  - Possível definição de cada etapa por ciclo (a revisar):
    tomografado = `Importar TC e Fusao` (ou "Confirmar Tomografia Realizada");
    planejado = `Planejamento Eletivo/Prioridade/Urgência/Nova TC` concluído;
    aprovado = `Aprovação <fluxo>`;
    iniciou = `Marcar Início do Tratamento` ou 1ª sessão no AL (início estimado);
    finalizou = `Em Tratamento - Finalizar Curso` (ou última sessão no AL + alta, quando houver fonte).
  - Decidir a base: coorte pelo mês da TC (segue o mesmo grupo de pacientes até o fim, mas os meses
    recentes ficam incompletos) ou contagem do que aconteceu em cada etapa no mês (fecha sempre, mas
    não é o mesmo grupo). Para a coorte, marcar "em andamento" quem ainda está no prazo, como já é
    feito com os 60 dias para iniciar.
  - Mostrar a perda entre etapas (% que avança) e permitir quebrar por tipo de fluxo e pelas
    segmentações da seção 5 (sítio, idade, sexo).
  - Braquiterapia em funil próprio (já tem tela) ou como fluxo separado.
