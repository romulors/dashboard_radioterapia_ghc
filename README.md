# Dashboard do Fluxo de Radioterapia (GHC / SUS)

Dashboard interativo em Python (Plotly Dash) sobre o fluxo de planejamento e tratamento do serviço de
Radioterapia do Grupo Hospitalar Conceição. O foco é acompanhar **cada paciente, ciclo a ciclo**, com o
**tempo entre atividades** como informação principal. O painel também traz os indicadores mensais das apresentações
de junho e agosto de 2026, com metas, e responde às perguntas de negócio (tela Perguntas de negócio).

## Autoria

Trabalho da disciplina de mestrado do Programa de Pós-Graduação em Tecnologia da Informação e Gestão em Saúde.

- **Curso:** Visualização de Dados
- **Programa:** Pós-Graduação em Tecnologia da Informação e Gestão em Saúde (PPG TIG Saúde)
- **Professora:** Profa. Dra. Isabel Cristina Siqueira da Silva
- **Mestrando:** Romulo Rocha Santos
- **Data:** novembro de 2026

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
python -m rt_dash.app     # sobe o dashboard em http://127.0.0.1:8050/telas/ (ou: rt-dash)
```

No Windows também dá para abrir o painel como aplicativo, sem janela de console: dê dois cliques em
`scripts/Abrir Dashboard.vbs`, que roda `pythonw -m rt_dash.app.desktop`. O navegador abre sozinho. O servidor se encerra
pouco depois de a última aba do painel ser fechada. O log fica em `%LOCALAPPDATA%\rt-dash\dashboard.log`.
`scripts/Lançar Dashboard.bat` abre com console, e `scripts/Encerrar Painel.bat` encerra o servidor.
Na primeira vez numa pasta nova (sem `.venv`), o `.vbs` cria o ambiente virtual e instala as dependências.

Na primeira execução o app monta o cache sozinho. O cache é refeito quando as planilhas mudam.

## Dados

As exportações do sistema Aria ficam em `data/tables/`, uma por ano. Os caminhos estão em `config/settings.yaml`
(chave `dados`); para acrescentar um ano, inclua o arquivo na lista.

| Arquivo | Conteúdo |
| --- | --- |
| `data/tables/Tarefas concluídas e data de vencimento - 2025.xlsx` / `- 2026.xlsx` | tarefas concluídas do fluxo (mar/2025 a nov/2026) |
| `data/tables/Tempo de aguardo de RT com duração tratamento - 2025.xlsx` / `- 2026.xlsx` | sessões no acelerador linear por sítio |

As planilhas têm nomes de pacientes: o ETL não lê essas colunas e elas **não estão no repositório**
(`.gitignore`). Para rodar o painel, coloque as suas exportações do Aria em `data/tables/` com esses nomes.
Detalhes em `CLAUDE.md`, seção "Fontes de dados".

As duas planilhas são ligadas pelo ID do paciente. O rodapé de totais (`Máx:`, `Média:`, `DEV STD:`) é descartado.

## Modelo de dados

O modelo segue a hierarquia **paciente → ciclo de planejamento → atividade**. O `Dataset` (`data.py`) tem cinco tabelas:

| Tabela | Uma linha por | Uso |
| --- | --- | --- |
| `tarefas` | tarefa concluída do Aria, anotada | prazo |
| `jornada` | atividade concluída do fluxo, com ciclo e tempos | atividades, Jornada do Paciente |
| `ciclos` | ciclo de planejamento | duração do ciclo, tipo de fluxo, ciclos abertos |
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

| Indicador | Meta | Tolerância |
| --- | --- | --- |
| Taxa de ocupação do acelerador linear | 80% a 85% | 60% a 90% |
| Taxa de ocupação do tomógrafo | 60% a 80% | 50% a 90% |
| Tarefas de planejamento concluídas no prazo | acima de 80% | 60% |
| Mediana da duração do ciclo | abaixo de 10 dias | padrão |
| Pacientes (sítios) que iniciaram tratamento | acima de 60 por mês | padrão |
| Sessões de radioterapia, dia e noite | acima de 800 por mês | 700 |
| Tempo médio de duração das sessões | abaixo de 15 min | padrão |

A tolerância é a zona de atenção entre a meta e "fora da meta" (seção `tolerancias` do `settings.yaml`). Sem valor
definido, vale a padrão: 10% além de um limite único ou 5% além de uma faixa.

Alguns indicadores ainda não têm meta. São eles: atividades de início, número de planejamentos e planejamentos por
tipo de fluxo (em número e em %). Também não têm meta as sessões à noite, sessões por tratamento, pacientes em
planejamento, pacientes atendidos, o tempo da importação da TC ao início do tratamento e a espera do check-in.

As metas e os prazos por tipo de fluxo (Urgência 1, Prioridade 5 e Eletivo 10 dias úteis) ficam em
`config/settings.yaml`. Uma meta sem definição fica `null`, e o painel mostra "Sem meta definida".
A situação frente à meta aparece sempre com ícone e palavra: dentro, pouco acima ou abaixo, fora.

## Painel de indicadores

A tela principal (`/telas/`) tem um **menu de tópicos** à esquerda e, ao lado, o **submenu de telas** do tópico.
Cada tela responde a uma pergunta: um gráfico grande mostra o indicador, um painel verde dá o número do mês, a meta e
a situação, e três gráficos menores explicam o porquê. Os botões do topo escolhem o mês em destaque e o ano. Cada tela
cabe sem rolagem numa janela de 1366 × 768.

| Tópico | Telas |
| --- | --- |
| Visão geral | Metas do mês · Pacientes novos · Perguntas de negócio |
| Entrada e TC | Ocupação do tomógrafo · Demanda por tipo de fluxo · Fila de planejamento |
| Planejamento | Tarefas no prazo · Duração do ciclo · Onde o tempo se acumula · Retomografias · Braquiterapia |
| Tratamento | Ocupação do acelerador · Sessões dia e noite · Tempo na sessão · Da TC ao início |
| Paciente | Jornada do paciente |
| Dados | As duas planilhas do Aria em tabela paginada, com filtro e ordenação |
| Referência | Fichas dos indicadores · Sobre o painel |

O filtro **Tipo de fluxo** (Eletivo, Prioridade, Urgência, Retomografado, Braquiterapia) vale para todos os gráficos.
As telas são declaradas em `app/telas/estrutura.py`, e os dados de cada uma vêm de `metrics/telas.py`.

O painel clássico, anterior, continua na rota `/` para análise exploratória, com as visões Fluxo de valor, Por atores e
Gestão mensal (PDCA), filtros completos e o plano de ação (`app/visoes.py`, `app/blocos.py`). As duas rotas usam a
mesma fábrica de gráficos (`viz/graficos.py`).
## Modelos de gráfico

A escolha dos gráficos seguiu um catálogo (fora deste repositório) que classifica 131 modelos de quatro catálogos
do Tableau Public, com 206 exemplos abertos e descritos no apêndice do catálogo.

- O cabeçalho de cada gráfico tem, nesta ordem: ⓘ (cálculo, meta e tolerância), título, índice da visualização (ex.: 2/4),
  ⇄ para alternar a visualização e o botão de expandir.
- Todo gráfico tem pelo menos três visualizações dos mesmos dados. A primeira é a mais interativa.
- As conversões comuns são feitas no navegador (`assets/a11y.js`, no painel clássico). Por exemplo: linhas, barras, área e degraus;
  histograma, caixa e violino; mapa de calor, bolhas e linhas.
- Formas especiais levam alternativas prontas do servidor (`viz/alternativas.py`): bullet, win/loss, waffle, Gantt,
  cascata e funil.
- Os gráficos novos (bullet, velocímetro, sparkline, win/loss, waffle, barbell, ridgeline, carta de controle, Pareto,
  lollipop, dot strip, WIP, entradas × saídas) ficam em `viz/novos.py`. Os cálculos ficam em `metrics/fluxo.py`.

## Acessibilidade

O painel foi pensado para vários contextos de uso, seguindo a WCAG 2.2 e a norma europeia EN 301 549:

- **Baixa visão:** o ícone de acessibilidade (ou Alt+Shift+A) liga o modo ampliado, com texto e gráficos maiores e uma
  peça por vez na tela (`assets/ampliado.js` e `ampliado.css`).
- **Percepção de cores:** a situação frente à meta nunca depende só da cor, sempre vem com ícone e palavra, e o
  contraste das cores foi medido. No painel clássico há ainda o modo de alto contraste, com traço e símbolo por série.
- **Leitor de tela:** rótulos nos controles, idioma declarado (`pt-BR`) e tabela como forma alternativa de todo
  gráfico (⇄).
- **Teclado:** foco visível em todos os controles e Esc para fechar painéis.
- **Sensibilidade a movimento:** a opção "Menos movimento" desliga as animações.
- **Notebook:** cada tela cabe em 1366 × 768 sem rolagem.
## Testes e qualidade

```bash
pytest -q
ruff check .
```

## Estrutura

```
config/settings.yaml   caminhos, acelerador, tomógrafo, corte dia/noite, metas, tolerâncias e prazos
config/categorias_atividades.csv   etapa de cada atividade do Aria
data/tables/           exportações do Aria (fora do Git)
data/processed/        cache parquet gerado pelo ETL (fora do Git)
scripts/               abrir (.vbs), lançar com console (.bat) e encerrar o servidor (.bat)
graphify-out/          mapa do código (Graphify): graph.html, graph.json e GRAPH_REPORT.md
src/rt_dash/
  config.py  data.py (Dataset, cache parquet, filtros)  etl.py
  io/        leitura das exportações do Aria (acha cabeçalho, remove rodapé)
  domain/    catálogo de atividades, segmentação em ciclos e tempos, sessões de tratamento
  metrics/   indicadores mensais (@indicador), atividades, pacientes, fluxo e metas (fluxo.py),
             gestão (gestao.py: indicadores-chave, desvios, qualidade dos dados, plano de ação)
  viz/       paleta GHC e template Plotly (theme.py), figuras (figures.py, novos.py), alternativas do ⇄
  app/       telas/ (Painel de indicadores: app.py, estrutura.py, dados.py, perguntas.py),
             main.py (painel clássico: layout e estado), visoes.py (as 3 visões e suas abas), blocos.py (todos os blocos),
             components.py (menu lateral, cartões, gráfico), ajuda.py, desktop.py e keepalive.py (modo aplicativo),
             pages/ (callbacks; gestao.py: cartões, cadeia, desvios e plano de ação)
  assets/    Bootstrap local, telas.css/js, ampliado.css/js, style.css, a11y.js, menu.js, visoes.js, logo e ícones SVG
tests/       pytest com dados sintéticos
```

## Limitações e próximos passos

- Ainda não há dados de faltas no acelerador, de CID por paciente nem da agenda da tomografia. Por isso, a tomografia
  usa `Importar TC e Fusao` como aproximação.
- Ciclos que só têm a recepção, sem importação, aparecem como "Sem tipo".
- As exportações atuais não trazem a hora de início das tarefas nem as canceladas. Por isso a espera usa o término
  como aproximação e a duração de execução das tarefas fica vazia. O início do tratamento é estimado pela primeira
  sessão do curso.
- Está previsto um assistente de IA local, que roda só no computador e nunca recebe dados de pacientes.
  - Nível 1 explica o painel. Nível 2 responde perguntas sobre os indicadores.
  - O modelo de texto escolhido é o LiquidAI LFM3-1.7B (Q4_0), rodando no llama.cpp ou no Ollama.
  - Para perguntas por áudio, o modelo avaliado é o LFM3-Omni-2B.
