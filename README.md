# Dashboard do Fluxo de Radioterapia (GHC / SUS)

Dashboard interativo em Python (Plotly Dash) sobre o fluxo de planejamento e tratamento do serviço de
Radioterapia do Grupo Hospitalar Conceição. O foco é acompanhar **cada paciente, ciclo a ciclo**, com o
**tempo entre atividades** como informação principal. O painel também traz os indicadores mensais das apresentações
de junho e agosto de 2026, com metas, e responde às perguntas de negócio de `PerguntasNegocio.txt`.

## Instalação

Requer Python 3.10 ou superior.

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows (no Linux/macOS: source .venv/bin/activate)
pip install -e ".[dev]"
```

## Uso

```bash
python -m rt_dash.etl     # opcional: lê as planilhas e gera o cache em data/processed/*.parquet
python -m rt_dash.app     # sobe o dashboard; telas em http://127.0.0.1:8050/telas/, painel clássico em /  (ou: rt-dash)
```

No Windows também dá para abrir o painel como aplicativo, sem janela de console: dê dois cliques em
`Abrir Dashboard.vbs`, que roda `pythonw -m rt_dash.app.desktop`. O navegador abre sozinho. O servidor se encerra
pouco depois de a última aba do painel ser fechada. O log fica em `%LOCALAPPDATA%\rt-dash\dashboard.log`.
`Lançar Dashboard.bat` continua disponível como modo com console.

Na primeira execução o app monta o cache sozinho. O cache é refeito quando as planilhas mudam.

## Dados

As exportações do sistema Aria ficam na raiz do projeto, uma por ano. Os caminhos estão em `config/settings.yaml`
(chave `dados`); para acrescentar um ano, inclua o arquivo na lista.

| Arquivo | Conteúdo |
| --- | --- |
| `Tarefas concluídas e data de vencimento - 2025.xlsx` / `- 2026.xlsx` | tarefas concluídas do fluxo (mar/2025 a nov/2026) |
| `Tempo de aguardo de RT com duração tratamento - 2025.xlsx` / `- 2026.xlsx` | sessões no acelerador linear por sítio |
| `antiga/Tarefas RT Anonimizado - 2026.xlsx` | exportação antiga (jan–ago/2026), usada só como complemento: início, categoria, canceladas |
| `antiga/Consultas AL Anonimizado - 2026.xlsx` | exportação antiga (jan–ago/2026), complemento: Início/Alta do Tratamento, internados e CQ |

As planilhas novas têm nomes de pacientes: o ETL não lê essas colunas e elas ficam fora do Git (`.gitignore`).
As antigas, anonimizadas, continuam versionadas. Detalhes em `CLAUDE.md`, seção "Fontes de dados".

As duas planilhas são ligadas pelo ID do paciente. O rodapé de totais (`Máx:`, `Média:`, `DEV STD:`) é descartado.

## Modelo de dados

O modelo segue a hierarquia **paciente → ciclo de planejamento → atividade**. O `Dataset` (`data.py`) tem cinco tabelas:

| Tabela | Uma linha por | Uso |
| --- | --- | --- |
| `tarefas` | tarefa do Aria, anotada (inclusive canceladas) | prazo, cancelamentos |
| `jornada` | atividade concluída do fluxo, com ciclo e tempos | atividades, Jornada do Paciente |
| `ciclos` | ciclo de planejamento (~715 em jan–ago/2026) | duração do ciclo, tipo de fluxo, ciclos abertos |
| `sessoes` | agendamento no acelerador linear | sessões, ocupação, turno, espera do check-in |
| `cursos` | curso de tratamento por paciente | inícios, sítio, internado × ambulatorial |

Regras principais (detalhes em `CLAUDE.md`):

- Um ciclo novo começa a cada `Importar TC e Fusao` concluído (ou `Importar Radiografia`, na braquiterapia).
  Recepção e Simulação pertencem ao ciclo da importação seguinte.
- O tipo de fluxo vem do sufixo da atividade: Eletivo, Prioridade, Urgência, Braquiterapia ou Retomografado.
- Os tempos de cada atividade, dentro do ciclo, são:
  - `espera` = início − término da atividade de que ela depende no fluxo do Aria (a importação da TC conta
    desde o exame de tomografia);
  - `duracao` = término − início;
  - `atraso` = término − vencimento;
  - `acumulado` = tempo desde a importação da TC.
- O ciclo é ligado ao tratamento pela primeira consulta `Início do Tratamento` em até 120 dias após o fim do ciclo.
- Turno: **dia** vai até 18h45, e **noite** começa às 19h00.
- Acelerador: 60 vagas/dia, das 07h às 22h30. As vagas são de 15 min, e de 20 min entre 10–11h e 15–16h.
- Tomógrafo: 30 vagas por semana. Ocupação = exames do mês ÷ (30 × semanas do mês). Os exames são contados pela
  atividade `Importar TC e Fusao`, enquanto não houver exportação da agenda da tomografia.

### Indicadores mensais

Os indicadores são registrados com `@indicador` em `metrics/registry.py`. Cada um tem uma série mensal com gráfico:

| Indicador | Meta |
| --- | --- |
| Taxa de ocupação do acelerador linear | 80% a 85% |
| Taxa de ocupação do tomógrafo | 60% a 80% |
| Tarefas de planejamento concluídas no prazo | acima de 90% |
| Mediana da duração do ciclo | abaixo de 10 dias |
| Pacientes (sítios) que iniciaram tratamento | acima de 60 por mês |
| Sessões de radioterapia, dia e noite | acima de 850 por mês |
| Tempo médio de duração das sessões | abaixo de 15 min |

Alguns indicadores ainda não têm meta. São eles: atividades de início, número de planejamentos e planejamentos por
tipo de fluxo (em número e em %). Também não têm meta as sessões à noite, sessões por tratamento, pacientes em
planejamento, pacientes atendidos, o tempo da importação da TC ao início do tratamento e a espera do check-in.

As metas e os prazos por tipo de fluxo (Urgência 1, Prioridade 5 e Eletivo 10 dias úteis) ficam em
`config/settings.yaml`. Uma meta sem definição fica `null`, e o painel mostra "Sem meta definida".
A situação frente à meta aparece sempre com ícone e palavra: dentro, pouco acima ou abaixo, fora.

## Visões, navegação e abas

À esquerda fica um **menu lateral**. Ele recolhe para uma faixa de ícones, e em telas estreitas vira uma gaveta aberta
pelo botão ☰. No topo do menu ficam a marca, o interruptor de alto contraste e a escolha da **Visão**. Abaixo vêm as
abas da visão escolhida e os filtros: período, tipo de fluxo, sítio, atendimento (ambulatorial × internado) e mês em
destaque. Depois dos filtros aparecem as opções que valem para a aba aberta: mês de referência, etapa, medida e
unidade das atividades, unidade da jornada ou o indicador em análise. Cada aba mostra só os filtros que valem para ela.
O menu cabe sem rolagem numa janela de 1366 × 768.

As três visões organizam os mesmos gráficos de formas diferentes, cada uma apoiada numa escola de gestão:

| Visão | Organiza por | Abas |
| --- | --- | --- |
| **Fluxo de valor** (inicial) | Etapa do caminho do paciente (gestão por processos, BPM/Lean) | Painel do serviço (cadeia Entrada → Planejamento → Tratamento com semáforos e desvios do mês) · Entrada · Planejamento · Tratamento · Jornada do Paciente · Guia e Sobre |
| **Por atores** | Nível de decisão e público (pirâmide de indicadores, Balanced Scorecard) | Estratégico · Direção (4 perspectivas) · Tático · Coordenação (scorecard, desvios, histórico por perspectiva) · Operacional: Fila, Atividades e Acelerador · Paciente · Assistência · Referência (fichas técnicas dos indicadores) |
| **Gestão mensal (PDCA)** | Perguntas da reunião de resultados (gerenciamento da rotina) | 1. Como estamos? · 2. Onde está o problema? · 3. Por quê? (espinha de peixe 6M) · 4. O que fazer? (plano de ação 5W2H) · Guia e Sobre |

Cada aba é uma lista de **blocos** (`app/visoes.py`). Cada gráfico, tabela ou cartão existe uma única vez na página
(`app/blocos.py`). Trocar de aba ou de visão só mostra, esconde e reordena os blocos (`assets/visoes.js`), sem
recalcular os gráficos. Os links "Ver em…" e os cliques em gráficos levam à aba da visão aberta onde está o bloco.

Na Gestão mensal, o botão "Investigar" de um desvio escolhe o indicador em análise. As abas 2 e 3 mostram os gráficos
que estratificam aquele indicador. O plano de ação é editado no próprio painel e salvo em `data/plano_acao.csv`
(caminho em `config/settings.yaml`). As causas registradas no plano formam a espinha de peixe da aba 3.

## Modelos de gráfico

A escolha dos gráficos segue o catálogo `docs/catalogo-graficos.md`. Ele classifica 131 modelos de quatro catálogos
do Tableau Public, com 206 exemplos abertos e descritos no Apêndice A. A seção 4.5 do catálogo mostra onde cada modelo
está no painel.

- O cabeçalho de cada gráfico tem, nesta ordem: ⓘ (cálculo, meta e tolerância), título, índice da visualização (ex.: 2/4),
  ⇄ para alternar a visualização e o botão de expandir.
- Todo gráfico tem pelo menos três visualizações dos mesmos dados. A primeira é a mais interativa.
- As conversões comuns são feitas no navegador (`assets/a11y.js`). Por exemplo: linhas, barras, área e degraus;
  histograma, caixa e violino; mapa de calor, bolhas e linhas.
- Formas especiais levam alternativas prontas do servidor (`viz/alternativas.py`): bullet, win/loss, waffle, Gantt,
  cascata e funil.
- Os gráficos novos (bullet, velocímetro, sparkline, win/loss, waffle, barbell, ridgeline, carta de controle, Pareto,
  lollipop, dot strip, WIP, entradas × saídas) ficam em `viz/novos.py`. Os cálculos ficam em `metrics/fluxo.py`.

## Acessibilidade

O painel segue a WCAG 2.2 AA:

- Cada gráfico tem um resumo em texto e a opção "Ver dados em tabela". Os dois são gerados a partir dos próprios dados.
- O modo de alto contraste troca as cores e acrescenta hachura, traço e símbolo por série.
- O foco é visível, há link para pular ao conteúdo e o idioma está declarado (`pt-BR`).
- A situação frente à meta nunca é indicada só pela cor.

## Testes e qualidade

```bash
pytest -q
ruff check .
```

## Estrutura

```
config/settings.yaml   caminhos, acelerador, tomógrafo, corte dia/noite, metas e prazos
src/rt_dash/
  config.py  data.py (Dataset, cache parquet, filtros)  etl.py
  io/        leitura das exportações do Aria (acha cabeçalho, remove rodapé)
  domain/    catálogo de atividades, segmentação em ciclos e tempos, sessões de tratamento
  metrics/   indicadores mensais (@indicador), atividades, pacientes, fluxo e metas (fluxo.py),
             gestão (gestao.py: indicadores-chave, desvios, qualidade dos dados, plano de ação)
  viz/       paleta GHC e template Plotly (theme.py), figuras (figures.py, novos.py), alternativas do ⇄
  app/       main.py (layout e estado), visoes.py (as 3 visões e suas abas), blocos.py (todos os blocos),
             components.py (menu lateral, cartões, gráfico), ajuda.py, desktop.py e keepalive.py (modo aplicativo),
             pages/ (callbacks; gestao.py: cartões, cadeia, desvios e plano de ação)
  assets/    Bootstrap local, style.css, a11y.js, menu.js, visoes.js, ícones SVG
tests/       pytest com dados sintéticos
docs/        plano do dashboard, catálogo de gráficos, fluxo e perguntas de negócio
TODO.md      pendências de versões futuras
```

## Limitações e próximos passos

- Ainda não há dados de faltas no acelerador, de CID por paciente nem da agenda da tomografia. Por isso, a tomografia
  usa `Importar TC e Fusao` como aproximação.
- Ciclos que só têm a recepção, sem importação, aparecem como "Sem tipo".
- Está previsto um assistente de IA local, que roda só no computador e nunca recebe dados de pacientes.
  - Nível 1 explica o painel. Nível 2 responde perguntas sobre os indicadores.
  - O modelo de texto escolhido é o LiquidAI LFM3-1.7B (Q4_0), rodando no llama.cpp ou no Ollama.
  - Para perguntas por áudio, o modelo avaliado é o LFM3-Omni-2B.
  - Os detalhes estão em `TODO.md`.
