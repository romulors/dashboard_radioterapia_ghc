"""Cálculos das telas de indicadores (rota /telas/): recortes do mês em destaque para os gráficos menores.

Funções puras (Dataset entra, DataFrame/Series sai). As séries mensais com meta vêm de `metrics/gestao.py`
(`INDICADORES`) e do registro (`metrics/registry.py`); aqui ficam só os recortes que as telas precisam.
"""

from __future__ import annotations

import pandas as pd

from rt_dash.config import Settings
from rt_dash.data import Dataset
from rt_dash.metrics import fluxo as fx
from rt_dash.metrics.gestao import INDICADORES

DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def _mes(s: pd.Series) -> pd.Series:
    return s.dt.to_period("M").dt.to_timestamp()


def meses_das_telas(ds: Dataset) -> list[pd.Timestamp]:
    """Meses com sessões de tratamento no acelerador (a janela dos dados de 2026)."""
    s = ds.sessoes
    return sorted(pd.Timestamp(m) for m in s.loc[s["eh_tratamento"], "mes"].dropna().unique())


# ---------------------------------------------------------------- metas
def grade_metas(ds: Dataset, st: Settings, meses: list[pd.Timestamp]) -> pd.DataFrame:
    """Uma linha por indicador com meta × mês: valor, situação (ok | atencao | fora) e desvio com sinal.

    `desvio_sinal` > 0 = folga do lado bom; < 0 = distância até a meta (relativa à meta).
    """
    linhas = []
    for chave, ind in INDICADORES.items():
        meta = ind.meta(st)
        if meta is None or ind.polaridade == "neutra":
            continue
        serie = ind.calcular(ds, st)
        total = serie.groupby("mes")["valor"].sum() if not serie.empty else pd.Series(dtype=float)
        lo, hi = meta if isinstance(meta, tuple | list) else (meta, meta)
        for mes in meses:
            v = float(total[mes]) if mes in total.index else None
            codigo = fx.status_meta(v, meta, ind.polaridade)[0]
            if v is None:
                desvio = None
            elif ind.polaridade in ("acima", "maior"):
                desvio = (v - lo) / lo
            elif ind.polaridade in ("abaixo", "menor"):
                desvio = (hi - v) / hi
            else:
                desvio = (v - lo) / lo if v < lo else (hi - v) / hi if v > hi else 0.0
            fator = 100 if ind.pct else 1
            texto = (
                "–"
                if v is None
                else (
                    f"{v * fator:,.{1 if ind.pct else ind.casas}f}".replace(",", "X")
                    .replace(".", ",")
                    .replace("X", ".")
                    + ("%" if ind.pct else "")
                )
            )
            linhas.append(
                {
                    "chave": chave,
                    "nome": ind.nome,
                    "curto": ind.curto,
                    "mes": mes,
                    "valor": v,
                    "valor_txt": texto,
                    "codigo": codigo,
                    "desvio_sinal": desvio,
                }
            )
    return pd.DataFrame(
        linhas, columns=["chave", "nome", "curto", "mes", "valor", "valor_txt", "codigo", "desvio_sinal"]
    )


# ---------------------------------------------------------------- inícios de tratamento
def inicios_por_sitio(ds: Dataset, mes: pd.Timestamp, top: int = 8) -> pd.Series:
    c = ds.cursos.dropna(subset=["inicio_tratamento"])
    c = c[_mes(c["inicio_tratamento"]) == mes]
    return c["sitio"].fillna("Não informado").value_counts().head(top)


FLUXOS_PRINCIPAIS = ["Eletivo", "Prioridade", "Urgência"]  # retomografia e braquiterapia têm telas próprias


def inicios_por_fluxo(ds: Dataset, mes: pd.Timestamp) -> pd.Series:
    """Inícios do mês por tipo de fluxo, só Eletivo, Prioridade e Urgência (pedido do Romulo, 27/11/2026)."""
    c = ds.ciclos.dropna(subset=["inicio_tratamento"])
    c = c[_mes(c["inicio_tratamento"]) == mes]
    n = c["tipo_fluxo"].astype(object).value_counts()
    return n.reindex(FLUXOS_PRINCIPAIS).dropna().astype(int)


