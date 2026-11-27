"""Componentes visuais reutilizáveis (menu lateral, filtros, cartões)."""

from __future__ import annotations

import base64
import inspect
import json

import dash_bootstrap_components as dbc
from dash import Input, Output, State, dcc, html

from rt_dash.app.ajuda import calculo, meta_e_tolerancia
from rt_dash.domain.activities import FLUXOS_FILTRO
from rt_dash.viz import theme as t

# Espera depois da última marcação no filtro de fluxo antes de redesenhar: dá tempo de marcar várias opções.
ESPERA_FLUXO_MS = 2500

_JS_ESPERA = """
function (valor, aplicado) {
  var nada = window.dash_clientside.no_update;
  var w = (window.rtEspera = window.rtEspera || {});
  var n = (w["%(saida)s"] = (w["%(saida)s"] || 0) + 1);
  var marca = document.getElementById("%(marca)s");
  var ordenar = function (v) { return JSON.stringify((v || []).slice().sort()); };
  if (ordenar(valor) === ordenar(aplicado)) {
    if (marca) marca.classList.remove("rt-aguardando");
    return nada;
  }
  if (marca) marca.classList.add("rt-aguardando");
  return new Promise(function (pronto) {
    window.setTimeout(function () {
      if (n !== w["%(saida)s"]) { pronto(nada); return; }  // houve outra marcação: espera de novo
      if (marca) marca.classList.remove("rt-aguardando");
      pronto(valor || []);
    }, %(ms)d);
  });
}
"""


def esperar_para_aplicar(app, entrada: str, saida: str, marca: str, ms: int = ESPERA_FLUXO_MS) -> None:
    """Copia `entrada.value` para o Store `saida` só depois de `ms` sem novas mudanças (no navegador).

    Enquanto espera, o elemento `marca` recebe a classe `rt-aguardando` (CSS mostra "aplicando…"). Os gráficos
    devem depender de `saida`, não da caixa de seleção.
    """
    app.clientside_callback(
        _JS_ESPERA % {"saida": saida, "marca": marca, "ms": ms},
        Output(saida, "data"),
        Input(entrada, "value"),
        State(saida, "data"),
        prevent_initial_call=True,
    )


def botao_acessibilidade() -> html.Button:
    """Botão de acessibilidade da linha da marca (painel clássico e telas): abre o painel do modo ampliado.

    O comportamento (painel, atalho Alt+Shift+A, gráficos ampliados) fica em assets/ampliado.js."""
    return html.Button(
        html.Span(className="rt-amp-icone", **{"aria-hidden": "true"}),
        id="rt-amp-botao",
        type="button",
        className="rt-amp-botao",
        title="Acessibilidade: texto e gráficos maiores (Alt+Shift+A)",
        **{"aria-label": "Acessibilidade", "aria-haspopup": "dialog", "aria-expanded": "false"},
    )


def fmt_num(valor, casas: int = 0, sufixo: str = "") -> str:
    """Número no padrão brasileiro: 1.234,5"""
    if valor is None or valor != valor:  # None ou NaN
        return "–"
    texto = f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return texto + sufixo


def fmt_pct(valor, casas: int = 0) -> str:
    return "–" if valor is None or valor != valor else fmt_num(valor * 100, casas, "%")


# Dash 4 mostra caixas numéricas ao lado do slider; aqui os índices dos meses não interessam.
_SEM_CAIXA_NUMERICA = (
    {"allow_direct_input": False} if "allow_direct_input" in inspect.signature(dcc.RangeSlider).parameters else {}
)


# Navegação: abas da visualização em ordem, com ícone (assets/icones/nav_*.svg).
FILTROS = ("periodo", "fluxo", "sitio", "atendimento", "destaque")
NOMES_FILTRO = {
    "periodo": "Período",
    "fluxo": "Fluxo",
    "sitio": "Sítio",
    "atendimento": "Atendimento",
    "destaque": "Mês em destaque",
}


def _rotulo_filtro(texto: str, alvo: str | None = None):
    if alvo:
        return html.Label(texto, htmlFor=alvo, className="filtro-rotulo")
    return html.Span(texto, className="filtro-rotulo")


