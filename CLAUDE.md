# CLAUDE.md — Dashboard do Fluxo de Radioterapia (GHC / SUS)

Dashboard em Python (Plotly Dash) sobre o fluxo de atendimento — planejamento e tratamento — do
serviço de Radioterapia do Grupo Hospitalar Conceição (GHC). Trabalho da disciplina de Visualização de Dados do
PPG TIG Saúde (autoria no README). Idioma do projeto, da interface e dos comentários: **português**.

Mapa do código (Graphify) em `graphify-out/`: abra `graph.html` no navegador e leia `GRAPH_REPORT.md`.
Para atualizar depois de mudar o código: `graphify update .` (pacote `graphifyy`, sem LLM).

## Objetivo central

Acompanhar o **fluxo de planejamento de cada paciente**, segmentado por paciente e por ciclo, com o
**tempo entre atividades** como informação-chave. Além disso, reproduzir os indicadores mensais de gestão do serviço,
com metas, e responder às perguntas de negócio (tela "Perguntas de negócio", `app/telas/perguntas.py`).

## Fontes de dados (exportações do sistema Aria)

As fontes são as exportações padrão do Aria, uma por ano, em `data/tables/` (lista em `config/settings.yaml`, chave
`dados`), unidas no ETL e gravadas juntas no cache parquet (`data/processed`):

| Arquivo | Formato | Conteúdo |
| --- | --- | --- |
| `data/tables/Tarefas concluídas e data de vencimento - <ano>.xlsx` | agrupado por atividade (linha `Nome da atividade : X` + cabeçalho repetido) | só tarefas concluídas: ID, validade (vencimento), conclusão (término), concluído por. **Sem** início, categoria e status |
| `data/tables/Tempo de aguardo de RT com duração tratamento - <ano>.xlsx` | uma linha por agendamento | **só sessões por sítio** (sem Início/Alta do Tratamento, internados e CQ) |

- As planilhas **não são anonimizadas** (nome do paciente e do oncologista): o ETL não lê essas colunas, e todo
  `.xlsx` fica fora do Git (`.gitignore`).
- `io/loaders.py`: `carregar_tarefas` reconhece o formato padrão e o detalhado (com início, categoria e status);
  `combinar_tarefas` une os anos e, se houver `complemento` no settings.yaml, completa casando paciente + atividade +
  término; `combinar_consultas` une e prefere o complemento no mesmo agendamento (paciente + horário + atividade sem
  "Internado - "). Hoje `complemento: {}` (não usado).
- Categoria das atividades: `config/categorias_atividades.csv` (as exportações não trazem a coluna). Atividade nova
  sem categoria fica fora da jornada: acrescente-a no CSV.
- Sem hora de início (`inicio_registrado` = False): início = término, `duracao_min` indefinida e a espera inclui a
  execução.
- Sem "Início do Tratamento", `treatment.estimar_inicios` marca a primeira sessão de cada curso (intervalo > 30 dias
  entre sessões) como início (`inicio_estimado`). Na validação, 98% dos estimados bateram com um início real (em geral
  1 dia depois, porque o dia do início não é sessão por sítio); os que faltam são de internados.
- IDs não numéricos (pacientes de teste e simuladores: T12345, CATPHAN, VARIAN001...) são descartados.
- Rodapé com totais deve ser descartado: manter só linhas com `#` numérico. Nomes de colunas têm espaços: `.str.strip()`.
- Ao reexportar do Aria, prefira os relatórios completos (com início/categoria/status e "Todas Atividades no AL"):
  o loader já aceita esse formato.

## Modelo de domínio

**Paciente → Ciclo de planejamento → Atividade.**

- Novo ciclo a cada `Importar TC e Fusao` (ou `Importar Radiografia`, braquiterapia) concluído.
- Tipo de fluxo vem do sufixo do nome: Eletivo, Prioridade, Urgência, Braquiterapia, Retomografado.
  Separar em `atividade_generica` + `tipo_fluxo`.
- Etapas (categoria Aria): 2-Recepção, 3-Simulação, 4-Planejamento, 5-Pré-Tratamento,
  8-Controle de Qualidade, G-Gestão, V-Revisão (revisão de imagens fica fora do fluxo de planejamento).
