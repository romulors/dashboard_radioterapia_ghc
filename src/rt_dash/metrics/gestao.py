"""Gestão dos indicadores: indicadores-chave com meta, desvios do mês, qualidade dos dados e plano de ação.

Funções puras (DataFrame entra, DataFrame/dict sai), usadas pelas três visões do painel:
Fluxo de valor (cartões por etapa), Por atores (perspectivas do Balanced Scorecard) e Gestão mensal (PDCA).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from rt_dash.config import Settings
from rt_dash.data import Dataset
from rt_dash.metrics import fluxo as fx
from rt_dash.metrics import monthly as mm


@dataclass(frozen=True)
class IndicadorChave:
    chave: str
    nome: str
    curto: str
    calcular: Callable[[Dataset, Settings], pd.DataFrame]
    meta: Callable[[Settings], tuple | float | None]
    polaridade: str  # faixa | acima | abaixo | neutra
    pct: bool
    casas: int
    etapa: str  # Entrada | Planejamento | Tratamento (dono do processo na visão Fluxo de valor)
    perspectiva: str  # Paciente e sociedade | Processos internos | Capacidade e recursos
    nivel: str  # KRI (resultado-chave) | KPI (desempenho) | PI (indicador de processo)
    dono: str
    periodicidade: str
    serie: str  # id do indicador no registro (gráfico g-vg-<serie>)


def _sessoes_total(ds: Dataset, st: Settings) -> pd.DataFrame:
    return mm.sessoes_por_turno(ds, st).groupby("mes", as_index=False)["valor"].sum()


def _registro(chave: str) -> Callable[[Dataset, Settings], pd.DataFrame]:
    def calcular(ds: Dataset, st: Settings) -> pd.DataFrame:
        from rt_dash.metrics import REGISTRO

        return REGISTRO[chave].calcular(ds, st)

    return calcular


# Indicadores-chave: os 7 com meta (scorecard) e 4 de acompanhamento, sem meta.
INDICADORES: dict[str, IndicadorChave] = {
    i.chave: i
    for i in [
        IndicadorChave(
            "pacientes_novos",
            "Pacientes novos (iniciaram tratamento)",
            "Pacientes novos",
            mm.pacientes_que_iniciaram,
            lambda s: s.meta_pacientes_novos,
            "acima",
            False,
            0,
            "Tratamento",
            "Paciente e sociedade",
            "KRI",
            "Coordenação do serviço",
            "Mensal",
            "pacientes_iniciaram",
        ),
        IndicadorChave(
            "ate_tratamento",
            "Importar TC → início do tratamento (dias)",
            "TC → início",
            _registro("ate_tratamento"),
            lambda s: None,
            "neutra",
            False,
            1,
            "Planejamento",
            "Paciente e sociedade",
            "KRI",
            "Coordenação do serviço",
            "Mensal",
            "ate_tratamento",
        ),
        IndicadorChave(
            "no_prazo",
            "Tarefas de planejamento no prazo",
            "No prazo",
            mm.pct_no_prazo,
            lambda s: s.meta_pct_no_prazo,
            "acima",
            True,
            0,
            "Planejamento",
            "Processos internos",
            "KPI",
            "Física médica e dosimetria",
            "Mensal",
            "no_prazo",
        ),
        IndicadorChave(
            "lead_time",
            "Mediana da duração do ciclo (dias)",
            "Duração do ciclo",
            lambda ds, st: fx.mediana_mensal(ds.ciclos),
            lambda s: s.meta_lead_time_dias,
            "abaixo",
            False,
            1,
            "Planejamento",
            "Processos internos",
            "KPI",
            "Física médica e dosimetria",
            "Mensal",
            "lead_time",
        ),
        IndicadorChave(
            "ocupacao_al",
            "Ocupação do acelerador linear",
            "Ocupação do AL",
            mm.ocupacao_acelerador,
            lambda s: s.meta_ocupacao_acelerador,
            "faixa",
            True,
            0,
            "Tratamento",
            "Capacidade e recursos",
            "KRI",
            "Coordenação do acelerador",
            "Mensal",
            "ocupacao_acelerador",
        ),
        IndicadorChave(
            "ocupacao_tc",
            "Ocupação do tomógrafo",
            "Ocupação da TC",
            mm.ocupacao_tomografo,
            lambda s: s.meta_ocupacao_tomografo,
            "faixa",
            True,
            0,
            "Entrada",
            "Capacidade e recursos",
            "KPI",
            "Recepção e tomografia",
            "Mensal",
            "ocupacao_tomografo",
        ),
        IndicadorChave(
            "sessoes",
            "Sessões de radioterapia (dia e noite)",
            "Sessões",
            _sessoes_total,
            lambda s: s.meta_sessoes_mes,
            "acima",
            False,
            0,
            "Tratamento",
            "Capacidade e recursos",
            "KPI",
            "Coordenação do acelerador",
            "Mensal",
            "sessoes_turno",
        ),
        IndicadorChave(
            "duracao_sessao",
            "Tempo médio de duração das sessões (min)",
            "Duração da sessão",
            mm.duracao_media_sessao,
            lambda s: s.meta_duracao_sessao_min,
            "abaixo",
            False,
            1,
            "Tratamento",
            "Capacidade e recursos",
            "PI",
            "Enfermagem e técnicos do AL",
            "Mensal",
            "duracao_sessao",
        ),
        IndicadorChave(
            "planejamentos",
            "Planejamentos iniciados (ciclos)",
            "Planejamentos",
            _registro("planejamentos"),
            lambda s: None,
            "neutra",
            False,
            0,
            "Entrada",
            "Processos internos",
            "PI",
            "Recepção e tomografia",
            "Mensal",
            "planejamentos",
        ),
        IndicadorChave(
            "pacientes_planejamento",
            "Pacientes em planejamento",
            "Em planejamento",
            _registro("pacientes_planejamento"),
            lambda s: None,
            "neutra",
            False,
            0,
            "Entrada",
            "Processos internos",
            "PI",
            "Recepção e tomografia",
            "Mensal",
            "pacientes_planejamento",
        ),
        IndicadorChave(
            "espera_checkin",
            "Espera do check-in ao início da sessão (min)",
            "Espera do check-in",
            _registro("espera_checkin"),
            lambda s: None,
            "neutra",
            False,
            0,
            "Tratamento",
            "Paciente e sociedade",
            "PI",
            "Enfermagem e técnicos do AL",
            "Mensal",
            "espera_checkin",
        ),
    ]
}

# Indicadores com meta, na ordem do scorecard.
SCORECARD = ["ocupacao_al", "ocupacao_tc", "no_prazo", "lead_time", "pacientes_novos", "sessoes", "duracao_sessao"]


def valor_no_mes(serie: pd.DataFrame, mes: pd.Timestamp) -> float | None:
    """Total do mês na série (mes, valor[, grupo]); None se o mês não tem dado."""
    if serie is None or serie.empty:
        return None
    total = serie.groupby("mes")["valor"].sum()
    return float(total[mes]) if mes in total.index else None


def desvio_relativo(valor: float | None, meta, polaridade: str) -> float:
    """Quanto o valor está fora da meta, relativo a ela (0 = dentro). Ordena os desvios do mês."""
    if valor is None or valor != valor or meta is None or polaridade == "neutra":
        return 0.0
    lo, hi = meta if isinstance(meta, tuple | list) else (meta, meta)
    if polaridade in ("acima", "maior"):
        return max(0.0, (lo - valor) / lo) if lo else 0.0
    if polaridade in ("abaixo", "menor"):
        return max(0.0, (valor - hi) / hi) if hi else 0.0
    if valor < lo:
        return (lo - valor) / lo if lo else 0.0
    if valor > hi:
        return (valor - hi) / hi if hi else 0.0
    return 0.0


def situacao_indicadores(ds: Dataset, st: Settings, mes: pd.Timestamp, chaves: list[str] | None = None) -> list[dict]:
    """Valor no mês, meta, situação, desvio e série de cada indicador-chave."""
    linhas = []
    for chave in chaves or list(INDICADORES):
        ind = INDICADORES[chave]
        serie = ind.calcular(ds, st)
        valor = valor_no_mes(serie, mes)
        meta = ind.meta(st)
        if ind.polaridade == "neutra":
            codigo, texto = ("sem_meta", "Sem dado") if valor is None else ("sem_meta", "Sem meta")
        else:
            codigo, texto = fx.status_meta(valor, meta, ind.polaridade)
        linhas.append(
            {
                "chave": chave,
                "nome": ind.nome,
                "curto": ind.curto,
                "valor": valor,
                "meta": meta,
                "polaridade": ind.polaridade,
                "pct": ind.pct,
                "casas": ind.casas,
                "codigo": codigo,
                "texto": texto,
                "desvio": desvio_relativo(valor, meta, ind.polaridade),
                "serie": serie,
                "etapa": ind.etapa,
            }
        )
    return linhas


def desvios_do_mes(situacao: list[dict]) -> list[dict]:
    """Indicadores fora ou perto do limite da meta, do maior para o menor desvio."""
    fora = [s for s in situacao if s["codigo"] in ("fora", "atencao")]
    return sorted(fora, key=lambda s: (s["codigo"] != "fora", -s["desvio"]))


ORDEM_STATUS = {"fora": 0, "atencao": 1, "ok": 2, "sem_meta": 3}


def pior_status(codigos: list[str]) -> str:
    """Pior situação de um conjunto (para o semáforo de cada etapa da cadeia)."""
    com_meta = [c for c in codigos if c != "sem_meta"]
    return min(com_meta, key=ORDEM_STATUS.get) if com_meta else "sem_meta"


def qualidade_dados(ds: Dataset) -> list[dict]:
    """Indicadores da perspectiva Aprendizado e qualidade dos dados (percentuais de 0 a 1)."""
    ciclos = ds.ciclos
    trat = ds.sessoes[ds.sessoes["eh_tratamento"]] if "eh_tratamento" in ds.sessoes else ds.sessoes
    com_imp = ciclos[ciclos["tem_importacao"]] if len(ciclos) else ciclos

    def pct(a, b):
        return float(a) / float(b) if b else None

    return [
        {
            "chave": "ciclos_com_tipo",
            "nome": "Ciclos com tipo de fluxo identificado",
            "valor": pct((ciclos["tipo_fluxo"] != "Sem tipo").sum(), len(ciclos)),
            "nota": "Sem tipo = ciclo só com recepção, sem importação de TC",
        },
        {
            "chave": "ciclos_ligados",
            "nome": "Ciclos com TC ligados a um início de tratamento",
            "valor": pct(com_imp["inicio_tratamento"].notna().sum(), len(com_imp)),
            "nota": "Primeiro “Início do Tratamento” até 120 dias após o ciclo",
        },
        {
            "chave": "sessoes_validas",
            "nome": "Sessões com duração válida",
            "valor": pct(trat["duracao_valida"].sum(), len(trat)) if "duracao_valida" in trat else None,
            "nota": "Sessões acima de 60 min são tratadas como erro de registro",
        },
        {
            "chave": "atividades_com_prazo",
            "nome": "Atividades com vencimento registrado",
            "valor": pct(ds.jornada["no_prazo"].notna().sum(), len(ds.jornada)),
            "nota": "Sem vencimento, a atividade não entra no % no prazo",
        },
    ]


# ------------------------------------------------------------------ plano de ação (5W2H)
CATEGORIAS_6M = ["Método", "Mão de obra", "Máquina", "Material", "Medida", "Meio ambiente"]
SITUACOES_ACAO = ["Aberta", "Em andamento", "Concluída", "Cancelada"]
COLUNAS_PLANO = [
    "id",
    "criado_em",
    "indicador",
    "o_que",
    "por_que",
    "categoria",
    "quem",
    "quando",
    "onde",
    "como",
    "quanto",
    "situacao",
]


def plano_vazio() -> pd.DataFrame:
    return pd.DataFrame(columns=COLUNAS_PLANO)


def normalizar_plano(df: pd.DataFrame | None) -> pd.DataFrame:
    """Garante as colunas do plano, em texto, na ordem esperada."""
    if df is None or df.empty:
        return plano_vazio()
    df = df.copy()
    for c in COLUNAS_PLANO:
        if c not in df:
            df[c] = ""
    df = df[COLUNAS_PLANO].fillna("").astype(str)
    df["id"] = pd.to_numeric(df["id"], errors="coerce").fillna(0).astype(int)
    return df


def nova_acao(plano: pd.DataFrame, campos: dict, agora: pd.Timestamp) -> pd.DataFrame:
    """Acrescenta uma ação ao plano. Exige "o_que", "quem" e "quando"; o resto é opcional."""
    plano = normalizar_plano(plano)
    faltando = [c for c in ("o_que", "quem", "quando") if not str(campos.get(c) or "").strip()]
    if faltando:
        raise ValueError(
            "Preencha: " + ", ".join({"o_que": "o quê", "quem": "quem", "quando": "quando"}[c] for c in faltando)
        )
    linha = {c: str(campos.get(c) or "").strip() for c in COLUNAS_PLANO}
    linha["id"] = int(plano["id"].max()) + 1 if len(plano) else 1
    linha["criado_em"] = agora.strftime("%Y-%m-%d %H:%M")
    linha["situacao"] = linha["situacao"] or "Aberta"
    return pd.concat([plano, pd.DataFrame([linha])], ignore_index=True)[COLUNAS_PLANO]


def remover_acoes(plano: pd.DataFrame, ids: list[int]) -> pd.DataFrame:
    plano = normalizar_plano(plano)
    return plano[~plano["id"].isin([int(i) for i in ids])].reset_index(drop=True)


def acoes_atrasadas(plano: pd.DataFrame, hoje: pd.Timestamp) -> pd.Series:
    """Ações não concluídas com prazo ("quando") anterior a hoje."""
    plano = normalizar_plano(plano)
    prazo = pd.to_datetime(plano["quando"], errors="coerce")
    abertas = ~plano["situacao"].isin(["Concluída", "Cancelada"])
    return abertas & prazo.notna() & (prazo < hoje.normalize())


def resumo_plano(plano: pd.DataFrame, hoje: pd.Timestamp) -> dict[str, int]:
    plano = normalizar_plano(plano)
    contagem = plano["situacao"].value_counts()
    return {
        "total": int(len(plano)),
        "abertas": int(contagem.get("Aberta", 0)),
        "andamento": int(contagem.get("Em andamento", 0)),
        "concluidas": int(contagem.get("Concluída", 0)),
        "atrasadas": int(acoes_atrasadas(plano, hoje).sum()),
    }


def causas_por_categoria(plano: pd.DataFrame, indicador: str | None = None) -> dict[str, list[str]]:
    """Causas registradas no plano, agrupadas pelos 6M (espinha de peixe), para um indicador ou todos."""
    plano = normalizar_plano(plano)
    if indicador:
        plano = plano[plano["indicador"] == indicador]
    grupos: dict[str, list[str]] = {c: [] for c in CATEGORIAS_6M}
    for _, linha in plano.iterrows():
        causa = linha["por_que"].strip()
        if causa and linha["categoria"] in grupos and causa not in grupos[linha["categoria"]]:
            grupos[linha["categoria"]].append(causa)
    return grupos
