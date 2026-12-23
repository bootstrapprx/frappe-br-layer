"""Catálogo publicado pelo escritório. Uma versão enviada é imutável."""

import json
import re
from hashlib import sha256
from pathlib import Path

import frappe

SERVICE = "Servico do Escritorio"
TEMPLATE = "Roteiro Contabil"
RUN = "Execucao Contabil"
FREQUENCY = {"monthly": "Mensal", "once": "Pontual", "other": "Outra"}
# Documentos, etapas antes da revisão e providências após a aprovação.
ROUTES = {
    "pf-irpf": (
        "Informes de rendimentos|Comprovantes de bens e despesas",
        "Conferir informes|Preparar declaração",
        "Transmitir e registrar recibo",
    ),
    "pf-regularizacao-rfb": (
        "Relatório de pendências do CPF",
        "Levantar pendências|Diagnóstico fiscal|Plano de regularização",
        "Executar e comprovar regularização",
    ),
    "emp-abertura-empresa": (
        "Identificação dos sócios|Comprovante do endereço",
        "Diagnóstico do negócio|Verificar viabilidade|Preparar ato constitutivo",
        "Registrar constituição e conferir CNPJ",
    ),
    "emp-alteracoes": (
        "Contrato vigente|Documentação da alteração",
        "Identificar mudanças|Preparar minuta",
        "Registrar e conferir alterações",
    ),
    "emp-encerramento": (
        "Contrato vigente|Relatório de pendências",
        "Diagnosticar situação|Resolver pendências|Preparar distrato",
        "Conferir baixas e protocolos",
    ),
    "emp-regularizacao": (
        "Comprovante de situação cadastral",
        "Diagnóstico cadastral|Levantar pendências|Preparar correções",
        "Validar situação atualizada",
    ),
    "pj-regularizacao-fiscal": (
        "Relatório de situação fiscal",
        "Diagnóstico fiscal|Levantar obrigações pendentes|Plano de regularização",
        "Executar e conferir regularização",
    ),
    "pj-apuracao-tributos": (
        "Resumo de documentos fiscais",
        "Conferir documentos fiscais|Apurar tributos",
        "Conferir obrigações e guias",
    ),
    "pj-contabilidade-mensal": (
        "Extratos bancários|Relatório de movimentações",
        "Classificar movimentações|Conciliar contas|Fechar período",
        "Preparar demonstrações",
    ),
    "pj-folha-pagamento": (
        "Movimentações da folha",
        "Conferir eventos e vínculos|Processar folha",
        "Conferir obrigações e protocolos",
    ),
    "indeciso-orientacao": (
        "",
        "Triagem inicial|Diagnóstico|Preparar recomendação",
        "Registrar encaminhamento",
    ),
}
APPROVAL = {
    "pf-irpf",
    "emp-abertura-empresa",
    "emp-alteracoes",
    "emp-encerramento",
    "pj-folha-pagamento",
}


def defaults():
    return json.loads(
        (Path(__file__).parent / "setup/service_catalog.json").read_text()
    )


def seed():
    for item in defaults()["services"]:
        code = item["code"]
        if not frappe.db.exists(SERVICE, code):
            frappe.get_doc(
                {
                    "doctype": SERVICE,
                    "codigo": code,
                    "titulo": item["title"],
                    "publico": item["audience"],
                    "frequencia": FREQUENCY[item["frequencyHint"]],
                    "resumo": item["summary"],
                    "exige_empresa": item["requiresCompanyName"],
                    "ativo": 1,
                }
            ).insert(ignore_permissions=True)
        if frappe.db.exists(TEMPLATE, {"servico": code}):
            continue
        docs, before, after = ROUTES[code]
        steps = [(s, "Trabalho") for s in before.split("|")] + [
            ("Revisão técnica", "Revisão")
        ]
        if code in APPROVAL:
            steps.append(("Aprovação do cliente", "Prévia"))
        steps.extend([(after, "Trabalho"), ("Publicar entrega", "Entrega")])
        model = frappe.get_doc(
            {
                "doctype": TEMPLATE,
                "servico": code,
                "versao": 1,
                "documentos": docs.replace("|", "\n"),
                "perguntas": json.dumps(
                    item["questions"], ensure_ascii=False, indent=2
                ),
                "etapas": [
                    {
                        "titulo": title,
                        "tipo": kind,
                        "dias": 2,
                        "instrucao": {
                            "Revisão": "Registre o parecer e a justificativa em caso de autorrevisão.",
                            "Prévia": "Envie uma prévia e aguarde o aceite desta versão.",
                            "Entrega": "Anexe o PDF final e descreva a entrega.",
                        }.get(
                            kind,
                            "Registre a conferência, o resultado ou o protocolo desta etapa.",
                        ),
                    }
                    for title, kind in steps
                ],
            }
        )
        model.insert(ignore_permissions=True)
        model.submit()