- Por atividade, dentro do ciclo, ordenado por início:
  - `espera` = início − término da atividade de que ela depende no fluxo (negativa = paralelismo, não zerar)
  - `duracao` = término − início
  - `atraso` = término − vencimento (> 0 = fora do prazo)
  - `acumulado` = tempo desde `Importar TC e Fusao`
- Ciclo → tratamento: primeira consulta `Início do Tratamento` após o fim do ciclo (até 120 dias).
- Tarefas de Recepção e Simulação pertencem ao ciclo da **próxima** importação (exceto as concluídas até 7 dias depois
  de uma importação sem outra nos 7 dias seguintes: em parte dos dados a Marcar Reserva era fechada depois da TC);
  demais tarefas anteriores à primeira importação do paciente (sobras de ciclos antigos) são descartadas.
- Precedência (`activities.PREDECESSORES`, das telas de fluxo do Aria):
  cadastro (Confirmar Cadastro → Vincular Médico → Agendar Simulacao → Selecionar Fluxo → Marcar Reserva) →
  tomografia → `Importar TC e Fusao` → contornos (OAR → PTV no Eletivo; em paralelo nos demais) → Criar
  Diagnostico → Prescrição → Planejamento → Aprovação → Preparar a ficha → Revisão do Plano / Marcar Início →
  Agendar Sala 1 → Ajustar Alta / Agendar CQ → Revisar CQ. A espera conta do término mais recente de um
  predecessor no ciclo; sem predecessor registrado, do maior término anterior (cummax).
- `Importar TC e Fusao` espera desde o exame de tomografia (etapa Simulação). Os exames quase não aparecem nas
  exportações, então essa espera fica indefinida (NaN); o intervalo recepção → importação fica em
  `espera_recepcao_min` e entra na etapa Simulação do fluxo de valor. Início de fluxo (Confirmar Cadastro,
  Agendar Sala HDR, Ajustar Plano, Planejamento de Ajuste) também tem espera indefinida.
- Ordem sempre: simulação (TC) → planejamento → tratamento. Usar o término real, não o vencimento.
- Sessões com duração > 60 min são excluídas da média de duração; grafias com/sem acento do sítio são
  unificadas e `Encaixe` não conta como sítio.

## Arquitetura (camadas, dependência num só sentido)

`io` → `domain` → `metrics` → `viz` → `app`

```
src/rt_dash/
  config.py  carrega config/settings.yaml (dataclass Settings)
  data.py    Dataset (tarefas, jornada, ciclos, sessoes, cursos), cache parquet e Filtros globais
  etl.py     python -m rt_dash.etl
  io/        loaders.py (lê xlsx, acha cabeçalho, remove rodapé), schemas.py (mapa de colunas)
  domain/    activities.py (catálogo), cycles.py (segmentação e tempos), treatment.py (sessões AL)
  metrics/   monthly.py (indicadores mensais), activity.py, patient.py, registry.py (@indicador),
             telas.py (dados das telas de indicadores)
  viz/       theme.py (paleta + template Plotly "ghc"), figures.py (DataFrame → Figure),
             graficos.py (fábrica compartilhada: cada gráfico = lista de ≥ 3 Visualizacao)
  app/       telas/ (rota /telas/: estrutura.py declara tópicos/telas/peças, app.py monta e liga os callbacks,
             dados.py e perguntas.py), main.py (painel clássico: estado, navegação), visoes.py, blocos.py,
             components.py, context.py, carga.py, servidor.py, desktop.py, keepalive.py, pages/
  assets/    bootstrap.min.css (local, CDN bloqueado), style.css, a11y.js; telas.* só para /telas/;
             ampliado.css/js nas duas rotas; logo e icones/ (únicas imagens versionadas)
config/      settings.yaml (caminhos, acelerador, corte dia/noite, metas, tolerâncias, prazos),
             categorias_atividades.csv
data/        tables/ (exportações do Aria, fora do Git), processed/ (cache parquet, fora do Git)
scripts/     Abrir Dashboard.vbs, Lançar Dashboard.bat, Encerrar Painel.bat (sobem uma pasta até a raiz)
tests/       pytest com dados sintéticos; perf/medir_carga.py
```