def dias_tc_ao_inicio(ds: Dataset, mes: pd.Timestamp, coluna: str = "ate_tratamento_dias") -> pd.Series:
    """Dias da importação da TC (ou da aprovação) ao início, de quem iniciou o tratamento no mês."""
    c = ds.ciclos.dropna(subset=["inicio_tratamento"])
    return c.loc[_mes(c["inicio_tratamento"]) == mes, coluna].dropna()


def inicios_por_dia_semana(ds: Dataset, mes: pd.Timestamp) -> pd.Series:
    s = ds.sessoes
    s = s[(s["tipo_agendamento"] == "Início") & (s["mes"] == mes)]
    return s["agendado"].dt.dayofweek.map(dict(enumerate(DIAS))).value_counts().reindex(DIAS[:5]).fillna(0)


# ---------------------------------------------------------------- tomografia e entrada
def _tc_concluidas(ds: Dataset) -> pd.DataFrame:
    t = ds.tarefas
    return t[(t["atividade"] == "Importar TC e Fusao") & (t["status"] == "Concluído")]


def tc_por_semana(ds: Dataset, mes: pd.Timestamp) -> pd.DataFrame:
    """Importações de TC concluídas por semana (início na segunda) dentro do mês: (rotulo, valor)."""
    tc = _tc_concluidas(ds)
    tc = tc[tc["mes"] == mes]
    if tc.empty:
        return pd.DataFrame(columns=["rotulo", "valor"])
    sem = tc["termino"].dt.to_period("W-SUN").dt.start_time
    return sem.value_counts().sort_index().rename_axis("rotulo").rename("valor").reset_index()


def ciclos_por_fluxo(ds: Dataset, mes: pd.Timestamp) -> pd.Series:
    c = ds.ciclos[ds.ciclos["tem_importacao"] & (ds.ciclos["mes"] == mes)]
    return c["tipo_fluxo"].fillna("Sem tipo").value_counts()


def ciclos_por_sitio(ds: Dataset, mes: pd.Timestamp, top: int = 8) -> pd.Series:
    c = fx.ciclos_com_sitio(ds.ciclos, ds.cursos)
    c = c[c["tem_importacao"] & (c["mes"] == mes)]
    return c["sitio"].fillna("Não informado").value_counts().head(top)


def entradas_aprovacoes(ds: Dataset) -> pd.DataFrame:
    """Ciclos que começam × planos aprovados, por mês: (mes, serie, valor)."""
    c = ds.ciclos
    ent = _mes(c["inicio"].dropna()).value_counts().rename("valor").rename_axis("mes").reset_index()
    sai = _mes(c["aprovacao"].dropna()).value_counts().rename("valor").rename_axis("mes").reset_index()
    return pd.concat([ent.assign(serie="Entradas"), sai.assign(serie="Aprovações")], ignore_index=True)


def abertos_no_fim_do_mes(ds: Dataset, mes: pd.Timestamp) -> pd.DataFrame:
    """Ciclos abertos no último dia do mês, com idade em dias (de `fluxo.idade_ciclos_abertos`)."""
    return fx.idade_ciclos_abertos(ds.ciclos, mes + pd.offsets.MonthEnd(0))


def entradas_saidas_semanas(ds: Dataset, mes: pd.Timestamp) -> tuple[pd.DataFrame, list[pd.Timestamp]]:
    """Entradas (TC importada) e saídas (plano aprovado) por semana do mês: ((mes=semana, serie, valor), semanas)."""
    es = fx.entradas_saidas_semana(ds.ciclos)
    es = es[_mes(es["semana"]) == mes].rename(columns={"semana": "mes"})
    es["serie"] = es["serie"].str.split(" ").str[0]
    return es, sorted(es["mes"].unique())


def pacientes_e_ciclos(ds: Dataset) -> pd.DataFrame:
    """Ciclos com TC importada × pacientes distintos, por mês: (mes, serie, valor)."""
    c = ds.ciclos[ds.ciclos["tem_importacao"]]
    g = c.groupby("mes").agg(ciclos=("ciclo_id", "size"), pacientes=("paciente_id", "nunique")).reset_index()
    return g.melt("mes", var_name="serie", value_name="valor").replace(
        {"serie": {"ciclos": "Ciclos", "pacientes": "Pacientes"}}
    )


