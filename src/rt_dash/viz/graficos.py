"""Fábrica de gráficos compartilhada entre as modalidades de visualização do painel.

Cada função recebe dados já calculados (DataFrame/Series de `metrics`) e devolve uma **lista de visualizações**
(`Visualizacao(nome, figura)`), sempre com pelo menos 3 formas do mesmo dado. A 1ª é a de maior interatividade
(regra do ⇄, docs/catalogo-graficos.md, seção 4.5). As funções não sabem em que tela ou modalidade vão aparecer:

- **Telas de indicadores** (`/telas/`, `app/telas/`): mostram a visualização escolhida pelo ⇄ (índice no servidor).
- **Painel clássico** (`/`, `app/blocos.py`): `como_figura()` junta tudo numa figura só, com as demais formas em
  `layout.meta` para o ⇄ do navegador (`viz/alternativas.py`, `assets/a11y.js`).

Convenções que as telas usam para a interatividade (e que o painel clássico ignora sem prejuízo):
- `customdata` de pontos mensais = data ISO do mês (`"2026-03-01"`): clicar escolhe o mês em destaque;
- `customdata` com prefixo `"ciclo:"` = abre a jornada daquele ciclo.
Cores só de `viz/theme.py`; altura vem do contêiner (`autosize`), não da figura.
"""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
import plotly.graph_objects as go

from rt_dash.metrics.fluxo import status_meta
from rt_dash.viz import theme
from rt_dash.viz.alternativas import com_alternativas

DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
COR_STATUS = {"ok": theme.NO_PRAZO, "atencao": theme.ATENCAO, "fora": theme.ATRASADO, "sem_meta": theme.DESTAQUE}
COR_DESTAQUE_MES = theme.MARCA_MES  # contorno do mês em destaque (não é cor de série)
COR_CLARA = theme.CLARO
COR_FAIXA = theme.FAIXA_META


@dataclass(frozen=True)
class Visualizacao:
    nome: str
    figura: go.Figure


Grafico = list[Visualizacao]


# ---------------------------------------------------------------- utilidades
def br(valor: float | None, casas: int = 0, sufixo: str = "") -> str:
    """Número no formato brasileiro (1.234,5)."""
    if valor is None or valor != valor:
        return "–"
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".") + sufixo


def rotulo_mes(ts) -> str:
    """'mar/26': com o ano, porque os dados cobrem mais de 12 meses (2025 e 2026) e o eixo é categórico."""
    ts = pd.Timestamp(ts)
    return f"{theme.MESES_PT[ts.month - 1].lower()}/{ts.strftime('%y')}"


def rotulo_mes_faixa(ts, primeiro: bool = False) -> str:
    """Botões da faixa de meses: 'mar', com o ano só no primeiro botão e em janeiro ('jan/26')."""
    ts = pd.Timestamp(ts)
    nome = theme.MESES_PT[ts.month - 1].lower()
    return f"{nome}/{ts.strftime('%y')}" if primeiro or ts.month == 1 else nome


def iso(ts) -> str:
    return pd.Timestamp(ts).strftime("%Y-%m-%d")


def como_figura(grafico: Grafico) -> go.Figure:
    """Painel clássico: a 1ª visualização, com as outras no ⇄ do navegador."""
    if not grafico:
        return vazio()
    primeira = grafico[0]
    return com_alternativas(primeira.figura, primeira.nome, [(v.nome, v.figura) for v in grafico[1:]])


def vazio(mensagem: str = "Sem dados para este mês ou filtro") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(
        text=mensagem,
        x=0.5,
        y=0.5,
        xref="paper",
        yref="paper",
        showarrow=False,
        font=dict(size=13, color=theme.TEXTO_SECUNDARIO),
    )
    return _base(fig, xaxis=dict(visible=False), yaxis=dict(visible=False))


def _vazio3(mensagem: str = "Sem dados para este mês ou filtro") -> Grafico:
    return [Visualizacao(n, vazio(mensagem)) for n in ("Gráfico", "Alternativa", "Tabela")]


def _base(fig: go.Figure, legenda: bool = False, **kw) -> go.Figure:
    margem = kw.pop("margin", dict(l=8, r=12, t=10, b=8))
    leg = dict(orientation="h", y=1.02, yanchor="bottom", x=0, font=dict(size=10.5), title_text="")
    leg.update(kw.pop("legend", {}))
    fig.update_layout(
        autosize=True,
        height=None,
        margin=margem,
        font=dict(size=11),
        showlegend=legenda,
        legend=leg,
        paper_bgcolor=theme.TRANSPARENTE,
        plot_bgcolor=theme.TRANSPARENTE,
        bargap=kw.pop("bargap", 0.28),
        hoverlabel=dict(bgcolor=theme.DICA_FUNDO, bordercolor=theme.DICA_FUNDO, font=dict(color=theme.BRANCO, size=11)),
        **kw,
    )
    fig.update_xaxes(automargin=True, fixedrange=True)
    fig.update_yaxes(automargin=True, fixedrange=True)
    return fig


def tabela(cabecalho: list[str], colunas: list[list], destaque: list[bool] | None = None) -> go.Figure:
    """Tabela Plotly (forma acessível de ler qualquer gráfico)."""
    n = len(colunas[0]) if colunas else 0
    preenchimento = [[theme.LINHA_DESTAQUE_TABELA if destaque and destaque[i] else theme.CARTAO for i in range(n)]]
    fig = go.Figure(
        go.Table(
            header=dict(
                values=cabecalho, fill_color=theme.CABECALHO_TABELA, align="left", font=dict(size=11, color=theme.TEXTO)
            ),
            cells=dict(values=colunas, align="left", height=22, font=dict(size=11), fill_color=preenchimento),
        )
    )
    return _base(fig, margin=dict(l=2, r=2, t=2, b=2))


