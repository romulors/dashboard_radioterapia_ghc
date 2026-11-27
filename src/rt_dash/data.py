"""Conjunto de dados do dashboard: ETL das planilhas, cache em parquet e filtros."""

from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path

import pandas as pd

from rt_dash.config import Settings
from rt_dash.domain.activities import anotar_tarefas
from rt_dash.domain.cycles import construir_jornada, resumir_ciclos
from rt_dash.domain.treatment import (
    cursos_de_tratamento,
    ligar_ciclos_ao_tratamento,
    preparar_sessoes,
)
from rt_dash.io.loaders import carregar_categorias, combinar_consultas, combinar_tarefas

# Aumente quando mudar o ETL ou as regras de domínio: invalida o cache parquet.
VERSAO_CACHE = "7"


@dataclass(frozen=True)
class Dataset:
    tarefas: pd.DataFrame  # todas as tarefas do Aria, anotadas
    jornada: pd.DataFrame  # atividades concluídas do fluxo, com ciclo e tempos
    ciclos: pd.DataFrame  # um registro por ciclo de planejamento
    sessoes: pd.DataFrame  # agendamentos no acelerador linear
    cursos: pd.DataFrame  # cursos de tratamento por paciente

    @property
    def meses(self) -> list[pd.Timestamp]:
        todos = pd.concat([self.jornada["mes"], self.sessoes["mes"]]).dropna().unique()
        return sorted(pd.Timestamp(m) for m in todos)


def construir_dataset(tarefas: pd.DataFrame, consultas: pd.DataFrame, settings: Settings) -> Dataset:
    tarefas = anotar_tarefas(tarefas)
    tarefas["mes"] = tarefas["termino"].fillna(tarefas["vencimento"]).dt.to_period("M").dt.to_timestamp()
    jornada = construir_jornada(tarefas)
    sessoes = preparar_sessoes(consultas, settings.inicio_noite)
    ciclos = ligar_ciclos_ao_tratamento(resumir_ciclos(jornada), sessoes)
    return Dataset(
        tarefas=tarefas,
        jornada=jornada,
        ciclos=ciclos,
        sessoes=sessoes,
        cursos=cursos_de_tratamento(sessoes),
    )


def _arquivos_cache(pasta: Path) -> dict[str, Path]:
    return {f.name: pasta / f"{f.name}.parquet" for f in fields(Dataset)}


def carregar_dataset(settings: Settings, recriar: bool = False) -> Dataset:
    """Lê do cache parquet; refaz o ETL se o cache não existir ou for mais antigo que as planilhas."""
    cache = _arquivos_cache(settings.pasta_processados)
    mais_novo = max(p.stat().st_mtime for p in settings.fontes if p.exists())
    arquivo_versao = settings.pasta_processados / "versao.txt"
    valido = (
        arquivo_versao.exists()
        and arquivo_versao.read_text(encoding="utf-8").strip() == VERSAO_CACHE
        and all(p.exists() and p.stat().st_mtime >= mais_novo for p in cache.values())
    )
    if valido and not recriar:
        return Dataset(**{nome: pd.read_parquet(p) for nome, p in cache.items()})

    ds = construir_dataset(
        combinar_tarefas(
            settings.arquivos_tarefas,
            settings.complemento_tarefas,
            carregar_categorias(settings.arquivo_categorias),
        ),
        combinar_consultas(settings.arquivos_consultas, settings.complemento_consultas),
        settings,
    )
    settings.pasta_processados.mkdir(parents=True, exist_ok=True)
    for nome, p in cache.items():
        getattr(ds, nome).to_parquet(p, index=False)
    arquivo_versao.write_text(VERSAO_CACHE, encoding="utf-8")
    return ds


@dataclass(frozen=True)
class Filtros:
    """Filtros globais da barra superior. Listas vazias = sem filtro."""

    mes_inicio: pd.Timestamp | None = None
    mes_fim: pd.Timestamp | None = None
    tipos_fluxo: tuple[str, ...] = ()
    sitios: tuple[str, ...] = ()
    internado: bool | None = None

    def _periodo(self, mes: pd.Series) -> pd.Series:
        ok = pd.Series(True, index=mes.index)
        if self.mes_inicio is not None:
            ok &= mes >= self.mes_inicio
        if self.mes_fim is not None:
            ok &= mes <= self.mes_fim
        return ok

    def aplicar(self, ds: Dataset) -> Dataset:
        ciclos = ds.ciclos[self._periodo(ds.ciclos["mes"])]
        if self.tipos_fluxo:
            ciclos = ciclos[ciclos["tipo_fluxo"].isin(self.tipos_fluxo)]
        jornada = ds.jornada[ds.jornada["ciclo_id"].isin(ciclos["ciclo_id"])]

        sessoes = ds.sessoes[self._periodo(ds.sessoes["mes"])]
        if self.sitios:
            sessoes = sessoes[sessoes["sitio"].isin(self.sitios)]
        if self.internado is not None:
            sessoes = sessoes[sessoes["internado"] == self.internado]
        cursos = ds.cursos[self._periodo(ds.cursos["inicio_tratamento"].dt.to_period("M").dt.to_timestamp())]
        if self.sitios:
            cursos = cursos[cursos["sitio"].isin(self.sitios)]
        if self.internado is not None:
            cursos = cursos[cursos["internado"] == self.internado]

        tarefas = ds.tarefas[self._periodo(ds.tarefas["mes"])]
        if self.tipos_fluxo:
            # Sessões, cursos e tarefas não têm tipo de fluxo próprio: herdam o do ciclo a que pertencem.
            fluxo = fluxos_dos_registros(ds)
            sessoes = sessoes[fluxo["sessoes"].reindex(sessoes.index).isin(self.tipos_fluxo)]
            cursos = cursos[fluxo["cursos"].reindex(cursos.index).isin(self.tipos_fluxo)]
            tarefas = tarefas[fluxo["tarefas"].reindex(tarefas.index).isin(self.tipos_fluxo)]
        return Dataset(tarefas=tarefas, jornada=jornada, ciclos=ciclos, sessoes=sessoes, cursos=cursos)