def _lista_marcavel(id_: str, nome: str, opcoes: list[str]) -> html.Details:
    """Caixas de seleção que abrem dentro do próprio menu (o resumo mostra o que está marcado)."""
    return html.Details(
        [
            html.Summary(
                [html.Span(f"{nome}: ", className="visually-hidden"), html.Span("Todos", className="menu-texto")],
                id=f"{id_}-resumo",
                className="lista-resumo",
            ),
            dbc.Checklist(
                id=id_,
                options=[{"label": o, "value": o} for o in opcoes],
                value=[],
                className="menu-checklist",
                inputClassName="form-check-input",
            ),
        ],
        id=f"{id_}-menu",
        className="lista-marcavel",
    )


def linha_menu(rotulo: str, controle, alvo: str | None = None, id_: str | None = None, **attrs) -> html.Div:
    """Linha compacta do menu: rótulo à esquerda e controle à direita (uma linha de ~34 px)."""
    texto = (
        html.Label(rotulo, htmlFor=alvo, className="filtro-rotulo")
        if alvo
        else html.Span(rotulo, className="filtro-rotulo")
    )
    extra = {"id": id_} if id_ else {}
    attrs.setdefault("className", "menu-linha")
    return html.Div([texto, html.Div(controle, className="menu-controle")], **extra, **attrs)


def _filtros(meses, sitios) -> list:
    from rt_dash.viz.theme import rotulo_mes

    opcoes_mes = [{"label": rotulo_mes(m), "value": i} for i, m in enumerate(meses)]
    opcoes_destaque = [{"label": rotulo_mes(m), "value": m.strftime("%Y-%m")} for m in meses]
    return [
        linha_menu(
            "Período",
            html.Div(
                [
                    dcc.Dropdown(
                        id="f-periodo-ini",
                        options=opcoes_mes,
                        value=0,
                        clearable=False,
                        searchable=False,
                        className="dd-filtro",
                    ),
                    html.Label("até", htmlFor="f-periodo-fim", className="filtro-ate"),
                    dcc.Dropdown(
                        id="f-periodo-fim",
                        options=opcoes_mes,
                        value=len(meses) - 1,
                        clearable=False,
                        searchable=False,
                        className="dd-filtro",
                    ),
                ],
                className="periodo-linha",
            ),
            alvo="f-periodo-ini",
            id_="fg-periodo",
            className="menu-linha menu-linha-empilhada",
        ),
        linha_menu("Fluxo", _lista_marcavel("f-fluxo", "Fluxo", FLUXOS_FILTRO), id_="fg-fluxo"),
        linha_menu("Sítio", _lista_marcavel("f-sitio", "Sítio", sitios), id_="fg-sitio"),
        linha_menu(
            "Atendimento",
            dcc.Dropdown(
                id="f-internado",
                options=[
                    {"label": "Todos", "value": ""},
                    {"label": "Ambulatorial", "value": "ambulatorial"},
                    {"label": "Internado", "value": "internado"},
                ],
                value="",
                clearable=False,
                searchable=False,
                className="dd-filtro",
            ),
            alvo="f-internado",
            id_="fg-atendimento",
        ),
        linha_menu(
            "Mês em destaque",
            dcc.Dropdown(
                id="f-mes-destaque",
                options=opcoes_destaque,
                placeholder="Nenhum",
                searchable=False,
                className="dd-filtro",
            ),
            alvo="f-mes-destaque",
            id_="fg-destaque",
        ),
    ]


def _nav(visao) -> html.Ul:
    return html.Ul(
        [
            html.Li(
                html.Button(
                    [_icone(aba.icone), html.Span(aba.rotulo, className="nav-rotulo")],
                    id={"type": "nav-aba", "aba": aba.id},
                    type="button",
                    className="nav-item",
                    title=aba.rotulo,
                    n_clicks=0,
                )
            )
            for aba in visao.abas
        ],
        id=f"nav-{visao.id}",
        className="nav-lista",
        style={"display": "none"},
    )