def _faixa_ou_linha(meta, polaridade: str, fator: float = 1.0, horizontal: bool = True) -> tuple[list, list]:
    """Faixa verde (meta em faixa) ou linha tracejada (meta acima/abaixo) e o rótulo da meta."""
    if meta is None or polaridade == "neutra":
        return [], []
    lo, hi = meta if isinstance(meta, tuple | list) else (meta, meta)
    lo, hi = lo * fator, hi * fator
    if polaridade == "faixa":
        forma = dict(
            type="rect", xref="paper", x0=0, x1=1, y0=lo, y1=hi, fillcolor=COR_FAIXA, line_width=0, layer="below"
        )
        y, txt = hi, f"meta {br(lo, 0)} a {br(hi, 0)}"
    else:
        y = lo if polaridade in ("acima", "maior") else hi
        forma = dict(
            type="line", xref="paper", x0=0, x1=1, y0=y, y1=y, line=dict(color=theme.NO_PRAZO, width=1.5, dash="dash")
        )
        txt = ("meta acima de " if polaridade in ("acima", "maior") else "meta abaixo de ") + br(y, 0)
    rotulo = dict(
        xref="paper",
        x=1,
        y=y,
        text=txt,
        showarrow=False,
        xanchor="right",
        yanchor="bottom",
        bgcolor=theme.ROTULO_FUNDO,
        font=dict(size=10, color=theme.NO_PRAZO),
    )
    return [forma], [rotulo]


# ---------------------------------------------------------------- séries mensais com meta
def serie_meta(
    serie: pd.DataFrame,
    meses: list[pd.Timestamp],
    destaque: pd.Timestamp | None,
    meta=None,
    polaridade: str = "neutra",
    pct: bool = False,
    casas: int = 0,
    unidade: str = "",
    primeira: str = "barras",
) -> Grafico:
    """Série mensal (mes, valor) com meta, cor por situação e o mês em destaque.

    `pct=True`: valores de 0 a 1 mostrados em %. `primeira`: "barras" ou "linha" (qual vem primeiro no ⇄).
    """
    s = serie.groupby("mes")["valor"].sum() if not serie.empty else pd.Series(dtype=float)
    s = s.reindex(meses)
    if s.dropna().empty:
        return _vazio3()
    fator = 100 if pct else 1
    y = s.to_numpy(dtype=float) * fator
    x = [rotulo_mes(m) for m in meses]
    cd = [iso(m) for m in meses]
    suf = "%" if pct else unidade
    status = [status_meta(v / fator if v == v else None, meta, polaridade)[0] for v in y]
    cores = [COR_STATUS[c] if c != "sem_meta" else theme.DESTAQUE for c in status]
    opac = [1 if destaque is None or m == destaque else 0.42 for m in meses]
    textos = [br(v, 1 if pct or casas else 0, suf) for v in y]
    formas, rotulos = _faixa_ou_linha(meta, polaridade, fator)
    eixo = dict(rangemode="tozero", ticksuffix="%" if pct else "")
    dica = "%{x}: %{text}<extra>clique para destacar o mês</extra>"

    barras = go.Figure(
        go.Bar(
            x=x,
            y=y,
            customdata=cd,
            text=textos,
            textposition="outside",
            cliponaxis=False,
            marker=dict(color=cores, opacity=opac),
            hovertemplate=dica,
        )
    )
    _base(barras, shapes=formas, annotations=rotulos, yaxis=eixo, margin=dict(l=8, r=12, t=18, b=8))

    tam = [13 if destaque is not None and m == destaque else 8 for m in meses]
    linha = go.Figure(
        go.Scatter(
            x=x,
            y=y,
            customdata=cd,
            mode="lines+markers+text",
            text=[t if o == 1 else "" for t, o in zip(textos, opac, strict=False)],
            textposition="top center",
            line=dict(color=theme.DESTAQUE, width=2.5),
            marker=dict(size=tam, color=cores, line=dict(color=theme.BRANCO, width=1.5)),
            hovertemplate=dica,
        )
    )
    _base(linha, shapes=formas, annotations=rotulos, yaxis=eixo, margin=dict(l=8, r=12, t=18, b=8))

    meta_txt = (
        "–"
        if meta is None
        else (
            f"{br(meta[0] * fator, 0)} a {br(meta[1] * fator, 0)}{suf}"
            if polaridade == "faixa"
            else ("> " if polaridade in ("acima", "maior") else "< ")
            + br(
                (
                    meta[0]
                    if isinstance(meta, tuple | list) and polaridade in ("acima", "maior")
                    else meta[1]
                    if isinstance(meta, tuple | list)
                    else meta
                )
                * fator,
                0,
            )
            + suf
        )
    )
    sit = {"ok": "Dentro", "atencao": "Perto do limite", "fora": "Fora", "sem_meta": "–"}
    tab = tabela(
        ["Mês", "Valor", "Meta", "Situação"],
        [
            [theme.MESES_PT[m.month - 1] + f"/{str(m.year)[2:]}" for m in meses],
            textos,
            [meta_txt] * len(meses),
            [sit[c] for c in status],
        ],
        [m == destaque for m in meses],
    )
    pares = [("Barras", barras), ("Linha", linha)] if primeira == "barras" else [("Linha", linha), ("Barras", barras)]
    return [Visualizacao(n, f) for n, f in pares] + [Visualizacao("Tabela", tab)]


def series_empilhadas(
    df: pd.DataFrame,
    meses: list[pd.Timestamp],
    destaque: pd.Timestamp | None,
    cores: dict[str, str] | None = None,
    meta: float | None = None,
    ordem: list[str] | None = None,
) -> Grafico:
    """Várias séries mensais (mes, serie, valor): barras empilhadas, linhas e tabela. `meta` = linha no total."""
    if df.empty:
        return _vazio3()
    piv = df.pivot_table(index="mes", columns="serie", values="valor", aggfunc="sum").reindex(meses).fillna(0)
    series = [s for s in (ordem or list(piv.columns)) if s in piv.columns]
    x = [rotulo_mes(m) for m in meses]
    cd = [iso(m) for m in meses]
    opac = [1 if destaque is None or m == destaque else 0.42 for m in meses]
    cor = lambda s, i: (cores or {}).get(s, theme.PALETA_CATEGORICA[i % len(theme.PALETA_CATEGORICA)])  # noqa: E731
    formas, rotulos = _faixa_ou_linha(meta, "acima") if meta else ([], [])

    emp = go.Figure(
        [
            go.Bar(
                name=s,
                x=x,
                y=piv[s],
                customdata=cd,
                marker=dict(color=cor(s, i), opacity=opac),
                hovertemplate=s + " %{x}: %{y:,.0f}<extra></extra>",
            )
            for i, s in enumerate(series)
        ]
    )
    total = piv[series].sum(axis=1)
    emp.add_trace(
        go.Scatter(
            x=x,
            y=total,
            mode="text",
            text=[br(v) for v in total],
            textposition="top center",
            hoverinfo="skip",
            showlegend=False,
        )
    )
    _base(emp, legenda=True, barmode="stack", shapes=formas, annotations=rotulos, margin=dict(l=8, r=12, t=26, b=8))
    teto = max(float(total.max() or 0), float(meta or 0))
    emp.update_yaxes(range=[0, teto * 1.22 if teto else 1])

    lin = go.Figure(
        [
            go.Scatter(
                name=s,
                x=x,
                y=piv[s],
                customdata=cd,
                mode="lines+markers",
                line=dict(color=cor(s, i), width=2),
                hovertemplate=s + " %{x}: %{y:,.0f}<extra></extra>",
            )
            for i, s in enumerate(series)
        ]
    )
    _base(lin, legenda=True, margin=dict(l=8, r=12, t=26, b=8))

    tab = tabela(
        ["Mês", *series, "Total"],
        [x, *[[br(v) for v in piv[s]] for s in series], [br(v) for v in total]],
        [m == destaque for m in meses],
    )
    return [Visualizacao("Barras empilhadas", emp), Visualizacao("Linhas", lin), Visualizacao("Tabela", tab)]