Regras:
- Callbacks do Dash **não** leem Excel nem calculam tempos; só chamam funções puras de `metrics`.
- Funções de `domain` e `metrics` são puras (DataFrame entra, DataFrame sai) e testadas.
- Indicador novo = função registrada com `@indicador(...)` em `metrics/registry.py`.
- Nenhuma cor escrita à mão em gráficos: usar `viz/theme.py`.
- Constantes de negócio (metas 80–85%, corte dia/noite 19h, 60 vagas/dia) ficam em `config/settings.yaml`.
- Ao mudar colunas derivadas do `Dataset`, incremente `VERSAO_CACHE` em `data.py` (invalida o parquet).

## Painel de indicadores (rota /telas/, tela principal)

Os lançadores abrem em `/telas/`. As telas ficam em `/telas/<id>` (segundo `Dash` no mesmo servidor Flask, criado em
`criar_app` e guardado em `app.apps_vinculados`; o keepalive é injetado nos dois). Assets: o app clássico usa
`assets_ignore=r"^telas"` e o das telas carrega só `telas.*`, `ampliado.*` e ícones.

- Menu lateral = tópicos (`estrutura.TOPICOS`): Visão geral, Entrada e TC, Planejamento, Tratamento, Paciente, Dados,
  Referência; submenu = telas do tópico, cada uma com valor do mês, situação e minigráfico.
- Cada tela: 1 gráfico grande + leitura do indicador + 3 menores, **sem rolagem em 1366×768** (área útil ~1366×657;
  confira com Playwright ao acrescentar controles). Só a tela aberta é desenhada (callback `desenhar` com 4 espaços
  fixos `p, m0, m1, m2`); depois as do mesmo tópico e as demais.
- Tela nova = `Tela(...)` em `estrutura.py`, com `Peca(titulo, info, gerar)`; `gerar(Estado) -> list[Visualizacao]`
  chama uma função de `metrics/telas.py` e um construtor de `viz/graficos.py`.
- **Fábrica compartilhada** `viz/graficos.py`: as telas mostram a visualização escolhida no ⇄ (servidor); o painel
  clássico usa o mesmo construtor com `como_figura(grafico)` (1ª visualização + alternativas no ⇄ do navegador).
- Filtro de meses no cabeçalho (`telas/app.faixa_meses`): período carregado e último registro, botões de ano e os 12
  meses do ano em destaque (sem dados = apagado, mês parcial com *).
- Filtro Tipo de fluxo (`activities.FLUXOS_FILTRO`: Eletivo, Prioridade, Urgência, Retomografado, Braquiterapia) vale
  para sessões, cursos e tarefas e espera um instante antes de redesenhar.
- Clique: `customdata` com mês ISO seleciona o mês; `"ciclo:<id>"` abre a Jornada do paciente daquele ciclo.
- Tópico **Dados**: telas com as planilhas do Aria (anos unidos) numa grade AG Grid com filtro, ordenação e páginas que
  se ajustam à altura. Modelo "infinite": o servidor devolve só a página pedida (`metrics/dados.py`, `pagina`);
  colunas em `COLUNAS_TAREFAS`/`COLUNAS_SESSOES` (derivadas em itálico). Sem nome de paciente/oncologista e sem os
  filtros do painel. Montagem e callback em `app/telas/dados.py`.
- Menu ⚙ no rodapé com Reiniciar/Desligar (`app/servidor.py`, só localhost + cabeçalho `X-RT-Comando`). Serviço
  "Backend Painel Radioterapia" (`servidor.NOME`); o servidor encerra sozinho após a última aba fechar (keepalive).
  Assets JS/CSS mudam sem reiniciar; mudanças em Python exigem reiniciar o servidor.

## Painel clássico (rota /)

Mantido para análise exploratória, sem link no menu das telas. Três **visões** escolhidas no topo do menu lateral
(`dcc.Dropdown(id="visao")`, salva no navegador): **Fluxo de valor** (Painel do serviço, Entrada, Planejamento,
Tratamento, Jornada, Guia e Sobre), **Por atores** (pirâmide de indicadores/BSC: Estratégico · Direção, Tático ·
Coordenação, Operacional · Fila/Atividades/Acelerador, Paciente · Assistência, Referência) e **Gestão mensal (PDCA)**
(1. Como estamos?, 2. Onde está o problema?, 3. Por quê?, 4. O que fazer?, Guia e Sobre).