def menu_lateral(meses, sitios, visoes: dict, visao_inicial: str, opcoes: dict[str, list]) -> html.Aside:
    """Menu lateral compacto (cabe sem rolagem numa janela de 1366 × 768): marca numa linha, a escolha da visão, as
    abas da visão e a seção "Filtros" com uma linha por filtro (rótulo ao lado do controle), seguida das opções que
    valem para a aba aberta. Filtros ativos e "Limpar tudo" ficam no topo do conteúdo. Recolhe para uma faixa de
    ícones (assets/menu.js guarda a escolha). O alto contraste fica na linha da marca."""
    escolha = html.Div(
        [
            html.Label("Visão", htmlFor="visao", className="menu-visao-rotulo"),
            dcc.Dropdown(
                id="visao",
                options=[{"label": v.nome, "value": v.id, "title": v.descricao} for v in visoes.values()],
                value=visao_inicial,
                clearable=False,
                searchable=False,
                persistence=True,
                persistence_type="local",
                className="dd-visao",
            ),
        ],
        className="menu-visao",
        title="Fluxo de valor: por etapa do caminho do paciente · Por atores: por nível de decisão · "
        "Gestão mensal: reunião de resultados (PDCA)",
    )
    navegacao = html.Nav(
        [_nav(v) for v in visoes.values()],
        className="menu-nav",
        **{"aria-label": "Abas da visão"},
    )
    grupos_opcoes = [
        html.Div(filhos, id=f"opc-{grupo}", className="menu-opcoes-grupo", style={"display": "none"})
        for grupo, filhos in opcoes.items()
    ]
    filtros = html.Section(
        [
            html.H2([_icone("filtro"), html.Span("Filtros", className="nav-rotulo")], className="menu-titulo"),
            html.P(id="filtros-aviso", className="filtros-aviso", role="status", **{"aria-live": "polite"}),
            html.Div(_filtros(meses, sitios), className="menu-filtros", role="search", **{"aria-label": "Filtros"}),
            *grupos_opcoes,
        ],
        className="menu-secao menu-secao-filtros",
        **{"aria-label": "Filtros e opções da aba"},
    )
    return html.Aside(
        id="menu-lateral",
        className="menu-lateral",
        **{"aria-label": "Menu do painel"},
        children=[
            html.Div(
                [
                    html.Img(src="/assets/ghc_logo.png", alt="GHC · 100% SUS", className="menu-logo"),
                    html.Span("Indicadores Radioterapia", className="menu-marca-titulo"),
                    html.Div(
                        [
                            dbc.Switch(
                                id="a11y-contraste",
                                label=html.Span("Alto contraste", className="visually-hidden"),
                                value=False,
                                persistence=True,
                                persistence_type="local",
                                className="switch-contraste",
                            ),
                        ],
                        className="menu-contraste",
                        title="Alto contraste (◐)",
                    ),
                    botao_acessibilidade(),
                    html.Button(
                        _icone("recolher"),
                        id="menu-recolher",
                        type="button",
                        className="menu-recolher",
                        title="Recolher menu",
                        **{"aria-label": "Recolher menu", "aria-expanded": "true", "aria-controls": "menu-lateral"},
                    ),
                ],
                className="menu-topo",
            ),
            escolha,
            html.Div([navegacao, filtros], className="menu-corpo"),
        ],
    )


def _controles_do_grafico(conteudo) -> tuple[html.Div | None, html.Div | None]:
    """Retira os controles (info e ações) do primeiro gráfico do cartão para colocá-los no cabeçalho."""
    for item in conteudo:
        filhos = getattr(item, "children", None)
        if (
            "grafico-a11y" in (getattr(item, "className", "") or "")
            and isinstance(filhos, list)
            and len(filhos) > 1
            and getattr(filhos[0], "className", "") == "grafico-cab-info"
        ):
            info, acoes = filhos[0], filhos[1]
            del filhos[:2]
            return info, acoes
    return None, None


def cartao(titulo: str, *conteudo, subtitulo: str | None = None, classe: str = "") -> dbc.Card:
    """Cartão com cabeçalho na ordem: ⓘ · título e subtítulo · 2/4 · alternar · expandir."""
    texto = [html.H3(titulo, className="cartao-titulo")]
    if subtitulo:
        texto.append(html.Div(subtitulo, className="cartao-sub"))
    info, acoes = _controles_do_grafico(conteudo)
    if info is None:
        return dbc.Card(dbc.CardBody([*texto, *conteudo]), className=f"cartao {classe}")
    cab = html.Div([info, html.Div(texto, className="cartao-cab-texto"), acoes], className="cartao-cab")
    return dbc.Card(dbc.CardBody([cab, *conteudo]), className=f"cartao {classe}")


def kpi(id_: str, titulo: str) -> html.Div:
    """Cartão KPI; valor e nota são preenchidos por callback (id_-valor, id_-nota)."""
    return html.Div(
        className="kpi",
        children=[
            html.Div(titulo, className="kpi-titulo"),
            html.Div("–", id=f"{id_}-valor", className="kpi-valor"),
            html.Div("", id=f"{id_}-nota", className="kpi-nota"),
        ],
    )


