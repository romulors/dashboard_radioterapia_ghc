"""Blocos do painel: cada gráfico, tabela, cartão ou texto existe uma única vez na página.

As abas das três visões (`app/visoes.py`) são listas destes blocos; `assets/visoes.js` mostra, esconde e reordena os
blocos ao trocar de aba ou de visão. Os callbacks ficam nos módulos de `pages`.
"""

from __future__ import annotations

import dash_ag_grid as dag
import dash_bootstrap_components as dbc
from dash import dcc, html

from rt_dash.app import visoes as vs
from rt_dash.app.components import cartao, grafico, kpi, linha_menu
from rt_dash.app.context import AppContext
from rt_dash.app.pages import atendimento, atividades, jornada, produtividade, visao_geral
from rt_dash.domain.activities import ETAPAS_FLUXO
from rt_dash.metrics import REGISTRO
from rt_dash.metrics.gestao import CATEGORIAS_6M, INDICADORES, SCORECARD, SITUACOES_ACAO
from rt_dash.viz.theme import rotulo_mes

# ---------------------------------------------------------------- gráficos: título e subtítulo do cartão
CARTOES: dict[str, tuple[str, str | None, int | None]] = {
    "g-vg-res-novos": ("Pacientes novos por mês", "Pacientes distintos que iniciaram tratamento no acelerador", 320),
    "g-vg-res-fluxo": (
        "Distribuição entre Eletivos, Prioridades e Urgências",
        "Percentual dos planejamentos de cada mês por tipo de fluxo",
        320,
    ),
    "g-vg-res-turno": ("Sessões de radioterapia – dia e noite", "Dia: até 18h45 · Noite: a partir das 19h", 320),
    "g-vg-res-sitio": (
        "Pacientes tratados por sítio",
        "Pacientes distintos no período · 15 sítios com mais pacientes",
        320,
    ),
    "g-sc-ocupacao": (
        "Ocupação do acelerador frente à meta",
        "Barra = mês de referência · faixa cinza = meta · traço = limite inferior",
        120,
    ),
    "g-sc-prazo": ("Tarefas no prazo frente à meta", "Barra = mês de referência · traço = meta (se definida)", 120),
    "g-sc-winloss": ("Meses dentro (▲ ✓) e fora (▼ ✕) da meta", "Um símbolo por mês para cada indicador com meta", 210),
    "g-al-ocupacao": (
        "Taxa de ocupação do acelerador linear",
        "Sessões ÷ (vagas/dia × dias com atendimento) · meta 80–85% (faixa)",
        None,
    ),
    "g-prod-inicios": (
        "Pacientes (sítios) que iniciaram tratamento",
        "Pacientes distintos com 'Início do Tratamento' no mês · clique num mês para o mês de referência",
        None,
    ),
    "g-prod-fluxo": (
        "Planejamentos Eletivos, Prioridades e Urgências",
        "Ciclos de planejamento por mês da aprovação",
        None,
    ),
    "g-prod-turno": ("Sessões de radioterapia – dia e noite", "Dia: até 18h45 · Noite: a partir das 19h", None),
    "g-prod-sitio": ("Pacientes tratados por sítio no mês de referência", None, None),
    "g-nv-waffle": (
        "Composição dos planejamentos por tipo de fluxo",
        "Waffle: cada quadrado = 1% dos ciclos com TC importada no período",
        None,
    ),
    "g-nv-ridgeline": (
        "Distribuição mensal da duração do ciclo",
        "Ridgeline: um perfil por mês; o traço e o número marcam a mediana",
        None,
    ),
    "g-al-espera": (
        "Espera entre check-in e início do atendimento",
        "P9 · atendimentos com espera entre −60 e 240 min",
        None,
    ),
    "g-nv-barbell": (
        "Espera de dia e de noite por sítio",
        "Barbell: ● dia, ◆ noite; sítios com pelo menos 20 sessões em cada turno",
        None,
    ),
    "g-al-espera-hora": ("Espera por hora agendada", "Mediana e faixa P25–P75", None),
    "g-al-duracao-sitio": ("Duração da sessão por sítio", "P10 · 12 sítios com mais sessões", None),
    "g-al-duracao": ("Tempo médio de duração das sessões", None, None),
    "g-al-sessoes-trat": ("Número médio de sessões por tratamento", None, None),
    "g-nv-indice": ("Crescimento relativo das sessões de dia e de noite", "Índice: primeiro mês = 100", None),
    "g-nv-calendario": (
        "Sessões por dia no acelerador",
        "Calendário: semanas nas colunas, dias da semana nas linhas, sessões na célula",
        None,
    ),
    "g-am-funnel": (
        "Funil de planejamento",
        "Ciclos em cada etapa: iniciado, TC importada, aprovado, tratamento iniciado",
        None,
    ),
    "g-nv-wip": ("Ciclos abertos em planejamento", "Por dia: TC importada e plano ainda não aprovado", None),
    "g-nv-entradas": (
        "Entradas × saídas por semana",
        "Entradas = TC importada · saídas = plano aprovado · barras = saldo",
        None,
    ),
    "g-nv-idade": (
        "Há quanto tempo os ciclos abertos esperam",
        "Cada ponto é um ciclo sem aprovação no fim do período; linha = P90 histórico",
        None,
    ),
    "g-nv-fluxo-valor": (
        "Espera e execução por etapa",
        "Mediana por ciclo, em horas · espera hachurada · a espera pela TC conta na Simulação",
        None,
    ),
    "g-nv-controle": (
        "Carta de controle da duração do ciclo",
        "Valores individuais · LSC/LIC = média ± 2,66 × amplitude móvel · ✕ = fora dos limites",
        None,
    ),
    "g-nv-pareto": (
        "Pareto da espera por atividade",
        "Horas de espera somadas por atividade · em destaque as que somam até 80% da espera",
        None,
    ),
    "g-nv-dotstrip": ("Duração do ciclo por tipo de fluxo", "Cada ponto é um ciclo; o traço marca a mediana", None),
    "g-nv-lollipop": (
        "Ciclos com atraso por sítio",
        "% de ciclos com ao menos uma tarefa atrasada · sítios com 5 ou mais ciclos",
        None,
    ),
    "g-am-scatter-facetas": (
        "Duração do ciclo × tempo até a aprovação",
        "Tamanho = nº de atividades · ◆ = ciclo com atraso, ● = sem atraso",
        None,
    ),
}