def _fluxo_por_data(registros: pd.DataFrame, data: pd.Series, ref: pd.DataFrame, reserva: pd.Series) -> pd.Series:
    """Tipo de fluxo de cada registro: o do último evento de `ref` (paciente_id, quando, tipo_fluxo) do mesmo
    paciente até a data do registro. Sem evento anterior (ex.: a tomografia que abre o ciclo) ou sem data,
    vale `reserva` (o fluxo do primeiro ciclo do paciente)."""
    base = pd.DataFrame({"paciente_id": registros["paciente_id"].astype(object), "quando": data})
    base["_i"] = range(len(base))
    ok = base["quando"].notna()
    ligado = pd.merge_asof(
        base[ok].sort_values("quando"),
        ref.astype({"paciente_id": object}).sort_values("quando"),
        on="quando",
        by="paciente_id",
        direction="backward",
    )
    fluxo = pd.Series(pd.NA, index=range(len(base)), dtype=object)
    fluxo[ligado["_i"].to_numpy()] = ligado["tipo_fluxo"].astype(object).to_numpy()
    fluxo.index = registros.index
    return fluxo.fillna(registros["paciente_id"].map(reserva))


_FLUXOS_CACHE: dict[int, tuple[Dataset, dict[str, pd.Series]]] = {}


def fluxos_dos_registros(ds: Dataset) -> dict[str, pd.Series]:
    """Tipo de fluxo herdado por sessões, cursos e tarefas (índices de `ds`), calculado uma vez por Dataset.

    - Curso de tratamento: o do ciclo ligado a ele (mesmo paciente e mesmo início do tratamento); senão, o do
      último ciclo iniciado até o início do curso.
    - Sessão de tratamento: a do seu curso (último início de curso até a sessão); demais agendamentos (consultas,
      tomografias) e tarefas: o do último ciclo do paciente iniciado até a data.
    """
    guardado = _FLUXOS_CACHE.get(id(ds))
    if guardado is not None and guardado[0] is ds:
        return guardado[1]
    ciclos = ds.ciclos.dropna(subset=["inicio"])
    ref_ciclos = ciclos[["paciente_id", "inicio", "tipo_fluxo"]].rename(columns={"inicio": "quando"})
    ref_ciclos = ref_ciclos.astype({"tipo_fluxo": object})
    reserva = ciclos.sort_values("inicio").groupby("paciente_id")["tipo_fluxo"].first().astype(object)
    reserva.index = reserva.index.astype(object)

    cursos = ds.cursos
    por_inicio = (
        ciclos.dropna(subset=["inicio_tratamento"])
        .astype({"paciente_id": object, "tipo_fluxo": object})
        .drop_duplicates(["paciente_id", "inicio_tratamento"], keep="last")
        .set_index(["paciente_id", "inicio_tratamento"])["tipo_fluxo"]
    )
    chave = pd.MultiIndex.from_arrays([cursos["paciente_id"].astype(object), cursos["inicio_tratamento"]])
    f_cursos = pd.Series(por_inicio.reindex(chave).to_numpy(), index=cursos.index, dtype=object)
    f_cursos = f_cursos.fillna(_fluxo_por_data(cursos, cursos["inicio_tratamento"], ref_ciclos, reserva))

    sessoes = ds.sessoes
    f_sessoes = _fluxo_por_data(sessoes, sessoes["agendado"], ref_ciclos, reserva)
    trat = sessoes["eh_tratamento"].fillna(False).astype(bool)
    ref_cursos = pd.DataFrame(
        {"paciente_id": cursos["paciente_id"], "quando": cursos["inicio_tratamento"], "tipo_fluxo": f_cursos}
    ).dropna(subset=["quando", "tipo_fluxo"])
    f_trat = _fluxo_por_data(sessoes[trat], sessoes.loc[trat, "agendado"], ref_cursos, reserva)
    f_sessoes[trat] = f_trat

    tarefas = ds.tarefas
    f_tarefas = _fluxo_por_data(tarefas, tarefas["termino"].fillna(tarefas["vencimento"]), ref_ciclos, reserva)
    # Atividades do fluxo já têm o ciclo: usa o tipo do próprio ciclo.
    da_jornada = ds.jornada.drop_duplicates("linha").set_index("linha")["tipo_fluxo"].astype(object)
    f_tarefas = tarefas["linha"].map(da_jornada).fillna(f_tarefas)

    resultado = {"sessoes": f_sessoes, "cursos": f_cursos, "tarefas": f_tarefas}
    _FLUXOS_CACHE.clear()  # um Dataset completo por processo: guarda só o último
    _FLUXOS_CACHE[id(ds)] = (ds, resultado)
    return resultado