# Gráficos cuja forma não admite outra renderização dos mesmos dados (mostram 1/1).
# Todos os gráficos têm ao menos duas visualizações (pedido do autor, 06/11): as automáticas de `assets/a11y.js`
# ou as montadas no servidor (`viz/alternativas.py`). Deixe aqui só um id que precise de exceção.
SEM_ALTERNATIVAS: set[str] = set()


def _icone(nome: str) -> html.Span:
    """Ícone do Material Symbols (Google, Apache 2.0), servido de assets/icones como máscara CSS."""
    return html.Span(className=f"icone icone-{nome}", **{"aria-hidden": "true"})


def _conteudo_info(id_: str) -> list[list[str]]:
    """Texto do ⓘ como pares [rótulo, texto]; `assets/dicas.js` monta a dica ao passar o mouse ou focar o botão."""
    partes = []
    texto = calculo(id_)
    if texto:
        partes.append(["Como é calculado: ", texto])
    meta = meta_e_tolerancia(id_)
    if meta:
        alvo, tolerancia = meta
        partes.append(["Meta: ", alvo])
        if tolerancia:
            partes.append(["Tolerância: ", tolerancia])
    return partes or [["", "Sem descrição de cálculo para este gráfico."]]


# Figura inicial de todo gráfico: sem eixos, para o Plotly desenhar quase nada até o callback mandar a real.
FIGURA_VAZIA = {
    "data": [],
    "layout": {
        "xaxis": {"visible": False},
        "yaxis": {"visible": False},
        "margin": {"l": 0, "r": 0, "t": 0, "b": 0},
        "template": None,
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
    },
}


def grafico(id_: str, altura: int | None = None, descricao: str = "", alternativas: bool = True) -> html.Figure:
    """Gráfico acessível (WCAG 1.1.1 e 1.3.1): o resumo em texto e a tabela de dados são gerados dos próprios
    dados a cada atualização por `assets/a11y.js`; `descricao` é o texto inicial, antes do primeiro desenho.

    Controles (ordem pedida): ícone de informação (cálculo, meta e tolerância) à esquerda do título e, à direita,
    o índice da visualização (ex.: 2/4), o botão que alterna a visualização e o de expandir. Dentro de `cartao`,
    eles vão para o cabeçalho do cartão; fora dele, ficam no topo da própria figura.
    """
    estilo = {"height": f"{altura}px"} if altura else None
    alternativas = alternativas and id_ not in SEM_ALTERNATIVAS
    info = html.Div(
        [
            # As dicas (ⓘ, alternar, expandir) são montadas por assets/dicas.js a partir de data-dica: antes eram
            # três dbc.Tooltip por gráfico (171 na página, com ~800 componentes), um peso grande na carga.
            html.Button(
                _icone("info"),
                id=f"{id_}-info",
                type="button",
                className="grafico-btn grafico-info",
                **{
                    "aria-label": "Como é calculado, meta e tolerância",
                    "data-dica": json.dumps(_conteudo_info(id_), ensure_ascii=False),
                    "data-dica-classe": "tooltip-info",
                    "data-dica-lado": "inicio",
                },
            ),
        ],
        className="grafico-cab-info",
    )
    acoes = html.Div(
        [
            html.Span(
                "1/1",
                id=f"{id_}-variante",
                className="grafico-variante",
                title="Visualização 1 de 1",
                **{"aria-live": "polite", "aria-label": "Visualização 1 de 1"},
            ),
            html.Button(
                _icone("alternar"),
                id=f"{id_}-alternar",
                type="button",
                className="grafico-btn grafico-alternar",
                disabled=not alternativas,
                **{
                    "data-grafico": id_,
                    "aria-label": "Alternar visualização: mesmos dados em outro tipo de gráfico",
                    "data-dica-tipo": "alternar",
                },
            ),
            html.Button(
                _icone("expandir"),
                id=f"{id_}-expandir",
                type="button",
                className="grafico-btn grafico-expandir",
                **{
                    "data-grafico": id_,
                    "aria-label": "Expandir gráfico para a largura total da tela",
                    "aria-expanded": "false",
                    "data-dica-tipo": "expandir",
                },
            ),
        ],
        className="grafico-cab-acoes",
    )
    return html.Figure(
        className="grafico-a11y",
        **{"data-alternativas": "1" if alternativas else "0"},
        children=[
            info,
            acoes,
            # Sem dcc.Loading: o Dash já marca o gráfico com data-dash-is-loading durante o cálculo, e o style.css
            # mostra o indicador de carregamento por CSS (57 dcc.Loading pesavam em cada atualização da página).
            dcc.Graph(
                id=id_,
                style=estilo,
                # Figura vazia sem eixos: o Plotly não mede rótulos nem desenha grade nos gráficos ainda não calculados.
                figure=FIGURA_VAZIA,
                config={
                    "displaylogo": False,
                    "locale": "pt-BR",
                    # Seleção por caixa e laço ficam (só aparecem em gráficos de pontos); o Plotly as esconde
                    # nos demais tipos.
                    "modeBarButtonsToRemove": ["autoScale2d"],
                    "toImageButtonOptions": {"format": "png", "scale": 2},
                },
            ),
            html.Figcaption(descricao or "Carregando gráfico…", id=f"{id_}-alt", className="grafico-alt"),
            html.Details(
                [
                    html.Summary("Ver dados em tabela"),
                    html.Div(id=f"{id_}-tabela", className="grafico-tabela"),
                ],
                className="grafico-detalhes",
            ),
        ],
    )