# Destino do link "Ver detalhe" dos gráficos de resumo (bloco; a aba é a da visão aberta).
DETALHE_RESUMO = {
    "g-vg-res-novos": "g-prod-inicios",
    "g-vg-res-fluxo": "g-prod-fluxo",
    "g-vg-res-turno": "g-prod-turno",
    "g-vg-res-sitio": "g-prod-sitio",
}


def ir(bloco: str, rotulo: str, origem: str, classe: str = "link-aba") -> html.Button:
    """Botão que abre, na visão atual, a aba onde está o bloco (ou a própria aba, se `bloco` for um id de aba)."""
    return html.Button(
        rotulo, id={"type": "ir-aba", "aba": bloco, "origem": origem}, className=classe, n_clicks=0, type="button"
    )


def _grafico(id_: str) -> dbc.Card:
    titulo, sub, altura = CARTOES[id_]
    filhos = [grafico(id_, altura=altura)]
    if id_ in DETALHE_RESUMO:
        filhos.append(ir(DETALHE_RESUMO[id_], "Ver detalhe →", f"res-{id_}"))
    return cartao(titulo, *filhos, subtitulo=sub)


def _serie(id_: str) -> dbc.Card:
    ind = REGISTRO[id_]
    sub = ind.descricao or ind.nota
    sub = f"{sub} · {ind.unidade}" if sub else ind.unidade
    return cartao(ind.titulo, grafico(f"g-vg-{id_}"), subtitulo=sub)


def _linha_kpis(titulo: str, kpis: list[tuple[str, str]], antes=None) -> html.Section:
    filhos = [html.H2(titulo, className="bloco-titulo")]
    if antes is not None:
        filhos.append(antes)
    filhos.append(html.Div([kpi(i, t) for i, t in kpis], className="linha-kpis"))
    return html.Section(filhos, className="bloco-kpis")


# ---------------------------------------------------------------- cartões de indicador (preenchidos por callback)
GRUPOS_CARTOES: dict[str, tuple[str, str, list[str]]] = {
    "entrada": (
        "Indicadores da Entrada",
        "Recepção e Simulação (TC) · mês de referência",
        ["ocupacao_tc", "planejamentos", "pacientes_planejamento"],
    ),
    "planejamento": (
        "Indicadores do Planejamento",
        "Planejamento, Pré-Tratamento e Controle de Qualidade",
        ["no_prazo", "lead_time", "ate_tratamento"],
    ),
    "tratamento": (
        "Indicadores do Tratamento",
        "Acelerador linear · mês de referência",
        ["ocupacao_al", "sessoes", "duracao_sessao", "pacientes_novos", "espera_checkin"],
    ),
    "paciente": (
        "Paciente e sociedade",
        "Acesso ao tratamento e tempo até tratar",
        ["pacientes_novos", "ate_tratamento", "espera_checkin"],
    ),
    "processos": ("Processos internos", "Prazo e duração do planejamento", ["no_prazo", "lead_time", "planejamentos"]),
    "recursos": (
        "Capacidade e recursos",
        "Uso do acelerador e do tomógrafo",
        ["ocupacao_al", "ocupacao_tc", "sessoes", "duracao_sessao"],
    ),
    "dados": ("Aprendizado e qualidade dos dados", "Completude dos registros do Aria no período filtrado", []),
}


def _cartoes(grupo: str) -> html.Section:
    titulo, nota, _ = GRUPOS_CARTOES[grupo]
    return html.Section(
        [
            html.Div(
                [html.H2(titulo, className="bloco-titulo"), html.Span(nota, className="bloco-nota")],
                className="bloco-cab",
            ),
            html.Div(id={"type": "cartoes", "grupo": grupo}, className="grade-cartoes"),
        ],
        className="bloco-cartoes" + (" perspectiva" if grupo in ("paciente", "processos", "recursos", "dados") else ""),
    )


