"""Callbacks de gestão das três visões: cartões de indicador, cadeia de valor, desvios do mês, investigação (PDCA)
e plano de ação. Só chamam funções puras de `metrics.gestao` e a leitura/gravação de `io.plano_acao`.
"""

from __future__ import annotations

import pandas as pd
from dash import ALL, Dash, Input, Output, State, html, no_update
from dash import ctx as dash_ctx

from rt_dash.app.blocos import ETAPAS_CADEIA, GRUPOS_CARTOES, ir
from rt_dash.app.components import fmt_num, fmt_pct, minigrafico, status_badge
from rt_dash.app.context import AppContext
from rt_dash.app.pages.novos import _texto_meta
from rt_dash.io.plano_acao import ler_plano, salvar_plano
from rt_dash.metrics import gestao as gs
from rt_dash.viz.theme import rotulo_mes


def _valor(s: dict) -> str:
    return fmt_pct(s["valor"]) if s["pct"] else fmt_num(s["valor"], s["casas"])


def _cartao_indicador(s: dict) -> html.Div:
    meta = _texto_meta(s["meta"], s["polaridade"], s["pct"]) if s["polaridade"] != "neutra" else "Sem meta"
    return html.Div(
        [
            html.H3(s["curto"], className="ci-titulo", title=s["nome"]),
            html.Div(_valor(s), className="ci-valor"),
            html.Div(status_badge(s["codigo"], s["texto"]), className="ci-status"),
            html.Div(f"Meta: {meta}", className="ci-meta"),
            html.Div(
                minigrafico(s["serie"], 160, 40),
                className="ci-spark",
                role="img",
                **{"aria-label": f"Tendência mensal de {s['nome']}"},
            ),
        ],
        className=f"cartao-indicador ci-{s['codigo']}",
    )


def _cartao_qualidade(q: dict) -> html.Div:
    v = q["valor"]
    codigo = "sem_meta" if v is None else "ok" if v >= 0.95 else "atencao" if v >= 0.8 else "fora"
    texto = {"ok": "Completo", "atencao": "Parcial", "fora": "Incompleto", "sem_meta": "Sem dado"}[codigo]
    return html.Div(
        [
            html.H3(q["nome"], className="ci-titulo"),
            html.Div(fmt_pct(v), className="ci-valor"),
            html.Div(status_badge(codigo, texto), className="ci-status"),
            html.Div(q["nota"], className="ci-meta"),
        ],
        className=f"cartao-indicador ci-{codigo}",
    )


def _destino_desvio(visao: str, s: dict) -> tuple[str, str, str]:
    """(bloco, origem, rótulo) do botão de cada desvio, conforme a visão aberta."""
    if visao == "mensal":
        return "investigacao-onde", f"desvio-{s['chave']}-kpi={s['chave']}", "Investigar →"
    if visao == "atores":
        return f"serie-{gs.INDICADORES[s['chave']].serie}", f"desvio-{s['chave']}", "Ver histórico →"
    etapa = s["etapa"]
    return f"cartoes-{etapa.lower()}", f"desvio-{s['chave']}", f"Ver em {etapa} →"


def _desvios(situacao: list[dict], visao: str) -> list:
    fora = gs.desvios_do_mes([s for s in situacao if s["chave"] in gs.SCORECARD])
    if not fora:
        return [
            html.P(
                [
                    html.Span("✓ ", **{"aria-hidden": "true"}),
                    "Todos os indicadores com meta estão dentro da meta neste mês.",
                ],
                className="desvios-vazio",
            )
        ]
    itens = []
    for s in fora:
        bloco, origem, rotulo = _destino_desvio(visao, s)
        meta = _texto_meta(s["meta"], s["polaridade"], s["pct"])
        itens.append(
            html.Li(
                [
                    html.Div([html.Strong(s["curto"]), status_badge(s["codigo"], s["texto"])], className="desvio-cab"),
                    html.Div(f"{_valor(s)} · meta {meta}", className="desvio-valor"),
                    ir(bloco, rotulo, origem),
                ],
                className=f"desvio desvio-{s['codigo']}",
            )
        )
    return [html.Ol(itens, className="desvios-lista")]


TEXTO_INVESTIGACAO = {
    "onde": "Análise do fenômeno: procure em que mês, tipo de fluxo, sítio, turno ou etapa o desvio aparece. "
    "Use os filtros do menu para estratificar.",
    "porque": "Análise do processo: desça às atividades e aos pacientes do recorte e registre as causas (6M) "
    "no plano de ação.",
}