# ---------------------------------------------------------------- planejamento
def prazo_por(ds: Dataset, mes: pd.Timestamp, coluna: str) -> pd.Series:
    """% de atividades no prazo no mês por `coluna` (tipo_fluxo ou etapa), de 0 a 100."""
    j = ds.jornada[ds.jornada["mes"] == mes]
    if j.empty:
        return pd.Series(dtype=float)
    return j.groupby(j[coluna].fillna("Sem tipo"))["no_prazo"].mean() * 100


def atrasos_por_atividade(ds: Dataset, mes: pd.Timestamp, top: int = 8) -> pd.Series:
    j = ds.jornada
    return j[(j["mes"] == mes) & (~j["no_prazo"])]["atividade_generica"].value_counts().head(top)


def pontos_dos_ciclos(ds: Dataset) -> pd.DataFrame:
    """Um ponto por ciclo com TC: (data, valor, grupo, id) = importação, duração em dias, tipo de fluxo, ciclo."""
    c = ds.ciclos[ds.ciclos["tem_importacao"]].dropna(subset=["lead_time_dias", "importacao"])
    return pd.DataFrame(
        {
            "data": c["importacao"],
            "valor": c["lead_time_dias"],
            "grupo": c["tipo_fluxo"].fillna("Sem tipo"),
            "id": c["ciclo_id"],
        }
    )


def duracao_por_fluxo(ds: Dataset, mes: pd.Timestamp, coluna: str = "lead_time_dias") -> pd.DataFrame:
    c = ds.ciclos[ds.ciclos["tem_importacao"] & (ds.ciclos["mes"] == mes)]
    return pd.DataFrame({"grupo": c["tipo_fluxo"].fillna("Sem tipo"), "valor": c[coluna]})


def espera_execucao_por_etapa(ds: Dataset, mes: pd.Timestamp) -> pd.DataFrame:
    """Fluxo de valor do mês (etapa, espera_h, execucao_h), de `fluxo.fluxo_valor_por_etapa`."""
    j = ds.jornada[ds.jornada["mes"] == mes]
    return fx.fluxo_valor_por_etapa(j)[["etapa", "espera_h", "execucao_h"]] if not j.empty else pd.DataFrame()


def ciclos_mais_longos(ds: Dataset, mes: pd.Timestamp, n: int = 6, fluxo: str | None = None) -> pd.DataFrame:
    c = ds.ciclos[ds.ciclos["tem_importacao"] & (ds.ciclos["mes"] == mes)].dropna(subset=["lead_time_dias"])
    if fluxo:
        c = c[c["tipo_fluxo"].astype(object).fillna("Sem tipo") == fluxo]
    return c.nlargest(n, "lead_time_dias")[["ciclo_id", "lead_time_dias", "tipo_fluxo"]]


def pareto_espera_mes(ds: Dataset, mes: pd.Timestamp, top: int = 8) -> pd.Series:
    """Horas de espera somadas por atividade no mês (as maiores)."""
    p = fx.pareto_espera(ds.jornada[ds.jornada["mes"] == mes], top=top)
    return p.set_index("atividade")["horas"] if not p.empty else pd.Series(dtype=float)


def espera_mediana_por_atividade(ds: Dataset, mes: pd.Timestamp, top: int = 8) -> pd.Series:
    j = ds.jornada[ds.jornada["mes"] == mes].dropna(subset=["espera_min"])
    return (j.groupby("atividade_generica")["espera_min"].median() / 60).sort_values(ascending=False).head(top)


# ---------------------------------------------------------------- acelerador
def _tratamento(ds: Dataset) -> pd.DataFrame:
    return ds.sessoes[ds.sessoes["eh_tratamento"]]


def ocupacao_diaria(ds: Dataset, st: Settings) -> pd.DataFrame:
    """Sessões de tratamento ÷ vagas por dia (0 a 1): (data, valor)."""
    d = fx.sessoes_por_dia(_tratamento(ds))
    return pd.DataFrame({"data": d["data"], "valor": d["sessoes"] / st.acelerador.vagas_por_dia})


