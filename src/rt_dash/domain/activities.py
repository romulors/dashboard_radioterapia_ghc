"""Catálogo das atividades do Aria: etapa do fluxo, tipo de fluxo e nome genérico."""

from __future__ import annotations

import re

import pandas as pd

TIPOS_FLUXO = ("Eletivo", "Prioridade", "Urgência", "Braquiterapia", "Retomografado")
# Ordem das opções no filtro "Tipo de fluxo" (pedido de 27/11/2026); gráficos e legendas seguem TIPOS_FLUXO.
FLUXOS_FILTRO = ("Eletivo", "Prioridade", "Urgência", "Retomografado", "Braquiterapia")

# Etapas na ordem do processo (2024 12 06 - Fluxo Radioterapia.PNG).
ETAPAS_FLUXO = ("Recepção", "Simulação", "Planejamento", "Pré-Tratamento", "Controle de Qualidade")

_ETAPA_POR_CODIGO = {
    "2": "Recepção",
    "3": "Simulação",
    "4": "Planejamento",
    "5": "Pré-Tratamento",
    "8": "Controle de Qualidade",
    "G": "Gestão",
    "V": "Revisão",
}

# Atividades que abrem um novo ciclo de planejamento (nova TC ou nova radiografia).
INICIO_CICLO = frozenset({"Importar TC e Fusao", "Importar Radiografia"})
PREFIXO_APROVACAO = "Aprovação"

# Precedência das atividades nos fluxos do Aria (telas enviadas pelo Romulo em 16/11/2026: Cadastro do
# Paciente, Eletivo, Prioridade, Urgência, Retomografado, Física Planejamento Nova TC, Física Ajustar
# Planejamento, Física Ajuste de Plano Após Primeiro Dia e Braquiterapia agendamento/planejamento).
# Chave: nome genérico da atividade; valor: atividades genéricas de que ela depende. A espera é medida a
# partir do término mais recente de uma delas no ciclo. A importação da TC depende do exame de
# tomografia (etapa Simulação) e é tratada à parte em `cycles`.
INICIO_DE_FLUXO = frozenset(
    {"Confirmar Cadastro Paciente", "Agendar Sala HDR", "Ajustar Plano", "Planejamento de Ajuste"}
)
_FICHA = ("Preparar a ficha", "Preparar a ficha - Em Tratamento")
PREDECESSORES: dict[str, tuple[str, ...]] = {
    # Recepção (cadastro do paciente)
    "Vincular Médico": ("Confirmar Cadastro Paciente",),
    "Agendar Simulacao": ("Vincular Médico",),
    "Selecionar Fluxo Tratamento": ("Agendar Simulacao",),
    "Marcar Reserva de Horário": ("Selecionar Fluxo Tratamento",),
    "Ajustar Fluxo Tratamento": ("Agendar Sala HDR",),
    # Simulação
    "Raio X": ("Ajustar Fluxo Tratamento", "Agendar Sala HDR"),
    # Planejamento
    "Contorno de OAR": ("Importar TC e Fusao",),
    "Contorno do PTV": ("Importar TC e Fusao",),
    "Criar Diagnostico": ("Contorno do PTV", "Agendar Sala HDR"),
    "Prescrição": ("Criar Diagnostico",),
    "Planejamento": ("Prescrição", "Contorno de OAR", "Importar Radiografia"),
    "Aprovação": ("Planejamento",),
    "Aprovação Replanejamento": ("Planejamento", "Ajustar Plano", "Planejamento de Ajuste"),
    # Pré-Tratamento e Controle de Qualidade
    "Preparar a ficha": ("Aprovação",),
    "Preparar a ficha - Em Tratamento": ("Aprovação Replanejamento",),
    "Revisão do Plano": _FICHA,
    "Marcar Início do Tratamento": _FICHA,
    "Agendar Sala 1 - Clinac CX": ("Marcar Início do Tratamento",),
    "Ajustar Alta do Tratamento": ("Agendar Sala 1 - Clinac CX",),
    "Agendar CQ do Plano": _FICHA,
    "Revisar CQ do Plano": ("Agendar CQ do Plano",),
}
# No fluxo Eletivo os contornos são em sequência (OAR -> PTV); nos demais, em paralelo.
_PREDECESSORES_POR_TIPO = {("Contorno do PTV", "Eletivo"): ("Contorno de OAR",)}


def predecessores(generica: str, tipo: str | None = None) -> tuple[str, ...]:
    """Atividades genéricas de que `generica` depende no fluxo (vazio = não definido)."""
    if generica.startswith("Tomografia"):
        return ("Marcar Reserva de Horário",)
    return _PREDECESSORES_POR_TIPO.get((generica, tipo), PREDECESSORES.get(generica, ()))


_SUFIXO_FLUXO = re.compile(
    r"\s*(?:-\s*)?(?:\d+\.\s*)?(Eletivo|Prioridade|Urgência|Retomografado|Braquiterapia|Nova TC)"
    r"(?:\s*-\s*.*)?$"
)


def etapa_da_categoria(categoria: str | None) -> str | None:
    if categoria is None or pd.isna(categoria):
        return None
    codigo = str(categoria).split("-")[0].strip()
    return _ETAPA_POR_CODIGO.get(codigo)


def tipo_fluxo_da_atividade(nome: str | None) -> str | None:
    """Tipo de fluxo indicado no nome da atividade, se houver."""
    if nome is None or pd.isna(nome):
        return None
    nome = str(nome)
    if "Retomografado" in nome or "Nova TC" in nome:
        return "Retomografado"
    if "Braquiterapia" in nome or nome == "Importar Radiografia":
        return "Braquiterapia"
    for tipo in ("Urgência", "Prioridade", "Eletivo"):
        if tipo in nome:
            return tipo
    return None


def atividade_generica(nome: str | None) -> str | None:
    """Nome da atividade sem o tipo de fluxo: 'Contorno do PTV Eletivo' -> 'Contorno do PTV'."""
    if nome is None or pd.isna(nome):
        return None
    limpo = _SUFIXO_FLUXO.sub("", str(nome)).strip(" -")
    return limpo or str(nome)


def anotar_tarefas(tarefas: pd.DataFrame) -> pd.DataFrame:
    """Acrescenta etapa, tipo de fluxo e atividade genérica a cada tarefa."""
    out = tarefas.copy()
    out["etapa"] = out["categoria"].map(etapa_da_categoria)
    out["tipo_fluxo_atividade"] = out["atividade"].map(tipo_fluxo_da_atividade)
    out["atividade_generica"] = out["atividade"].map(atividade_generica)
    return out