def _investigacao(s: dict, mes: pd.Timestamp, sufixo: str) -> list:
    meta = _texto_meta(s["meta"], s["polaridade"], s["pct"])
    proximo = ("m-porque", "Ir para 3. Por quê? →") if sufixo == "onde" else ("m-acao", "Registrar ação →")
    return [
        html.Div(
            [
                html.Span("Em análise", className="inv-rotulo"),
                html.Strong(s["nome"], className="inv-nome"),
                html.Span(f"{rotulo_mes(mes)}: {_valor(s)} · meta {meta}", className="inv-valor"),
                status_badge(s["codigo"], s["texto"]),
            ],
            className="inv-cab",
        ),
        html.P(TEXTO_INVESTIGACAO[sufixo], className="inv-texto"),
        html.Div(
            [
                ir("m-como", "← Voltar ao scorecard", f"inv-{sufixo}-voltar"),
                ir(proximo[0], proximo[1], f"inv-{sufixo}-seguir"),
            ],
            className="inv-acoes",
        ),
        html.P("Troque o indicador em “Em análise”, no menu.", className="nota"),
    ]


def _registros_plano(plano: pd.DataFrame) -> list[dict]:
    plano = gs.normalizar_plano(plano)
    atrasadas = gs.acoes_atrasadas(plano, pd.Timestamp.now())
    nomes = {k: v.curto for k, v in gs.INDICADORES.items()} | {"geral": "Geral"}
    return [
        r | {"indicador_nome": nomes.get(r["indicador"], r["indicador"]), "atrasada": bool(a)}
        for r, a in zip(plano.to_dict("records"), atrasadas, strict=False)
    ]