def sessoes_por_dia_do_mes(ds: Dataset, mes: pd.Timestamp) -> pd.DataFrame:
    s = _tratamento(ds)
    d = s[s["mes"] == mes].groupby("data").size()
    return d.rename("valor").rename_axis("rotulo").reset_index()


def sessoes_dia_hora(ds: Dataset, mes: pd.Timestamp) -> pd.DataFrame:
    """Média de sessões por dia útil × hora no mês (seg–sex × 7h–22h)."""
    s = _tratamento(ds)
    s = s[s["mes"] == mes]
    if s.empty:
        return pd.DataFrame()
    dias_uteis = s.groupby(s["agendado"].dt.dayofweek)["data"].nunique()
    t = s.groupby([s["agendado"].dt.dayofweek, s["hora"]]).size().unstack(fill_value=0)
    t = t.reindex(index=range(5), columns=range(7, 23), fill_value=0)
    t = t.div(dias_uteis.reindex(range(5)).replace(0, pd.NA), axis=0).fillna(0)
    t.index = DIAS[:5]
    t.columns = [f"{h}h" for h in t.columns]
    return t.astype(float)


def sessoes_por_sitio(ds: Dataset, mes: pd.Timestamp, top: int = 7) -> pd.Series:
    s = _tratamento(ds)
    return s.loc[s["mes"] == mes, "sitio"].dropna().value_counts().head(top)


def espera_por_hora(ds: Dataset, mes: pd.Timestamp) -> pd.Series:
    s = _tratamento(ds)
    s = s[(s["mes"] == mes)].dropna(subset=["espera_checkin_min"])
    return s.groupby("hora")["espera_checkin_min"].median().rename(lambda h: f"{h}h")


def duracao_por_sitio(ds: Dataset, mes: pd.Timestamp, top: int = 8) -> pd.Series:
    s = _tratamento(ds)
    s = s[(s["mes"] == mes) & (s["duracao_valida"].fillna(False).astype(bool))].dropna(subset=["sitio"])
    g = s.groupby("sitio")["duracao_min"].agg(["mean", "size"])
    return g[g["size"] >= 5]["mean"].astype(float).sort_values(ascending=False).head(top)


def espera_checkin(ds: Dataset, mes: pd.Timestamp) -> pd.Series:
    s = _tratamento(ds)
    return s.loc[s["mes"] == mes, "espera_checkin_min"].dropna()


# ---------------------------------------------------------------- jornada de um ciclo
def ciclos_para_escolha(ds: Dataset, fluxo: str | None = None) -> pd.DataFrame:
    """Ciclos com TC e atividades, do mais recente para o mais antigo (opções do seletor da Jornada).

    `fluxo` restringe a um tipo de fluxo (Eletivo, Prioridade, Urgência, Retomografado, Braquiterapia ou
    "Sem tipo"); None ou vazio = todos."""
    c = ds.ciclos[ds.ciclos["tem_importacao"]].dropna(subset=["lead_time_dias"])
    if fluxo:
        c = c[c["tipo_fluxo"].astype(object).fillna("Sem tipo") == fluxo]
    return c.sort_values("importacao", ascending=False)[["ciclo_id", "tipo_fluxo", "lead_time_dias", "mes"]]


def fluxos_para_escolha(ds: Dataset) -> pd.Series:
    """Quantos ciclos do seletor da Jornada há em cada tipo de fluxo (filtro antes de escolher o paciente)."""
    return ciclos_para_escolha(ds)["tipo_fluxo"].astype(object).fillna("Sem tipo").value_counts()