# ---------------------------------------------------------------- cadeia de valor (visão Fluxo de valor)
ETAPAS_CADEIA = [
    ("Entrada", "Recepção e Simulação (TC)", "cartoes-entrada"),
    ("Planejamento", "Planejamento, Pré-Tratamento e Controle de Qualidade", "cartoes-planejamento"),
    ("Tratamento", "Sessões no acelerador linear", "cartoes-tratamento"),
]


def _cadeia() -> html.Section:
    etapas = []
    for n, (nome, detalhe, destino) in enumerate(ETAPAS_CADEIA, 1):
        chave = nome.lower()
        etapas.append(
            html.Li(
                [
                    html.Button(
                        [
                            html.Span(id=f"cadeia-{chave}-sinal", className="cadeia-sinal"),
                            html.Span(
                                [html.Span(f"{n}. ", className="visually-hidden"), nome], className="cadeia-nome"
                            ),
                            html.Span(detalhe, className="cadeia-detalhe"),
                        ],
                        id={"type": "ir-aba", "aba": destino, "origem": f"cadeia-{chave}"},
                        n_clicks=0,
                        type="button",
                        className="cadeia-etapa",
                        **{"aria-label": f"Etapa {n}: {nome}. Abrir a aba da etapa."},
                    ),
                    html.Ul(id=f"cadeia-{chave}-itens", className="cadeia-itens"),
                ],
                className="cadeia-coluna",
            )
        )
    return html.Section(
        [
            html.Ol(etapas, className="cadeia", **{"aria-label": "Macroprocessos, na ordem do caminho do paciente"}),
            html.P(
                ["A Jornada do Paciente atravessa as três etapas. ", ir("v-jornada", "Abrir a Jornada →", "cadeia-jo")],
                className="nota cadeia-nota",
            ),
        ],
        className="bloco-cadeia",
    )


# ---------------------------------------------------------------- roteiros (Guia de cada visão)
PERGUNTAS_NEGOCIO = [
    ("Como evoluiu a quantidade de planejamentos concluídos em 2026?", "serie-planejamentos"),
    ("Como se distribuem os planejamentos entre Urgência, Prioridade e Eletivo?", "g-prod-fluxo"),
    ("Quais atividades do planejamento levam mais tempo?", "g-at-barras"),
    ("Como a duração das atividades varia entre os tipos de fluxo?", "g-at-box"),
    ("Quais atividades têm maior variabilidade de tempo?", "kpis-at"),
    ("Como evoluiu o tempo de execução das atividades mês a mês?", "g-at-tendencia"),
    ("Qual percentual das tarefas é concluído no prazo?", "serie-no_prazo"),
    ("Quais atividades têm os maiores atrasos?", "g-nv-lollipop"),
    ("Quanto o paciente espera entre o check-in e o início do atendimento?", "g-al-espera"),
    ("Qual a duração média dos atendimentos por tipo de tratamento?", "g-al-duracao-sitio"),
]
DETALHE_ETAPA = {
    "Recepção": "cadastro e escolha do fluxo",
    "Simulação": "TC de planejamento e importação",
    "Planejamento": "contornos, cálculo e aprovação",
    "Pré-Tratamento": "ficha, prescrição e agenda",
    "Controle de Qualidade": "verificação física do plano",
    "Tratamento": "sessões no acelerador linear",
}
ETAPAS_ROTEIRO = [*ETAPAS_FLUXO, "Tratamento"]
ETAPA_DA_PERGUNTA = {
    2: "Recepção",
    3: "Planejamento",
    4: "Planejamento",
    5: "Planejamento",
    6: "Pré-Tratamento",
    8: "Pré-Tratamento",
    1: "Controle de Qualidade",
    7: "Controle de Qualidade",
    9: "Tratamento",
    10: "Tratamento",
}
TAMBEM_NA_ETAPA = {
    "Recepção": [("Ciclos abertos e entradas × saídas", "g-nv-entradas")],
    "Simulação": [("Espera pela TC", "g-nv-fluxo-valor"), ("Ocupação do tomógrafo", "serie-ocupacao_tomografo")],
    "Tratamento": [("Ocupação do acelerador", "g-al-ocupacao"), ("Sessões dia × noite", "g-prod-turno")],
}


def _destino(visao: str, bloco: str) -> tuple[str, str]:
    """(origem com o indicador em análise, se a Gestão mensal precisar trocar de indicador; rótulo da aba)."""
    aba, kpi = vs.localizar(visao, bloco)
    if aba is None:
        return "", ""
    return (f"kpi={kpi}" if kpi else ""), vs.ABA_POR_ID[aba].rotulo


