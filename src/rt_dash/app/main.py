"""Monta a aplicação Dash: menu lateral (visão, abas, filtros e opções), grade de blocos e estado compartilhado.

Uso: python -m rt_dash.app   (ou o comando `rt-dash`)
"""

from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path
from urllib.parse import parse_qs

import dash_bootstrap_components as dbc
from dash import ALL, ClientsideFunction, Dash, Input, Output, State, dcc, html, no_update
from dash import ctx as dash_ctx
from dash.exceptions import PreventUpdate

from rt_dash.app import ajuda
from rt_dash.app import visoes as vs
from rt_dash.app.blocos import grade, modal_apresentacao, opcoes_menu
from rt_dash.app.carga import CargaSobDemanda
from rt_dash.app.components import FILTROS, NOMES_FILTRO, esperar_para_aplicar, menu_lateral
from rt_dash.app.context import AppContext
from rt_dash.app.pages import (
    analise_multidimensional,
    atendimento,
    atividades,
    gestao,
    jornada,
    novos,
    produtividade,
    visao_geral,
)
from rt_dash.app.servidor import NOME as NOME_SERVICO
from rt_dash.app.servidor import esperar_reinicio, instalar_controle, nomear_processo
from rt_dash.app.telas import PREFIXO as PREFIXO_TELAS
from rt_dash.app.telas import criar_app_telas
from rt_dash.config import DEFAULT_SETTINGS, Settings, load_settings
from rt_dash.data import Dataset, carregar_dataset
from rt_dash.viz import theme
from rt_dash.viz.theme import registrar_template, rotulo_mes

MODULOS = [analise_multidimensional, produtividade, visao_geral, atividades, jornada, atendimento, novos, gestao]