Arquitetura de blocos: `app/visoes.py` define cada aba como lista ordenada de blocos com largura (grade de 12 colunas;
`h(...)` = título de seção; `("kpi", "onde"|"porque")` = blocos que dependem do indicador em análise, em
`INVESTIGACAO`). `app/blocos.py` monta **todos** os blocos uma única vez (`bl-<nome>` dentro de `#grade-blocos`).
`main.aba_ativa` manda a lista da aba para `plano-tela`, e `assets/visoes.js` mostra, esconde e reordena os blocos no
DOM. Assim um gráfico pode estar em várias abas sem duplicar ids nem callbacks. Mover gráfico de aba = editar só
`visoes.py`. Bloco novo = acrescentar em `montar_blocos` e numa aba (o teste `test_visoes.py` exige que todo bloco
esteja em alguma aba). Filtros e opções de cada aba vêm dos blocos dela (`FILTROS_BLOCO`, `OPCOES_BLOCO`).

Navegação: `dcc.Store(id="abas")` guarda a aba aberta; o único escritor é `main.definir_aba` (menu `nav-aba`, links
`{"type": "ir-aba", "aba": <bloco ou aba>, "origem": ...}` e `destino`, escrito por `selecionar`). Um link aponta para
um **bloco**: abre a aba da visão atual que o contém (`visoes.localizar`) e rola até ele; `origem` com `kpi=<chave>`
troca o indicador em análise (`pdca-kpi`). Gestão: `pages/gestao.py` (cartões, cadeia com semáforos, desvios do mês,
faixas de investigação, plano de ação 5W2H em `data/plano_acao.csv` via `io/plano_acao.py`); cálculos puros em
`metrics/gestao.py` (`INDICADORES`, `SCORECARD`, `situacao_indicadores`, `desvios_do_mes`, `qualidade_dados`, plano).

Layout: menu lateral (`components.menu_lateral`, 260 px; recolhe para 64 px só com ícones via `assets/menu.js`;
abaixo de 992 px vira gaveta), cabendo sem rolagem em 1366 × 768 em todas as abas.

## Gráficos

Gráficos novos: cálculos em `metrics/fluxo.py`, figuras em `viz/novos.py`, callbacks em `app/pages/novos.py`.
Cabeçalho de cada gráfico: ⓘ · título e subtítulo · índice 2/4 · ⇄ · expandir.
Ícones do Material Symbols (info_i, sync_alt, open_in_full, close_fullscreen) em `assets/icones/` como máscara CSS.
ⓘ mostra cálculo (`app/ajuda.py`, `CALCULO`; séries `g-vg-*`/`g-ap-*` usam a `descricao` do registro), meta e
tolerância (`METAS_GRAFICO`; tolerância = `TOLERANCIA_*` de `metrics/fluxo.py`, a mesma de `status_meta`).
⇄ troca a renderização no navegador (`assets/a11y.js`, `classificar`): linhas/barras/área/pontos/degraus, barras/
pirulito/pontos/colunas, histograma/caixa/violino/acumulada, caixa/violino/caixa com pontos, mapa de calor/bolhas/
linhas, dispersão/densidade/contornos. Onde a conversão automática não serve (bullet, win/loss, waffle, Gantt,
cascata, funil, comparação da Jornada), a figura leva alternativas prontas do servidor: `com_alternativas()` de
`viz/alternativas.py` grava em `layout.meta` (`rt_nome`, `rt_alternativas`, `rt_auto=False` desliga as automáticas).
Regra: a visualização 1 é a de maior interatividade e todo gráfico tem ≥ 3 opções.
Figura nova do servidor volta à visualização 1. `SEM_ALTERNATIVAS` (`app/components.py`) está vazio; as sparklines
estáticas da tabela de KPIs não têm ⇄.
Expandir: o cartão vira sobreposição na largura da tela (Esc, fundo ou o botão recolhem).

## Metas e tolerâncias