def _roteiro(visao: str) -> html.Ol:
    colunas = []
    for n, etapa in enumerate(ETAPAS_ROTEIRO, 1):
        itens = []
        for i, (texto, bloco) in enumerate(PERGUNTAS_NEGOCIO, 1):
            if ETAPA_DA_PERGUNTA.get(i) != etapa:
                continue
            extra, rotulo = _destino(visao, bloco)
            itens.append(
                html.Li(
                    html.Button(
                        [
                            html.Span(str(i), className="pergunta-num", **{"aria-hidden": "true"}),
                            html.Span(texto, className="roteiro-texto"),
                            html.Span(rotulo, className="roteiro-aba"),
                        ],
                        id={
                            "type": "ir-aba",
                            "aba": bloco,
                            "origem": f"{visao}-perg-{i}{'-' + extra if extra else ''}",
                        },
                        n_clicks=0,
                        type="button",
                        className="roteiro-pergunta",
                        **{"aria-label": f"Pergunta {i}: {texto} Abrir {rotulo}."},
                    )
                )
            )
        for j, (texto, bloco) in enumerate(TAMBEM_NA_ETAPA.get(etapa, [])):
            extra, rotulo = _destino(visao, bloco)
            itens.append(
                html.Li(
                    html.Button(
                        [texto, " → ", rotulo],
                        id={
                            "type": "ir-aba",
                            "aba": bloco,
                            "origem": f"{visao}-tambem-{n}-{j}{'-' + extra if extra else ''}",
                        },
                        n_clicks=0,
                        type="button",
                        className="roteiro-tambem",
                    )
                )
            )
        colunas.append(
            html.Li(
                [
                    html.Div(
                        [
                            html.H3([html.Span(f"{n}. ", className="visually-hidden"), etapa]),
                            html.Span(DETALHE_ETAPA[etapa], className="roteiro-detalhe"),
                        ],
                        className="roteiro-etapa" + (" roteiro-etapa-final" if etapa == "Tratamento" else ""),
                    ),
                    html.Ul(itens, className="roteiro-itens") if itens else html.P("Sem pergunta.", className="nota"),
                ],
                className="roteiro-coluna",
            )
        )
    return html.Ol(colunas, className="roteiro", **{"aria-label": "Etapas do serviço, em ordem, com as perguntas"})


RITO_REUNIAO = [
    (
        "m-como",
        "1. Como estamos?",
        "Verificar",
        "Leia o scorecard e os desvios do mês. Escolha um indicador fora da meta e clique em “Investigar”.",
    ),
    (
        "m-onde",
        "2. Onde está o problema?",
        "Análise do fenômeno",
        "Estratifique o desvio: em que mês, tipo de fluxo, sítio, turno ou etapa ele aparece? Use os filtros do menu.",
    ),
    (
        "m-porque",
        "3. Por quê?",
        "Análise do processo",
        "Desça às atividades e aos pacientes. Registre as causas nos 6M "
        "(método, mão de obra, máquina, material, medida, meio ambiente).",
    ),
    (
        "m-acao",
        "4. O que fazer?",
        "Planejar e executar",
        "Registre a ação em 5W2H: o quê, por quê, quem, quando, onde, "
        "como e quanto. Na reunião seguinte, verifique as ações atrasadas.",
    ),
]


def _roteiro_visao(visao: str) -> html.Section:
    v = vs.VISOES[visao]
    filhos = [
        html.Div(
            [html.H2(f"Visão {v.nome}", className="bloco-titulo"), html.Span(v.descricao, className="bloco-nota")],
            className="bloco-cab",
        )
    ]
    if visao == "mensal":
        filhos.append(
            html.Ol(
                [
                    html.Li(
                        [
                            html.Div([html.Strong(titulo), html.Span(fase, className="rito-fase")]),
                            html.P(texto),
                            ir(aba, "Abrir →", f"rito-{aba}"),
                        ],
                        className="rito-passo",
                    )
                    for aba, titulo, fase, texto in RITO_REUNIAO
                ],
                className="rito",
                **{"aria-label": "Roteiro da reunião mensal"},
            )
        )
    filhos += [
        html.H3("O caminho do paciente e onde cada pergunta é respondida nesta visão", className="bloco-subtitulo"),
        _roteiro(visao),
    ]
    return html.Section(filhos, className="bloco-roteiro")


# ---------------------------------------------------------------- fichas técnicas (visão Por atores)
POLARIDADE = {
    "acima": "Quanto maior, melhor",
    "abaixo": "Quanto menor, melhor",
    "faixa": "Dentro da faixa",
    "neutra": "Acompanhamento",
}


def _texto_meta(ctx: AppContext, chave: str) -> str:
    ind = INDICADORES[chave]
    meta = ind.meta(ctx.settings)
    if meta is None:
        return "Sem meta definida"

    def f(v):
        return f"{v * 100:.0f}%" if ind.pct else f"{v:g}"

    if isinstance(meta, tuple | list):
        return f"{f(meta[0])} a {f(meta[1])}" if ind.polaridade == "faixa" else f"acima de {f(meta[0])}"
    return f"{'acima' if ind.polaridade == 'acima' else 'abaixo'} de {f(meta)}"


