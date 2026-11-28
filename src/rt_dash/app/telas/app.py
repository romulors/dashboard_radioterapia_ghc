"""Telas de indicadores: segundo app Dash, na rota /telas/, no mesmo servidor do painel clássico (/).

Menu lateral = tópicos; submenu = telas do tópico (com valor do mês, situação e minitendência); cada tela =
gráfico principal + leitura do mês + 3 gráficos menores, tudo dentro da janela (sem rolagem em 1366 × 768).

Só a tela aberta é desenhada: um callback (`desenhar`) lê a URL e o estado e devolve as 4 figuras, geradas pela
fábrica compartilhada `viz/graficos.py`. Clicar num mês (botões do topo ou pontos dos gráficos) troca o mês em
destaque; clicar num ciclo abre a Jornada; ⇄ troca a forma de cada gráfico (≥ 3 formas por gráfico).
"""

from __future__ import annotations

import base64
import json
from functools import lru_cache

import pandas as pd
from dash import ALL, Dash, Input, Output, State, dcc, html, no_update
from dash import ctx as dash_ctx
from flask import Flask

from rt_dash.app.carga import CacheSaidas, PreCarga, chave_de
from rt_dash.app.components import botao_acessibilidade, esperar_para_aplicar
from rt_dash.app.telas import dados as dados_tela
from rt_dash.app.telas import estrutura as es
from rt_dash.app.telas import perguntas as perguntas_tela
from rt_dash.config import Settings
from rt_dash.data import Dataset, Filtros
from rt_dash.domain.activities import FLUXOS_FILTRO
from rt_dash.metrics import telas as mt
from rt_dash.metrics.gestao import INDICADORES
from rt_dash.metrics.registry import ficha_tecnica
from rt_dash.viz import theme

PREFIXO = "/telas/"
PECAS = ("p", "m0", "m1", "m2")
GRAFICO_CFG = {"displayModeBar": False, "responsive": True}
TODOS = "todos"  # valor do filtro de fluxo da Jornada que mostra todos os ciclos
ICONE_STATUS = {"ok": "✓", "atencao": "!", "fora": "✕", "sem_meta": "–", "neutro": ""}