# Página base com idioma declarado (WCAG 3.1.1) e a paleta de alto contraste para assets/a11y.js.
INDEX = """<!DOCTYPE html>
<html lang="pt-BR">
<head>
{%metas%}
<title>{%title%}</title>
{%favicon%}
{%css%}
<script>window.RT_A11Y = __A11Y__;</script>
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


def _config_a11y() -> str:
    return json.dumps(
        {
            "mapa": theme.ALTO_CONTRASTE,
            "escala": theme.ESCALA_ALTO_CONTRASTE,
            "padroes": theme.PADROES_BARRA,
            "tracos": theme.TRACOS_LINHA,
            "simbolos": theme.SIMBOLOS,
        }
    )


ASSETS = Path(__file__).resolve().parents[1] / "assets"

# Gráficos de séries mensais: um clique num mês vira filtro de mês nas outras abas.
GRAFICOS_MES = ["g-vg-planejamentos", "g-vg-inicios", "g-vg-sessoes_turno", "g-vg-planejamentos_fluxo", "g-vg-no_prazo"]


def criar_app(settings: Settings, ds: Dataset) -> Dash:
    registrar_template()
    contexto = AppContext(settings, ds)
    ajuda.configurar(settings)
    app = Dash(
        __name__,
        title="Indicadores Radioterapia · GHC",
        assets_folder=str(ASSETS),
        assets_ignore=r"^telas",  # telas.css / telas.js são do app das telas de indicadores (/telas/)
        suppress_callback_exceptions=False,
    )
    app.index_string = INDEX.replace("__A11Y__", _config_a11y())
    adiados: dict = {}  # conteúdo dos blocos que só entram na página quando aparecem (BLOCOS_ADIADOS)
    app.layout = html.Div(
        id="app-shell",
        className="app-shell",
        children=[
            html.A("Pular para o conteúdo principal", href="#conteudo", className="pular-link"),
            dcc.Location(id="url", refresh=False),
            dcc.Store(id="store-filtros"),
            dcc.Store(id="f-fluxo-ok", data=[]),  # filtro de fluxo aplicado (f-fluxo após a espera)
            dcc.Store(id="store-selecao", data={}),
            dcc.Store(id="store-plano"),
            dcc.Store(id="a11y-aplicado"),
            # Estado da navegação: aba aberta, pedido de ir a um bloco, blocos da tela e rolagem até o bloco.
            dcc.Store(id="abas"),
            dcc.Store(id="destino"),
            dcc.Store(id="rolar"),
            dcc.Store(id="plano-tela"),
            dcc.Store(id="adiados-montados", data=[]),
            dcc.Store(id="visoes-aplicado"),
            # Carga sob demanda (app/carga.py): o que já foi desenhado neste navegador e o gatilho da pré-carga.
            dcc.Store(id="carga-feito", data={}),
            dcc.Store(id="carga-precarga"),
            menu_lateral(contexto.meses, contexto.sitios, vs.VISOES, vs.VISAO_INICIAL, opcoes_menu(contexto)),
            html.Div(id="menu-fundo", className="menu-fundo", **{"aria-hidden": "true"}),
            html.Div(
                className="area-conteudo",
                children=[
                    html.Div(
                        className="topo-conteudo",
                        children=[
                            html.Button(
                                html.Span(className="icone icone-menu", **{"aria-hidden": "true"}),
                                id="menu-abrir",
                                type="button",
                                className="menu-abrir",
                                **{
                                    "aria-label": "Abrir menu",
                                    "aria-controls": "menu-lateral",
                                    "aria-expanded": "false",
                                },
                            ),
                            html.Div(
                                [
                                    html.Span(id="titulo-visao", className="titulo-visao"),
                                    html.H1(id="titulo-aba", className="titulo-aba"),
                                ],
                                className="titulo-bloco",
                            ),
                            html.A(
                                "Painel de indicadores",
                                href=PREFIXO_TELAS,
                                className="btn btn-sm botao-ghc link-telas",
                                title="Abrir o painel de indicadores (nova navegação, rota /telas/)",
                            ),
                            dbc.Button(
                                "Modo apresentação",
                                id="vg-apresentar",
                                size="sm",
                                className="botao-ghc",
                                style={"display": "none"},
                            ),
                            html.Div(
                                [
                                    html.Span("Filtros:", className="faixa-rotulo"),
                                    html.Div(
                                        id="filtros-ativos",
                                        className="faixa-tags",
                                        role="status",
                                        **{"aria-live": "polite"},
                                    ),
                                    html.Button("Limpar tudo", id="f-limpar", type="button", className="link-limpar"),
                                    html.Div(
                                        id="chips-selecao",
                                        className="faixa-tags",
                                        role="status",
                                        **{"aria-live": "polite"},
                                    ),
                                    html.Button(
                                        "Limpar seleção", id="limpar-selecao", type="button", className="link-limpar"
                                    ),
                                ],
                                className="topo-selecao",
                            ),
                        ],
                    ),
                    html.Main(
                        id="conteudo",
                        tabIndex="-1",
                        children=[
                            html.P(id="pergunta-aba", className="pergunta-aba"),
                            grade(contexto, adiados),
                            modal_apresentacao(),
                        ],
                    ),
                    html.Footer(
                        "Fonte: Sistema Aria (Radioterapia) · Hospital Nossa Senhora da Conceição · dados anonimizados",
                        className="rodape",
                    ),
                ],
            ),
        ],
    )
    # Callbacks pesados só rodam para a aba aberta; as outras abas são calculadas depois, em segundo plano.
    contexto.carga = CargaSobDemanda(app, app.layout["grade-blocos"])
    _registrar_estado(app, contexto)
    _registrar_adiados(app, adiados)
    for modulo in MODULOS:
        modulo.registrar(app, contexto)
    contexto.carga.finalizar(app.layout)
    # Segunda modalidade de navegação, no mesmo servidor: telas de indicadores em /telas/ (o painel clássico fica em /).
    app.apps_vinculados = [criar_app_telas(app.server, settings, ds, str(ASSETS))]
    instalar_controle(app.server)  # desligar / reiniciar pelo menu ⚙ do painel de indicadores
    return app


def _registrar_adiados(app: Dash, adiados: dict) -> None:
    """Põe na página o conteúdo de um bloco adiado (BLOCOS_ADIADOS) na primeira vez que a aba aberta o mostra."""
    nomes = list(adiados)

    @app.callback(
        [Output(f"bl-{n}", "children") for n in nomes],
        Output("adiados-montados", "data"),
        Input("plano-tela", "data"),
        State("adiados-montados", "data"),
    )
    def montar_adiados(plano, montados):
        visiveis = {i["b"] for i in plano or []}
        novos = [n for n in nomes if n in visiveis and n not in (montados or [])]
        if not novos:
            raise PreventUpdate
        return *[adiados[n] if n in novos else no_update for n in nomes], [*(montados or []), *novos]


def _registrar_estado(app: Dash, contexto: AppContext) -> None:
    app.clientside_callback(
        ClientsideFunction(namespace="rtA11y", function_name="alternarContraste"),
        Output("a11y-aplicado", "data"),
        Input("a11y-contraste", "value"),
    )

    @app.callback(
        Output("abas", "data"),
        Output("rolar", "data"),
        Output("pdca-kpi", "value"),
        Input("visao", "value"),
        Input({"type": "nav-aba", "aba": ALL}, "n_clicks"),
        Input({"type": "ir-aba", "aba": ALL, "origem": ALL}, "n_clicks"),
        Input("destino", "data"),
        State("abas", "data"),
        State("pdca-kpi", "value"),
    )
    def definir_aba(visao, _nav, _ir, destino, atual, kpi):
        """Aba aberta na visão escolhida: pelo menu, por um link "ver em…" (vai à aba onde está o bloco) ou por uma
        seleção (paciente → Jornada). Um link pode trocar o indicador em análise da Gestão mensal."""
        visao = visao if visao in vs.VISOES else vs.VISAO_INICIAL
        gatilho = dash_ctx.triggered_id
        if isinstance(gatilho, dict) and gatilho.get("type") == "nav-aba":
            if not any(t["value"] for t in dash_ctx.triggered):
                return no_update, no_update, no_update
            return gatilho["aba"], None, no_update
        bloco, novo_kpi = None, None
        if isinstance(gatilho, dict) and gatilho.get("type") == "ir-aba":
            if not any(t["value"] for t in dash_ctx.triggered):
                return no_update, no_update, no_update
            bloco = gatilho["aba"]
            if "kpi=" in gatilho["origem"]:
                novo_kpi = gatilho["origem"].split("kpi=")[-1]
        elif gatilho == "destino" and destino:
            bloco = destino.get("bloco")
        if bloco:
            aba, precisa = vs.localizar(visao, bloco, atual, novo_kpi or kpi)
            if aba is None:
                return no_update, no_update, no_update
            novo_kpi = novo_kpi or precisa
            if novo_kpi and novo_kpi != kpi:
                aba, _ = vs.localizar(visao, bloco, atual, novo_kpi)
            rolar = None if bloco == aba else {"bloco": bloco, "t": time.time()}
            return aba, rolar, novo_kpi if novo_kpi and novo_kpi != kpi else no_update
        # troca de visão (ou carga da página): mantém a aba se ela é da visão; senão, a primeira da visão
        if atual in vs.VISAO_DA_ABA and vs.VISAO_DA_ABA[atual] == visao:
            return no_update, no_update, no_update
        return vs.aba_inicial(visao), None, no_update

    @app.callback(
        Output("plano-tela", "data"),
        [Output(f"nav-{v}", "style") for v in vs.VISOES],
        Output({"type": "nav-aba", "aba": ALL}, "className"),
        Output({"type": "nav-aba", "aba": ALL}, "aria-current"),
        Output("titulo-visao", "children"),
        Output("titulo-aba", "children"),
        Output("pergunta-aba", "children"),
        [Output(f"fg-{f}", "style") for f in FILTROS],
        Output("filtros-aviso", "children"),
        Output("vg-apresentar", "style"),
        [Output(f"opc-{g}", "style") for g in vs.GRUPOS_OPCOES],
        Input("abas", "data"),
        Input("pdca-kpi", "value"),
    )
    def aba_ativa(aba, kpi):
        """Monta a tela da aba (blocos e larguras) e mostra no menu só as abas da visão, os filtros e as opções que
        valem para ela."""
        if aba not in vs.ABA_POR_ID:
            aba = vs.aba_inicial(vs.VISAO_INICIAL)
        visao = vs.VISAO_DA_ABA[aba]
        info = vs.ABA_POR_ID[aba]
        blocos = vs.blocos_da_aba(aba, kpi)
        navs = [{} if v == visao else {"display": "none"} for v in vs.VISOES]
        ids = [o["id"]["aba"] for o in dash_ctx.outputs_list[1 + len(vs.VISOES)]]
        classes = ["nav-item ativo" if i == aba else "nav-item" for i in ids]
        correntes = ["page" if i == aba else None for i in ids]
        validos = vs.filtros_da_aba(aba, kpi)
        estilos = [{} if f in validos else {"display": "none"} for f in FILTROS]
        fora = [NOMES_FILTRO[f] for f in FILTROS if f not in validos]
        if not validos:
            aviso = "Esta aba não usa filtros."
        elif fora:
            lista = ", ".join(fora[:-1]) + (" e " if len(fora) > 1 else "") + fora[-1]
            aviso = f"Sem efeito aqui: {lista.lower()}."
        else:
            aviso = ""
        opcoes = vs.opcoes_da_aba(aba, kpi)
        apresentar = {} if vs.BLOCOS_APRESENTACAO & {b for b, _ in blocos} else {"display": "none"}
        pergunta = [
            html.Strong("Pergunta desta aba: "),
            info.pergunta,
            html.Span(f" · Para: {info.publico}", className="nota"),
        ]
        return (
            [{"b": b, "s": s} for b, s in blocos],
            *navs,
            classes,
            correntes,
            f"Visão {vs.VISOES[visao].nome}",
            info.rotulo,
            pergunta,
            *estilos,
            aviso,
            apresentar,
            *[{} if g in opcoes else {"display": "none"} for g in vs.GRUPOS_OPCOES],
        )

    app.clientside_callback(
        ClientsideFunction(namespace="rtVisoes", function_name="organizar"),
        Output("visoes-aplicado", "data"),
        Input("plano-tela", "data"),
        Input("rolar", "data"),
    )

    ultimo = len(contexto.meses) - 1
    # Marcar um tipo de fluxo só refiltra após ~2,5 s sem nova marcação (dá para marcar vários de uma vez).
    esperar_para_aplicar(app, "f-fluxo", "f-fluxo-ok", "fg-fluxo")

    @app.callback(
        Output("store-filtros", "data"),
        Input("f-periodo-ini", "value"),
        Input("f-periodo-fim", "value"),
        Input("f-fluxo-ok", "data"),
        Input("f-sitio", "value"),
        Input("f-internado", "value"),
    )
    def filtros(ini, fim, fluxos, sitios, internado):
        ini = 0 if ini is None else ini
        fim = ultimo if fim is None else fim
        periodo = sorted([ini, fim])
        return {"periodo": periodo, "fluxos": fluxos or [], "sitios": sitios or [], "internado": internado or ""}

    @app.callback(
        Output("f-periodo-ini", "value"),
        Output("f-periodo-fim", "value"),
        Output("f-fluxo", "value"),
        Output("f-sitio", "value"),
        Output("f-internado", "value"),
        Output("f-fluxo-ok", "data", allow_duplicate=True),  # limpar/remover aplica na hora, sem a espera
        Input("f-limpar", "n_clicks"),
        Input({"type": "remover-filtro", "campo": ALL, "valor": ALL}, "n_clicks"),
        State("store-filtros", "data"),
        prevent_initial_call=True,
    )
    def limpar_ou_remover(_limpar, remocoes, estado):
        disparos = dash_ctx.triggered_prop_ids
        if "f-limpar.n_clicks" in disparos:
            return 0, ultimo, [], [], "", []
        # Só vale o ✕ realmente clicado (botões recém-criados chegam com n_clicks = 0).
        clicados = [t for t in dash_ctx.triggered if t["value"] and "remover-filtro" in t["prop_id"]]
        if not clicados:
            return (no_update,) * 6
        gatilho = json.loads(clicados[0]["prop_id"].rsplit(".", 1)[0])
        estado = estado or {}
        campo, valor = gatilho["campo"], gatilho["valor"]
        if campo == "periodo":
            return 0, ultimo, no_update, no_update, no_update, no_update
        if campo == "fluxo":
            fluxos = [f for f in estado.get("fluxos", []) if f != valor]
            return no_update, no_update, fluxos, no_update, no_update, fluxos
        if campo == "sitio":
            sitios = [x for x in estado.get("sitios", []) if x != valor]
            return no_update, no_update, no_update, sitios, no_update, no_update
        return no_update, no_update, no_update, no_update, "", no_update

    @app.callback(
        Output("f-fluxo-resumo", "children"),
        Output("f-sitio-resumo", "children"),
        Output("filtros-ativos", "children"),
        Input("store-filtros", "data"),
    )
    def resumo_filtros(estado):
        estado = estado or {}

        def rotulo(nome, marcados):
            texto = (
                "Todos"
                if not marcados
                else ", ".join(marcados)
                if len(marcados) <= 2
                else f"{marcados[0]} e +{len(marcados) - 1}"
            )
            partes = [html.Span(f"{nome}: ", className="visually-hidden"), html.Span(texto, className="menu-texto")]
            if marcados:
                partes.append(html.Span(str(len(marcados)), className="contador"))
            return partes

        def tag(texto, campo, valor):
            return html.Span(
                [
                    texto,
                    html.Button(
                        "✕",
                        id={"type": "remover-filtro", "campo": campo, "valor": valor},
                        type="button",
                        className="tag-remover",
                        n_clicks=0,
                        **{"aria-label": f"Remover filtro {texto}"},
                    ),
                ],
                className="tag-filtro",
            )

        tags = []
        ini, fim = estado.get("periodo") or [0, ultimo]
        if [ini, fim] != [0, ultimo]:
            tags.append(
                tag(f"Período: {rotulo_mes(contexto.meses[ini])}–{rotulo_mes(contexto.meses[fim])}", "periodo", "")
            )
        tags += [tag(f"Fluxo: {f}", "fluxo", f) for f in estado.get("fluxos", [])]
        tags += [tag(f"Sítio: {x}", "sitio", x) for x in estado.get("sitios", [])]
        if estado.get("internado"):
            tags.append(tag(f"Atendimento: {estado['internado'].capitalize()}", "internado", ""))
        if not tags:
            tags = [html.Span("todos os dados", className="nota")]
        return (
            rotulo("Fluxo", estado.get("fluxos", [])),
            rotulo("Sítio", estado.get("sitios", [])),
            tags,
        )

    @app.callback(
        Output("f-limpar", "style"),
        Input("store-filtros", "data"),
        Input("store-selecao", "data"),
    )
    def mostrar_limpar(estado, selecao):
        estado = estado or {}
        filtrado = (
            (estado.get("periodo") or [0, ultimo]) != [0, ultimo]
            or estado.get("fluxos")
            or estado.get("sitios")
            or estado.get("internado")
        )
        return {} if filtrado or selecao else {"display": "none"}

    @app.callback(
        Output("store-selecao", "data"),
        Output("destino", "data"),
        Output("f-mes-destaque", "value"),
        [Input(g, "clickData") for g in GRAFICOS_MES]
        + [
            Input("g-at-barras", "clickData"),
            Input("g-at-heatmap", "clickData"),
            Input("g-at-box", "clickData"),
            Input("grid-at-pacientes", "selectedRows"),
            Input("grid-jornada", "selectedRows"),
            Input("jo-ciclo", "value"),
            Input("url", "search"),
            Input("f-mes-destaque", "value"),
            Input("limpar-selecao", "n_clicks"),
            Input("f-limpar", "n_clicks"),
        ],
        State("store-selecao", "data"),
        prevent_initial_call=True,
    )
    def selecionar(*args):
        selecao = dict(args[-1] or {})
        gatilho = dash_ctx.triggered_id
        valor = dash_ctx.triggered[0]["value"] if dash_ctx.triggered else None
        aba = no_update
        if gatilho in ("limpar-selecao", "f-limpar"):
            return {}, no_update, None
        if gatilho == "f-mes-destaque":
            # equivalente, por teclado, ao clique num mês do gráfico (WCAG 2.1.1)
            if valor == selecao.get("mes"):
                return no_update, no_update, no_update
            selecao["mes"] = valor
        elif gatilho in GRAFICOS_MES and valor:
            mes = valor["points"][0].get("customdata")
            selecao["mes"] = None if selecao.get("mes") == mes else mes
        elif gatilho == "g-at-barras" and valor:
            selecao["atividade"] = valor["points"][0]["customdata"][0]
        elif gatilho == "g-at-heatmap" and valor:
            selecao["atividade"] = valor["points"][0]["y"]
        elif gatilho == "g-at-box" and valor:
            paciente, ciclo = valor["points"][0]["customdata"][:2]
            selecao.update(paciente=str(paciente), ciclo=int(ciclo))
            aba = {"bloco": "jornada", "t": time.time()}
        elif gatilho == "grid-at-pacientes" and valor:
            selecao.update(paciente=str(valor[0]["paciente_id"]), ciclo=int(valor[0]["ciclo"]))
            aba = {"bloco": "jornada", "t": time.time()}
        elif gatilho == "grid-jornada" and valor:
            if str(valor[0]["paciente_id"]) == selecao.get("paciente"):
                return no_update, no_update, no_update
            selecao.update(paciente=str(valor[0]["paciente_id"]), ciclo=None)
        elif gatilho == "jo-ciclo" and valor is not None:
            if valor == selecao.get("ciclo"):
                return no_update, no_update, no_update
            selecao["ciclo"] = valor
        elif gatilho == "url" and valor:
            consulta = parse_qs(valor.lstrip("?"))
            if "paciente" in consulta:
                selecao.update(paciente=consulta["paciente"][0], ciclo=None)
                aba = {"bloco": "jornada", "t": time.time()}
        else:
            return no_update, no_update, no_update
        return selecao, aba, selecao.get("mes")

    @app.callback(
        Output("chips-selecao", "children"),
        Output("limpar-selecao", "style"),
        Input("store-selecao", "data"),
    )
    def chips(selecao):
        selecao = selecao or {}
        itens = []
        if selecao.get("mes"):
            import pandas as pd

            itens.append(f"Mês: {rotulo_mes(pd.Timestamp(selecao['mes']))}")
        if selecao.get("atividade"):
            itens.append(f"Atividade: {selecao['atividade']}")
        if selecao.get("paciente"):
            itens.append(
                f"Paciente: {selecao['paciente']}" + (f" · ciclo {selecao['ciclo']}" if selecao.get("ciclo") else "")
            )
        if not itens:
            dica = "Dica: clique num mês, atividade ou paciente para filtrar as outras abas."
            return [html.Span(dica, className="nota")], {"display": "none"}
        conteudo = [html.Span("Seleção:", className="rotulo-controle")] + [
            html.Span(i, className="chip chip-ativo") for i in itens
        ]
        return conteudo, {}


def main() -> None:
    parser = argparse.ArgumentParser(description="Dashboard de Radioterapia (GHC)")
    parser.add_argument("--config", default=str(DEFAULT_SETTINGS))
    parser.add_argument("--recriar", action="store_true", help="refaz o ETL a partir das planilhas")
    parser.add_argument("--debug", action="store_true")
    parser.add_argument("--servico", default=NOME_SERVICO, help=argparse.SUPPRESS)  # rótulo na linha de comando
    args = parser.parse_args()
    settings = load_settings(args.config)
    app = criar_app(settings, carregar_dataset(settings, recriar=args.recriar))
    base = f"http://{'127.0.0.1' if settings.host in ('0.0.0.0', '') else settings.host}:{settings.port}"
    esperar_reinicio(settings.host, settings.port)  # reinício pelo menu ⚙: espera o processo anterior sair
    nomear_processo()
    print(f"{NOME_SERVICO} (PID {os.getpid()})", flush=True)
    print(f"Painel de indicadores: {base}{PREFIXO_TELAS}  ·  painel clássico: {base}/", flush=True)
    app.run(host=settings.host, port=settings.port, debug=args.debug or settings.debug)


if __name__ == "__main__":
    main()