def _fichas(ctx: AppContext) -> html.Section:
    colunas = ["Indicador", "Nível", "Perspectiva", "Cálculo", "Meta", "Polaridade", "Dono", "Periodicidade"]
    linhas = []
    for chave, ind in INDICADORES.items():
        reg = REGISTRO.get(ind.serie)
        calculo = (reg.descricao or reg.nota or "") if reg else ""
        linhas.append(
            html.Tr(
                [
                    html.Th(ind.nome, scope="row"),
                    html.Td(html.Span(ind.nivel, className=f"nivel nivel-{ind.nivel.lower()}")),
                    html.Td(ind.perspectiva),
                    html.Td(calculo, className="ficha-calculo"),
                    html.Td(_texto_meta(ctx, chave)),
                    html.Td(POLARIDADE[ind.polaridade]),
                    html.Td(ind.dono),
                    html.Td(ind.periodicidade),
                ]
            )
        )
    return html.Section(
        [
            html.Div(
                [
                    html.H2("Fichas técnicas dos indicadores", className="bloco-titulo"),
                    html.Span(
                        "KRI = resultado-chave (direção) · KPI = desempenho (coordenação) · PI = indicador de "
                        "processo (equipe)",
                        className="bloco-nota",
                    ),
                ],
                className="bloco-cab",
            ),
            html.Div(
                html.Table(
                    [
                        html.Caption("Definição, meta, dono e periodicidade de cada indicador"),
                        html.Thead(html.Tr([html.Th(c, scope="col") for c in colunas])),
                        html.Tbody(linhas),
                    ],
                    className="tabela-fichas",
                ),
                className="tabela-rolavel",
            ),
        ],
        className="cartao-sobre",
    )


# ---------------------------------------------------------------- Gestão mensal: investigação e plano de ação
def _investigacao(sufixo: str) -> html.Section:
    return html.Section(
        id=f"investigacao-{sufixo}-texto", className="faixa-investigacao", role="status", **{"aria-live": "polite"}
    )


def _plano_form() -> dbc.Card:
    def campo(rotulo, controle, alvo):
        return html.Div([html.Label(rotulo, htmlFor=alvo, className="form-rotulo"), controle], className="form-campo")

    opcoes_kpi = [{"label": INDICADORES[k].curto, "value": k} for k in SCORECARD] + [
        {"label": "Outro / geral", "value": "geral"}
    ]
    return cartao(
        "Nova ação (5W2H)",
        html.Div(
            [
                campo(
                    "Indicador",
                    dcc.Dropdown(
                        id="plano-indicador",
                        options=opcoes_kpi,
                        value=vs.KPI_INICIAL,
                        clearable=False,
                        searchable=False,
                    ),
                    "plano-indicador",
                ),
                campo("O quê *", dbc.Input(id="plano-o-que", placeholder="Ação a executar"), "plano-o-que"),
                campo(
                    "Por quê (causa)",
                    dbc.Input(id="plano-por-que", placeholder="Causa que a ação ataca"),
                    "plano-por-que",
                ),
                campo(
                    "Categoria da causa (6M)",
                    dcc.Dropdown(
                        id="plano-categoria", options=CATEGORIAS_6M, value="Método", clearable=False, searchable=False
                    ),
                    "plano-categoria",
                ),
                html.Div(
                    [
                        campo("Quem *", dbc.Input(id="plano-quem", placeholder="Responsável"), "plano-quem"),
                        campo("Quando *", dbc.Input(id="plano-quando", type="date"), "plano-quando"),
                    ],
                    className="form-duplo",
                ),
                html.Div(
                    [
                        campo("Onde", dbc.Input(id="plano-onde", placeholder="Setor ou etapa"), "plano-onde"),
                        campo("Quanto", dbc.Input(id="plano-quanto", placeholder="Custo ou esforço"), "plano-quanto"),
                    ],
                    className="form-duplo",
                ),
                campo("Como", dbc.Input(id="plano-como", placeholder="Passos principais"), "plano-como"),
                html.Button(
                    "Adicionar ação", id="plano-adicionar", type="button", className="btn botao-ghc mt-2", n_clicks=0
                ),
                html.Div(id="plano-msg", className="plano-msg", role="status", **{"aria-live": "polite"}),
            ],
            className="plano-form",
        ),
        subtitulo="* obrigatório · salvo em data/plano_acao.csv neste computador",
    )


COLUNAS_GRADE_PLANO = [
    {"field": "id", "headerName": "#", "width": 60, "editable": False},
    {"field": "indicador_nome", "headerName": "Indicador", "width": 140, "editable": False},
    {"field": "o_que", "headerName": "O quê", "width": 220},
    {"field": "por_que", "headerName": "Por quê", "width": 180},
    {
        "field": "categoria",
        "headerName": "6M",
        "width": 120,
        "cellEditor": "agSelectCellEditor",
        "cellEditorParams": {"values": CATEGORIAS_6M},
    },
    {"field": "quem", "headerName": "Quem", "width": 120},
    {"field": "quando", "headerName": "Quando", "width": 115},
    {
        "field": "situacao",
        "headerName": "Situação",
        "width": 130,
        "cellEditor": "agSelectCellEditor",
        "cellEditorParams": {"values": SITUACOES_ACAO},
        "cellClassRules": {"celula-atraso": "params.data.atrasada"},
    },
    {"field": "onde", "headerName": "Onde", "width": 120},
    {"field": "como", "headerName": "Como", "width": 180},
    {"field": "quanto", "headerName": "Quanto", "width": 100},
    {"field": "criado_em", "headerName": "Criada em", "width": 135, "editable": False},
]