def desvios_mensais(
    grade: pd.DataFrame, meses: list[pd.Timestamp], destaque: pd.Timestamp | None, selecionado: str | None = None
) -> Grafico:
    """Grade de metas (chave, curto, mes, valor_txt, codigo, desvio_sinal): mapa de situação, desvios e tabela."""
    if grade.empty:
        return _vazio3()
    nomes = list(dict.fromkeys(grade["curto"]))
    x = [rotulo_mes(m) for m in meses]
    piv_cod = grade.pivot(index="curto", columns="mes", values="codigo").reindex(index=nomes, columns=meses)
    piv_txt = grade.pivot(index="curto", columns="mes", values="valor_txt").reindex(index=nomes, columns=meses)
    piv_des = grade.pivot(index="curto", columns="mes", values="desvio_sinal").reindex(index=nomes, columns=meses)
    num = {"fora": 0, "atencao": 1, "ok": 2}
    z = [[num.get(c) for c in linha] for linha in piv_cod.to_numpy()]
    escala = [
        [0, theme.ATRASADO],
        [0.33, theme.ATRASADO],
        [0.33, theme.ATENCAO],
        [0.66, theme.ATENCAO],
        [0.66, theme.NO_PRAZO],
        [1, theme.NO_PRAZO],
    ]
    cd = [[iso(m) for m in meses] for _ in nomes]
    mapa = go.Figure(
        go.Heatmap(
            x=x,
            y=[n + "  " for n in nomes],
            z=z,
            zmin=0,
            zmax=2,
            colorscale=escala,
            showscale=False,
            xgap=3,
            ygap=3,
            text=piv_txt.fillna("–").to_numpy(),
            texttemplate="%{text}",
            textfont=dict(size=11, color=theme.BRANCO),
            customdata=cd,
            hovertemplate="%{y}<br>%{x}: %{text}<extra>clique para destacar o mês</extra>",
        )
    )
    formas = []
    if destaque is not None and destaque in meses:
        i = meses.index(destaque)
        formas.append(
            dict(
                type="rect",
                xref="x",
                yref="paper",
                x0=i - 0.5,
                x1=i + 0.5,
                y0=0,
                y1=1,
                line=dict(color=COR_DESTAQUE_MES, width=3),
            )
        )
    _base(
        mapa,
        shapes=formas,
        yaxis=dict(autorange="reversed", showgrid=False, tickfont=dict(size=11.5)),
        xaxis=dict(showgrid=False),
    )

    lin = go.Figure(
        [
            go.Scatter(
                name=n,
                x=x,
                y=piv_des.loc[n] * 100,
                customdata=[iso(m) for m in meses],
                mode="lines+markers",
                line=dict(
                    width=3 if n == selecionado else 1.4,
                    color=theme.DESTAQUE if n == selecionado else theme.SERIE_APAGADA,
                ),
                hovertemplate=n + "<br>%{x}: %{y:.1f}%<extra></extra>",
            )
            for n in nomes
        ]
    )
    _base(lin, yaxis=dict(ticksuffix="%", zeroline=True, zerolinecolor=theme.NO_PRAZO, zerolinewidth=2))

    sit = {"ok": "✓", "atencao": "!", "fora": "✕"}
    tab = tabela(
        ["Indicador", *x],
        [nomes, *[[f"{piv_txt.loc[n, m]} {sit.get(piv_cod.loc[n, m], '')}" for n in nomes] for m in meses]],
    )
    return [
        Visualizacao("Mapa de situação", mapa),
        Visualizacao("Desvio da meta (%)", lin),
        Visualizacao("Tabela", tab),
    ]


# ---------------------------------------------------------------- categorias
def barras_h(
    serie: pd.Series,
    cor: str | dict[str, str] = theme.DESTAQUE,
    casas: int = 0,
    sufixo: str = "",
    referencia: float | None = None,
    customdata: list | None = None,
    maximo: float | None = None,
) -> Grafico:
    """Categorias (índice = rótulo, valor = número): barras horizontais, pirulito e tabela."""
    serie = serie.dropna()
    if serie.empty:
        return _vazio3()
    s = serie.sort_values()
    cores = [cor.get(k, theme.NEUTRO) for k in s.index] if isinstance(cor, dict) else [cor] * len(s)
    textos = [br(v, casas, sufixo) for v in s]
    cd = customdata if customdata is not None else None
    if cd is not None:  # acompanha a ordenação
        mapa = dict(zip(serie.index, cd, strict=False))
        cd = [mapa[k] for k in s.index]
    formas = (
        []
        if referencia is None
        else [
            dict(
                type="line",
                x0=referencia,
                x1=referencia,
                yref="paper",
                y0=0,
                y1=1,
                line=dict(color=theme.NO_PRAZO, dash="dash", width=1.5),
            )
        ]
    )
    eixo_x = dict(showticklabels=False, showgrid=False, range=[0, maximo] if maximo else None)
    rotulos = [str(k) for k in s.index]

    bar = go.Figure(
        go.Bar(
            orientation="h",
            y=rotulos,
            x=s,
            text=textos,
            textposition="outside",
            cliponaxis=False,
            marker=dict(color=cores),
            customdata=cd,
            hovertemplate="%{y}: %{text}<extra></extra>",
        )
    )
    _base(
        bar,
        shapes=formas,
        xaxis=eixo_x,
        yaxis=dict(tickfont=dict(size=10.5), type="category"),
        margin=dict(l=8, r=40, t=4, b=4),
    )

    pir = go.Figure(
        [
            go.Scatter(
                x=sum([[0, v, None] for v in s], []),
                y=sum([[k, k, None] for k in rotulos], []),
                mode="lines",
                line=dict(color=theme.GRADE, width=3),
                hoverinfo="skip",
            ),
            go.Scatter(
                x=s,
                y=rotulos,
                mode="markers+text",
                text=textos,
                textposition="middle right",
                customdata=cd,
                marker=dict(size=11, color=cores),
                hovertemplate="%{y}: %{text}<extra></extra>",
            ),
        ]
    )
    _base(
        pir,
        shapes=formas,
        xaxis=eixo_x,
        yaxis=dict(tickfont=dict(size=10.5), type="category"),
        margin=dict(l=8, r=40, t=4, b=4),
    )

    desc = serie.sort_values(ascending=False)
    tab = tabela(["Categoria", "Valor"], [[str(k) for k in desc.index], [br(v, casas, sufixo) for v in desc]])
    return [Visualizacao("Barras", bar), Visualizacao("Pirulito", pir), Visualizacao("Tabela", tab)]