def registrar(app: Dash, ctx: AppContext) -> None:
    @ctx.carga.callback(
        Output({"type": "cartoes", "grupo": ALL}, "children"),
        [Output(f"cadeia-{nome.lower()}-sinal", "children") for nome, *_ in ETAPAS_CADEIA],
        [Output(f"cadeia-{nome.lower()}-itens", "children") for nome, *_ in ETAPAS_CADEIA],
        Output("desvios-lista", "children"),
        Output("investigacao-onde-texto", "children"),
        Output("investigacao-porque-texto", "children"),
        Input("store-filtros", "data"),
        Input("prod-mes", "value"),
        Input("pdca-kpi", "value"),
        Input("visao", "value"),
        precarregar=False,  # usa dash_ctx.outputs_list, que só existe dentro de um pedido do navegador
    )
    def gestao(estado, mes_ref, kpi, visao):
        ds = ctx.dados(estado)
        mes = pd.Timestamp(mes_ref)
        situacao = gs.situacao_indicadores(ds, ctx.settings, mes)
        por_chave = {s["chave"]: s for s in situacao}
        grupos = [o["id"]["grupo"] for o in dash_ctx.outputs_list[0]]
        cartoes = []
        for g in grupos:
            if g == "dados":
                cartoes.append([_cartao_qualidade(q) for q in gs.qualidade_dados(ds)])
            else:
                cartoes.append([_cartao_indicador(por_chave[k]) for k in GRUPOS_CARTOES[g][2]])
        sinais, itens = [], []
        for nome, *_ in ETAPAS_CADEIA:
            da_etapa = [s for s in situacao if s["etapa"] == nome]
            pior = gs.pior_status([s["codigo"] for s in da_etapa])
            texto = {"ok": "Dentro da meta", "atencao": "Atenção", "fora": "Fora da meta", "sem_meta": "Sem meta"}
            sinais.append(status_badge(pior, texto[pior]))
            itens.append(
                [
                    html.Li(
                        [
                            html.Span(s["curto"], className="cadeia-ind"),
                            html.Span(_valor(s), className="cadeia-val"),
                            status_badge(s["codigo"], s["texto"] if s["codigo"] != "sem_meta" else "sem meta"),
                        ],
                        className=f"cadeia-item ci-{s['codigo']}",
                    )
                    for s in da_etapa
                ]
            )
        foco = por_chave.get(kpi) or por_chave["lead_time"]
        return (
            cartoes,
            *sinais,
            *itens,
            _desvios(situacao, visao or "valor"),
            _investigacao(foco, mes, "onde"),
            _investigacao(foco, mes, "porque"),
        )

    campos = ["indicador", "o-que", "por-que", "categoria", "quem", "quando", "onde", "como", "quanto"]

    @app.callback(
        Output("store-plano", "data"),
        Output("plano-msg", "children"),
        Output("plano-o-que", "value"),
        Output("plano-por-que", "value"),
        Input("url", "pathname"),
        Input("plano-adicionar", "n_clicks"),
        Input("grid-plano", "cellValueChanged"),
        Input("plano-excluir", "n_clicks"),
        [State(f"plano-{c}", "value") for c in campos],
        State("grid-plano", "selectedRows"),
    )
    def plano_mudar(_url, _adicionar, alteracao, _excluir, *estado):
        """Lê o plano salvo e aplica a alteração pedida (nova ação, célula editada ou exclusão), gravando no CSV."""
        *valores, selecionadas = estado
        caminho = ctx.settings.arquivo_plano_acao
        plano = ler_plano(caminho)
        gatilho = dash_ctx.triggered_id
        msg, limpar = no_update, (no_update, no_update)
        try:
            if gatilho == "plano-adicionar":
                dados = dict(zip([c.replace("-", "_") for c in campos], valores, strict=True))
                plano = gs.nova_acao(plano, dados, pd.Timestamp.now())
                salvar_plano(plano, caminho)
                msg, limpar = f"Ação {int(plano['id'].max())} registrada.", ("", "")
            elif gatilho == "grid-plano" and alteracao:
                mudancas = alteracao if isinstance(alteracao, list) else [alteracao]
                for m in mudancas:
                    linha = plano.index[plano["id"] == int(m["data"]["id"])]
                    if len(linha) and m.get("colId") in gs.COLUNAS_PLANO:
                        plano.loc[linha, m["colId"]] = str(m.get("value") or "")
                salvar_plano(plano, caminho)
                msg = "Alteração salva."
            elif gatilho == "plano-excluir":
                ids = [r["id"] for r in (selecionadas or [])]
                if not ids:
                    msg = "Marque as ações a excluir na primeira coluna."
                else:
                    plano = gs.remover_acoes(plano, ids)
                    salvar_plano(plano, caminho)
                    msg = f"{len(ids)} ação(ões) excluída(s)."
        except ValueError as erro:
            msg = str(erro)
        except OSError as erro:
            msg = f"Não foi possível gravar o plano: {erro}"
        return gs.normalizar_plano(plano).to_dict("records"), msg, *limpar

    @app.callback(
        Output("grid-plano", "rowData"),
        Output("plano-resumo-conteudo", "children"),
        Output("espinha-conteudo", "children"),
        Input("store-plano", "data"),
        Input("pdca-kpi", "value"),
    )
    def plano_mostrar(registros, kpi):
        plano = gs.normalizar_plano(pd.DataFrame(registros or []))
        resumo = gs.resumo_plano(plano, pd.Timestamp.now())
        cartoes = [
            ("Ações no plano", resumo["total"], "registradas"),
            ("Abertas", resumo["abertas"], "ainda não iniciadas"),
            ("Em andamento", resumo["andamento"], "em execução"),
            ("Concluídas", resumo["concluidas"], "verificar o efeito no indicador"),
            ("Atrasadas", resumo["atrasadas"], "prazo vencido e não concluídas"),
        ]
        resumo_html = [
            html.Div(
                [
                    html.Div(t, className="kpi-titulo"),
                    html.Div(fmt_num(v), className="kpi-valor"),
                    html.Div(n, className="kpi-nota"),
                ],
                className="kpi" + (" kpi-alerta" if t == "Atrasadas" and v else ""),
            )
            for t, v, n in cartoes
        ]
        causas = gs.causas_por_categoria(plano, kpi)
        espinha = [
            html.Div(
                [
                    html.H3(categoria, className="espinha-cat"),
                    html.Ul([html.Li(c) for c in lista])
                    if lista
                    else html.P("Nenhuma causa registrada.", className="nota"),
                ],
                className="espinha-osso",
            )
            for categoria, lista in causas.items()
        ]
        nome = gs.INDICADORES[kpi].nome if kpi in gs.INDICADORES else ""
        espinha.append(
            html.Div([html.Span("Efeito", className="espinha-cat"), html.Strong(nome)], className="espinha-efeito")
        )
        return _registros_plano(plano), resumo_html, espinha

    @app.callback(Output("plano-indicador", "value"), Input("pdca-kpi", "value"))
    def plano_indicador(kpi):
        return kpi

    @app.callback(
        Output("grid-plano", "exportDataAsCsv"),
        Input("plano-exportar", "n_clicks"),
        prevent_initial_call=True,
    )
    def plano_exportar(_):
        return True
