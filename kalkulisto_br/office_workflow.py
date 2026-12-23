"""Operação de um atendimento ou competência. O cliente recebe uma projeção explícita."""

import base64
import binascii
import json

import frappe
from frappe.utils import add_days, now, today
from frappe.utils.file_manager import save_file

from kalkulisto_br.office import COMPETENCE, REQUEST, insert_competence
from kalkulisto_br.office_catalog import RUN, SERVICE, TEMPLATE, answers_for, published
from kalkulisto_br.office_lifecycle import INTERNAL_CHANGE


def validate_request(doc, old):
    if not doc.empresa:
        if doc.servico and frappe.db.get_value(SERVICE, doc.servico, "exige_empresa"):
            frappe.throw("Informe o nome da empresa.")
        doc.empresa = doc.solicitante
    internal = doc.flags.from_office_bridge is INTERNAL_CHANGE
    for key in ("portal_pedido", "portal_conta", "item_proposta", "aceite"):
        if not internal and (doc.get(key) or "") != ((old and old.get(key)) or ""):
            frappe.throw("Vínculo reservado à integração.", frappe.PermissionError)
    if not doc.servico:
        doc.roteiro = None
        if old and old.servico:
            frappe.throw("O serviço não pode ser removido.")
        if not doc.descricao:
            frappe.throw("Selecione um serviço ou descreva o pedido.")
        if doc.etapa == "Contratada" and (not old or old.etapa != doc.etapa):
            frappe.throw("Selecione o serviço antes de contratar.")
        return
    if old and old.servico and doc.servico != old.servico:
        frappe.throw("Abra outra solicitação para mudar de serviço.")
    item = frappe.get_doc(SERVICE, doc.servico)
    model = (
        frappe.get_doc(TEMPLATE, old.roteiro)
        if old and old.roteiro
        else published(item.name)
    )
    doc.roteiro = model.name
    doc.tipo_servico = old.tipo_servico if old and old.roteiro else item.titulo
    doc.periodicidade = item.frequencia
    contracted = doc.etapa in ("Contratada", "Em implantação", "Em execução")
    if contracted and (not old or old.etapa not in ("Contratada", "Em implantação", "Em execução")):
        from kalkulisto_br.pilot_store import check_execution

        check_execution(doc)
    doc.respostas = json.dumps(
        answers_for(model, frappe.parse_json(doc.respostas or "{}"), contracted),
        ensure_ascii=False,
    )
    if (
        doc.servico == "pf-irpf"
        and contracted
        and not 1900 <= (doc.exercicio or 0) <= 9999
    ):
        frappe.throw("Indique o exercício da declaração.")
    if old and old.pj_constituida and old.pj_constituida != doc.pj_constituida:
        frappe.throw("O cadastro da PJ já foi confirmado.")
    if (
        old
        and old.etapa not in ("Recebida", "Em negociação")
        and old.servico
        and doc.exercicio != old.exercicio
    ):
        frappe.throw("O exercício contratado está fixado.")
    if doc.pj_constituida:
        customer = frappe.get_doc("Customer", doc.pj_constituida)
        customer.check_permission("read")
        if (
            doc.servico != "emp-abertura-empresa"
            or customer.customer_type != "Company"
            or customer.disabled
            or customer.name == doc.cliente
        ):
            frappe.throw(
                "Selecione o cadastro da nova pessoa jurídica, distinto do contratante."
            )
    if (
        contracted
        and not doc.aceite
        and not frappe.db.exists(
            "File",
            {
                "file_url": doc.comprovante or "",
                "attached_to_doctype": REQUEST,
                "attached_to_name": doc.name,
                "is_private": 1,
            },
        )
    ):
        frappe.throw(
            "Registre o aceite digital ou um comprovante privado neste atendimento."
        )