def _plano_grid() -> dbc.Card:
    return cartao(
        "Plano de ação",
        dag.AgGrid(
            id="grid-plano",
            columnDefs=COLUNAS_GRADE_PLANO,
            rowData=[],
            defaultColDef={"sortable": True, "filter": True, "resizable": True, "editable": True},
            dashGridOptions={
                "rowSelection": {"mode": "multiRow", "checkboxes": True, "headerCheckbox": True},
                "pagination": True,
                "paginationPageSize": 12,
                "singleClickEdit": True,
                "stopEditingWhenCellsLoseFocus": True,
            },
            getRowId="params.data.id",
            csvExportParams={"fileName": "plano_acao.csv"},
            style={"height": "430px"},
            className="ag-theme-alpine",
        ),
        html.Div(
            [
                html.Button(
                    "Excluir selecionadas", id="plano-excluir", type="button", className="link-limpar", n_clicks=0
                ),
                html.Button("Exportar CSV", id="plano-exportar", type="button", className="link-limpar", n_clicks=0),
            ],
            className="plano-acoes",
        ),
        subtitulo="Clique numa célula para editar (situação, prazo, responsável); a alteração é salva na hora · "
        "situação em vermelho = prazo vencido",
    )


# ---------------------------------------------------------------- Sobre
REFERENCIAS = [
    "PMI. PMBOK Guide, 7ª ed. — domínio de desempenho de Medição (indicadores de tendência e de resultado, metas).",
    "Kaplan, R. S.; Norton, D. P. A estratégia em ação: Balanced Scorecard (perspectivas e mapa estratégico).",
    "Campos, V. F. Gerenciamento da rotina do trabalho do dia a dia (PDCA, análise de fenômeno e de processo, 5W2H).",
    "ABPMP. BPM CBOK — gestão por processos de negócio; Rother e Shook, Aprendendo a enxergar (fluxo de valor).",
    "W3C. Web Content Accessibility Guidelines (WCAG) 2.2, nível AA.",
    "ETSI. EN 301 549 — requisitos de acessibilidade para produtos e serviços de TIC (cláusulas 9 e 11).",
    "Financial Times / Andy Kriebel. Visual Vocabulary. Ken e Kevin Flerlage. Tableau Chart Catalog.",
    "oHub. Paleta e acessibilidade em dashboards.",
]

ACESSIBILIDADE = [
    ("⌨", "Teclado", "Tab e Shift+Tab percorrem o menu, os filtros e os controles dos gráficos."),
    ("↷", "Pular para o conteúdo", "É o primeiro item ao pressionar Tab."),
    (
        "◐",
        "Alto contraste",
        "O interruptor ao lado da marca, no topo do menu, troca o gradiente por cores sólidas, hachuras, traços e "
        "símbolos. A escolha fica salva neste navegador.",
    ),
    (
        "▤",
        "Texto e tabela",
        "Cada gráfico tem um resumo em texto e o botão “Ver dados em tabela” com os mesmos valores.",
    ),
    ("✓", "Não só cor", "Situações frente à meta usam ícone e palavra (✓ ! ✕)."),
    (
        "i",
        "Ícone de informação",
        "O ⓘ de cada gráfico explica o cálculo, a meta e a tolerância; abre com o mouse ou o "
        "foco do teclado, e Esc fecha.",
    ),
    (
        "⇄",
        "Outras visualizações",
        "O ⇄ mostra os mesmos dados em outro tipo de gráfico; o índice (ex.: 2/4) diz qual está na tela.",
    ),
]


def _fato(rotulo: str, valor) -> html.Div:
    return html.Div(
        [html.Span(rotulo, className="fato-rotulo"), html.Span(valor, className="fato-valor")], className="fato"
    )


def _cartao_sobre(titulo: str, nota: str, *filhos, classe: str = "") -> html.Section:
    return html.Section(
        [html.H2(titulo, className="secao-titulo"), html.P(nota, className="secao-nota"), *filhos],
        className=f"cartao-sobre {classe}".strip(),
    )


def _situacao(codigo: str, texto: str) -> html.Span:
    icone = {"ok": "✓", "aviso": "!", "falta": "✕", "sem": "–"}[codigo]
    return html.Span(
        [html.Span(icone, className="situacao-icone", **{"aria-hidden": "true"}), " ", texto],
        className=f"situacao situacao-{codigo}",
    )