def atividades_do_ciclo(ds: Dataset, ciclo_id: str) -> pd.DataFrame:
    """Atividades concluídas do ciclo na ordem do fluxo: espera_ini (fim da espera = início), inicio, termino."""
    j = ds.jornada[(ds.jornada["ciclo_id"] == ciclo_id)].dropna(subset=["termino"]).sort_values("ordem")
    if j.empty:
        return pd.DataFrame(
            columns=["atividade", "etapa", "espera_ini", "inicio", "termino", "no_prazo", "atraso_dias"]
        )
    inicio = j["inicio"].fillna(j["termino"])
    espera_ini = j["termino"] - pd.to_timedelta(j["tempo_etapa_min"].fillna(0), unit="m")
    return pd.DataFrame(
        {
            "atividade": j["atividade_generica"].astype(str),
            "etapa": j["etapa"].astype(str),
            "espera_ini": pd.concat([espera_ini, inicio], axis=1).min(axis=1),
            "inicio": inicio,
            "termino": j["termino"],
            "no_prazo": j["no_prazo"].astype(bool),
            "atraso_dias": j["atraso_min"].fillna(0) / 1440,
        }
    ).reset_index(drop=True)


def tempo_por_etapa(ds: Dataset, ciclo_id: str) -> pd.DataFrame:
    """Dias por etapa neste ciclo × mediana de todos os ciclos: (categoria, caso, referencia)."""
    j = ds.jornada
    por_ciclo = j.groupby(["ciclo_id", "etapa"])["tempo_etapa_min"].sum() / 1440
    ref = por_ciclo.groupby("etapa").median()
    caso = por_ciclo.loc[ciclo_id] if ciclo_id in por_ciclo.index.get_level_values(0) else pd.Series(dtype=float)
    etapas = [
        e
        for e in ["Recepção", "Simulação", "Planejamento", "Pré-Tratamento", "Controle de Qualidade"]
        if e in caso.index
    ]
    return pd.DataFrame(
        {"categoria": etapas, "caso": [caso[e] for e in etapas], "referencia": [ref[e] for e in etapas]}
    )


def atividades_atrasadas(ds: Dataset, ciclo_id: str, top: int = 8) -> pd.Series:
    a = atividades_do_ciclo(ds, ciclo_id)
    a = a[~a["no_prazo"].astype(bool)].sort_values("atraso_dias", ascending=False).head(top)
    return pd.Series(a["atraso_dias"].to_numpy(), index=a["atividade"])


def sessoes_do_ciclo(ds: Dataset, ciclo_id: str, dias: int = 150) -> pd.DataFrame:
    """Agendamentos do paciente no acelerador até `dias` após o início do ciclo: (data, valor=duração, tipo)."""
    c = ds.ciclos[ds.ciclos["ciclo_id"] == ciclo_id]
    if c.empty:
        return pd.DataFrame(columns=["data", "valor", "tipo"])
    c = c.iloc[0]
    t0 = c["inicio"] if pd.notna(c["inicio"]) else c["importacao"]
    s = ds.sessoes[
        (ds.sessoes["paciente_id"] == c["paciente_id"])
        & (ds.sessoes["agendado"] >= t0)
        & (ds.sessoes["agendado"] <= t0 + pd.Timedelta(days=dias))
    ]
    return pd.DataFrame(
        {"data": s["agendado"], "valor": s["duracao_min"].astype(float), "tipo": s["tipo_agendamento"].astype(str)}
    ).dropna(subset=["valor"])


def resumo_do_ciclo(ds: Dataset, ciclo_id: str) -> dict:
    c = ds.ciclos[ds.ciclos["ciclo_id"] == ciclo_id]
    if c.empty:
        return {}
    c = c.iloc[0]
    a = atividades_do_ciclo(ds, ciclo_id)
    return {
        "fluxo": c["tipo_fluxo"] or "Sem tipo",
        "lead_time": c["lead_time_dias"],
        "ate_tratamento": c["ate_tratamento_dias"],
        "n": len(a),
        "atrasadas": int((~a["no_prazo"].astype(bool)).sum()),
    }


# ---------------------------------------------------------------- retomografia e replanejamento
# Um ciclo sem início de tratamento só conta como "não tratou" quando a TC tem mais que este prazo; antes disso,
# ainda pode iniciar.
DIAS_PARA_TRATAR = 60
ATIVIDADES_RETRABALHO = {
    "Planejamento Nova TC": "Planejamento em nova TC",
    "Aprovação Replanejamento": "Replanejamento aprovado",
    "Ajustar Plano": "Ajuste de plano",
    "Planejamento de Ajuste": "Planejamento de ajuste",
}


