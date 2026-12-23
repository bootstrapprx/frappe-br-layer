"""Regras comuns ao formulário, à carteira e à abertura de competências."""
from datetime import date

# A requisição HTTP não pode fabricar a identidade deste objeto.
INTERNAL_CHANGE = object()

STAGES = {
    "Recebida": ("Em negociação", "Contratada", "Encerrada"),
    "Em negociação": ("Contratada", "Encerrada"),
    "Contratada": ("Em implantação", "Em execução", "Suspensa", "Encerrada"),
    "Em implantação": ("Em execução", "Suspensa", "Encerrada"),
    "Em execução": ("Suspensa", "Encerrada"),
    "Suspensa": ("Em implantação", "Em execução", "Encerrada"),
    "Encerrada": (),
}
CLIENT_STAGES = {
    "Recebida": "Interessada",
    "Em negociação": "Em negociação",
    "Contratada": "Contratada",
    "Em implantação": "Em implantação",
    "Em execução": "Ativa",
    "Suspensa": "Suspensa",
    "Encerrada": "Encerrada",
}
# Prioridade da relação de maior atividade, independentemente da ordem dos pedidos.
PRIORITY = ["Encerrada", "Suspensa", "Recebida", "Em negociação", "Contratada", "Em implantação", "Em execução"]
TEAM = {"Kalkulisto Contador", "System Manager"}


def legacy_stage(status):
    return {"Aceita": "Em execução", "Encerrada": "Encerrada", "Suspensa": "Suspensa"}.get(status, "Recebida")


def service_status(stage):
    if stage in ("Recebida", "Em negociação"):
        return "Recebida"
    if stage in ("Suspensa", "Encerrada"):
        return stage
    return "Aceita"


def validate_stage(previous, stage, customer, start, reason, today):
    if stage not in STAGES or previous not in STAGES:
        raise ValueError("Etapa de serviço inválida.")
    if previous != stage and stage not in STAGES[previous]:
        raise ValueError(f"Transição indisponível de {previous} para {stage}.")
    if stage == "Em execução" and start and str(start) > today and previous != stage:
        raise ValueError("A data de início ainda não chegou. Mantenha o serviço em implantação.")
    if previous == stage:
        return
    if stage in ("Contratada", "Em implantação", "Em execução") and not customer:
        raise ValueError("Vincule o cliente comercial antes de contratar ou iniciar o serviço.")
    if stage in ("Suspensa", "Encerrada") and not (reason or "").strip():
        raise ValueError("Registre o motivo da suspensão ou do encerramento.")


def check_period(period):
    if not isinstance(period, str) or len(period) != 7:
        raise ValueError("Informe a competência no formato AAAA-MM.")
    date.fromisoformat(period + "-01")


def summarize(services, periods):
    """Sem ligação confirmada, cada solicitação continua independente."""
    groups = {}
    for row in services:
        row["etapa"] = row.get("etapa") or legacy_stage(row["estado"])
        key = "customer:" + row["cliente"] if row.get("cliente") else "request:" + row["name"]
        row["group"] = key
        groups.setdefault(key, []).append(row)
    for rows in groups.values():
        stage = max((r["etapa"] for r in rows), key=PRIORITY.index)
        for row in rows:
            row["client_stage"] = CLIENT_STAGES[stage]
    visible = {s["name"] for s in services}
    return {
        "services": services,
        "periods": [p for p in periods if p["solicitacao"] in visible],
        "transitions": STAGES,
    }