def _sobre(ctx: AppContext) -> html.Div:
    st = ctx.settings
    ini, fim = rotulo_mes(ctx.meses[0]), rotulo_mes(ctx.meses[-1])

    def n(v):
        return f"{v:,}".replace(",", ".")

    prazos = " · ".join(
        f"{k} {v} dia{'s' if v > 1 else ''} út{'eis' if v > 1 else 'il'}"
        for k, v in st.prazo_planejamento_dias_uteis.items()
    )
    definicoes = [
        ("Ciclo de planejamento", "Da importação da TC até a última atividade antes do próximo ciclo."),
        (
            "Tipo de fluxo",
            "Eletivo, Prioridade, Urgência, Braquiterapia e Retomografado (pelo nome da tarefa no Aria).",
        ),
        ("Prazo do planejamento", prazos + "."),
        ("Turno", "Dia: atendimentos agendados até 18h45. Noite: a partir das 19h."),
        (
            "Capacidade do acelerador",
            f"{st.acelerador.vagas_por_dia} vagas por dia, das {st.acelerador.abertura:%H:%M} "
            f"às {st.acelerador.fechamento:%H:%M}.",
        ),
        (
            "Visões",
            "Fluxo de valor (por etapa do caminho do paciente), Por atores (por nível de decisão) e Gestão "
            "mensal (PDCA, com plano de ação). Escolha no topo do menu.",
        ),
    ]
    metas = [
        (INDICADORES[k].nome, ("ok" if INDICADORES[k].meta(st) is not None else "sem", _texto_meta(ctx, k)))
        for k in SCORECARD
    ]
    qualidade = [
        ("ok", f"Período coberto: {ini} a {fim}. Dados anonimizados do Sistema Aria."),
        (
            "ok",
            f"{n(len(ctx.ds.ciclos))} ciclos de planejamento, {n(len(ctx.ds.jornada))} atividades e "
            f"{n(len(ctx.ds.sessoes))} agendamentos no acelerador.",
        ),
        ("falta", "Faltas no acelerador e CID por paciente: sem fonte de dados até agora."),
        ("aviso", "Tomografia sem agenda própria: a ocupação é estimada por “Importar TC e Fusao”."),
        ("aviso", "Sessões acima de 60 min são tratadas como erro de registro."),
    ]
    icone_q = {"ok": ("✓", "dado completo"), "aviso": ("!", "estimativa"), "falta": ("✕", "sem fonte")}
    return html.Div(
        className="sobre",
        children=[
            html.Section(
                className="sobre-hero",
                children=[
                    html.H2("Sobre o painel", className="secao-titulo"),
                    html.P(
                        "Acompanhar o fluxo de planejamento e tratamento do Serviço de Radioterapia do Grupo "
                        "Hospitalar Conceição (100% SUS), paciente a paciente e ciclo a ciclo, com o tempo entre as "
                        "atividades como informação central.",
                        className="sobre-objetivo",
                    ),
                    html.Div(
                        [
                            _fato("Autoria", "Romulo Rocha Santos · disciplina de Visualização de Dados"),
                            _fato("Fonte", "Sistema Aria · exportações anonimizadas"),
                            _fato("Período", f"{ini} a {fim}"),
                            _fato("Tecnologia", "Python · Plotly Dash · Bootstrap · AG Grid · pandas"),
                            _fato(
                                "Código-fonte",
                                html.A(
                                    "github.com/romulors/dashboard_radioterapia_ghc",
                                    href="https://github.com/romulors/dashboard_radioterapia_ghc",
                                    target="_blank",
                                    rel="noopener",
                                ),
                            ),
                        ],
                        className="sobre-fatos",
                    ),
                ],
            ),
            html.Div(
                className="sobre-grade",
                children=[
                    _cartao_sobre(
                        "Definições",
                        "Regras de negócio usadas nos cálculos (config/settings.yaml).",
                        html.Dl([x for d, t in definicoes for x in (html.Dt(d), html.Dd(t))], className="sobre-pares"),
                    ),
                    _cartao_sobre(
                        "Metas",
                        "Valores que o serviço quer atingir.",
                        html.Ul(
                            [html.Li([html.Span(m), _situacao(*sit)], className="sobre-meta") for m, sit in metas],
                            className="sobre-lista",
                        ),
                        html.H2("Qualidade e limites dos dados", className="secao-titulo mt-3"),
                        html.P("O que o painel cobre e o que ainda falta.", className="secao-nota"),
                        html.Ul(
                            [
                                html.Li(
                                    [
                                        html.Span(
                                            icone_q[c][0],
                                            className=f"q-icone q-{c}",
                                            title=icone_q[c][1],
                                            **{"aria-label": icone_q[c][1]},
                                        ),
                                        html.Span(t),
                                    ],
                                    className="sobre-qualidade",
                                )
                                for c, t in qualidade
                            ],
                            className="sobre-lista",
                        ),
                    ),
                    _cartao_sobre(
                        "Acessibilidade",
                        "Segue a WCAG 2.2 nível AA (base da EN 301 549).",
                        html.Ul(
                            [
                                html.Li(
                                    [
                                        html.Span(i, className="a11y-icone", **{"aria-hidden": "true"}),
                                        html.Div([html.Strong(t), html.Span(d)]),
                                    ],
                                    className="sobre-a11y",
                                )
                                for i, t, d in ACESSIBILIDADE
                            ],
                            className="sobre-lista",
                        ),
                    ),
                ],
            ),
            _cartao_sobre(
                "Referências",
                "Base metodológica para os indicadores, as visões, os gráficos e a acessibilidade.",
                html.Ol([html.Li(r) for r in REFERENCIAS], className="sobre-refs"),
                classe="mt-3",
            ),
        ],
    )