def _fim_dos_dados(ds: Dataset) -> pd.Timestamp:
    return max(ds.tarefas["termino"].max(), ds.sessoes["agendado"].max())


def _ciclos_planejamento(ds: Dataset) -> pd.DataFrame:
    """Ciclos de teleterapia com TC importada (sem braquiterapia, que tem tela própria)."""
    c = ds.ciclos
    return c[c["tem_importacao"] & (c["tipo_fluxo"].astype(object) != "Braquiterapia")]


def funil_planejamento(ds: Dataset, mes: pd.Timestamp) -> pd.Series:
    """Dos ciclos com TC no mês: quantos são retomografia, quantos viraram plano, quantos trataram e quantos não."""
    c = _ciclos_planejamento(ds)
    c = c[_mes(c["importacao"]) == mes]
    if c.empty:
        return pd.Series(dtype=float)
    sem_inicio = c["inicio_tratamento"].isna()
    maduro = c["importacao"] <= _fim_dos_dados(ds) - pd.Timedelta(days=DIAS_PARA_TRATAR)
    return pd.Series(
        {
            "Tomografaram (TC importada)": len(c),
            "Retomografias": int((c["tipo_fluxo"].astype(object) == "Retomografado").sum()),
            "Plano aprovado": int(c["aprovacao"].notna().sum()),
            "Iniciaram tratamento": int((~sem_inicio).sum()),
            f"Não trataram (> {DIAS_PARA_TRATAR} dias)": int((sem_inicio & maduro).sum()),
            "Aguardando início": int((sem_inicio & ~maduro).sum()),
        }
    )


def eficiencia_planejamento_mensal(ds: Dataset) -> pd.DataFrame:
    """Por mês da TC: tomografaram, retomografias, planos aprovados, iniciaram e não trataram (mes, serie, valor)."""
    c = _ciclos_planejamento(ds).assign(mes_tc=lambda d: _mes(d["importacao"]))
    maduro = c["importacao"] <= _fim_dos_dados(ds) - pd.Timedelta(days=DIAS_PARA_TRATAR)
    c = c.assign(
        retomo=c["tipo_fluxo"].astype(object) == "Retomografado",
        aprov=c["aprovacao"].notna(),
        trat=c["inicio_tratamento"].notna(),
        nao=c["inicio_tratamento"].isna() & maduro,
    )
    g = c.groupby("mes_tc").agg(
        tc=("ciclo_id", "size"),
        retomo=("retomo", "sum"),
        aprov=("aprov", "sum"),
        trat=("trat", "sum"),
        nao=("nao", "sum"),
    )
    nomes = {
        "tc": "Tomografaram",
        "aprov": "Plano aprovado",
        "trat": "Iniciaram",
        "retomo": "Retomografias",
        "nao": "Não trataram",
    }
    return (
        g.rename(columns=nomes)
        .rename_axis("mes")
        .reset_index()
        .melt(id_vars="mes", var_name="serie", value_name="valor")
    )


def taxa_retomografia(ds: Dataset) -> pd.DataFrame:
    """Retomografias ÷ TC importadas, por mês da TC (mes, valor de 0 a 1)."""
    c = _ciclos_planejamento(ds)
    g = c.groupby(_mes(c["importacao"]))["tipo_fluxo"].agg(lambda s: (s.astype(object) == "Retomografado").mean())
    return g.rename("valor").rename_axis("mes").reset_index()


def retrabalho_no_mes(ds: Dataset, mes: pd.Timestamp) -> pd.Series:
    """Tarefas de retrabalho do planejamento concluídas no mês (nova TC, replanejamento, ajustes)."""
    t = ds.tarefas
    t = t[t["atividade"].isin(list(ATIVIDADES_RETRABALHO)) & (t["mes"] == mes)]
    return t["atividade"].map(ATIVIDADES_RETRABALHO).value_counts()