def start(service, period=None):
    if not service.roteiro or service.etapa != "Em execução":
        return
    from kalkulisto_br.pilot_store import check_execution

    check_execution(service)
    if (
        service.periodicidade == "Mensal"
        and not period
        and service.inicio_do_atendimento
    ):
        month = today()[:7]
        key = f"{service.name}-{month}"
        if str(service.inicio_do_atendimento) <= today() and not frappe.db.exists(
            COMPETENCE, key
        ):
            insert_competence(
                {
                    "chave": key,
                    "solicitacao": service.name,
                    "empresa": service.empresa,
                    "competencia": month,
                    "responsavel": service.responsavel,
                }
            )
        return
    if (service.periodicidade == "Mensal") != bool(period):
        return
    key = period.name if period else service.name
    if frappe.db.exists(RUN, key):
        return
    model = frappe.get_doc(TEMPLATE, service.roteiro)
    docs = [s.strip() for s in (model.documentos or "").splitlines() if s.strip()]
    run = frappe.get_doc(
        {
            "doctype": RUN,
            "chave": key,
            "solicitacao": service.name,
            "roteiro": model.name,
            "periodo": period.name if period else None,
            "referencia": period.competencia
            if period
            else (str(service.exercicio) if service.exercicio else "Pontual"),
            "exigencias": [{"titulo": d, "estado": "Pendente"} for d in docs],
            "tarefas": [
                {
                    "titulo": s.titulo,
                    "tipo": s.tipo,
                    "instrucao": s.instrucao,
                    "dias": s.dias,
                    "responsavel": (period and period.responsavel)
                    or service.responsavel,
                }
                for s in model.etapas
            ],
        }
    )
    refresh(run)
    run.flags.workflow_change = INTERNAL_CHANGE
    run.insert(ignore_permissions=True, ignore_if_duplicate=True)


def current(run):
    return next((step for step in run.tarefas if not step.conclusao), None)


def refresh(run):
    task = current(run)
    if not task:
        run.estado = "Concluída"
        return
    if not task.prazo:
        task.prazo = add_days(today(), task.dias)
    if any(d.estado != "Aceito" for d in run.exigencias):
        run.estado = "Documentos"
    elif task.tipo == "Prévia" and run.previa and run.aprovada != run.versao:
        run.estado = "Aguardando cliente"
    else:
        run.estado = "Em andamento" if task.tipo == "Trabalho" else task.tipo


def event(run, action, note="", file=None, actor=None):
    run.append(
        "historico",
        {
            "acao": action,
            "autor": actor or frappe.session.user,
            "data": now(),
            "detalhe": note,
            "arquivo": file,
            "versao": run.versao or 0,
        },
    )


def require(condition, msg="Ação indisponível nesta etapa."):
    if not condition:
        frappe.throw(msg)


def lock(name, modified=None, portal=False):
    run = frappe.get_doc(RUN, name, for_update=True)
    service = frappe.get_doc(REQUEST, run.solicitacao, for_update=True)
    if not portal:
        service.check_permission("write")
        run.check_permission("read")
    require(service.etapa == "Em execução" and current(run))
    require(
        str(run.modified) == modified, "A execução mudou. Atualize antes de continuar."
    )
    return run


def persist(run):
    refresh(run)
    run.flags.workflow_change = INTERNAL_CHANGE
    run.save(ignore_permissions=True)
    if run.periodo:
        period = frappe.get_doc(COMPETENCE, run.periodo)
        period.flags.workflow_change = INTERNAL_CHANGE
        period.estado = "Concluída" if run.entrega else "Em andamento"
        period.save(ignore_permissions=True)


def attach(run, content, label):
    try:
        data = base64.b64decode(content or "", validate=True)
    except (binascii.Error, TypeError, ValueError):
        frappe.throw("PDF inválido.")
    require(
        data.startswith(b"%PDF-") and len(data) <= 2097152, "Envie um PDF de até 2 MiB."
    )
    return save_file(label + ".pdf", data, RUN, run.name, is_private=1).file_url


def finish(task, note, actor=None):
    task.autor, task.conclusao, task.evidencia = (
        actor or frappe.session.user,
        now(),
        note,
    )


def document(run, name):
    doc = next((d for d in run.exigencias if d.name == name), None)
    require(doc)
    return doc


def receive(run, name, content, actor=None):
    doc = document(run, name)
    require(doc.estado in ("Pendente", "Devolvido"))
    doc.arquivo = attach(run, content, "Documento")
    doc.estado, doc.motivo = "Recebido", ""
    event(run, "Documento recebido", doc.titulo, doc.arquivo, actor)