# ---------------------------------------------------------------- opções do menu e modo apresentação
def opcoes_menu(ctx: AppContext) -> dict[str, list]:
    """Opções que aparecem no menu, abaixo dos filtros, conforme os blocos da aba aberta."""
    meses = [{"label": rotulo_mes(m), "value": m.strftime("%Y-%m")} for m in ctx.meses]
    return {
        "mes": [
            linha_menu(
                "Mês de referência",
                dcc.Dropdown(
                    id="prod-mes",
                    options=meses,
                    value=meses[-1]["value"],
                    clearable=False,
                    searchable=False,
                    className="dd-filtro",
                ),
                alvo="prod-mes",
                title="Mês dos cartões, do scorecard e dos desvios, comparado à meta",
            )
        ],
        "atividades": atividades.opcoes(ctx),
        "jornada": jornada.opcoes(ctx),
        "pdca": [
            linha_menu(
                "Em análise",
                dcc.Dropdown(
                    id="pdca-kpi",
                    options=[{"label": INDICADORES[k].curto, "value": k} for k in SCORECARD],
                    value=vs.KPI_INICIAL,
                    clearable=False,
                    searchable=False,
                    className="dd-filtro dd-largo",
                ),
                alvo="pdca-kpi",
                title="Indicador investigado nas abas 2, 3 e 4",
            )
        ],
    }


def modal_apresentacao() -> dbc.Modal:
    return dbc.Modal(
        [
            dbc.ModalHeader(dbc.ModalTitle("Indicadores Radioterapia · formato de apresentação")),
            dbc.ModalBody(
                [
                    html.Div(
                        [html.H2(REGISTRO[i].titulo, className="slide-titulo"), grafico(f"g-ap-{i}")], className="slide"
                    )
                    for i in visao_geral.APRESENTACAO
                ]
                + [
                    html.Div(
                        [html.H2("Pacientes tratados por sítio", className="slide-titulo"), grafico("g-ap-sitios")],
                        className="slide",
                    )
                ]
            ),
        ],
        id="vg-modal",
        fullscreen=True,
        is_open=False,
    )


# ---------------------------------------------------------------- registro de todos os blocos
def montar_blocos(ctx: AppContext) -> dict:
    """Nome do bloco → componente. Cada nome aparece uma vez na página."""
    blocos: dict = {g: _grafico(g) for g in CARTOES}
    blocos.update({f"serie-{i}": _serie(i) for i in REGISTRO})
    blocos.update(atividades.blocos(ctx))
    blocos["jornada"] = jornada.layout(ctx)
    blocos.update(
        {
            "kpis-producao": _linha_kpis(
                "Produção do mês de referência (contra a média dos 6 meses anteriores)", produtividade.KPIS
            ),
            "kpis-planej": _linha_kpis("Planejamento no período filtrado", visao_geral.KPIS),
            "kpis-al": _linha_kpis("Acelerador linear no período filtrado", atendimento.KPIS),
            "scorecard": cartao(
                "Scorecard do mês",
                html.Div(id="sc-tabela", className="tabela-rolavel"),
                subtitulo="Valor, meta, situação (ícone e palavra) e tendência de cada indicador com meta",
            ),
            "desvios": cartao(
                "Desvios do mês",
                html.Div(id="desvios-lista", className="desvios"),
                subtitulo="Indicadores fora ou perto do limite da meta, do maior desvio para o menor",
            ),
            "cadeia": _cadeia(),
            **{f"cartoes-{g}": _cartoes(g) for g in GRUPOS_CARTOES},
            **{f"roteiro-{v}": _roteiro_visao(v) for v in vs.VISOES},
            "fichas": _fichas(ctx),
            "sobre": _sobre(ctx),
            "investigacao-onde": _investigacao("onde"),
            "investigacao-porque": _investigacao("porque"),
            "espinha": cartao(
                "Espinha de peixe: causas registradas (6M)",
                html.Div(id="espinha-conteudo", className="espinha"),
                subtitulo="Causas do plano de ação para o indicador em análise · registre novas em “4. O que fazer?”",
            ),
            "plano-resumo": html.Div(id="plano-resumo-conteudo", className="linha-kpis plano-resumo"),
            "plano-form": _plano_form(),
            "plano-grid": _plano_grid(),
        }
    )
    for nome, (titulo, nota) in vs.cabecalhos().items():
        filhos = [html.H2(titulo, className="secao-titulo")]
        if nota:
            filhos.append(html.P(nota, className="secao-nota"))
        blocos[nome] = html.Div(filhos, className="bloco-secao")
    return blocos


# Blocos só de texto e links (~600 componentes): entram na página quando aparecem pela primeira vez, para a carga
# inicial não pagar por eles (ver `main._registrar_adiados`).
BLOCOS_ADIADOS = ("sobre", "fichas", *(f"roteiro-{v}" for v in vs.VISOES))


def grade(ctx: AppContext, adiados: dict | None = None) -> html.Div:
    """Todos os blocos numa grade de 12 colunas, ocultos até `assets/visoes.js` montar a aba aberta. Se `adiados` é
    dado, os blocos de BLOCOS_ADIADOS vão vazios e o conteúdo deles fica nesse dicionário."""
    filhos = []
    for nome, c in montar_blocos(ctx).items():
        if adiados is not None and nome in BLOCOS_ADIADOS:
            adiados[nome], c = c, None
        filhos.append(html.Div(c, id=f"bl-{nome}", className="bloco", hidden=True))
    return html.Div(filhos, id="grade-blocos", className="grade-blocos")