INDEX = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
{%metas%}
<title>{%title%}</title>
{%favicon%}
{%css%}
</head>
<body>
{%app_entry%}
<footer>
{%config%}
{%scripts%}
{%renderer%}
</footer>
</body>
</html>"""


# ---------------------------------------------------------------- componentes
def _icone(nome: str) -> html.Span:
    return html.Span(className=f"t-icone icone-{nome}", **{"aria-hidden": "true"})


def _cartao(k: str, principal: bool = False) -> html.Section:
    botoes = [
        html.Button(
            _icone("sync_alt"),
            id=f"t-alt-{k}",
            n_clicks=0,
            className="t-ic",
            type="button",
            title="Trocar a forma do gráfico",
            **{"aria-label": "Trocar a forma do gráfico"},
        )
    ]
    if principal:
        botoes.append(
            html.Button(
                _icone("open_in_full"),
                id="t-exp",
                className="t-ic t-exp",
                type="button",
                title="Ampliar o gráfico principal",
                **{"aria-label": "Ampliar"},
            )
        )
    return html.Section(
        id=f"t-card-{k}",
        className="t-cartao",
        children=[
            html.Div(
                className="t-cartao-cab",
                children=[
                    html.Span(
                        className="t-info",
                        tabIndex="0",
                        **{"aria-label": "Como é calculado"},
                        children=[_icone("info_i"), html.Span(id=f"t-info-{k}", className="t-dica", role="tooltip")],
                    ),
                    html.H3(id=f"t-tit-{k}"),
                    html.Span(id=f"t-altnome-{k}", className="t-altnome"),
                    *botoes,
                ],
            ),
            dcc.Graph(
                id=f"t-g-{k}",
                className="t-grafico",
                config=GRAFICO_CFG,
                responsive=True,
                style={"height": "100%", "width": "100%"},
            ),
        ],
    )


def _layout(opcoes_fluxo: list[dict] | None = None) -> html.Div:
    return html.Div(
        id="t-app",
        className="t-app",
        children=[
            dcc.Location(id="t-url", refresh=False),
            dcc.Store(id="t-mes", storage_type="session"),
            dcc.Store(id="t-ciclo", storage_type="session"),
            dcc.Store(id="t-meta", storage_type="session", data="pacientes_novos"),
            dcc.Store(id="t-alt", data={}),
            dcc.Store(id="t-fluxos-ok", data=[]),  # filtro de fluxo aplicado (t-fluxos após a espera)
            dcc.Store(id="t-pronto"),  # avisa telas.js que a tela nova chegou (fim do "carregando")
            html.Nav(
                className="t-menu",
                **{"aria-label": "Tópicos"},
                children=[
                    html.Div(
                        className="t-marca",
                        children=[
                            html.Img(src="/assets/ghc_icone.png", alt="GHC", className="t-logo"),
                            html.Span(["Radioterapia", html.Small("Painel de indicadores")], className="t-rotulo"),
                            botao_acessibilidade(),
                        ],
                    ),
                    html.Div(id="t-topicos", className="t-topicos"),
                    html.Div(
                        className="t-menu-rodape",
                        children=[
                            html.Div("Tipo de fluxo", className="t-rotulo t-legenda", id="t-fluxos-rot"),
                            dcc.Checklist(
                                id="t-fluxos",
                                options=[{"label": f, "value": f} for f in FLUXOS_FILTRO],
                                value=[],
                                className="t-rotulo t-fluxos",
                                labelClassName="t-fluxo",
                            ),
                            html.Div(
                                className="t-linha-rodape",
                                children=[
                                    html.Button(
                                        [_icone("recolher"), html.Span("Recolher menu", className="t-rotulo")],
                                        id="t-recolher",
                                        className="t-topico",
                                        type="button",
                                        **{"aria-label": "Recolher menu"},
                                    ),
                                    html.Button(
                                        _icone("config"),
                                        id="t-config",
                                        className="t-topico t-config",
                                        type="button",
                                        title="Servidor: desligar ou reiniciar",
                                        **{
                                            "aria-label": "Configurações do servidor",
                                            "aria-haspopup": "menu",
                                            "aria-expanded": "false",
                                            "aria-controls": "t-config-menu",
                                        },
                                    ),
                                ],
                            ),
                        ],
                    ),
                ],
            ),
            # Menu do ⚙ (assets/telas.js → rotas de app/servidor.py). Fora do menu verde, que corta o que transborda.
            html.Div(
                id="t-config-menu",
                className="t-config-menu",
                role="menu",
                hidden=True,
                children=[
                    html.Div("Backend Painel Radioterapia", className="t-config-tit"),
                    html.Div(id="t-config-info", className="t-config-info"),
                    html.Button("Reiniciar servidor", id="t-reiniciar", type="button", role="menuitem"),
                    html.Button("Desligar servidor", id="t-desligar", type="button", role="menuitem"),
                ],
            ),
            html.Div(id="t-aviso-servidor", className="t-aviso-servidor", role="status", hidden=True),
            html.Aside(id="t-sub", className="t-sub", **{"aria-label": "Telas do tópico"}),
            html.Main(
                id="t-tela",
                className="t-tela",
                children=[
                    html.Header(
                        className="t-cab",
                        children=[
                            html.Div(
                                className="t-tit",
                                children=[
                                    html.Div(id="t-migalha", className="t-migalha"),
                                    html.H1(id="t-titulo"),
                                    html.Div(id="t-pergunta", className="t-pergunta"),
                                ],
                            ),
                            # Modo ampliado: lista "Tela" no lugar do submenu (preenchida por assets/ampliado.js).
                            html.Div(id="t-amp-nav", className="t-amp-nav"),
                            html.Div(
                                id="t-meses", className="t-meses", role="group", **{"aria-label": "Mês em destaque"}
                            ),
                            html.Div(
                                id="t-ciclo-wrap",
                                className="t-ciclo",
                                children=[
                                    # Filtro do seletor: escolher o tipo de fluxo e só depois o paciente/ciclo.
                                    html.Label("Fluxo", htmlFor="t-ciclo-fluxo", className="t-migalha"),
                                    dcc.Dropdown(
                                        id="t-ciclo-fluxo",
                                        options=opcoes_fluxo or [{"label": "Todos", "value": TODOS}],
                                        value=TODOS,
                                        clearable=False,
                                        searchable=False,
                                        persistence=True,
                                        persistence_type="session",
                                        className="t-dropdown t-dropdown-fluxo",
                                    ),
                                    html.Label("Ciclo", htmlFor="t-ciclo-sel", className="t-migalha"),
                                    dcc.Dropdown(
                                        id="t-ciclo-sel",
                                        clearable=False,
                                        searchable=True,
                                        placeholder="Nenhum ciclo neste fluxo",
                                        className="t-dropdown",
                                    ),
                                ],
                            ),
                        ],
                    ),
                    # Modo ampliado: abas Indicador / gráficos menores, um por vez (assets/ampliado.js).
                    html.Div(
                        id="t-amp-abas",
                        className="t-amp-abas",
                        role="tablist",
                        hidden=True,
                        **{"aria-label": "Gráficos desta tela"},
                    ),
                    html.Div(
                        id="t-principal",
                        className="t-principal",
                        children=[
                            _cartao("p", principal=True),
                            html.Div(id="t-leitura", className="t-leitura", **{"aria-live": "polite"}),
                        ],
                    ),
                    html.Div(id="t-menores", className="t-menores", children=[_cartao(k) for k in PECAS[1:]]),
                    html.Div(id="t-especial", className="t-especial"),
                ],
            ),
        ],
    )


def _spark(valores: list[float] | None) -> html.Img | None:
    """Minitendência como SVG embutido (sem um gráfico Plotly por item do submenu)."""
    v = [x for x in (valores or []) if x == x]
    if len(v) < 2:
        return None
    w, h, lo, hi = 54, 22, min(v), max(v)
    r = (hi - lo) or 1
    pts = " ".join(
        f"{2 + i * (w - 4) / (len(v) - 1):.1f},{h - 3 - (x - lo) / r * (h - 6):.1f}" for i, x in enumerate(v)
    )
    ux, uy = pts.split(" ")[-1].split(",")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}">'
        f'<polyline fill="none" stroke="{theme.PALETA_GRADIENTE[3]}" '
        f'stroke-width="1.6" points="{pts}"/><circle cx="{ux}" cy="{uy}" r="2.6" fill="{theme.MARCA_MES}"/></svg>'
    )
    return html.Img(
        src="data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(), className="t-spark", alt=""
    )


def _leitura(lt: es.Leitura) -> list:
    filhos = [
        html.Div(lt.rotulo, className="t-lrot"),
        html.Div([lt.numero, html.Small(lt.unidade)] if lt.unidade else lt.numero, className="t-lnum"),
        html.Div(lt.meta, className="t-lmeta"),
    ]
    if lt.codigo != "sem_meta" and lt.situacao:
        filhos.append(html.Span(f"{ICONE_STATUS[lt.codigo]} {lt.situacao}", className=f"t-estado {lt.codigo}"))
    filhos.append(html.P(lt.frase, className="t-lfrase"))
    if lt.acao:
        filhos.append(dcc.Link(lt.acao[0], href=PREFIXO + lt.acao[1], className="t-lacao"))
    return filhos


def _tabela_html(df: pd.DataFrame) -> html.Table:
    return html.Table(
        className="t-tabela",
        children=[
            html.Thead(html.Tr([html.Th(c) for c in df.columns])),
            html.Tbody(
                [
                    html.Tr([html.Td("" if pd.isna(v) else str(v)) for v in linha])
                    for linha in df.itertuples(index=False)
                ]
            ),
        ],
    )


def _especial(tipo: str, st: Settings) -> list:
    if tipo == "fichas":
        metas = pd.DataFrame(
            [
                {
                    "Indicador": i.nome,
                    "Meta": es.texto_meta(k, st).replace("Meta: ", ""),
                    "Responsável": i.dono,
                    "Periodicidade": i.periodicidade,
                    "Etapa": i.etapa,
                }
                for k, i in INDICADORES.items()
            ]
        )
        return [
            html.Section(
                className="t-cartao t-texto", children=[html.H3("Indicadores-chave e metas"), _tabela_html(metas)]
            ),
            html.Section(
                className="t-cartao t-texto",
                children=[html.H3("Como cada indicador é calculado"), _tabela_html(ficha_tecnica())],
            ),
        ]
    return [
        html.Section(
            className="t-cartao t-texto",
            children=[
                html.H3("O que é"),
                html.P(
                    "Painel do fluxo de planejamento e tratamento da Radioterapia do GHC (SUS), com dados "
                    "do sistema Aria de março de 2025 a novembro de 2026, sem nomes de pacientes."
                ),
                html.P(
                    "Cada tela responde a uma pergunta. O gráfico grande mostra o indicador; o painel verde dá o "
                    "número do mês, a meta e a situação; os três gráficos menores explicam o porquê."
                ),
                html.H3("Como usar"),
                html.Ul(
                    [
                        html.Li("Escolha o tópico no menu verde e a tela no submenu claro."),
                        html.Li("Clique num mês (botões do topo ou no gráfico) para atualizar a tela inteira."),
                        html.Li("⇄ troca a forma de cada gráfico (barras, linhas, tabela…); ⓘ explica o cálculo."),
                        html.Li("Na Duração do ciclo, clique num ciclo para abrir a jornada do paciente."),
                    ]
                ),
            ],
        ),
        html.Section(
            className="t-cartao t-texto",
            children=[
                html.H3("Autoria"),
                html.Ul(
                    [
                        html.Li([html.Strong("Curso: "), "Visualização de Dados"]),
                        html.Li(
                            [
                                html.Strong("Programa: "),
                                "Pós-Graduação em Tecnologia da Informação e Gestão em Saúde (PPG TIG Saúde)",
                            ]
                        ),
                        html.Li([html.Strong("Professora: "), "Profa. Dra. Isabel Cristina Siqueira da Silva"]),
                        html.Li([html.Strong("Mestrando: "), "Romulo Rocha Santos"]),
                        html.Li("Novembro de 2026"),
                    ]
                ),
                html.H3("Acessibilidade"),
                html.P(
                    "O painel foi pensado para vários contextos de uso, seguindo a WCAG 2.2 e a norma europeia "
                    "EN 301 549:"
                ),
                html.Ul(
                    [
                        html.Li(
                            "Baixa visão: o ícone de acessibilidade (ou Alt+Shift+A) liga o modo ampliado, com texto "
                            "e gráficos maiores e uma peça por vez na tela."
                        ),
                        html.Li(
                            "Percepção de cores: a situação nunca depende só da cor, sempre vem com ícone e palavra, "
                            "e o contraste das cores foi medido."
                        ),
                        html.Li(
                            "Leitor de tela: rótulos nos controles, idioma declarado e tabela como forma alternativa "
                            "de todo gráfico (⇄)."
                        ),
                        html.Li("Teclado: foco visível em todos os controles e Esc para fechar painéis."),
                        html.Li("Sensibilidade a movimento: a opção “Menos movimento” desliga as animações."),
                        html.Li("Notebook: cada tela cabe em 1366×768 sem rolagem."),
                    ]
                ),
            ],
        ),
    ]


# ---------------------------------------------------------------- app
MESES_NOMES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def faixa_meses(meses: list[pd.Timestamp], mes: pd.Timestamp, ultima_data: pd.Timestamp) -> list:
    """Filtro de meses do cabeçalho: período carregado, anos e os 12 meses do ano do mês em destaque.

    Os botões de ano levam ao mesmo mês no outro ano (ou ao mais próximo com dados). O id do botão de ano usa o
    dia 15 para não repetir o id do botão do mês; `interagir` normaliza para o 1º dia.
    """
    if not meses:
        return []
    anos = sorted({m.year for m in meses})
    no_ano = {m.month: m for m in meses if m.year == mes.year}

    def alvo_do_ano(ano: int) -> pd.Timestamp:
        candidatos = [m for m in meses if m.year == ano]
        return min(candidatos, key=lambda m: abs(m.month - mes.month))

    def botao(rotulo, iso, pressionado, titulo, classe):
        return html.Button(
            rotulo,
            id={"type": "t-mesbtn", "mes": iso},
            title=titulo,
            type="button",
            n_clicks=0,
            className=classe,
            **{"aria-pressed": "true" if pressionado else "false"},
        )

    parcial = ultima_data.to_period("M") == meses[-1].to_period("M") and (
        ultima_data.normalize() < meses[-1] + pd.offsets.MonthEnd(0)
    )
    periodo = f"Dados carregados: {es.gr.rotulo_mes(meses[0])} a {es.gr.rotulo_mes(meses[-1])}"
    detalhe = f"último registro em {ultima_data:%d/%m/%Y}" + (
        f" ({es.gr.rotulo_mes(meses[-1])} parcial)" if parcial else ""
    )
    itens = [
        html.Span(
            [html.Span(periodo, className="t-periodo-ini"), html.Span(detalhe, className="t-periodo-fim")],
            className="t-periodo",
            title=f"{periodo}; {detalhe}. Fontes em config/settings.yaml.",
        ),
        html.Div(
            [botao(str(a), es.gr.iso(alvo_do_ano(a))[:8] + "15", a == mes.year, f"Ver {a}", "t-ano") for a in anos],
            className="t-anos",
            role="group",
            **{"aria-label": "Ano"},
        ),
    ]
    for i, nome in enumerate(MESES_NOMES, start=1):
        m = no_ano.get(i)
        if m is None:
            itens.append(html.Span(nome, className="t-mes-vazio", title=f"{nome}/{mes.year}: sem dados carregados"))
        else:
            pal = f"{es.gr.rotulo_mes(m)}" + (" (parcial)" if parcial and m == meses[-1] else "")
            itens.append(botao(nome + ("*" if parcial and m == meses[-1] else ""), es.gr.iso(m), m == mes, pal, ""))
    return itens


def criar_app_telas(server: Flask, settings: Settings, ds: Dataset, assets_folder: str) -> Dash:
    app = Dash(
        __name__,
        server=server,
        url_base_pathname=PREFIXO,
        title="Painel de indicadores · Radioterapia GHC",
        assets_folder=assets_folder,
        assets_ignore=r"^(?!telas|ampliado)",  # só telas.* e ampliado.* (modo ampliado, comum aos dois apps)
        suppress_callback_exceptions=True,
    )
    app.index_string = INDEX
    # Fim do aviso de carregamento que telas.js mostra ao clicar no menu: roda quando desenhar() entrega a tela.
    app.clientside_callback(
        "function () { if (window.rtTelas) window.rtTelas.pronto(); return window.dash_clientside.no_update; }",
        Output("t-pronto", "data"),
        Input("t-titulo", "children"),
    )
    # Marcar um tipo de fluxo só redesenha após ~2,5 s sem nova marcação (dá para marcar vários de uma vez).
    esperar_para_aplicar(app, "t-fluxos", "t-fluxos-ok", "t-fluxos-rot")
    meses = mt.meses_das_telas(ds)
    ultima_data = max(ds.sessoes["agendado"].max(), ds.tarefas["termino"].max())
    caches: dict[tuple, dict] = {}
    telas_prontas, precarga = CacheSaidas(maximo=256), PreCarga()

    @lru_cache(maxsize=16)
    def dados(fluxos: tuple[str, ...]) -> Dataset:
        return Filtros(tipos_fluxo=fluxos).aplicar(ds) if fluxos else ds

    @lru_cache(maxsize=64)
    def opcoes_ciclo(fluxos: tuple[str, ...], fluxo: str | None) -> list[dict]:
        """Opções do seletor de ciclo da Jornada: respeitam o filtro geral (`fluxos`) e o da própria tela."""
        return [
            {
                "label": f"{r.ciclo_id} · {r.tipo_fluxo or 'Sem tipo'} · {r.lead_time_dias:.1f} d".replace(".", ","),
                "value": r.ciclo_id,
            }
            for r in mt.ciclos_para_escolha(dados(fluxos), fluxo).itertuples()
        ]

    @lru_cache(maxsize=16)
    def opcoes_fluxo(fluxos: tuple[str, ...]) -> list[dict]:
        """Tipos de fluxo do filtro da Jornada, com a quantidade de ciclos de cada um."""
        n = mt.fluxos_para_escolha(dados(fluxos))
        ordem = [*FLUXOS_FILTRO, "Sem tipo"]
        ops = [{"label": f"Todos ({int(n.sum())})", "value": TODOS}]
        # Os 5 fluxos sempre aparecem (com 0 quando o filtro geral os exclui); "Sem tipo" só quando houver.
        ops += [{"label": f"{f} ({int(n.get(f, 0))})", "value": f} for f in ordem if f != "Sem tipo" or n.get(f, 0)]
        return ops

    # Opções do filtro de fluxo já no layout: o rótulo do valor escolhido aparece mesmo antes da Jornada abrir.
    app.layout = lambda: _layout(opcoes_fluxo(()))
    tipo_do_ciclo = ds.ciclos.set_index("ciclo_id")["tipo_fluxo"].astype(object).fillna("Sem tipo").to_dict()

    @lru_cache(maxsize=4)
    def tabela_dados(tela: str) -> pd.DataFrame:
        """Planilha do Aria em tabela (todas as linhas, sem os filtros do painel), montada uma vez."""
        return dados_tela.FONTES[tela].tabela(ds)

    def tela_da_url(pathname: str | None) -> str:
        tid = (pathname or "").rstrip("/").split("/")[-1]
        return tid if tid in es.TELAS else es.TELA_INICIAL

    def mes_do(valor) -> pd.Timestamp:
        m = pd.to_datetime(valor, errors="coerce") if valor else pd.NaT
        if pd.isna(m):
            return meses[-1]
        m = m.to_period("M").to_timestamp()
        return m if m in meses else meses[-1]

    @app.callback(
        Output("t-mes", "data"),
        Output("t-ciclo", "data"),
        Output("t-meta", "data"),
        Output("t-url", "pathname"),
        Output("t-ciclo-fluxo", "value"),
        Input({"type": "t-mesbtn", "mes": ALL}, "n_clicks"),
        *[Input(f"t-g-{k}", "clickData") for k in PECAS],
        Input("t-ciclo-sel", "value"),
        State("t-url", "pathname"),
        State("t-ciclo-fluxo", "value"),
        prevent_initial_call=True,
    )
    def interagir(_botoes, *args):
        saida = _interagir(_botoes, *args[:6])
        ciclo, fluxo = saida[1], args[6]
        # Clicar num ciclo em outra tela abre a Jornada: se o filtro de fluxo o esconderia, volta para "Todos".
        if saida[3] is not no_update and fluxo not in (None, TODOS) and tipo_do_ciclo.get(ciclo) != fluxo:
            return (*saida, TODOS)
        return (*saida, no_update)

    def _interagir(_botoes, *args):
        cliques, ciclo_sel, pathname = args[:4], args[4], args[5]
        gatilho = dash_ctx.triggered_id
        tela = tela_da_url(pathname)
        if isinstance(gatilho, dict) and gatilho.get("type") == "t-mesbtn":
            if not dash_ctx.triggered[0]["value"]:
                return no_update, no_update, no_update, no_update
            return es.gr.iso(mes_do(gatilho["mes"])), no_update, no_update, no_update
        if gatilho == "t-ciclo-sel":
            return no_update, ciclo_sel or no_update, no_update, no_update
        if isinstance(gatilho, str) and gatilho.startswith("t-g-"):
            dados_clique = cliques[PECAS.index(gatilho[4:])]
            pontos = (dados_clique or {}).get("points") or []
            if not pontos:
                return no_update, no_update, no_update, no_update
            pt = pontos[0]
            cd = pt.get("customdata")
            if isinstance(cd, list):
                cd = cd[0] if cd else None
            meta = no_update
            if tela == "metas" and gatilho == "t-g-p" and isinstance(pt.get("y"), str):
                curto = pt["y"].strip()
                meta = next((k for k, i in INDICADORES.items() if i.curto == curto), no_update)
            if isinstance(cd, str) and cd.startswith("ciclo:"):
                return no_update, cd[6:], no_update, PREFIXO + "jornada"
            if isinstance(cd, str) and len(cd) >= 7 and cd[:4].isdigit():
                return cd, no_update, meta, no_update
            return no_update, no_update, meta, no_update
        return no_update, no_update, no_update, no_update

    @app.callback(
        Output("t-alt", "data"),
        *[Input(f"t-alt-{k}", "n_clicks") for k in PECAS],
        Input("t-url", "pathname"),
        State("t-alt", "data"),
    )
    def alternar(*args):
        alt, gatilho = dict(args[-1] or {}), dash_ctx.triggered_id
        if gatilho in (None, "t-url"):
            return {}
        k = gatilho.replace("t-alt-", "")
        alt[k] = alt.get(k, 0) + 1
        return alt

    saidas = [
        Output("t-topicos", "children"),
        Output("t-sub", "children"),
        Output("t-migalha", "children"),
        Output("t-titulo", "children"),
        Output("t-pergunta", "children"),
        Output("t-meses", "children"),
        Output("t-meses", "style"),
        Output("t-ciclo-wrap", "style"),
        Output("t-ciclo-sel", "options"),
        Output("t-ciclo-sel", "value"),
        Output("t-ciclo-fluxo", "options"),
        Output("t-principal", "style"),
        Output("t-menores", "style"),
        Output("t-especial", "children"),
        Output("t-especial", "style"),
        Output("t-especial", "className"),
        Output("t-leitura", "children"),
    ]
    for k in PECAS:
        saidas += [
            Output(f"t-g-{k}", "figure"),
            Output(f"t-tit-{k}", "children"),
            Output(f"t-altnome-{k}", "children"),
            Output(f"t-info-{k}", "children"),
        ]

    @app.callback(
        *saidas,
        Input("t-url", "pathname"),
        Input("t-mes", "data"),
        Input("t-ciclo", "data"),
        Input("t-meta", "data"),
        Input("t-alt", "data"),
        Input("t-fluxos-ok", "data"),
        Input("t-ciclo-fluxo", "value"),
    )
    def desenhar(pathname, mes_iso, ciclo, meta_sel, alt, fluxos, fluxo_ciclo):
        """Desenha a tela aberta e, logo depois, pré-calcula em segundo plano as outras telas com o mesmo estado
        (primeiro as do mesmo tópico). Voltar a uma tela, ou abrir outra, devolve o resultado guardado."""
        tid = tela_da_url(pathname)
        estado = [mes_iso, ciclo, meta_sel, tuple(sorted(fluxos or []))]
        fluxo_ciclo = None if fluxo_ciclo in (None, "", TODOS) else fluxo_ciclo

        def obter(t: str, alt_t: dict) -> list:
            # O filtro de fluxo da Jornada só muda as telas que usam o ciclo: as demais reaproveitam o guardado.
            fc = fluxo_ciclo if es.TELAS[t].usa_ciclo else None
            k = chave_de("tela", [t, alt_t, *estado, fc])
            saida = telas_prontas.obter(k)
            if saida is None:
                saida = montar(t, mes_iso, ciclo, meta_sel, alt_t, estado[3], fc)
                telas_prontas.guardar(k, saida)
            return saida

        saida = precarga.calcular_visivel(lambda: obter(tid, alt or {}))
        topico = es.topico_da_tela(tid)
        ordem = [t for t in topico.telas if t != tid] + [t for t in es.TELAS if t != tid and t not in topico.telas]
        precarga.agendar([lambda t=t: obter(t, {}) for t in ordem])
        return saida

    def titulos_das_telas(e: es.Estado) -> dict:
        """Por tela: migalha, título, pergunta e títulos dos 4 gráficos (None quando dependem do ciclo escolhido)."""
        mapa = {}
        for t_id, t in es.TELAS.items():
            pecas = [] if t.especial else [t.principal, *t.menores]
            try:
                cards = [None if t.usa_ciclo or p is None else p.rotulo(e) for p in pecas]
            except Exception:  # um título que não se calcula aqui chega com a tela
                cards = [None] * len(pecas)
            mapa[t_id] = [f"{es.topico_da_tela(t_id).nome} › {t.nome}", t.nome, t.pergunta, cards]
        return mapa

    def montar(tid, mes_iso, ciclo, meta_sel, alt, chave, fluxo_ciclo=None):
        tela, topico = es.TELAS[tid], es.topico_da_tela(tid)
        d = dados(chave)
        mes = mes_do(mes_iso)
        ops_ciclo = opcoes_ciclo(chave, fluxo_ciclo) if tela.usa_ciclo else []
        if tela.usa_ciclo and ciclo not in {o["value"] for o in ops_ciclo}:
            # Sem ciclo escolhido, ou o escolhido não é do fluxo filtrado: o mais longo do mês nesse fluxo.
            longos = mt.ciclos_mais_longos(d, mes, 1, fluxo_ciclo)
            ciclo = longos["ciclo_id"].iat[0] if not longos.empty else (ops_ciclo[0]["value"] if ops_ciclo else None)
        e = es.Estado(d, settings, meses, mes, ciclo, meta_sel or "pacientes_novos", caches.setdefault(chave, {}))

        topicos = [
            dcc.Link(
                [
                    _icone(t.icone),
                    html.Span(t.nome, className="t-rotulo"),
                    html.Span(str(len(t.telas)), className="t-qtd t-rotulo"),
                ],
                href=PREFIXO + t.telas[0],
                title=t.nome,
                className="t-topico ativo" if t is topico else "t-topico",
            )
            for t in es.TOPICOS
        ]
        itens = [html.H2(topico.nome), html.P(topico.descricao, className="t-desc")]
        for t_id in topico.telas:
            t = es.TELAS[t_id]
            valor, codigo, serie = es.resumo_item(e, t)
            val = [html.Span(ICONE_STATUS.get(codigo, ""), className=f"t-pino {codigo}"), valor] if valor else []
            itens.append(
                dcc.Link(
                    [html.Span(t.nome, className="t-nome"), html.Span(val, className="t-val"), _spark(serie)],
                    href=PREFIXO + t_id,
                    className="t-item ativo" if t_id == tid else "t-item",
                )
            )
        itens.append(
            html.Div(
                f"Valores de {e.nome_mes}/{mes.year}. ✓ dentro da meta · ! perto do limite · ✕ fora.",
                className="t-nota",
            )
        )
        # Títulos de cada tela que o menu abre: telas.js os mostra no instante do clique, antes da tela chegar.
        itens.append(html.Div(hidden=True, className="t-titulos", **{"data-mapa": json.dumps(titulos_das_telas(e))}))

        botoes_mes = faixa_meses(meses, mes, ultima_data)
        mostra, esconde = {}, {"display": "none"}
        saida = [
            topicos,
            itens,
            f"{topico.nome} › {tela.nome}",
            tela.nome,
            tela.pergunta,
            botoes_mes,
            esconde if tela.usa_ciclo or tela.especial not in (None, "perguntas") else mostra,  # perguntas usa o mês
            mostra if tela.usa_ciclo else esconde,
            ops_ciclo if tela.usa_ciclo else no_update,
            ciclo if tela.usa_ciclo else no_update,
            opcoes_fluxo(chave) if tela.usa_ciclo else no_update,
        ]
        if tela.especial:
            especial = (
                dados_tela.conteudo(tid, ds, tabela_dados(tid))
                if tela.especial == "dados"
                else perguntas_tela.conteudo(e)
                if tela.especial == "perguntas"
                else _especial(tela.especial, settings)
            )
            saida += [
                esconde,
                esconde,
                especial,
                {"gridRow": "2 / 4"},
                "t-especial coluna" if tela.especial in ("fichas", "dados") else "t-especial",
                [],
            ]
            for _ in PECAS:
                saida += [es.gr.vazio(""), "", "", ""]
            return saida
        if tela.leitura:
            lt = tela.leitura(e)
        else:
            lt = es.leitura_indicador(e, tela.indicador, tela.frase(e) if tela.frase else "")
        saida += [mostra, mostra, [], esconde, "t-especial", _leitura(lt)]
        for k, peca in zip(PECAS, (tela.principal, *tela.menores), strict=False):
            graf = peca.gerar(e)
            i = (alt or {}).get(k, 0) % len(graf)
            saida += [graf[i].figura, peca.rotulo(e), f"{graf[i].nome} · {i + 1}/{len(graf)}", peca.info]
        return saida

    dados_tela.registrar(app, tabela_dados)
    return app