def published(code):
    name = frappe.db.get_value(
        TEMPLATE, {"servico": code, "docstatus": 1}, "name", order_by="versao desc"
    )
    if not name or not frappe.db.get_value(SERVICE, code, "ativo"):
        frappe.throw("Serviço sem roteiro publicado.")
    return frappe.get_doc(TEMPLATE, name)


def catalog():
    items, versions = [], {}
    latest = {}
    for model in frappe.get_all(
        TEMPLATE,
        filters={"docstatus": 1},
        fields=["servico", "name", "perguntas"],
        order_by="versao desc",
    ):
        latest.setdefault(model.servico, model)
    for s in frappe.get_all(
        SERVICE, filters={"ativo": 1}, fields=["*"], order_by="titulo"
    ):
        model = latest.get(s.name)
        if not model:
            continue
        versions[s.name] = [model.name, str(s.modified)]
        items.append(
            {
                "code": s.name,
                "title": s.titulo,
                "audience": s.publico,
                "summary": s.resumo,
                "frequencyHint": next(
                    k for k, v in FREQUENCY.items() if v == s.frequencia
                ),
                "requiresCompanyName": bool(s.exige_empresa),
                "questions": json.loads(model.perguntas),
                "template": model.name,
            }
        )
    return {
        "audiences": defaults()["audiences"],
        "services": items,
        "version": sha256(json.dumps(versions).encode()).hexdigest()[:20],
    }


def questions(raw):
    def check(value):
        if not value:
            raise ValueError

    try:
        rows = json.loads(raw)
        check(isinstance(rows, list) and len(rows) <= 20)
        seen = set()
        for q in rows:
            check(re.fullmatch("[a-z0-9_]{2,64}", q["id"]) and q["id"] not in seen)
            seen.add(q["id"])
            check(q["type"] in ("select", "boolean", "text", "textarea", "number"))
            check(
                isinstance(q["required"], bool)
                and isinstance(q["label"], str)
                and 2 <= len(q["label"]) <= 240
            )
            for key, limit in (("helpText", 320), ("placeholder", 180)):
                check(isinstance(q.get(key, ""), str) and len(q.get(key, "")) <= limit)
            if q["type"] == "select":
                check(isinstance(q["options"], list) and 1 <= len(q["options"]) <= 20)
                for opt in q["options"]:
                    check(
                        re.fullmatch("[a-z0-9_-]{1,80}", opt["value"])
                        and isinstance(opt["label"], str)
                        and 1 <= len(opt["label"]) <= 160
                    )
            else:
                check("options" not in q)
    except (KeyError, TypeError, ValueError):
        frappe.throw(
            "Perguntas inválidas. Confira identificadores, tipos, opções e campos obrigatórios."
        )
    return rows


def answers_for(model, answers, complete=True):
    if not isinstance(answers, dict):
        frappe.throw("Respostas de triagem inválidas.")
    result = {}
    for q in questions(model.perguntas):
        value = answers.get(q["id"])
        if isinstance(value, str):
            value = value.strip()
        if value is None or value == "":
            if complete and q["required"]:
                frappe.throw("Preencha as respostas obrigatórias da triagem.")
            continue
        kind = q["type"]
        if not (
            (kind == "boolean" and isinstance(value, bool))
            or (
                kind == "number"
                and type(value) in (float, int)
                and 0 <= value <= 100000
            )
            or (
                kind in ("text", "textarea")
                and isinstance(value, str)
                and len(value) <= 1000
            )
            or (kind == "select" and value in [o["value"] for o in q["options"]])
        ):
            frappe.throw("Confira o formato das respostas da triagem.")
        result[q["id"]] = value
    return result