def preview(run, content, note):
    task = current(run)
    require(task.tipo == "Prévia")
    run.versao = (run.versao or 0) + 1
    run.previa = attach(run, content, "Previa")
    run.aprovada = 0
    event(run, "Prévia enviada", note, run.previa)


def decide(run, version, approved, note, actor, proof=None):
    require(
        run.estado == "Aguardando cliente"
        and version == run.versao
        and type(approved) is bool
    )
    require(approved or note, "Indique o ajuste solicitado.")
    if approved:
        run.aprovada = version
        finish(current(run), note or "Aprovada", actor)
    else:
        run.previa = None
        review = next(t for t in run.tarefas if t.tipo == "Revisão")
        review.autor = review.conclusao = review.evidencia = review.prazo = None
    event(
        run,
        "Prévia aprovada" if approved else "Ajustes solicitados",
        note,
        proof,
        actor,
    )


def operate(run, action, note, value, content, request_preview):
    task = current(run)
    if action == "receive":
        receive(run, value, content)
    elif action in ("accept", "return"):
        doc = document(run, value)
        require(doc.estado == "Recebido" and (action == "accept" or note))
        doc.estado = "Aceito" if action == "accept" else "Devolvido"
        doc.motivo = note if action == "return" else ""
        event(run, doc.estado, doc.titulo + " · " + note)
    elif action == "schedule":
        require(value and str(frappe.utils.getdate(value)) == value)
        run.vencimento = value
        event(run, "Vencimento confirmado", value)
    elif action == "assign":
        require(
            frappe.db.exists(
                "User", {"name": value, "user_type": "System User", "enabled": 1}
            )
        )
        task.responsavel = value
        event(run, "Atribuição", value)
    elif action == "preview":
        require(run.estado in ("Prévia", "Aguardando cliente"))
        preview(run, content, note)
    elif action == "external":
        require(note)
        decide(
            run,
            run.versao,
            True,
            note,
            frappe.session.user,
            attach(run, content, "Aceite"),
        )
    elif action == "revise":
        require(run.aprovada and note)
        for step in run.tarefas:
            if step.idx >= next(t.idx for t in run.tarefas if t.tipo == "Revisão"):
                step.autor = step.conclusao = step.evidencia = step.prazo = None
        run.previa, run.aprovada = None, 0
        event(run, "Reabrir revisão", note)
    elif action == "complete":
        require(
            note and run.estado in ("Em andamento", "Revisão", "Entrega"),
            "Registre a evidência e confira as pendências.",
        )
        if task.tipo == "Revisão":
            if any(
                t.autor == frappe.session.user
                for t in run.tarefas
                if t.tipo == "Trabalho"
            ):
                require(value, "Justifique a autorrevisão.")
                event(run, "Autorrevisão", value)
            if request_preview and not any(t.tipo == "Prévia" for t in run.tarefas):
                run.append(
                    "tarefas",
                    {
                        "titulo": "Aprovação do cliente",
                        "tipo": "Prévia",
                        "dias": 2,
                        "responsavel": task.responsavel,
                    },
                    position=task.idx,
                )
        elif task.tipo == "Entrega":
            require(not run.versao or run.aprovada == run.versao)
            run.entrega = attach(run, content, "Entrega")
        finish(task, note)
        event(run, task.titulo, note, run.entrega)
    else:
        frappe.throw("Ação inválida.")


@frappe.whitelist(methods=["POST"])
def change(rows, action, note="", value="", content="", request_preview=0):
    from kalkulisto_br.office_desk import _authorize, _selected

    _authorize()
    rows = _selected(rows)
    require(len(rows) == 1 or action in ("assign", "complete"))
    for row in rows:
        run = lock(row["name"], row["modified"])
        if len(rows) > 1:
            require(
                action == "assign"
                or (
                    run.estado == "Em andamento"
                    and current(run).idx < len(run.tarefas)
                    and run.tarefas[current(run).idx].tipo == "Revisão"
                )
            )
        operate(
            run,
            action,
            (note or "").strip(),
            (value or "").strip(),
            content,
            frappe.utils.cint(request_preview),
        )
        persist(run)
    return len(rows)