def rosca(serie: pd.Series, cores: dict[str, str] | None = None) -> Grafico:
    """Composição (índice = categoria): rosca, barra 100% e tabela."""
    serie = serie[serie > 0]
    if serie.empty:
        return _vazio3()
    rot = [str(k) for k in serie.index]
    cor = [(cores or {}).get(k, theme.PALETA_CATEGORICA[i % 10]) for i, k in enumerate(rot)]
    pct = serie / serie.sum() * 100
    r = go.Figure(
        go.Pie(
            labels=rot,
            values=serie,
            hole=0.58,
            sort=True,
            textinfo="percent",
            marker=dict(colors=cor, line=dict(color=theme.BRANCO, width=2)),
            hovertemplate="%{label}: %{value} (%{percent})<extra></extra>",
        )
    )
    _base(
        r, legenda=True, legend=dict(x=1, y=0.5, orientation="v", font=dict(size=10.5)), margin=dict(l=4, r=4, t=4, b=4)
    )
    b = go.Figure(
        [
            go.Bar(
                name=k,
                orientation="h",
                y=[""],
                x=[p],
                marker_color=c,
                text=[br(p, 0, "%")],
                textposition="inside",
                hovertemplate=k + ": %{x:.1f}%<extra></extra>",
            )
            for k, p, c in zip(rot, pct, cor, strict=False)
        ]
    )
    _base(
        b, legenda=True, barmode="stack", xaxis=dict(range=[0, 100], ticksuffix="%"), margin=dict(l=4, r=8, t=26, b=4)
    )
    tab = tabela(["Categoria", "Quantidade", "%"], [rot, [br(v) for v in serie], [br(p, 1, "%") for p in pct]])
    return [Visualizacao("Rosca", r), Visualizacao("Barra 100%", b), Visualizacao("Tabela", tab)]


# ---------------------------------------------------------------- distribuições
def distribuicao(
    valores: pd.Series,
    unidade: str = "dias",
    passo: float | None = None,
    limite: float | None = None,
    referencia: float | None = None,
) -> Grafico:
    """Valores soltos: histograma com a mediana, caixa com pontos e tabela-resumo."""
    v = valores.dropna()
    if limite is not None:
        v = v[v <= limite]
    if v.empty:
        return _vazio3()
    med = float(v.median())
    forma = [dict(type="line", x0=med, x1=med, yref="paper", y0=0, y1=1, line=dict(color=COR_DESTAQUE_MES, width=2))]
    if referencia is not None:
        forma.append(
            dict(
                type="line",
                x0=referencia,
                x1=referencia,
                yref="paper",
                y0=0,
                y1=1,
                line=dict(color=theme.NO_PRAZO, width=1.5, dash="dash"),
            )
        )
    rot = [
        dict(
            x=med,
            yref="paper",
            y=1,
            text=f"mediana {br(med, 1)} {unidade}",
            showarrow=False,
            yanchor="bottom",
            font=dict(size=10),
        )
    ]
    h = go.Figure(
        go.Histogram(
            x=v,
            xbins=dict(size=passo) if passo else None,
            marker=dict(color=theme.DESTAQUE, line=dict(color=theme.BRANCO, width=1)),
            hovertemplate="%{x} " + unidade + ": %{y}<extra></extra>",
        )
    )
    _base(
        h,
        shapes=forma,
        annotations=rot,
        xaxis=dict(title=dict(text=unidade, font=dict(size=10))),
        margin=dict(l=8, r=8, t=18, b=8),
    )
    c = go.Figure(
        go.Box(
            x=v,
            boxpoints="all",
            jitter=0.4,
            pointpos=0,
            marker=dict(size=4, color=theme.DESTAQUE, opacity=0.5),
            line=dict(color=theme.GHC_VERDE),
            name="",
            hovertemplate="%{x:.1f}<extra></extra>",
        )
    )
    _base(c, shapes=forma[1:], xaxis=dict(title=dict(text=unidade, font=dict(size=10))))
    q = v.quantile([0.25, 0.5, 0.75, 0.9])
    tab = tabela(
        ["Medida", "Valor"],
        [
            ["Casos", "P25", "Mediana", "P75", "P90", "Máximo"],
            [br(len(v)), *[br(x, 1, " " + unidade) for x in q], br(v.max(), 1, " " + unidade)],
        ],
    )
    return [Visualizacao("Histograma", h), Visualizacao("Caixa com pontos", c), Visualizacao("Resumo", tab)]