def status_badge(codigo: str, texto: str) -> html.Span:
    """Situação frente à meta com ícone + palavra (nunca só cor, WCAG 1.4.1)."""
    icone, _ = t.STATUS.get(codigo, t.STATUS["sem_meta"])
    return html.Span(
        [html.Span(icone, className="status-icone", **{"aria-hidden": "true"}), " ", texto],
        className=f"status status-{codigo}",
    )


def kpi_meta(id_: str, titulo: str, destino: str | None = None) -> html.Div:
    """KPI de manchete: valor, situação frente à meta e link para a aba onde é analisado."""
    filhos = [
        html.H3(titulo, className="kpi-titulo"),
        html.Div("–", id=f"{id_}-valor", className="kpi-valor"),
        html.Div("", id=f"{id_}-status", className="kpi-status"),
        html.Div("", id=f"{id_}-nota", className="kpi-nota"),
    ]
    if destino:
        filhos.append(
            html.Button(
                f"Ver em {destino[1]} →",
                id={"type": "ir-aba", "aba": destino[0], "origem": id_},
                className="link-aba",
                n_clicks=0,
            )
        )
    return html.Div(filhos, className="kpi kpi-meta")


def seletor_unidade(id_: str, valor: str = "h") -> dbc.RadioItems:
    return dbc.RadioItems(
        id=id_,
        options=[{"label": "horas", "value": "h"}, {"label": "dias", "value": "d"}],
        value=valor,
        inline=True,
        inputClassName="btn-check",
        labelClassName="chip",
        labelCheckedClassName="chip-ativo",
    )


def minigrafico(df, largura: int = 160, altura: int = 48, rotulo: str = "") -> html.Img:
    """Minitendência (série mensal) como SVG embutido. Substitui um gráfico Plotly estático por item: as tabelas de
    KPIs e da Gestão mensal tinham 28 deles, cada um com custo de montagem no servidor e de desenho no navegador."""
    total = df.groupby("mes")["valor"].sum().sort_index() if not df.empty else []
    v = [float(x) for x in total if x == x] if len(total) else []
    if len(v) < 2:
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}"/>'
    else:
        lo, hi = min(v), max(v)
        r = (hi - lo) or 1
        m = 5
        pts = " ".join(
            f"{m + i * (largura - 2 * m) / (len(v) - 1):.1f},{altura - m - (x - lo) / r * (altura - 2 * m):.1f}"
            for i, x in enumerate(v)
        )
        ux, uy = pts.split(" ")[-1].split(",")
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {largura} {altura}">'
            f'<polyline fill="none" stroke="{t.GHC_PETROLEO}" stroke-width="2" stroke-linejoin="round" points="{pts}"/>'
            f'<circle cx="{ux}" cy="{uy}" r="4" fill="{t.GHC_VERDE}"/></svg>'
        )
    return html.Img(
        src="data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode(),
        alt=rotulo,
        className="sparkline",
        style={"width": f"{largura}px", "height": f"{altura}px", "maxWidth": "100%"},
    )