Em `config/settings.yaml`: acelerador 80–85%, tomógrafo 60–80% (30 vagas/semana), no prazo > 80%, mediana do ciclo
< 10 dias, pacientes novos > 60, sessões > 800/mês, duração da sessão < 15 min; meta sem definição fica `null`.
Tolerância ("atenção") por indicador na seção `tolerancias`: no prazo ≥ 60%, AL 60–90%, TC 50–90%, sessões ≥ 700;
sem ela, 10% (limite único) ou 5% (faixa). "Metas cumpridas" conta dentro da meta + tolerância.

## Desempenho

Medição: `python tests/perf/medir_carga.py` com o dashboard rodando (`pip install -e ".[perf]"` e
`python -m playwright install chromium` uma vez; `--cpu-lento 4` simula um computador mais lento). Orçamento: primeira
tela ≤ 2,5 s, troca de aba ≤ 0,8 s, filtro ≤ 1,5 s.

Regras para não perder o ganho:
- **Template Plotly**: o padrão é `theme.TEMPLATE` ("ghc_pronto", plotly_white + ghc mesclados uma vez em
  `registrar_template`). Nunca use `template="plotly_white+ghc"`: o Plotly remescla a cada figura (~20 ms cada).
- **Callbacks pesados do painel clássico** usam `@ctx.carga.callback(...)` (em `app/carga.py`), não `@app.callback`.
  Eles só rodam para a aba aberta; os blocos vêm das saídas do callback. As entradas viram State e um "porteiro"
  (`carga-vez-N`) dispara o callback. Resultado em cache por entradas; `carga-feito` evita redesenhar o que o navegador
  já tem. Um callback que usa `dash_ctx` precisa de `precarregar=False` (a pré-carga roda fora de um pedido).
- **Ordem de carga**: primeiro a aba aberta; depois o servidor pré-calcula as outras (`PreCarga`, em segundo plano,
  cedendo a vez à aba aberta) e `assets/carga.js` desenha as abas ocultas no navegador, uma por vez, quando a página
  fica quieta. As telas de indicadores (/telas/) fazem o mesmo em `desenhar()`: a tela aberta, depois as do mesmo tópico,
  depois as demais.
- **Gráfico novo** usa `components.grafico` (figura inicial `FIGURA_VAZIA`, sem eixos): o Plotly não desenha eixos
  nos gráficos ainda não calculados.
- **Blocos só de texto/links** (Guia, Sobre, Fichas: `blocos.BLOCOS_ADIADOS`) entram na página na primeira vez que
  aparecem (`main._registrar_adiados`). Bloco com callback próprio não pode ser adiado.
- **Minitendências** são SVG (`components.minigrafico`), não `dcc.Graph`.
- **Dicas dos botões dos gráficos** vêm de `data-dica` / `data-dica-tipo` e são montadas por `assets/dicas.js` (um
  elemento só). Não volte a usar `dbc.Tooltip` por gráfico.
- **Redesenho**: não dispare `resize` na janela; use `Plotly.Plots.resize` só nos gráficos visíveis (`menu.js`,
  `visoes.js`). `a11y.js` liga gráficos novos por `MutationObserver`, não por varredura periódica.

## Acessibilidade (WCAG 2.2 AA / EN 301 549)

Contextos atendidos: baixa visão, percepção de cores, leitor de tela, teclado, sensibilidade a movimento e notebook
(1366 × 768 sem rolagem).

- **Modo ampliado** (`assets/ampliado.js` + `ampliado.css`, nas duas rotas): ícone de acessibilidade ao lado do logo
  (`components.botao_acessibilidade()`) ou Alt+Shift+A; painel com "Texto e gráficos maiores", "Alto contraste" (só no
  clássico) e "Menos movimento"; estado em localStorage ou `?ampliado=1`. Texto × 1,4 (mín. 15 px), alvos de 44 px,
  linhas ≥ 4 px e marcadores ≥ 12 px via `Plotly.react` com a figura original guardada. Nas telas mostra **uma peça
  por vez** (`t-amp-nav`, `t-amp-abas`, setas ← →) para manter a regra sem rolagem. Regra nova com font-size em
  telas.css/style.css → acrescente a versão ampliada em `ampliado.css`. Gráfico desenhado escondido precisa
  `Plotly.relayout(g, {autosize: true})`.