def caixas_grupo(
    df: pd.DataFrame,
    cores: dict[str, str] | None = None,
    unidade: str = "dias",
    referencia: float | None = None,
    limite: float | None = None,
) -> Grafico:
    """Valores por grupo (grupo, valor): caixas horizontais, pontos e tabela de medianas."""
    d = df.dropna(subset=["valor"])
    if limite is not None:
        d = d[d["valor"] <= limite]
    if d.empty:
        return _vazio3()
    grupos = list(d.groupby("grupo")["valor"].median().sort_values(ascending=False).index)
    cor = lambda g: (cores or {}).get(g, theme.DESTAQUE)  # noqa: E731
    forma = (
        []
        if referencia is None
        else [
            dict(
                type="line",
                x0=referencia,
                x1=referencia,
                yref="paper",
                y0=0,
                y1=1,
                line=dict(color=theme.NO_PRAZO, dash="dash", width=1.5),
            )
        ]
    )
    eixo = dict(title=dict(text=unidade, font=dict(size=10)), rangemode="tozero")
    cx = go.Figure(
        [
            go.Box(
                x=d.loc[d["grupo"] == g, "valor"],
                name=str(g),
                orientation="h",
                boxpoints=False,
                marker_color=cor(g),
                hovertemplate="%{x:.1f} " + unidade + "<extra>" + str(g) + "</extra>",
            )
            for g in grupos
        ]
    )
    _base(cx, shapes=forma, xaxis=eixo, yaxis=dict(tickfont=dict(size=10.5)))
    pt = go.Figure(
        [
            go.Box(
                x=d.loc[d["grupo"] == g, "valor"],
                name=str(g),
                orientation="h",
                boxpoints="all",
                jitter=0.5,
                pointpos=0,
                fillcolor=theme.TRANSPARENTE,
                line=dict(width=0),
                marker=dict(size=5, color=cor(g), opacity=0.7),
                hovertemplate="%{x:.1f} " + unidade + "<extra>" + str(g) + "</extra>",
            )
            for g in grupos
        ]
    )
    _base(pt, shapes=forma, xaxis=eixo, yaxis=dict(tickfont=dict(size=10.5)))
    est = d.groupby("grupo")["valor"].agg(["size", "median", "max"]).reindex(grupos)
    tab = tabela(
        ["Grupo", "Casos", "Mediana", "Máximo"],
        [grupos, [br(v) for v in est["size"]], [br(v, 1) for v in est["median"]], [br(v, 1) for v in est["max"]]],
    )
    return [Visualizacao("Caixas", cx), Visualizacao("Pontos", pt), Visualizacao("Tabela", tab)]


def pontos_no_tempo(
    pontos: pd.DataFrame,
    mediana: pd.DataFrame,
    meses: list[pd.Timestamp],
    destaque: pd.Timestamp | None,
    meta: float | None = None,
    cores: dict[str, str] | None = None,
    unidade: str = "dias",
    teto: float | None = 40,
    abriveis: set[str] | None = None,
) -> Grafico:
    """Cada caso no tempo (data, valor, grupo, id) com a mediana mensal (mes, valor): pontos, caixas e tabela.

    `abriveis`: ids que viram link (customdata "ciclo:<id>").
    """
    if pontos.empty:
        return _vazio3()
    p = pontos[pontos["data"].dt.to_period("M").dt.to_timestamp().isin(meses)]
    no_mes = p["data"].dt.to_period("M").dt.to_timestamp() == destaque if destaque is not None else True
    cor = [(cores or {}).get(g, theme.NEUTRO) for g in p["grupo"]]
    cd = (
        [f"ciclo:{i}" for i in p["id"]]
        if abriveis is None
        else [
            f"ciclo:{i}" if i in abriveis else iso(d)
            for i, d in zip(p["id"], p["data"].dt.to_period("M").dt.start_time, strict=False)
        ]
    )
    formas, rotulos = _faixa_ou_linha(meta, "abaixo") if meta else ([], [])
    med = mediana.set_index("mes")["valor"].reindex(meses)
    xs, ys = [], []
    for m, v in med.items():
        xs += [m, m + pd.offsets.MonthEnd(0), None]
        ys += [v, v, None]
    eixo_x = dict(tickvals=[m + pd.Timedelta(days=14) for m in meses], ticktext=[rotulo_mes(m) for m in meses])
    eixo_y = dict(title=dict(text=unidade, font=dict(size=10)), range=[0, teto] if teto else None)
    pts = go.Figure(
        [
            go.Scattergl(
                x=p["data"],
                y=p["valor"],
                mode="markers",
                customdata=cd,
                text=p["grupo"] + " · " + p["id"],
                marker=dict(
                    size=6,
                    color=cor,
                    opacity=pd.Series(no_mes, index=p.index).map({True: 0.95, False: 0.3}).tolist()
                    if destaque is not None
                    else 0.8,
                ),
                hovertemplate="%{text}<br>%{y:.1f} " + unidade + "<extra>clique para abrir a jornada</extra>",
            ),
            go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=theme.GHC_VERDE, width=2.5), hoverinfo="skip"),
        ]
    )
    _base(pts, shapes=formas, annotations=rotulos, xaxis=eixo_x, yaxis=eixo_y)
    pm = p.assign(mes=p["data"].dt.to_period("M").dt.to_timestamp())
    cx = go.Figure(
        [
            go.Box(
                y=pm.loc[pm["mes"] == m, "valor"],
                name=rotulo_mes(m),
                boxpoints=False,
                marker_color=theme.DESTAQUE if m == destaque else COR_CLARA,
                customdata=[iso(m)] * int((pm["mes"] == m).sum()),
                hovertemplate="%{y:.1f} " + unidade + "<extra></extra>",
            )
            for m in meses
        ]
    )
    _base(cx, shapes=formas, yaxis=eixo_y)
    cont = pm.groupby("mes").size().reindex(meses).fillna(0)
    tab = tabela(
        ["Mês", "Mediana", "Casos"],
        [[rotulo_mes(m) for m in meses], [br(v, 1) for v in med], [br(v) for v in cont]],
        [m == destaque for m in meses],
    )
    return [Visualizacao("Pontos por caso", pts), Visualizacao("Caixas por mês", cx), Visualizacao("Tabela", tab)]


# ---------------------------------------------------------------- tempo diário, horas, calendário
def diario_com_faixa(
    diario: pd.DataFrame,
    mensal: pd.DataFrame,
    meses: list[pd.Timestamp],
    destaque: pd.Timestamp | None,
    meta=None,
    polaridade: str = "faixa",
    pct: bool = True,
) -> Grafico:
    """Valor por dia (data, valor) com a média do mês (mes, valor): barras diárias, barras mensais e tabela."""
    if diario.empty:
        return _vazio3()
    fator = 100 if pct else 1
    d = diario[diario["data"].dt.to_period("M").dt.to_timestamp().isin(meses)]
    mes_d = d["data"].dt.to_period("M").dt.to_timestamp()
    y = d["valor"] * fator
    cores = [COR_STATUS[status_meta(v / fator, meta, polaridade)[0]] if meta else theme.DESTAQUE for v in y]
    opac = [1 if destaque is None or m == destaque else 0.35 for m in mes_d]
    formas, rotulos = _faixa_ou_linha(meta, polaridade, fator)
    med = mensal.set_index("mes")["valor"].reindex(meses) * fator
    xs, ys = [], []
    for m, v in med.items():
        xs += [m, m + pd.offsets.MonthEnd(0), None]
        ys += [v, v, None]
    eixo_x = dict(tickvals=[m + pd.Timedelta(days=14) for m in meses], ticktext=[rotulo_mes(m) for m in meses])
    fig = go.Figure(
        [
            go.Bar(
                x=d["data"],
                y=y,
                customdata=[iso(m) for m in mes_d],
                marker=dict(color=cores, opacity=opac, line_width=0),
                hovertemplate="%{x|%d/%m}: %{y:.0f}" + ("%" if pct else "") + "<extra></extra>",
            ),
            go.Scatter(x=xs, y=ys, mode="lines", line=dict(color=theme.GHC_VERDE, width=2.5), hoverinfo="skip"),
        ]
    )
    _base(
        fig,
        bargap=0.15,
        shapes=formas,
        annotations=rotulos,
        xaxis=eixo_x,
        yaxis=dict(ticksuffix="%" if pct else "", rangemode="tozero"),
    )
    mensal_fig = serie_meta(mensal, meses, destaque, meta, polaridade, pct=pct)
    return [Visualizacao("Diária", fig), Visualizacao("Mensal", mensal_fig[0].figura), mensal_fig[2]]


