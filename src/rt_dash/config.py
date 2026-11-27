"""Leitura da configuração (config/settings.yaml) e regras de negócio derivadas dela."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import time
from pathlib import Path

import yaml

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SETTINGS = PROJECT_ROOT / "config" / "settings.yaml"


def _parse_time(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


def _minutes(t: time) -> int:
    return t.hour * 60 + t.minute


@dataclass(frozen=True)
class FaixaEspecial:
    inicio: time
    fim: time
    vaga_minutos: int


@dataclass(frozen=True)
class Acelerador:
    abertura: time
    fechamento: time
    vaga_minutos: int
    faixas_especiais: tuple[FaixaEspecial, ...] = ()

    @property
    def minutos_por_dia(self) -> int:
        return _minutes(self.fechamento) - _minutes(self.abertura)

    @property
    def vagas_por_dia(self) -> int:
        """Vagas diárias: faixas especiais com vaga própria, resto com a vaga padrão."""
        especiais = sum((_minutes(f.fim) - _minutes(f.inicio)) // f.vaga_minutos for f in self.faixas_especiais)
        minutos_especiais = sum(_minutes(f.fim) - _minutes(f.inicio) for f in self.faixas_especiais)
        regulares = (self.minutos_por_dia - minutos_especiais) // self.vaga_minutos
        return regulares + especiais


@dataclass(frozen=True)
class Settings:
    raiz: Path
    arquivos_tarefas: tuple[Path, ...]  # "Tarefas concluídas e data de vencimento" (um por ano)
    arquivos_consultas: tuple[Path, ...]  # "Tempo de aguardo de RT com duração tratamento" (um por ano)
    pasta_processados: Path
    arquivo_plano_acao: Path
    inicio_noite: time
    acelerador: Acelerador
    meta_ocupacao_acelerador: tuple[float, float]
    meta_ocupacao_tomografo: tuple[float, float]
    prazo_planejamento_dias_uteis: dict[str, int] = field(default_factory=dict)
    meta_pct_no_prazo: tuple[float, float] | None = None
    meta_lead_time_dias: float | None = None
    meta_pacientes_novos: float | None = None  # por mês; meta = acima deste valor
    vagas_tomografo_semana: float | None = None  # capacidade do tomógrafo, para a taxa de ocupação
    meta_sessoes_mes: float | None = None  # sessões dia + noite por mês; meta = acima deste valor
    meta_duracao_sessao_min: float | None = None  # duração média da sessão; meta = abaixo deste valor
    # Exportações antigas, mais detalhadas, que completam as principais (vazio = não usar).
    complemento_tarefas: tuple[Path, ...] = ()
    complemento_consultas: tuple[Path, ...] = ()
    arquivo_categorias: Path | None = None  # categoria de cada atividade (as novas tarefas não trazem)
    host: str = "127.0.0.1"
    port: int = 8050
    debug: bool = False

    @property
    def fontes(self) -> tuple[Path, ...]:
        """Todos os arquivos de que o cache depende (para saber se precisa refazer o ETL)."""
        extras = (self.arquivo_categorias,) if self.arquivo_categorias else ()
        return (
            *self.arquivos_tarefas,
            *self.arquivos_consultas,
            *self.complemento_tarefas,
            *self.complemento_consultas,
            *extras,
        )


def _caminhos(raiz: Path, valor: str | list[str] | None) -> tuple[Path, ...]:
    """Aceita um arquivo ou uma lista de arquivos no settings.yaml."""
    if not valor:
        return ()
    if isinstance(valor, str):
        valor = [valor]
    return tuple(raiz / v for v in valor)


class MetaFaixa(tuple):
    """Meta em faixa (mín, máx) com a faixa de tolerância (“perto do limite”) opcional em `.tolerancia`."""

    tolerancia: tuple[float, float] | float | None = None


class MetaLimite(float):
    """Meta de limite único com o limite de tolerância opcional em `.tolerancia` (ex.: acima de 800, tolerância 700)."""

    tolerancia: tuple[float, float] | float | None = None


def _tolerancia(valor):
    if valor is None:
        return None
    return tuple(float(v) for v in valor) if isinstance(valor, list | tuple) else float(valor)


def _meta(valor, tolerancia=None):
    """Meta do settings.yaml com a tolerância da seção `tolerancias` (None = tolerância padrão, em %)."""
    if valor is None or valor == []:
        return None
    meta = MetaFaixa(float(v) for v in valor) if isinstance(valor, list | tuple) else MetaLimite(valor)
    meta.tolerancia = _tolerancia(tolerancia)
    return meta


def load_settings(path: Path | str = DEFAULT_SETTINGS, raiz: Path | None = None) -> Settings:
    path = Path(path)
    raiz = raiz or path.resolve().parents[1]
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    dados, acel, metas, app = cfg["dados"], cfg["acelerador"], cfg["metas"], cfg.get("app", {})
    complemento = dados.get("complemento") or {}
    tol = cfg.get("tolerancias") or {}

    def meta(chave: str):
        return _meta(metas.get(chave), tol.get(chave))

    return Settings(
        raiz=raiz,
        arquivos_tarefas=_caminhos(raiz, dados["tarefas"]),
        arquivos_consultas=_caminhos(raiz, dados["consultas"]),
        complemento_tarefas=_caminhos(raiz, complemento.get("tarefas")),
        complemento_consultas=_caminhos(raiz, complemento.get("consultas")),
        arquivo_categorias=raiz / dados["categorias"] if dados.get("categorias") else None,
        pasta_processados=raiz / dados["processados"],
        arquivo_plano_acao=raiz / dados.get("plano_acao", "data/plano_acao.csv"),
        inicio_noite=_parse_time(cfg["turno"]["inicio_noite"]),
        acelerador=Acelerador(
            abertura=_parse_time(acel["abertura"]),
            fechamento=_parse_time(acel["fechamento"]),
            vaga_minutos=int(acel["vaga_minutos"]),
            faixas_especiais=tuple(
                FaixaEspecial(_parse_time(f["inicio"]), _parse_time(f["fim"]), int(f["vaga_minutos"]))
                for f in acel.get("faixas_especiais", [])
            ),
        ),
        meta_ocupacao_acelerador=meta("ocupacao_acelerador"),
        meta_ocupacao_tomografo=meta("ocupacao_tomografo"),
        prazo_planejamento_dias_uteis=dict(metas.get("prazo_planejamento_dias_uteis", {})),
        meta_pct_no_prazo=meta("pct_no_prazo"),
        meta_lead_time_dias=meta("lead_time_mediana_dias"),
        meta_pacientes_novos=meta("pacientes_novos_mes"),
        vagas_tomografo_semana=float(cfg["tomografo"]["vagas_por_semana"])
        if cfg.get("tomografo", {}).get("vagas_por_semana")
        else None,
        meta_sessoes_mes=meta("sessoes_mes"),
        meta_duracao_sessao_min=meta("duracao_sessao_min"),
        host=app.get("host", "127.0.0.1"),
        port=int(app.get("port", 8050)),
        debug=bool(app.get("debug", False)),
    )