# ---------------------------------------------------------------- braquiterapia
# Nas exportações do Aria a braquiterapia aparece só nas tarefas (a sala HDR não está na agenda do acelerador):
# cada aplicação tem raio X, importação, planejamento e aprovação; o curso é agendado ("Agendar Sala HDR") e
# encerrado ("Em Tratamento - Finalizar Curso - Braquiterapia"). Não há status de cancelamento: um curso agendado
# sem encerramento depois de DIAS_PARA_TRATAR dias conta como "não concluído (provável cancelamento)".
APLICACAO_BRAQUI = "Aprovação Braquiterapia"
FIM_CURSO_BRAQUI = "Em Tratamento - Finalizar Curso - Braquiterapia"


def _braqui(ds: Dataset, prefixo: str) -> pd.DataFrame:
    t = ds.tarefas
    return t[t["atividade"].astype(str).str.startswith(prefixo)]


def aplicacoes_braqui_mensal(ds: Dataset) -> pd.DataFrame:
    """Aplicações de braquiterapia (planos aprovados) por mês (mes, valor)."""
    a = _braqui(ds, APLICACAO_BRAQUI)
    return a.groupby("mes").size().rename("valor").reset_index()


def pacientes_braqui_mensal(ds: Dataset) -> pd.DataFrame:
    """Por mês: pacientes com aplicação, cursos agendados e cursos concluídos (mes, serie, valor)."""
    partes = []
    for nome, prefixo in (
        ("Pacientes com aplicação", APLICACAO_BRAQUI),
        ("Cursos agendados", "Agendar Sala HDR"),
        ("Cursos concluídos", FIM_CURSO_BRAQUI),
    ):
        t = _braqui(ds, prefixo)
        partes.append(t.groupby("mes")["paciente_id"].nunique().rename("valor").reset_index().assign(serie=nome))
    return pd.concat(partes, ignore_index=True)


def situacao_cursos_braqui(ds: Dataset, ate: pd.Timestamp) -> pd.Series:
    """Cursos agendados até o fim do mês: concluídos, em andamento e não concluídos (provável cancelamento)."""
    fim_mes = ate + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1)
    ag = _braqui(ds, "Agendar Sala HDR")
    ag = ag[ag["termino"] < fim_mes].groupby("paciente_id")["termino"].min()
    if ag.empty:
        return pd.Series(dtype=float)
    fim = _braqui(ds, FIM_CURSO_BRAQUI)
    concluidos = set(fim.loc[fim["termino"] < fim_mes, "paciente_id"])
    corte = min(fim_mes, _fim_dos_dados(ds)) - pd.Timedelta(days=DIAS_PARA_TRATAR)
    situacao = [
        "Concluídos" if p in concluidos else "Provável cancelamento" if d < corte else "Em andamento"
        for p, d in ag.items()
    ]
    return (
        pd.Series(situacao)
        .value_counts()
        .reindex(["Concluídos", "Em andamento", "Provável cancelamento"])
        .dropna()
        .astype(int)
    )


def aplicacoes_por_paciente_braqui(ds: Dataset, ate: pd.Timestamp) -> pd.Series:
    """Quantas aplicações cada paciente teve, de quem concluiu o curso até o mês (índice = "n aplicações")."""
    fim_mes = ate + pd.offsets.MonthEnd(0) + pd.Timedelta(days=1)
    fim = _braqui(ds, FIM_CURSO_BRAQUI)
    pac = set(fim.loc[fim["termino"] < fim_mes, "paciente_id"])
    a = _braqui(ds, APLICACAO_BRAQUI)
    n = a[a["paciente_id"].isin(pac)].groupby("paciente_id").size()
    cont = n.value_counts().sort_index()
    cont.index = [f"{k} aplicaç{'ão' if k == 1 else 'ões'}" for k in cont.index]
    return cont


def resumo_braqui_mes(ds: Dataset, mes: pd.Timestamp) -> dict:
    a = _braqui(ds, APLICACAO_BRAQUI)
    f = _braqui(ds, FIM_CURSO_BRAQUI)
    return {
        "aplicacoes": int((a["mes"] == mes).sum()),
        "pacientes": int(a.loc[a["mes"] == mes, "paciente_id"].nunique()),
        "concluidos": int(f.loc[f["mes"] == mes, "paciente_id"].nunique()),
    }