def mapa_calor(matriz: pd.DataFrame, rotulo_valor: str = "", zmax: float | None = None, casas: int = 1) -> Grafico:
    """Matriz (linhas × colunas): mapa de calor, linhas por linha da matriz e tabela."""
    if matriz.empty or matriz.to_numpy().sum() == 0:
        return _vazio3()
    linhas, colunas = [str(i) for i in matriz.index], [str(c) for c in matriz.columns]
    h = go.Figure(
        go.Heatmap(
            z=matriz.to_numpy(),
            x=colunas,
            y=linhas,
            colorscale=theme.ESCALA_SEQUENCIAL,
            zmin=0,
            zmax=zmax,
            xgap=1,
            ygap=1,
            colorbar=dict(thickness=8, len=0.9, tickfont=dict(size=9)),
            hovertemplate="%{y} %{x}: %{z:.1f} " + rotulo_valor + "<extra></extra>",
        )
    )
    _base(h, xaxis=dict(showgrid=False, tickfont=dict(size=9.5)), yaxis=dict(showgrid=False, autorange="reversed"))
    lin = go.Figure(
        [
            go.Scatter(
                name=r,
                x=colunas,
                y=matriz.iloc[i],
                mode="lines",
                line=dict(color=theme.PALETA_CATEGORICA[i % 10], width=1.8),
                hovertemplate=r + " %{x}: %{y:.1f}<extra></extra>",
            )
            for i, r in enumerate(linhas)
        ]
    )
    _base(lin, legenda=True, margin=dict(l=8, r=8, t=26, b=8))
    tab = tabela(["", *colunas], [linhas, *[[br(v, casas) for v in matriz[c]] for c in matriz.columns]])
    return [Visualizacao("Mapa de calor", h), Visualizacao("Linhas", lin), Visualizacao("Tabela", tab)]


def linha_diaria(
    df: pd.DataFrame,
    coluna: str,
    meses: list[pd.Timestamp],
    destaque: pd.Timestamp | None,
    rotulo: str,
    referencia: float | None = None,
) -> Grafico:
    """Série diária (data, coluna): linha em degraus, área e tabela semanal."""
    if df.empty:
        return _vazio3()
    d = df[df["data"].dt.to_period("M").dt.to_timestamp().isin(meses)]
    eixo_x = dict(tickvals=[m + pd.Timedelta(days=14) for m in meses], ticktext=[rotulo_mes(m) for m in meses])
    formas = []
    if destaque is not None:
        formas.append(
            dict(
                type="rect",
                xref="x",
                yref="paper",
                x0=destaque,
                x1=destaque + pd.offsets.MonthEnd(0),
                y0=0,
                y1=1,
                fillcolor=theme.MARCA_MES_FUNDO,
                line_width=0,
                layer="below",
            )
        )
    if referencia is not None:
        formas.append(
            dict(
                type="line",
                xref="paper",
                x0=0,
                x1=1,
                y0=referencia,
                y1=referencia,
                line=dict(color=theme.ATRASADO, dash="dash", width=1.5),
            )
        )
    cd = [iso(m) for m in d["data"].dt.to_period("M").dt.to_timestamp()]
    dica = "%{x|%d/%m}: %{y} " + rotulo + "<extra></extra>"
    deg = go.Figure(
        go.Scatter(
            x=d["data"],
            y=d[coluna],
            customdata=cd,
            mode="lines",
            line=dict(shape="hv", color=theme.DESTAQUE, width=2),
            hovertemplate=dica,
        )
    )
    _base(deg, shapes=formas, xaxis=eixo_x, yaxis=dict(rangemode="tozero"))
    area = go.Figure(
        go.Scatter(
            x=d["data"],
            y=d[coluna],
            customdata=cd,
            fill="tozeroy",
            mode="lines",
            line=dict(color=theme.DESTAQUE, width=1),
            fillcolor=theme.FAIXA_REFERENCIA,
            hovertemplate=dica,
        )
    )
    _base(area, shapes=formas, xaxis=eixo_x, yaxis=dict(rangemode="tozero"))
    sem = d.set_index("data")[coluna].resample("W-MON", label="left", closed="left").max()
    tab = tabela(["Semana", "Máximo " + rotulo], [[s.strftime("%d/%m") for s in sem.index], [br(v) for v in sem]])
    return [Visualizacao("Degraus", deg), Visualizacao("Área", area), Visualizacao("Tabela semanal", tab)]


def barras_tempo(
    df: pd.DataFrame,
    rotulo: str,
    referencia: float | None = None,
    formato_data: str = "%d/%m",
    cores_por_valor: bool = False,
) -> Grafico:
    """Contagem por período curto (rotulo, valor), ex.: semanas ou dias: colunas, linha e tabela."""
    if df.empty:
        return _vazio3()
    x = [d.strftime(formato_data) if hasattr(d, "strftime") else str(d) for d in df["rotulo"]]
    cores = [
        theme.ATRASADO if cores_por_valor and referencia and v > referencia else theme.DESTAQUE for v in df["valor"]
    ]
    formas, rot = ([], []) if referencia is None else _faixa_ou_linha(referencia, "acima")
    if rot:
        rot[0]["text"] = f"{br(referencia)} {rotulo}"
    col = go.Figure(
        go.Bar(
            x=x,
            y=df["valor"],
            marker_color=cores,
            text=[br(v) for v in df["valor"]],
            textposition="outside",
            cliponaxis=False,
            hovertemplate="%{x}: %{y}<extra></extra>",
        )
    )
    _base(
        col,
        shapes=formas,
        annotations=rot,
        yaxis=dict(rangemode="tozero"),
        margin=dict(l=8, r=8, t=14, b=8),
        xaxis=dict(type="category"),
    )
    lin = go.Figure(
        go.Scatter(
            x=x,
            y=df["valor"],
            mode="lines+markers",
            line=dict(color=theme.DESTAQUE, width=2),
            hovertemplate="%{x}: %{y}<extra></extra>",
        )
    )
    _base(lin, shapes=formas, yaxis=dict(rangemode="tozero"), xaxis=dict(type="category"))
    tab = tabela(["Período", rotulo.capitalize()], [x, [br(v) for v in df["valor"]]])
    return [Visualizacao("Colunas", col), Visualizacao("Linha", lin), Visualizacao("Tabela", tab)]