- `components.grafico()` envolve cada gráfico em `<figure>` com resumo visível e "Ver dados em tabela";
  `assets/a11y.js` gera o resumo e a tabela a partir dos dados desenhados (não escreva alt text à mão).
- Alto contraste (painel clássico): `a11y.js` troca as cores pelo mapa `ALTO_CONTRASTE` de `viz/theme.py` e
  acrescenta hachura, traço e símbolo por série. Cor nova em gráfico → acrescente o par em `ALTO_CONTRASTE`
  (contraste ≥ 4,5:1 com branco).
- Situação frente à meta sempre com ícone + palavra (`components.status_badge`, `metrics.fluxo.status_meta`).
- `lang="pt-BR"`, link "Pular para o conteúdo", foco visível de 3 px, `aria-current="page"` no item aberto, `aria-label`
  nos controles, "Mês em destaque" equivalente ao clique no gráfico, região `aria-live` com a seleção.

## Paleta

- Moldura GHC: `#004231` (verde escuro), `#006E77` (petróleo), `#7ABBB1` (verde-água), fundo `#F4F6F6`.
- Paletas de referência em `viz/theme.py`: `PALETA_ACESSIVEIS`, `PALETA_COMPLEMENTARES`, `PALETA_CONTRASTE`,
  `PALETA_GRADIENTE` (e `PALETA_CATEGORICA` para séries sem cor fixa).
- Tipo de fluxo: Eletivo `#038C8C`, Prioridade `#C2AA61`, Urgência `#8C3603`,
  Braquiterapia `#180042`, Retomografado `#61C2AA`. Dia `#04BABA` (clara) / Noite `#014040` (escura), do gradiente.
- Escala sequencial (heatmaps): branco → `#04BABA` → `#038C8C` → `#026969` → `#014040` (gradiente).
- No prazo `#038C3E` / atrasado `#8C3603`, sempre com ícone ou texto.
- Máx. 5–8 cores categóricas; sem arco-íris; escalas sequenciais de uma matiz.

## Stack e comandos

Python 3.10+, pandas, plotly, dash, dash-bootstrap-components, dash-ag-grid, pyarrow, pyyaml, pytest, ruff.

```bash
pip install -e ".[dev]"
python -m rt_dash.etl          # opcional: gera data/processed/*.parquet
python -m rt_dash.app          # sobe o dashboard (ou: rt-dash); telas em /telas/, painel clássico em /
pytest -q && ruff check .
```

No Windows: `scripts/Abrir Dashboard.vbs` (sem console; cria a `.venv` na primeira vez), `scripts/Lançar
Dashboard.bat` (com console) e `scripts/Encerrar Painel.bat`.

## Convenções

- Código, nomes e textos da interface em português; nomes de variáveis em snake_case sem acento.
- Tempos internos em minutos; exibir em horas ou dias úteis conforme seletor.
- Datas sempre `datetime64`; mês de referência = mês do término da atividade.
- Commits só com pedido explícito do autor; o push é feito por ele.
- Repositório público: PDFs, imagens (exceto `src/rt_dash/assets/`), `.txt`, planilhas e pacotes ficam fora do Git.
- Sem datas de solicitação ou histórico de pedidos neste arquivo: registre só regras e decisões vigentes.

## Perguntas em aberto

- Fonte para faltas (absenteísmo) do acelerador e CID por paciente.
- Exportação com as atividades de tomografia (ex.: "Tomografia Pelve"); as planilhas atuais não as trazem.

## Regras de negócio confirmadas

- Acelerador linear: atende das 07h00 às 22h30, vagas de 15 min; entre 10h–11h e 15h–16h as vagas são
  de 20 min, preferencialmente para inícios de tratamento. Capacidade = 54 + 6 = **60 vagas/dia** (930 min).
- Turno: **dia** = atendimentos até 18h45; **noite** = a partir das 19h00.
- Tomógrafo: não há agenda própria; estimar a ocupação pelas atividades de tomografia por sítio
  (ex.: "Tomografia Pelve"). Enquanto não houver essa exportação, usar `Importar TC e Fusao` como proxy.
