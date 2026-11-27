"""Telas do tópico "Dados": as planilhas do Aria em tabela navegável (filtro, ordenação e páginas).

Cada tela mostra um relatório (`metrics/dados.py`). A grade usa o modelo "infinite" do AG Grid: o navegador pede
uma página por vez (`getRowsRequest`) e o servidor devolve só aquelas linhas, já filtradas e ordenadas. A página se
ajusta à altura da janela (`paginationAutoPageSize`), então a tela não rola.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import dash_ag_grid as dag
import pandas as pd
from dash import MATCH, Dash, Input, Output, html, no_update
from dash import ctx as dash_ctx

from rt_dash.data import Dataset
from rt_dash.metrics import dados as md

GRADE_ID = "t-dados-grade"


@dataclass(frozen=True)
class Fonte:
    tela: str  # id da tela em estrutura.TELAS
    titulo: str
    arquivos: str  # planilhas de origem (texto mostrado)
    colunas: tuple[md.Coluna, ...]
    tabela: Callable[[Dataset], pd.DataFrame]
    coluna_data: str  # período mostrado no resumo


FONTES: dict[str, Fonte] = {
    "dados_tarefas": Fonte(
        "dados_tarefas",
        "Tarefas concluídas e data de vencimento",
        "Tarefas concluídas e data de vencimento - 2025.xlsx e - 2026.xlsx",
        md.COLUNAS_TAREFAS,
        md.tabela_tarefas,
        "termino",
    ),
    "dados_sessoes": Fonte(
        "dados_sessoes",
        "Tempo de aguardo de RT com duração tratamento",
        "Tempo de aguardo de RT com duração tratamento - 2025.xlsx e - 2026.xlsx",
        md.COLUNAS_SESSOES,
        md.tabela_sessoes,
        "agendado",
    ),
}

FILTRO = {"texto": "agTextColumnFilter", "numero": "agNumberColumnFilter", "data": "agDateColumnFilter"}
OPCOES_FILTRO = {
    "texto": ["contains", "notContains", "equals", "notEqual", "startsWith", "endsWith", "blank", "notBlank"],
    "numero": [
        "equals",
        "notEqual",
        "lessThan",
        "lessThanOrEqual",
        "greaterThan",
        "greaterThanOrEqual",
        "inRange",
        "blank",
        "notBlank",
    ],
    "data": ["equals", "lessThan", "greaterThan", "inRange", "blank", "notBlank"],
}

# Textos da grade em português (o AG Grid vem em inglês).
LOCALE = {
    "page": "Página",
    "thousandSeparator": ".",
    "decimalSeparator": ",",
    "of": "de",
    "to": "a",
    "more": "mais",
    "next": "Próxima",
    "last": "Última",
    "first": "Primeira",
    "previous": "Anterior",
    "loadingOoo": "Carregando...",
    "noRowsToShow": "Nenhuma linha com esses filtros",
    "pageSizeSelectorLabel": "Linhas por página:",
    "filterOoo": "Filtrar...",
    "applyFilter": "Aplicar",
    "resetFilter": "Limpar",
    "clearFilter": "Limpar",
    "equals": "Igual a",
    "notEqual": "Diferente de",
    "blank": "Em branco",
    "notBlank": "Preenchido",
    "lessThan": "Menor que",
    "greaterThan": "Maior que",
    "lessThanOrEqual": "Menor ou igual a",
    "greaterThanOrEqual": "Maior ou igual a",
    "inRange": "Entre",
    "inRangeStart": "de",
    "inRangeEnd": "até",
    "contains": "Contém",
    "notContains": "Não contém",
    "startsWith": "Começa com",
    "endsWith": "Termina com",
    "before": "Antes de",
    "after": "Depois de",
    "andCondition": "E",
    "orCondition": "OU",
    "dateFormatOoo": "dd/mm/aaaa",
    "sortAscending": "Ordem crescente",
    "sortDescending": "Ordem decrescente",
    "columnFilter": "Filtro da coluna",
    "ariaFilterInput": "Valor do filtro",
}


def _coldef(c: md.Coluna) -> dict:
    d = {
        "field": c.campo,
        "headerName": c.titulo,
        "width": c.largura,
        "filter": FILTRO[c.tipo],
        "filterParams": {"filterOptions": OPCOES_FILTRO[c.tipo], "maxNumConditions": 2, "debounceMs": 400},
        "headerTooltip": c.titulo + (" (calculada pelo painel, não está na planilha)" if c.derivada else ""),
    }
    if c.tipo == "numero":
        d["type"] = "rightAligned"
        d["valueFormatter"] = {"function": "params.value == null ? '' : params.value.toLocaleString('pt-BR')"}
    if c.derivada:
        d["headerClass"] = "t-col-derivada"
    return d


def _br(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def conteudo(tela: str, ds: Dataset, tabela: pd.DataFrame) -> list:
    """Cartão da tela: resumo do relatório + grade paginada."""
    f = FONTES[tela]
    r = md.resumo(tabela, f.coluna_data)
    periodo = f"{r.inicio:%d/%m/%Y} a {r.fim:%d/%m/%Y}" if r.inicio is not None else "sem datas"
    return [
        html.Section(
            className="t-cartao t-dados",
            children=[
                html.Div(
                    className="t-dados-cab",
                    children=[
                        html.Span([html.B(_br(r.linhas)), " linhas"], className="t-dados-chip"),
                        html.Span([html.B(_br(r.pacientes)), " pacientes"], className="t-dados-chip"),
                        html.Span(["Período: ", html.B(periodo)], className="t-dados-chip"),
                        html.Span(
                            f"Fonte: {f.arquivos}. Sem nome de paciente nem de oncologista. Não usa os filtros do "
                            "painel. Colunas em itálico são calculadas pelo painel. Clique no cabeçalho para ordenar; "
                            "☰ filtra.",
                            className="t-dados-nota",
                        ),
                    ],
                ),
                dag.AgGrid(
                    # Um id por relatório: trocar de tela monta outra grade (e refaz o pedido de linhas).
                    id={"type": GRADE_ID, "tela": tela},
                    className="ag-theme-quartz t-dados-grade",
                    columnDefs=[_coldef(c) for c in f.colunas],
                    defaultColDef={"sortable": True, "resizable": True, "suppressHeaderMenuButton": False},
                    rowModelType="infinite",
                    dashGridOptions={
                        "pagination": True,
                        "paginationAutoPageSize": True,
                        "cacheBlockSize": 100,
                        "maxBlocksInCache": 20,
                        "rowHeight": 28,
                        "headerHeight": 34,
                        "tooltipShowDelay": 300,
                        "localeText": LOCALE,
                        "suppressCellFocus": False,
                        "enableCellTextSelection": True,
                    },
                    style={"height": "100%", "width": "100%"},
                ),
            ],
        )
    ]


def registrar(app: Dash, tabelas: Callable[[str], pd.DataFrame]) -> None:
    """Liga o pedido de linhas da grade à função pura `metrics.dados.pagina`."""

    @app.callback(
        Output({"type": GRADE_ID, "tela": MATCH}, "getRowsResponse"),
        Input({"type": GRADE_ID, "tela": MATCH}, "getRowsRequest"),
        prevent_initial_call=True,
    )
    def linhas(pedido):
        tela = (dash_ctx.triggered_id or {}).get("tela")
        if not pedido or tela not in FONTES:
            return no_update
        return md.pagina(tabelas(tela), pedido, FONTES[tela].colunas)