def duas_series(
    df: pd.DataFrame,
    meses: list[pd.Timestamp],
    destaque: pd.Timestamp | None,
    cores: dict[str, str] | None = None,
    formato_x: str | None = None,
) -> Grafico:
    """Duas ou mais séries mensais para comparar (mes, serie, valor): linhas, barras lado a lado e tabela."""
    if df.empty:
        return _vazio3()
    piv = df.pivot_table(index="mes", columns="serie", values="valor", aggfunc="sum").reindex(meses).fillna(0)
    x = [pd.Timestamp(m).strftime(formato_x) if formato_x else rotulo_mes(m) for m in meses]
    cd = [iso(m) for m in meses] if not formato_x else None
    cor = lambda s, i: (cores or {}).get(s, theme.PALETA_CATEGORICA[i % 10])  # noqa: E731
    formas = []
    if destaque is not None and destaque in meses:
        i = meses.index(destaque)
        formas.append(
            dict(
                type="rect",
                xref="x",
                yref="paper",
                x0=i - 0.4,
                x1=i + 0.4,
                y0=0,
                y1=1,
                fillcolor=theme.MARCA_MES_FUNDO_FORTE,
                line_width=0,
                layer="below",
            )
        )
    lin = go.Figure(
        [
            go.Scatter(
                name=s,
                x=x,
                y=piv[s],
                customdata=cd,
                mode="lines+markers",
                line=dict(color=cor(s, i), width=2, dash="solid" if i == 0 else "dot"),
                hovertemplate=s + " %{x}: %{y}<extra></extra>",
            )
            for i, s in enumerate(piv.columns)
        ]
    )
    _base(lin, legenda=True, shapes=formas, margin=dict(l=8, r=8, t=26, b=8))
    bar = go.Figure(
        [
            go.Bar(
                name=s,
                x=x,
                y=piv[s],
                customdata=cd,
                marker_color=cor(s, i),
                hovertemplate=s + " %{x}: %{y}<extra></extra>",
            )
            for i, s in enumerate(piv.columns)
        ]
    )
    _base(bar, legenda=True, barmode="group", margin=dict(l=8, r=8, t=26, b=8))
    tab = tabela(
        ["Mês", *piv.columns], [x, *[[br(v) for v in piv[s]] for s in piv.columns]], [m == destaque for m in meses]
    )
    return [Visualizacao("Linhas", lin), Visualizacao("Barras lado a lado", bar), Visualizacao("Tabela", tab)]


def empilhadas_h(df: pd.DataFrame, categorias: list[str], series: dict[str, str], unidade: str = "h") -> Grafico:
    """Categorias com partes (categoria + uma coluna por série; `series` = coluna → cor): barras empilhadas,
    agrupadas e tabela. Ex.: espera × execução por etapa."""
    d = df.set_index(df.columns[0]).reindex([c for c in categorias if c in set(df[df.columns[0]])])
    if d.empty:
        return _vazio3()
    rot = [str(i) for i in d.index]
    nomes = {c: {"espera_h": "Espera", "execucao_h": "Execução"}.get(c, c.split("_")[0].capitalize()) for c in series}

    def fig(modo: str) -> go.Figure:
        f = go.Figure(
            [
                go.Bar(
                    name=nomes[c],
                    orientation="h",
                    y=rot,
                    x=d[c],
                    marker_color=cor,
                    hovertemplate="%{y}<br>" + nomes[c].lower() + " %{x:.1f} " + unidade + "<extra></extra>",
                )
                for c, cor in series.items()
            ]
        )
        return _base(
            f,
            legenda=True,
            barmode=modo,
            xaxis=dict(ticksuffix=" " + unidade),
            yaxis=dict(autorange="reversed", tickfont=dict(size=10.5)),
            margin=dict(l=8, r=10, t=26, b=8),
        )

    tab = tabela(["", *[nomes[c] for c in series]], [rot, *[[br(v, 1, " " + unidade) for v in d[c]] for c in series]])
    return [
        Visualizacao("Barras empilhadas", fig("stack")),
        Visualizacao("Barras agrupadas", fig("group")),
        Visualizacao("Tabela", tab),
    ]


def comparacao_h(df: pd.DataFrame, cores: dict[str, str] | None, unidade: str = "d") -> Grafico:
    """Categoria com valor do caso e referência (categoria, caso, referencia): agrupadas, halteres e tabela."""
    if df.empty:
        return _vazio3()
    rot = list(df["categoria"])
    cor = [(cores or {}).get(c, theme.DESTAQUE) for c in rot]
    g = go.Figure(
        [
            go.Bar(
                name="Este caso",
                orientation="h",
                y=rot,
                x=df["caso"],
                marker_color=cor,
                hovertemplate="%{y}: %{x:.1f} " + unidade + "<extra>este caso</extra>",
            ),
            go.Bar(
                name="Mediana do serviço",
                orientation="h",
                y=rot,
                x=df["referencia"],
                marker_color=theme.REFERENCIA,
                hovertemplate="%{y}: %{x:.1f} " + unidade + "<extra>mediana</extra>",
            ),
        ]
    )
    _base(
        g,
        legenda=True,
        barmode="group",
        xaxis=dict(ticksuffix=" " + unidade),
        yaxis=dict(autorange="reversed", tickfont=dict(size=10.5)),
        margin=dict(l=8, r=10, t=26, b=8),
    )
    hal = go.Figure(
        [
            go.Scatter(
                x=sum([[a, b, None] for a, b in zip(df["caso"], df["referencia"], strict=False)], []),
                y=sum([[r, r, None] for r in rot], []),
                mode="lines",
                line=dict(color=theme.GRADE, width=3),
                hoverinfo="skip",
                showlegend=False,
            ),
            go.Scatter(
                name="Mediana do serviço",
                x=df["referencia"],
                y=rot,
                mode="markers",
                marker=dict(size=10, color=theme.SERIE_APAGADA),
                hovertemplate="%{y}: %{x:.1f}<extra>mediana</extra>",
            ),
            go.Scatter(
                name="Este caso",
                x=df["caso"],
                y=rot,
                mode="markers",
                marker=dict(size=11, color=cor),
                hovertemplate="%{y}: %{x:.1f}<extra>este caso</extra>",
            ),
        ]
    )
    _base(
        hal,
        legenda=True,
        xaxis=dict(ticksuffix=" " + unidade),
        yaxis=dict(autorange="reversed"),
        margin=dict(l=8, r=10, t=26, b=8),
    )
    tab = tabela(
        ["Etapa", "Este caso", "Mediana"], [rot, [br(v, 1) for v in df["caso"]], [br(v, 1) for v in df["referencia"]]]
    )
    return [Visualizacao("Barras agrupadas", g), Visualizacao("Halteres", hal), Visualizacao("Tabela", tab)]


