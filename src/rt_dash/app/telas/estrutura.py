"""Tópicos e telas de indicadores (rota /telas/).

Cada **tópico** aparece no menu lateral; cada **tela** aparece no submenu do tópico. Uma tela tem:
- um gráfico principal (o indicador grande) e três gráficos menores, todos da fábrica `viz/graficos.py`;
- a leitura do mês (valor, meta, situação e uma frase) ao lado do gráfico principal;
- opcionalmente a chave de um indicador-chave com meta (`metrics/gestao.py`, `INDICADORES`).

Para criar uma tela: escreva as funções `gerar(e: Estado) -> Grafico` (dados de `metrics/telas.py`, figura de
`viz/graficos.py`) e acrescente a `Tela` em `TELAS` e o id dela no tópico. O layout e os callbacks não mudam.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property

import pandas as pd

from rt_dash.config import Settings
from rt_dash.data import Dataset
from rt_dash.metrics import REGISTRO
from rt_dash.metrics import fluxo as fx
from rt_dash.metrics import monthly as mm
from rt_dash.metrics import telas as mt
from rt_dash.metrics.gestao import INDICADORES, qualidade_dados
from rt_dash.viz import graficos as gr
from rt_dash.viz import theme
from rt_dash.viz.graficos import Grafico, br


@dataclass
class Estado:
    """O que uma tela precisa para se desenhar: dados (já filtrados), mês em destaque, ciclo e escolhas."""

    ds: Dataset
    st: Settings
    meses: list[pd.Timestamp]
    mes: pd.Timestamp
    ciclo: str | None = None
    meta_sel: str = "pacientes_novos"
    cache: dict = field(default_factory=dict)

    @property
    def nome_mes(self) -> str:
        return [
            "janeiro",
            "fevereiro",
            "março",
            "abril",
            "maio",
            "junho",
            "julho",
            "agosto",
            "setembro",
            "outubro",
            "novembro",
            "dezembro",
        ][self.mes.month - 1]

    @cached_property
    def grade(self) -> pd.DataFrame:
        if "grade" not in self.cache:
            self.cache["grade"] = mt.grade_metas(self.ds, self.st, self.meses)
        return self.cache["grade"]

    def serie(self, chave: str) -> pd.DataFrame:
        """Série mensal de um indicador-chave (gestao.INDICADORES) ou do registro (REGISTRO)."""
        k = "serie:" + chave
        if k not in self.cache:
            self.cache[k] = (
                INDICADORES[chave].calcular(self.ds, self.st)
                if chave in INDICADORES
                else REGISTRO[chave].calcular(self.ds, self.st)
            )
        return self.cache[k]


@dataclass(frozen=True)
class Peca:
    """Um gráfico da tela. `titulo` pode depender do estado (ex.: nome do mês)."""

    titulo: str | Callable[[Estado], str]
    info: str
    gerar: Callable[[Estado], Grafico]

    def rotulo(self, e: Estado) -> str:
        return self.titulo(e) if callable(self.titulo) else self.titulo


@dataclass(frozen=True)
class Leitura:
    rotulo: str
    numero: str
    unidade: str = ""
    meta: str = ""
    codigo: str = "sem_meta"  # ok | atencao | fora | sem_meta
    situacao: str = ""
    frase: str = ""
    acao: tuple[str, str] | None = None  # (texto, id da tela)


@dataclass(frozen=True)
class Tela:
    id: str
    nome: str
    pergunta: str
    principal: Peca | None = None
    menores: tuple[Peca, ...] = ()
    indicador: str | None = None  # chave em gestao.INDICADORES
    frase: Callable[[Estado], str] | None = None
    leitura: Callable[[Estado], Leitura] | None = None
    especial: str | None = None  # fichas | sobre | acoes | dados (telas de texto/tabela)
    usa_ciclo: bool = False


@dataclass(frozen=True)
class Topico:
    id: str
    nome: str
    icone: str  # arquivo em assets/icones (sem .svg)
    descricao: str
    telas: tuple[str, ...]


# ---------------------------------------------------------------- ajudantes
def _meta(chave: str, st: Settings):
    return INDICADORES[chave].meta(st)


def serie_ind(chave: str, primeira: str = "barras") -> Callable[[Estado], Grafico]:
    """Gráfico mensal de um indicador-chave, com meta e situação (a mesma função em qualquer tela)."""

    def gerar(e: Estado) -> Grafico:
        ind = INDICADORES[chave]
        return gr.serie_meta(
            e.serie(chave), e.meses, e.mes, ind.meta(e.st), ind.polaridade, ind.pct, ind.casas, primeira=primeira
        )

    return gerar


def valor_mes(e: Estado, chave: str) -> float | None:
    s = e.serie(chave)
    if s.empty:
        return None
    t = s.groupby("mes")["valor"].sum()
    return float(t[e.mes]) if e.mes in t.index else None


def texto_meta(chave: str, st: Settings) -> str:
    ind, meta = INDICADORES[chave], _meta(chave, st)
    if meta is None or ind.polaridade == "neutra":
        return "Sem meta definida"
    f, suf = (100, "%") if ind.pct else (1, "")
    lo, hi = meta if isinstance(meta, tuple | list) else (meta, meta)
    if ind.polaridade == "faixa":
        return f"Meta: {br(lo * f)}{suf} a {br(hi * f)}{suf}"
    return (
        f"Meta: acima de {br(lo * f)}{suf}"
        if ind.polaridade in ("acima", "maior")
        else f"Meta: abaixo de {br(hi * f)}{suf}"
    )


def leitura_indicador(e: Estado, chave: str, frase: str, unidade: str = "") -> Leitura:
    ind = INDICADORES[chave]
    v = valor_mes(e, chave)
    codigo, texto = (
        fx.status_meta(v, _meta(chave, e.st), ind.polaridade) if ind.polaridade != "neutra" else ("sem_meta", "")
    )
    numero = "–" if v is None else br(v * (100 if ind.pct else 1), 1 if ind.pct or ind.casas else 0)
    return Leitura(
        f"{ind.curto} · {e.nome_mes}",
        numero,
        "%" if ind.pct else unidade,
        texto_meta(chave, e.st),
        codigo,
        texto,
        frase,
    )


def meses_dentro(e: Estado, chave: str) -> int:
    g = e.grade
    return int(((g["chave"] == chave) & (g["codigo"] == "ok")).sum())


# ---------------------------------------------------------------- telas: Visão geral


def _ciclos_longos(e: Estado):
    """Ciclos mais longos do mês; o clique numa barra abre a jornada do ciclo."""
    t = mt.ciclos_mais_longos(e.ds, e.mes)
    return gr.barras_h(
        pd.Series(t["lead_time_dias"].to_numpy(), index=t["ciclo_id"]),
        dict(zip(t["ciclo_id"], t["tipo_fluxo"].map(theme.CORES_FLUXO), strict=False)),
        1,
        " d",
        customdata=[f"ciclo:{c}" for c in t["ciclo_id"]],
    )


def _metas_principal(e: Estado) -> Grafico:
    sel = INDICADORES[e.meta_sel].curto if e.meta_sel in INDICADORES else None
    return gr.desvios_mensais(e.grade, e.meses, e.mes, sel)


def _metas_desvio_mes(e: Estado) -> Grafico:
    g = e.grade[e.grade["mes"] == e.mes].dropna(subset=["desvio_sinal"])
    s = pd.Series((g["desvio_sinal"] * 100).to_numpy(), index=g["curto"])
    cores = {k: theme.NO_PRAZO if v >= 0 else theme.ATRASADO for k, v in s.items()}
    graf = gr.barras_h(s, cores, casas=1, sufixo="%")
    for v in graf[:2]:  # desvio tem sinal: eixo com zero e sem cortar as barras negativas
        v.figura.update_xaxes(
            showticklabels=True,
            ticksuffix="%",
            zeroline=True,
            zerolinecolor=theme.NEUTRO,
            range=[min(0, s.min()) * 2.8 - 12, max(0, s.max()) * 1.4 + 6],
        )
    return graf


# Meta cumprida = dentro da meta ou na tolerância (“perto do limite”), pedido do Romulo em 27/11/2026.
CUMPRIDA = ("ok", "atencao")


def _situacao_cumpridas(n: int, total: int) -> str:
    """Todas cumpridas = ok; até 2 de fora = atenção; mais que isso = fora."""
    return "ok" if n >= total else "atencao" if n >= total - 2 else "fora"


CORES_EFICIENCIA = {
    "Tomografaram": theme.PALETA_GRADIENTE[3],
    "Plano aprovado": theme.CORES_FLUXO["Eletivo"],
    "Iniciaram": theme.NO_PRAZO,
    "Retomografias": theme.CORES_FLUXO["Prioridade"],
    "Não trataram": theme.ATRASADO,
}
CORES_FUNIL = {
    "Tomografaram (TC importada)": theme.PALETA_GRADIENTE[3],
    "Retomografias": theme.CORES_FLUXO["Prioridade"],
    "Plano aprovado": theme.CORES_FLUXO["Eletivo"],
    "Iniciaram tratamento": theme.NO_PRAZO,
    f"Não trataram (> {mt.DIAS_PARA_TRATAR} dias)": theme.ATRASADO,
    "Aguardando início": theme.NEUTRO,
}
CORES_BRAQUI = {
    "Pacientes com aplicação": theme.CORES_FLUXO["Braquiterapia"],
    "Cursos agendados": theme.CORES_FLUXO["Eletivo"],
    "Cursos concluídos": theme.NO_PRAZO,
}
CORES_CURSO = {
    "Concluídos": theme.NO_PRAZO,
    "Em andamento": theme.NEUTRO,
    "Provável cancelamento": theme.ATRASADO,
}


def _leitura_retomografia(e: Estado) -> Leitura:
    f = mt.funil_planejamento(e.ds, e.mes)
    if f.empty:
        return _sem_meta(f"Retomografias · {e.nome_mes}", None, "", "Sem TC importada neste mês.")
    tc, retomo = int(f.iloc[0]), int(f["Retomografias"])
    nao = int(f.iloc[4])
    frase = (
        f"{br(retomo / tc * 100, 1)}% das {tc} TC do mês. {int(f['Plano aprovado'])} viraram plano aprovado, "
        f"{int(f['Iniciaram tratamento'])} iniciaram o tratamento e {nao} não trataram."
    )
    return _sem_meta(f"Retomografias · {e.nome_mes}", retomo, "TC refeitas", frase)


def _leitura_braqui(e: Estado) -> Leitura:
    r = mt.resumo_braqui_mes(e.ds, e.mes)
    cursos = mt.situacao_cursos_braqui(e.ds, e.mes)
    nao = int(cursos.get("Provável cancelamento", 0))
    frase = (
        f"{r['pacientes']} pacientes com aplicação no mês; {r['concluidos']} concluíram o curso. "
        f"Até {e.nome_mes}, {nao} cursos agendados não foram concluídos (provável cancelamento)."
    )
    return _sem_meta(f"Aplicações de braquiterapia · {e.nome_mes}", r["aplicacoes"], "aplicações", frase)


def _metas_cumpridas(e: Estado) -> Grafico:
    g = e.grade
    df = g[g["codigo"].isin(CUMPRIDA)].groupby("mes").size().reindex(e.meses).fillna(0).rename("valor").reset_index()
    return gr.serie_meta(df, e.meses, e.mes)


def _leitura_metas(e: Estado) -> Leitura:
    g = e.grade[e.grade["mes"] == e.mes]
    n, total = int(g["codigo"].isin(CUMPRIDA).sum()), len(g)
    fora = ", ".join(g.loc[~g["codigo"].isin(CUMPRIDA), "curto"])
    tolerancia = ", ".join(g.loc[g["codigo"] == "atencao", "curto"])
    sel = e.meta_sel if e.meta_sel in INDICADORES else "pacientes_novos"
    destino = {
        "pacientes_novos": "novos",
        "ocupacao_al": "acelerador",
        "ocupacao_tc": "tomografo",
        "no_prazo": "prazo",
        "lead_time": "ciclo",
        "sessoes": "turno",
        "duracao_sessao": "sessao",
    }
    return Leitura(
        f"Metas cumpridas · {e.nome_mes}",
        str(n),
        f"/ {total}",
        "Metas definidas pelo serviço",
        _situacao_cumpridas(n, total),
        "Dentro da meta" if n == total else f"{total - n} fora da meta",
        " ".join(
            [
                ("Fora da meta: " + fora + ".") if fora else "Todas as metas cumpridas.",
                ("Cumpridas pela tolerância: " + tolerancia + ".") if tolerancia else "",
            ]
        ).strip(),
        (f"Abrir {INDICADORES[sel].curto} →", destino.get(sel, "novos")),
    )


# ---------------------------------------------------------------- telas: Tratamento
def _ocupacao_diaria(e: Estado) -> Grafico:
    k = "ocup_diaria"
    if k not in e.cache:
        e.cache[k] = mt.ocupacao_diaria(e.ds, e.st)
    return gr.diario_com_faixa(e.cache[k], e.serie("ocupacao_al"), e.meses, e.mes, _meta("ocupacao_al", e.st))


def _sessoes_turno(e: Estado) -> Grafico:
    return gr.series_empilhadas(
        mm.sessoes_por_turno(e.ds, e.st),
        e.meses,
        e.mes,
        theme.CORES_TURNO,
        meta=e.st.meta_sessoes_mes,
        ordem=["Dia", "Noite"],
    )


CORES_SESSAO = theme.CORES_SESSAO


# ---------------------------------------------------------------- jornada
def _ciclo(e: Estado) -> str | None:
    return e.ciclo


def _leitura_jornada(e: Estado) -> Leitura:
    r = mt.resumo_do_ciclo(e.ds, e.ciclo) if e.ciclo else {}
    if not r:
        return Leitura("Duração do ciclo", "–", frase="Escolha um ciclo no seletor acima.")
    meta = e.st.meta_lead_time_dias
    codigo, texto = fx.status_meta(r["lead_time"], meta, "abaixo")
    ate = "" if pd.isna(r["ate_tratamento"]) else f" Início do tratamento {br(r['ate_tratamento'])} dias após a TC."
    return Leitura(
        "Duração do ciclo",
        br(r["lead_time"], 1),
        "dias",
        f"Meta do serviço: mediana abaixo de {br(meta)} dias",
        codigo,
        texto,
        f"Fluxo {r['fluxo']}. {r['n']} atividades, {r['atrasadas']} fora do prazo." + ate,
        ("← Voltar à duração do ciclo", "ciclo"),
    )


# ---------------------------------------------------------------- definição das telas
def _sem_meta(rotulo: str, valor: float | None, unidade: str, frase: str, casas: int = 0) -> Leitura:
    return Leitura(rotulo, br(valor, casas), unidade, "Indicador de acompanhamento, sem meta", "sem_meta", "", frase)


TELAS: dict[str, Tela] = {
    t.id: t
    for t in [
        # ---- Visão geral
        Tela(
            "metas",
            "Metas do mês",
            "Quais metas o serviço cumpriu em cada mês, e onde está o desvio agora?",
            Peca(
                "Situação das metas por mês",
                "Cada célula é o valor do indicador no mês: verde = dentro da meta, amarelo = perto do limite, "
                "marrom = fora. Clique numa célula para destacar o mês e escolher o indicador do histórico.",
                _metas_principal,
            ),
            (
                Peca(
                    lambda e: f"Distância da meta em {e.nome_mes}",
                    "Quanto cada indicador está do lado bom (+) ou longe (−) da meta, em % da própria meta.",
                    _metas_desvio_mes,
                ),
                Peca(
                    lambda e: "Histórico: " + INDICADORES.get(e.meta_sel, INDICADORES["pacientes_novos"]).curto,
                    "Série mensal do indicador escolhido no mapa.",
                    lambda e: serie_ind(e.meta_sel if e.meta_sel in INDICADORES else "pacientes_novos", "linha")(e),
                ),
                Peca(
                    "Metas cumpridas por mês",
                    "Metas cumpridas em cada mês (no alvo ou na tolerância).",
                    _metas_cumpridas,
                ),
            ),
            leitura=_leitura_metas,
        ),
        Tela(
            "novos",
            "Pacientes novos",
            "Quantos pacientes iniciaram o tratamento, de onde vieram e quanto esperaram?",
            Peca(
                "Pacientes que iniciaram o tratamento, por mês",
                "Pacientes distintos com agendamento “Início do Tratamento” no mês.",
                serie_ind("pacientes_novos"),
            ),
            (
                Peca(
                    lambda e: f"Por sítio · {e.nome_mes}",
                    "Cursos de tratamento iniciados no mês, por sítio.",
                    lambda e: gr.barras_h(mt.inicios_por_sitio(e.ds, e.mes)),
                ),
                Peca(
                    lambda e: f"Por tipo de fluxo · {e.nome_mes}",
                    "Tipo de fluxo do ciclo que levou ao início: só Eletivo, Prioridade e Urgência (retomografia e "
                    "braquiterapia têm telas próprias em Planejamento).",
                    lambda e: gr.rosca(mt.inicios_por_fluxo(e.ds, e.mes), theme.CORES_FLUXO),
                ),
                Peca(
                    lambda e: f"Dias da TC ao início · {e.nome_mes}",
                    "Dias entre a importação da TC e o início do tratamento, de quem iniciou no mês.",
                    lambda e: gr.distribuicao(mt.dias_tc_ao_inicio(e.ds, e.mes), "dias", passo=5, limite=120),
                ),
            ),
            indicador="pacientes_novos",
            frase=lambda e: f"{meses_dentro(e, 'pacientes_novos')} de {len(e.meses)} meses acima da meta.",
        ),
        # ---- Entrada e TC
        Tela(
            "tomografo",
            "Ocupação do tomógrafo",
            "O tomógrafo está bem usado para a demanda, sem fila crescendo?",
            Peca(
                "Taxa de ocupação do tomógrafo, por mês",
                "Exames do mês ÷ (vagas por semana × semanas do mês). "
                "Exames estimados pela tarefa “Importar TC e Fusao” concluída.",
                serie_ind("ocupacao_tc", "linha"),
            ),
            (
                Peca(
                    lambda e: f"Exames por semana · {e.nome_mes}",
                    "Importações de TC concluídas por semana (início na segunda). Linha = vagas por semana.",
                    lambda e: gr.barras_tempo(
                        mt.tc_por_semana(e.ds, e.mes), "vagas", e.st.vagas_tomografo_semana, cores_por_valor=True
                    ),
                ),
                Peca(
                    lambda e: f"Tipo de fluxo das TC · {e.nome_mes}",
                    "Ciclos com TC importada no mês, por tipo de fluxo.",
                    lambda e: gr.barras_h(mt.ciclos_por_fluxo(e.ds, e.mes), theme.CORES_FLUXO),
                ),
                Peca(
                    "Entradas × aprovações",
                    "Ciclos que começam × planos aprovados no mês. Se entra mais do que sai, a fila cresce.",
                    lambda e: gr.duas_series(
                        mt.entradas_aprovacoes(e.ds),
                        e.meses,
                        e.mes,
                        theme.CORES_ENTRADA,
                    ),
                ),
            ),
            indicador="ocupacao_tc",
            frase=lambda e: (
                f"{br(valor_mes(e, 'planejamentos'))} planejamentos em {e.nome_mes}. "
                f"{meses_dentro(e, 'ocupacao_tc')} de {len(e.meses)} meses dentro da faixa."
            ),
        ),
        Tela(
            "demanda",
            "Demanda por tipo de fluxo",
            "Quantos ciclos começam, e com que urgência?",
            Peca(
                "Planejamentos por mês e tipo de fluxo",
                "Ciclos de planejamento com TC importada, pelo mês da importação, por tipo de fluxo.",
                lambda e: gr.series_empilhadas(
                    e.serie("planejamentos_fluxo"), e.meses, e.mes, theme.CORES_FLUXO, ordem=list(theme.CORES_FLUXO)
                ),
            ),
            (
                Peca(
                    lambda e: f"Composição · {e.nome_mes}",
                    "Participação de cada tipo de fluxo nos ciclos do mês.",
                    lambda e: gr.rosca(mt.ciclos_por_fluxo(e.ds, e.mes), theme.CORES_FLUXO),
                ),
                Peca(
                    "Ciclos × pacientes",
                    "Ciclos com TC por mês e pacientes distintos (um paciente pode ter mais de um ciclo).",
                    lambda e: gr.duas_series(mt.pacientes_e_ciclos(e.ds), e.meses, e.mes),
                ),
                Peca(
                    lambda e: f"Sítios dos ciclos · {e.nome_mes}",
                    "Sítio do tratamento ligado a cada ciclo do mês.",
                    lambda e: gr.barras_h(mt.ciclos_por_sitio(e.ds, e.mes)),
                ),
            ),
            leitura=lambda e: _sem_meta(
                f"Planejamentos · {e.nome_mes}",
                valor_mes(e, "planejamentos"),
                "ciclos",
                "Urgência e Prioridade têm prazos de 1 e 5 dias úteis; Eletivo, 10.",
            ),
        ),
        Tela(
            "fila",
            "Fila de planejamento",
            "A fila está crescendo, e há quanto tempo os ciclos esperam?",
            Peca(
                "Ciclos abertos por dia (WIP)",
                "Ciclos com TC importada e plano ainda não aprovado, em cada dia. Faixa amarela = mês em destaque.",
                lambda e: gr.linha_diaria(fx.wip_diario(e.ds.ciclos), "abertos", e.meses, e.mes, "ciclos"),
            ),
            (
                Peca(
                    lambda e: f"Idade dos abertos no fim de {e.nome_mes}",
                    "Dias desde a importação da TC dos ciclos abertos no último dia do mês.",
                    lambda e: gr.distribuicao(mt.abertos_no_fim_do_mes(e.ds, e.mes)["idade_dias"], "dias", passo=2),
                ),
                Peca(
                    lambda e: f"Entradas e saídas por semana · {e.nome_mes}",
                    "TC importadas (entradas) e planos aprovados (saídas) por semana.",
                    lambda e: gr.duas_series(*mt.entradas_saidas_semanas(e.ds, e.mes), None, formato_x="%d/%m"),
                ),
                Peca(
                    lambda e: f"Abertos por fluxo · {e.nome_mes}",
                    "Ciclos abertos no fim do mês por tipo de fluxo.",
                    lambda e: gr.barras_h(
                        mt.abertos_no_fim_do_mes(e.ds, e.mes)["tipo_fluxo"].fillna("Sem tipo").value_counts(),
                        theme.CORES_FLUXO,
                    ),
                ),
            ),
            leitura=lambda e: _sem_meta(
                f"Abertos no fim de {e.nome_mes}",
                len(mt.abertos_no_fim_do_mes(e.ds, e.mes)),
                "ciclos",
                "Fila estável é sinal de equilíbrio entre entradas e aprovações.",
            ),
        ),
        # ---- Planejamento
        Tela(
            "prazo",
            "Tarefas no prazo",
            "As tarefas de planejamento cumprem o prazo do Aria, e onde atrasam?",
            Peca(
                "Tarefas concluídas dentro do vencimento, por mês",
                "% das atividades concluídas até o vencimento configurado no Aria.",
                serie_ind("no_prazo"),
            ),
            (
                Peca(
                    lambda e: f"Por tipo de fluxo · {e.nome_mes}",
                    "% no prazo em cada tipo de fluxo. Linha = meta.",
                    lambda e: gr.barras_h(
                        mt.prazo_por(e.ds, e.mes, "tipo_fluxo"), theme.CORES_FLUXO, 0, "%", referencia=90, maximo=115
                    ),
                ),
                Peca(
                    lambda e: f"Por etapa · {e.nome_mes}",
                    "% no prazo por etapa do fluxo.",
                    lambda e: gr.barras_h(mt.prazo_por(e.ds, e.mes, "etapa"), theme.CORES_ETAPA, 1, "%", maximo=118),
                ),
                Peca(
                    lambda e: f"Onde mais atrasa · {e.nome_mes}",
                    "Atividades concluídas depois do vencimento no mês.",
                    lambda e: gr.barras_h(mt.atrasos_por_atividade(e.ds, e.mes), theme.ATRASADO),
                ),
            ),
            indicador="no_prazo",
            frase=lambda e: (
                lambda s: (
                    f"A atividade que mais atrasou em {e.nome_mes} foi “{s.index[0]}” ({s.iloc[0]} vezes)."
                    if len(s)
                    else "Sem atrasos no mês."
                )
            )(mt.atrasos_por_atividade(e.ds, e.mes)),
        ),
        Tela(
            "ciclo",
            "Duração do ciclo",
            "Quanto tempo leva da importação da TC até o plano pronto?",
            Peca(
                "Duração de cada ciclo e mediana mensal",
                "Cada ponto é um ciclo (importação da TC até a última "
                "atividade), na data da importação; linha = mediana do mês. Clique num ponto para abrir a jornada.",
                lambda e: gr.pontos_no_tempo(
                    mt.pontos_dos_ciclos(e.ds),
                    e.serie("lead_time"),
                    e.meses,
                    e.mes,
                    e.st.meta_lead_time_dias,
                    theme.CORES_FLUXO,
                ),
            ),
            (
                Peca(
                    lambda e: f"Por tipo de fluxo · {e.nome_mes}",
                    "Distribuição da duração do ciclo por tipo de fluxo.",
                    lambda e: gr.caixas_grupo(
                        mt.duracao_por_fluxo(e.ds, e.mes),
                        theme.CORES_FLUXO,
                        "dias",
                        e.st.meta_lead_time_dias,
                        limite=60,
                    ),
                ),
                Peca(
                    lambda e: f"Espera × execução por etapa · {e.nome_mes}",
                    "Horas médias de espera (desde o predecessor no fluxo) e de execução por ciclo, em cada etapa.",
                    lambda e: gr.empilhadas_h(
                        mt.espera_execucao_por_etapa(e.ds, e.mes),
                        list(theme.CORES_ETAPA),
                        {"espera_h": theme.ESPERA, "execucao_h": theme.PALETA_GRADIENTE[3]},
                    ),
                ),
                Peca(
                    lambda e: f"Ciclos mais longos · {e.nome_mes}",
                    "Os ciclos mais demorados do mês. Clique numa barra para abrir a jornada.",
                    _ciclos_longos,
                ),
            ),
            indicador="lead_time",
            frase=lambda e: (
                f"{meses_dentro(e, 'lead_time')} de {len(e.meses)} meses dentro da meta. Os ciclos acima "
                "de 20 dias (pontos altos) são onde agir."
            ),
        ),
        Tela(
            "gargalo",
            "Onde o tempo se acumula",
            "Em que etapa e atividade o ciclo para?",
            Peca(
                lambda e: f"Fluxo de valor: espera × execução por etapa · {e.nome_mes}",
                "Horas médias por ciclo em cada etapa, separando espera (fila) de execução (trabalho).",
                lambda e: gr.empilhadas_h(
                    mt.espera_execucao_por_etapa(e.ds, e.mes),
                    list(theme.CORES_ETAPA),
                    {"espera_h": theme.ESPERA, "execucao_h": theme.PALETA_GRADIENTE[3]},
                ),
            ),
            (
                Peca(
                    lambda e: f"Pareto da espera · {e.nome_mes}",
                    "Horas de espera somadas por atividade no mês.",
                    lambda e: gr.barras_h(mt.pareto_espera_mes(e.ds, e.mes), theme.ATRASADO, 0, " h"),
                ),
                Peca(
                    lambda e: f"Espera mediana por atividade · {e.nome_mes}",
                    "Mediana das horas de espera de cada atividade (desde o predecessor no fluxo).",
                    lambda e: gr.barras_h(mt.espera_mediana_por_atividade(e.ds, e.mes), theme.DESTAQUE, 1, " h"),
                ),
                Peca(
                    "Duração do ciclo: estabilidade",
                    "Mediana mensal da duração do ciclo (carta de controle simplificada) com a meta.",
                    serie_ind("lead_time", "linha"),
                ),
            ),
            leitura=lambda e: (
                lambda d: _sem_meta(
                    f"Maior espera · {e.nome_mes}",
                    None if d.empty else d["espera_h"].max(),
                    "h por ciclo",
                    "" if d.empty else f"Etapa com mais espera: {d.loc[d['espera_h'].idxmax(), 'etapa']}.",
                    1,
                )
            )(mt.espera_execucao_por_etapa(e.ds, e.mes)),
        ),
        Tela(
            "retomografia",
            "Retomografias",
            "Quantos tomografam, quantos refazem a TC ou o plano, e quantos não chegam a tratar?",
            Peca(
                "Eficiência do planejamento, por mês da TC",
                "Ciclos de teleterapia com TC importada no mês (sem braquiterapia) e o que aconteceu com eles: "
                f"plano aprovado, início do tratamento, retomografia e “não tratou” (sem início após "
                f"{mt.DIAS_PARA_TRATAR} dias da TC).",
                lambda e: gr.duas_series(mt.eficiencia_planejamento_mensal(e.ds), e.meses, e.mes, CORES_EFICIENCIA),
            ),
            (
                Peca(
                    lambda e: f"Do que tomografou em {e.nome_mes}",
                    "Ciclos com TC importada no mês: quantos são retomografia, viraram plano aprovado, iniciaram o "
                    f"tratamento, não trataram (> {mt.DIAS_PARA_TRATAR} dias) ou ainda aguardam o início.",
                    lambda e: gr.barras_h(mt.funil_planejamento(e.ds, e.mes), CORES_FUNIL),
                ),
                Peca(
                    "Taxa de retomografia, por mês",
                    "Retomografias ÷ TC importadas no mês (ciclos de tipo Retomografado).",
                    lambda e: gr.serie_meta(mt.taxa_retomografia(e.ds), e.meses, e.mes, pct=True, casas=1),
                ),
                Peca(
                    lambda e: f"Retrabalho no planejamento · {e.nome_mes}",
                    "Tarefas concluídas no mês: planejamento em nova TC, replanejamento aprovado e ajustes de plano.",
                    lambda e: gr.barras_h(mt.retrabalho_no_mes(e.ds, e.mes), theme.ATRASADO),
                ),
            ),
            leitura=lambda e: _leitura_retomografia(e),
        ),
        Tela(
            "braquiterapia",
            "Braquiterapia",
            "Quantas aplicações de braquiterapia, quantos pacientes concluíram e quantos não concluíram?",
            Peca(
                "Aplicações de braquiterapia, por mês",
                "Planos de braquiterapia aprovados (“Aprovação Braquiterapia”): um por aplicação. A sala HDR não "
                "está na agenda do acelerador, por isso as aplicações vêm das tarefas do Aria.",
                lambda e: gr.serie_meta(mt.aplicacoes_braqui_mensal(e.ds), e.meses, e.mes),
            ),
            (
                Peca(
                    "Pacientes e cursos, por mês",
                    "Pacientes com aplicação no mês, cursos agendados (“Agendar Sala HDR”) e cursos concluídos "
                    "(“Em Tratamento - Finalizar Curso - Braquiterapia”).",
                    lambda e: gr.duas_series(mt.pacientes_braqui_mensal(e.ds), e.meses, e.mes, CORES_BRAQUI),
                ),
                Peca(
                    lambda e: f"Cursos agendados até {e.nome_mes}",
                    "Situação de cada curso agendado: concluído, em andamento ou não concluído. O Aria não exporta "
                    f"cancelamentos: curso sem conclusão {mt.DIAS_PARA_TRATAR} dias após o agendamento conta como "
                    "provável cancelamento.",
                    lambda e: gr.rosca(mt.situacao_cursos_braqui(e.ds, e.mes), CORES_CURSO),
                ),
                Peca(
                    lambda e: f"Aplicações por paciente (concluídos até {e.nome_mes})",
                    "Número de aplicações (planos aprovados) de cada paciente que concluiu o curso.",
                    lambda e: gr.barras_h(
                        mt.aplicacoes_por_paciente_braqui(e.ds, e.mes), theme.CORES_FLUXO["Braquiterapia"]
                    ),
                ),
            ),
            leitura=lambda e: _leitura_braqui(e),
        ),
        # ---- Tratamento
        Tela(
            "acelerador",
            "Ocupação do acelerador",
            "O acelerador está ocupado na medida certa, e em que horários?",
            Peca(
                "Ocupação diária do acelerador e média do mês",
                "Sessões de tratamento ÷ vagas por dia (07h–22h30, "
                "vagas de 15 min e de 20 min nas faixas de início). Barras = dias; linha = média do mês.",
                _ocupacao_diaria,
            ),
            (
                Peca(
                    lambda e: f"Sessões por dia e hora · {e.nome_mes}",
                    "Média de sessões agendadas por dia útil e hora.",
                    lambda e: gr.mapa_calor(mt.sessoes_dia_hora(e.ds, e.mes), "sessões", zmax=5),
                ),
                Peca(
                    "Sessões de dia e de noite",
                    "Sessões agendadas até 18h45 (dia) e a partir das 19h (noite).",
                    _sessoes_turno,
                ),
                Peca(
                    lambda e: f"Sessões por sítio · {e.nome_mes}",
                    "Sessões de tratamento no mês por sítio.",
                    lambda e: gr.barras_h(mt.sessoes_por_sitio(e.ds, e.mes)),
                ),
            ),
            indicador="ocupacao_al",
            frase=lambda e: (
                f"{meses_dentro(e, 'ocupacao_al')} de {len(e.meses)} meses na faixa. O mapa por hora "
                "mostra onde há vagas livres."
            ),
        ),
        Tela(
            "turno",
            "Sessões dia e noite",
            "O volume de sessões bate a meta do mês, e como se divide entre turnos?",
            Peca(
                "Sessões por mês, de dia e de noite",
                "Sessões de tratamento no acelerador por turno; linha = meta do total.",
                _sessoes_turno,
            ),
            (
                Peca(
                    lambda e: f"Sessões por dia · {e.nome_mes}",
                    "Sessões de tratamento em cada dia do mês.",
                    lambda e: gr.barras_tempo(
                        mt.sessoes_por_dia_do_mes(e.ds, e.mes), "vagas por dia", e.st.acelerador.vagas_por_dia
                    ),
                ),
                Peca(
                    "Pacientes atendidos",
                    "Pacientes distintos com sessão de tratamento no mês.",
                    lambda e: gr.serie_meta(e.serie("pacientes_atendidos"), e.meses, e.mes),
                ),
                Peca(
                    "Sessões por tratamento",
                    "Média de sessões por curso de tratamento.",
                    lambda e: gr.serie_meta(
                        e.serie("sessoes_por_tratamento"), e.meses, e.mes, casas=1, primeira="linha"
                    ),
                ),
            ),
            indicador="sessoes",
            frase=lambda e: f"{meses_dentro(e, 'sessoes')} de {len(e.meses)} meses acima da meta.",
        ),
        Tela(
            "sessao",
            "Tempo na sessão",
            "Quanto o paciente espera e quanto dura a sessão?",
            Peca(
                "Duração média da sessão, por mês",
                "Média da duração das sessões de tratamento (até 60 min).",
                serie_ind("duracao_sessao", "linha"),
            ),
            (
                Peca(
                    lambda e: f"Espera do check-in por hora · {e.nome_mes}",
                    "Mediana dos minutos entre o check-in e o início da sessão, por hora agendada.",
                    lambda e: gr.barras_tempo(
                        mt.espera_por_hora(e.ds, e.mes).rename_axis("rotulo").rename("valor").reset_index(), "min"
                    ),
                ),
                Peca(
                    lambda e: f"Duração por sítio · {e.nome_mes}",
                    "Duração média da sessão por sítio (5 sessões ou mais). Linha = meta.",
                    lambda e: gr.barras_h(
                        mt.duracao_por_sitio(e.ds, e.mes),
                        theme.DESTAQUE,
                        1,
                        " min",
                        referencia=e.st.meta_duracao_sessao_min,
                    ),
                ),
                Peca(
                    lambda e: f"Espera do check-in · {e.nome_mes}",
                    "Distribuição dos minutos entre o check-in e o início da sessão.",
                    lambda e: gr.distribuicao(mt.espera_checkin(e.ds, e.mes), "min", passo=10, limite=240),
                ),
            ),
            indicador="duracao_sessao",
            frase=lambda e: f"Espera mediana do check-in: {br(valor_mes(e, 'espera_checkin'))} min em {e.nome_mes}.",
        ),
        Tela(
            "ate",
            "Da TC ao início",
            "Quanto tempo o paciente leva da tomografia ao primeiro dia de tratamento?",
            Peca(
                "Mediana de dias da TC ao início, por mês",
                "Mediana, por mês da importação, dos dias entre a importação da TC e o início do tratamento.",
                serie_ind("ate_tratamento", "linha"),
            ),
            (
                Peca(
                    lambda e: f"Por tipo de fluxo · {e.nome_mes}",
                    "Dias da TC ao início por tipo de fluxo (ciclos importados no mês).",
                    lambda e: gr.caixas_grupo(
                        mt.duracao_por_fluxo(e.ds, e.mes, "ate_tratamento_dias"), theme.CORES_FLUXO, "dias", limite=120
                    ),
                ),
                Peca(
                    lambda e: f"Aprovação → início · {e.nome_mes}",
                    "Dias entre a aprovação do plano e o início, de quem iniciou no mês.",
                    lambda e: gr.distribuicao(
                        mt.dias_tc_ao_inicio(e.ds, e.mes, "aprovacao_ate_tratamento_dias"), "dias", passo=2, limite=60
                    ),
                ),
                Peca(
                    lambda e: f"Inícios por dia da semana · {e.nome_mes}",
                    "Agendamentos de início de tratamento por dia da semana.",
                    lambda e: gr.barras_tempo(
                        mt.inicios_por_dia_semana(e.ds, e.mes).rename_axis("rotulo").rename("valor").reset_index(),
                        "inícios",
                    ),
                ),
            ),
            leitura=lambda e: _sem_meta(
                f"TC → início · {e.nome_mes}",
                valor_mes(e, "ate_tratamento"),
                "dias",
                "Mediana dos ciclos importados no mês.",
                1,
            ),
        ),
        # ---- Paciente
        Tela(
            "jornada",
            "Jornada do paciente",
            "O que aconteceu com este paciente, passo a passo, e onde ele esperou?",
            Peca(
                "Linha do tempo das atividades do ciclo",
                "Barra clara = espera desde a atividade anterior no fluxo; "
                "barra escura = execução. Contorno marrom = concluída depois do vencimento.",
                lambda e: gr.linha_do_tempo(mt.atividades_do_ciclo(e.ds, e.ciclo or ""), theme.CORES_ETAPA),
            ),
            (
                Peca(
                    "Tempo por etapa × mediana do serviço",
                    "Dias em cada etapa neste ciclo e a mediana de todos os ciclos.",
                    lambda e: gr.comparacao_h(mt.tempo_por_etapa(e.ds, e.ciclo or ""), theme.CORES_ETAPA),
                ),
                Peca(
                    "Atividades fora do prazo",
                    "Dias de atraso em relação ao vencimento do Aria.",
                    lambda e: gr.barras_h(mt.atividades_atrasadas(e.ds, e.ciclo or ""), theme.ATRASADO, 1, " d"),
                ),
                Peca(
                    "Sessões no acelerador",
                    "Agendamentos do paciente depois do ciclo: data e duração (min).",
                    lambda e: gr.pontos_datas(
                        mt.sessoes_do_ciclo(e.ds, e.ciclo or ""), CORES_SESSAO, e.st.meta_duracao_sessao_min
                    ),
                ),
            ),
            leitura=_leitura_jornada,
            usa_ciclo=True,
        ),
        # ---- Gestão mensal
        Tela(
            "desvios",
            "Desvios do mês",
            "Quais metas saíram do lugar, quanto e desde quando?",
            Peca(
                "Desvio da meta por indicador, mês a mês",
                "Distância de cada indicador até a meta, em % da meta "
                "(acima de zero = do lado bom). O indicador escolhido fica em destaque.",
                lambda e: (lambda g: [g[1], g[0], g[2]])(_metas_principal(e)),
            ),
            (
                Peca(
                    lambda e: f"Distância da meta em {e.nome_mes}",
                    "Desvio de cada indicador no mês.",
                    _metas_desvio_mes,
                ),
                Peca(
                    "Qualidade dos dados",
                    "Percentual de registros completos que sustentam os indicadores.",
                    lambda e: gr.barras_h(
                        pd.Series({q["nome"]: q["valor"] * 100 for q in qualidade_dados(e.ds)}),
                        theme.DESTAQUE,
                        0,
                        "%",
                        maximo=125,
                    ),
                ),
                Peca(
                    "Metas cumpridas por mês",
                    "Metas cumpridas em cada mês (no alvo ou na tolerância).",
                    _metas_cumpridas,
                ),
            ),
            leitura=_leitura_metas,
        ),
        Tela(
            "perguntas",
            "Perguntas de negócio",
            "Onde cada pergunta acontece no caminho do paciente, e qual é a resposta do mês?",
            especial="perguntas",
        ),
        Tela("acoes", "Plano de ação", "O que vamos fazer, quem responde e até quando?", especial="acoes"),
        # ---- Referência
        Tela("fichas", "Fichas dos indicadores", "Como cada número é calculado, e qual é a meta?", especial="fichas"),
        Tela("sobre", "Sobre o painel", "Quem fez, com que dados e como navegar?", especial="sobre"),
        # ---- Dados (planilhas do Aria em tabela; app/telas/dados.py)
        Tela(
            "dados_tarefas",
            "Tarefas concluídas e data de vencimento",
            "Quais tarefas foram concluídas, por quem, e em relação à data de validade?",
            especial="dados",
        ),
        Tela(
            "dados_sessoes",
            "Tempo de aguardo de RT com duração tratamento",
            "Quais agendamentos houve no acelerador, quanto o paciente aguardou e quanto durou a sessão?",
            especial="dados",
        ),
    ]
}

TOPICOS: tuple[Topico, ...] = (
    Topico(
        "geral",
        "Visão geral",
        "nav_rapida",
        "O mês em uma olhada: metas e o resultado final do serviço.",
        ("metas", "novos", "perguntas"),
    ),
    Topico(
        "entrada",
        "Entrada e TC",
        "nav_tendencia",
        "Quem chega, de que tipo, e se o tomógrafo dá conta.",
        ("tomografo", "demanda", "fila"),
    ),
    Topico(
        "planejamento",
        "Planejamento",
        "nav_processos",
        "Prazo e tempo do ciclo, da TC ao plano aprovado.",
        ("prazo", "ciclo", "gargalo", "retomografia", "braquiterapia"),
    ),
    Topico(
        "tratamento",
        "Tratamento",
        "nav_eficacia",
        "Acelerador: ocupação, turnos e tempo do paciente na sessão.",
        ("acelerador", "turno", "sessao", "ate"),
    ),
    Topico("paciente", "Paciente", "nav_jornada", "O caminho de um paciente, atividade por atividade.", ("jornada",)),
    Topico(
        "gestao", "Gestão mensal", "nav_kpis", "Reunião de resultados: desvios e plano de ação.", ("desvios", "acoes")
    ),
    Topico(
        "dados",
        "Dados",
        "nav_dados",
        "As planilhas do Aria em tabela: filtre, ordene e navegue pelas linhas.",
        ("dados_tarefas", "dados_sessoes"),
    ),
    Topico(
        "referencia",
        "Referência",
        "nav_sobre",
        "Como cada indicador é calculado e como o painel foi feito.",
        ("fichas", "sobre"),
    ),
)
TELA_INICIAL = "metas"


def topico_da_tela(tela_id: str) -> Topico:
    return next(t for t in TOPICOS if tela_id in t.telas)


def resumo_item(e: Estado, tela: Tela) -> tuple[str, str, list[float] | None]:
    """Valor do mês, situação e minitendência de uma tela, para o submenu."""
    if tela.id in ("metas", "desvios"):
        g = e.grade
        ok = g[g["codigo"].isin(CUMPRIDA)].groupby("mes").size().reindex(e.meses).fillna(0)
        n, total = int(ok.get(e.mes, 0)), int((g["mes"] == e.mes).sum())
        return f"{n} de {total}", _situacao_cumpridas(n, total), ok.tolist()
    if tela.indicador:
        ind = INDICADORES[tela.indicador]
        s = e.serie(tela.indicador)
        t = s.groupby("mes")["valor"].sum().reindex(e.meses) if not s.empty else pd.Series(dtype=float)
        v = valor_mes(e, tela.indicador)
        codigo = fx.status_meta(v, ind.meta(e.st), ind.polaridade)[0]
        f = 100 if ind.pct else 1
        return (
            br(None if v is None else v * f, 1 if ind.pct or ind.casas else 0, "%" if ind.pct else ""),
            codigo,
            (t * f).tolist(),
        )
    if tela.especial == "perguntas":
        from rt_dash.app.telas.perguntas import PERGUNTAS  # import tardio: perguntas.py importa este módulo

        return f"{len(PERGUNTAS)} perguntas", "neutro", None
    if tela.especial or tela.usa_ciclo:
        return "", "neutro", None
    if tela.leitura:
        lt = tela.leitura(e)
        return f"{lt.numero} {lt.unidade}".strip(), "neutro", None
    return "", "neutro", None