def pontos_datas(
    df: pd.DataFrame, cores: dict[str, str] | None, referencia: float | None = None, unidade: str = "min"
) -> Grafico:
    """Eventos no tempo (data, valor, tipo): pontos, linha e tabela. Ex.: sessões de um paciente."""
    if df.empty:
        return _vazio3("Sem registros no período")
    cor = [(cores or {}).get(t, theme.NEUTRO) for t in df["tipo"]]
    forma = (
        []
        if referencia is None
        else [
            dict(
                type="line",
                xref="paper",
                x0=0,
                x1=1,
                y0=referencia,
                y1=referencia,
                line=dict(color=theme.NO_PRAZO, dash="dash", width=1),
            )
        ]
    )
    dica = "%{x|%d/%m %H:%M}<br>%{text} · %{y} " + unidade + "<extra></extra>"
    p = go.Figure(
        go.Scatter(
            x=df["data"],
            y=df["valor"],
            text=df["tipo"],
            mode="markers",
            marker=dict(size=8, color=cor),
            hovertemplate=dica,
        )
    )
    _base(p, shapes=forma, xaxis=dict(tickformat="%d/%m"), yaxis=dict(rangemode="tozero"))
    linha = go.Figure(
        go.Scatter(
            x=df["data"],
            y=df["valor"],
            text=df["tipo"],
            mode="lines+markers",
            line=dict(color=theme.DESTAQUE, width=1.5),
            marker=dict(size=6, color=cor),
            hovertemplate=dica,
        )
    )
    _base(linha, shapes=forma, xaxis=dict(tickformat="%d/%m"), yaxis=dict(rangemode="tozero"))
    tab = tabela(
        ["Data", "Tipo", unidade],
        [[d.strftime("%d/%m %H:%M") for d in df["data"]], list(df["tipo"]), [br(v) for v in df["valor"]]],
    )
    return [Visualizacao("Pontos", p), Visualizacao("Linha", linha), Visualizacao("Tabela", tab)]


# ---------------------------------------------------------------- jornada de um ciclo
def linha_do_tempo(atividades: pd.DataFrame, cores_etapa: dict[str, str]) -> Grafico:
    """Atividades de um ciclo (atividade, etapa, espera_ini, inicio, termino, no_prazo, atraso_dias) em dias desde
    a primeira: barras de espera + execução (Gantt), avanço acumulado e tabela."""
    a = atividades
    if a.empty:
        return _vazio3("Ciclo sem atividades concluídas")
    t0 = a["espera_ini"].min()
    dias = lambda s: (s - t0).dt.total_seconds() / 86400  # noqa: E731
    y = [f"{i + 1}. {n}" for i, n in enumerate(a["atividade"])]
    cor = [cores_etapa.get(e, theme.DESTAQUE) for e in a["etapa"]]
    ini, esp, fim = dias(a["inicio"]), dias(a["espera_ini"]), dias(a["termino"])
    info = [
        e + (" · no prazo" if ok else f" · atraso {br(at, 1)} d")
        for e, ok, at in zip(a["etapa"], a["no_prazo"], a["atraso_dias"], strict=False)
    ]
    g = go.Figure(
        [
            go.Bar(
                orientation="h",
                y=y,
                base=esp,
                x=(ini - esp).clip(lower=0),
                marker=dict(color=cor, opacity=0.28),
                hovertemplate="%{y}<br>espera %{x:.1f} d<extra></extra>",
            ),
            go.Bar(
                orientation="h",
                y=y,
                base=ini,
                x=(fim - ini).clip(lower=0.06),
                customdata=info,
                marker=dict(
                    color=cor,
                    line=dict(color=[(theme.TRANSPARENTE if ok else theme.ATRASADO) for ok in a["no_prazo"]], width=2),
                ),
                hovertemplate="%{y}<br>%{customdata}<extra></extra>",
            ),
        ]
    )
    _base(
        g,
        barmode="overlay",
        bargap=0.25,
        xaxis=dict(title=dict(text="dias desde a primeira atividade", font=dict(size=10))),
        yaxis=dict(autorange="reversed", tickfont=dict(size=9.5)),
    )
    ac = go.Figure(
        go.Scatter(
            x=fim,
            y=list(range(1, len(a) + 1)),
            text=a["atividade"],
            mode="lines+markers",
            line=dict(shape="hv", color=theme.DESTAQUE, width=2),
            marker=dict(size=8, color=[theme.NO_PRAZO if ok else theme.ATRASADO for ok in a["no_prazo"]]),
            hovertemplate="%{text}<br>dia %{x:.1f}<extra></extra>",
        )
    )
    _base(
        ac,
        xaxis=dict(title=dict(text="dias", font=dict(size=10))),
        yaxis=dict(title=dict(text="atividades concluídas", font=dict(size=10))),
    )
    tab = tabela(
        ["#", "Atividade", "Etapa", "Espera (h)", "Execução (h)", "Prazo"],
        [
            list(range(1, len(a) + 1)),
            list(a["atividade"]),
            list(a["etapa"]),
            [br(v * 24, 1) for v in ini - esp],
            [br(v * 24, 1) for v in fim - ini],
            [
                "no prazo" if ok else f"atraso {br(at, 1)} d"
                for ok, at in zip(a["no_prazo"], a["atraso_dias"], strict=False)
            ],
        ],
    )
    return [Visualizacao("Linha do tempo", g), Visualizacao("Avanço acumulado", ac), Visualizacao("Tabela", tab)]
