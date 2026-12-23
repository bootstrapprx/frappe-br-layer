import base64
import binascii

import frappe
from frappe.utils.file_manager import save_file

from kalkulisto_br.office import COMPETENCE, REQUEST
from kalkulisto_br.office_lifecycle import INTERNAL_CHANGE

ROLE = "Kalkulisto Office Bridge"
INTAKE_ROLE = "Kalkulisto Office Intake"
MAX_PDF = 2 * 1024 * 1024
CONTRACT_SCHEMA_VERSION = 1
OFFICE_SITE_ROLE = "office"


def attest_office_site(office_id=None, site_id=None, purpose="commercial"):
    if purpose not in ("commercial", "intake"):
        raise frappe.PermissionError("Finalidade inválida para o site comercial.")
    if frappe.session.user in ("Guest", "Administrator"):
        raise frappe.PermissionError("Usuário técnico inválido para o portal do escritório.")

    finance_conf = frappe._dict(frappe.conf.get("kalkulisto_finance") or {})
    if (
        finance_conf.get("site_role") == "operational"
        and frappe.conf.get("kalkulisto_site_role") != OFFICE_SITE_ROLE
    ):
        raise frappe.PermissionError(
            "Site operacional não pode atender endpoints comerciais do escritório."
        )

    required_role = ROLE if purpose == "commercial" else INTAKE_ROLE
    if required_role not in frappe.get_roles():
        raise frappe.PermissionError("Papel de integração do escritório ausente.")

    office_conf = frappe._dict(frappe.conf.get("kalkulisto_office") or {})
    if office_conf or office_id is not None or site_id is not None:
        if not office_conf:
            raise frappe.PermissionError("Configuração kalkulisto_office ausente neste site.")
        if office_conf.get("enabled") is False:
            raise frappe.ValidationError("Integração comercial desativada neste site.")
        if office_conf.get("site_role") != OFFICE_SITE_ROLE:
            raise frappe.PermissionError("Papel comercial explícito obrigatório neste site.")
        if office_conf.get("site_name") != frappe.local.site:
            raise frappe.PermissionError("Nome do site comercial diverge da configuração.")
        if office_id is not None and office_conf.get("office_id") != office_id:
            raise frappe.PermissionError("Escritório informado diverge do site comercial.")
        if site_id is not None and office_conf.get("site_id") != site_id:
            raise frappe.PermissionError("site_id informado diverge do site comercial.")
        expected_user = (
            office_conf.get("bridge_user")
            if purpose == "commercial"
            else office_conf.get("intake_user")
        )
        if expected_user and frappe.session.user != expected_user:
            raise frappe.PermissionError("Conta de integração do escritório inválida.")
    return office_conf


@frappe.whitelist(methods=["POST"])
def identity(officeId, siteId, purpose="commercial"):
    office_conf = attest_office_site(office_id=officeId, site_id=siteId, purpose=purpose)
    return {
        "schemaVersion": CONTRACT_SCHEMA_VERSION,
        "officeId": office_conf.office_id,
        "siteId": office_conf.site_id,
        "siteName": office_conf.site_name,
        "siteRole": OFFICE_SITE_ROLE,
        "purpose": purpose,
        "integrationUser": frappe.session.user,
        "capabilities": {
            "officePortal": True,
        },
    }


@frappe.whitelist(methods=["POST"])
def list_service_requests(offset=0, limit=100, reference=None, office_id=None, site_id=None):
    """Fila do escritório. A conta de entrada continua restrita à criação."""
    attest_office_site(office_id=office_id, site_id=site_id, purpose="commercial")
    if reference is not None and (not isinstance(reference, str) or not reference.strip()):
        raise frappe.ValidationError("Referência inválida.")
    filters = {"estado": ["in", ["Recebida", "Aceita"]]}
    if reference:
        filters["name"] = reference
    rows = frappe.get_all(
        REQUEST,
        filters=filters,
        fields=["name", "empresa", "solicitante", "email", "periodicidade", "estado", "creation"],
        order_by="creation desc, name desc",
        start=max(0, int(offset)),
        limit=1 if reference else min(101, max(1, int(limit))),
    )
    for row in rows:
        local, _, domain = (row.pop("email", "") or "").partition("@")
        row["emailMasked"] = f"{local[:1]}***@{domain}" if domain else ""
    return rows


@frappe.whitelist(methods=["POST"])
def sync_client_account(portal_account_id, kind, display_name, legal_name=None, tax_id=None,
                        office_id=None, site_id=None):
    """A referência legada de atendimento não identifica o cliente comercial."""
    attest_office_site(office_id=office_id, site_id=site_id, purpose="commercial")
    name = (legal_name or display_name or "").strip()[:140]
    if not portal_account_id or not name or kind not in ("pf", "pj"):
        raise frappe.ValidationError("Confira os dados do cliente.")
    customer_type = "Individual" if kind == "pf" else "Company"
    if tax_id:
        if not isinstance(tax_id, str) or not tax_id.isascii() or not tax_id.isdigit() or len(tax_id) != (11 if kind == "pf" else 14):
            raise frappe.ValidationError("Confira o CPF ou CNPJ.")
        formatted = (
            f"{tax_id[:3]}.{tax_id[3:6]}.{tax_id[6:9]}-{tax_id[9:]}"
            if kind == "pf"
            else f"{tax_id[:2]}.{tax_id[2:5]}.{tax_id[5:8]}/{tax_id[8:12]}-{tax_id[12:]}"
        )
        matches = frappe.get_list(
            "Customer", filters={"tax_id": ["in", [tax_id, formatted]]},
            fields=["name", "customer_type"], limit=2,
        )
        if matches:
            if len(matches) != 1 or matches[0].customer_type != customer_type:
                raise frappe.ValidationError("Confira os cadastros comerciais para este documento.")
            return {"customer_ref": matches[0].name}
    if frappe.get_list("Customer", filters={"customer_name": name}, fields=["name"], limit=1):
        raise frappe.ValidationError("Confira o documento do cliente de mesmo nome.")
    customer = frappe.get_doc({
        "doctype": "Customer", "customer_name": name, "customer_type": customer_type,
        "tax_id": tax_id or "",
    })
    customer.insert()
    return {"customer_ref": customer.name}


def client(ref, *, office_id=None, site_id=None, request_ref=None):
    attest_office_site(office_id=office_id, site_id=site_id, purpose="commercial")
    target = request_ref or ref
    record = frappe.db.get_value(REQUEST, {"name": target, "estado": "Aceita"}, "name")
    if not record:
        raise frappe.DoesNotExistError
    return record


def competence(ref, name, *, office_id=None, site_id=None, request_ref=None):
    root = client(ref, office_id=office_id, site_id=site_id, request_ref=request_ref)
    if not frappe.db.exists(COMPETENCE, {"name": name, "solicitacao": root}):
        raise frappe.DoesNotExistError
    return frappe.get_doc(COMPETENCE, name)


def published_file(row, allow_payroll):
    if row.estado != "Concluída" or not row.arquivo_publicado:
        return None
    if row.tipo_entrega == "Folha" and not allow_payroll:
        return None
    return frappe.db.get_value("File", {
        "file_url": row.arquivo_publicado, "is_private": 1,
        "attached_to_doctype": COMPETENCE, "attached_to_name": row.name,
    }, "name")


@frappe.whitelist(methods=["POST"])
def list_competences(ref, allow_payroll=False, request_ref=None, office_id=None, site_id=None):
    root = client(ref, office_id=office_id, site_id=site_id, request_ref=request_ref)
    rows = frappe.get_all(COMPETENCE, filters={"solicitacao": root},
                          fields=["name", "competencia", "estado", "arquivo_publicado", "tipo_entrega"],
                          order_by="competencia desc", limit=100)
    return [{
        "id": row.name, "period": row.competencia, "status": row.estado,
        "downloadAvailable": bool(published_file(row, allow_payroll is True)),
    } for row in rows]


@frappe.whitelist(methods=["POST"])
def upload_document(ref, name, content, request_ref=None, office_id=None, site_id=None):
    row = competence(ref, name, office_id=office_id, site_id=site_id, request_ref=request_ref)
    if row.estado == "Concluída":
        frappe.throw("Esta competência foi concluída.")
    if len(content) > 4 * ((MAX_PDF + 2) // 3):
        frappe.throw("O documento excede o limite.")
    try:
        data = base64.b64decode(content, validate=True)
    except (ValueError, binascii.Error):
        frappe.throw("Documento inválido.")
    if len(data) > MAX_PDF or not data.startswith(b"%PDF-"):
        frappe.throw("Envie um PDF válido de até 2 MiB.")
    save_file("Documento enviado pelo portal.pdf", data, COMPETENCE, row.name, is_private=1)
    return {"received": True}


@frappe.whitelist(methods=["POST"])
def download_document(ref, name, allow_payroll=False, request_ref=None, office_id=None, site_id=None):
    row = competence(ref, name, office_id=office_id, site_id=site_id, request_ref=request_ref)
    file_id = published_file(row, allow_payroll is True)
    if not file_id:
        raise frappe.DoesNotExistError
    data = frappe.get_doc("File", file_id).get_content()
    if not isinstance(data, bytes) or len(data) > MAX_PDF or not data.startswith(b"%PDF-"):
        frappe.throw("O documento publicado deve ser um PDF de até 2 MiB.")
    return {"content": base64.b64encode(data).decode("ascii"), "filename": f"documento-{row.competencia}.pdf"}


@frappe.whitelist(methods=["POST"])
def list_service_catalog(office_id=None, site_id=None):
    from kalkulisto_br.office_catalog import catalog
    attest_office_site(office_id, site_id)
    return catalog()


def _account(value):
    from uuid import UUID
    try:
        return str(UUID(str(value)))
    except ValueError:
        frappe.throw("Identificação do portal inválida.")


@frappe.whitelist(methods=["POST"])
def create_service_request(portal_request_id, portal_account_id, service_code, applicant_name, applicant_email,
                           audience, display_name, answers, company_name=None, office_id=None, site_id=None,
                           kind=None, legal_name=None, service_title=None, frequency_hint=None, office_ref=None):
    from kalkulisto_br.office_catalog import SERVICE, answers_for, published
    attest_office_site(office_id, site_id)
    account, key = _account(portal_account_id), _account(portal_request_id)
    existing = frappe.db.get_value(REQUEST, {"portal_pedido": key}, ["name", "portal_conta", "servico"], as_dict=True)
    if existing:
        if existing.portal_conta != account or existing.servico != service_code:
            raise frappe.PermissionError
        return {"office_request_ref": existing.name, "status": "submitted"}
    model = published(service_code)
    item = frappe.get_doc(SERVICE, service_code)
    if item.publico != audience or (item.exige_empresa and not company_name):
        frappe.throw("Confira o serviço e o cadastro selecionados.")
    data = answers_for(model, frappe.parse_json(answers))
    doc = frappe.get_doc({
        "doctype": REQUEST, "portal_pedido": key, "portal_conta": account, "servico": service_code,
        "empresa": company_name or display_name, "solicitante": applicant_name, "email": applicant_email,
        "respostas": frappe.as_json(data), "descricao": item.titulo,
    })
    doc.flags.from_office_bridge = INTERNAL_CHANGE
    doc.insert(ignore_permissions=True)
    return {"office_request_ref": doc.name, "status": "submitted"}


@frappe.whitelist(methods=["POST"])
def prepare_services(portal_account_id, engagement_id, version, services, actor_name, actor_email,
                     decided_at, display_name, office_id=None, site_id=None):
    """Recebe somente decisões persistidas pelo BFF. A conferência e a ativação cabem ao escritório."""
    from kalkulisto_br.office_catalog import published
    attest_office_site(office_id, site_id)
    account, proposal = _account(portal_account_id), _account(engagement_id)
    services = frappe.parse_json(services)
    if not decided_at or not version or not isinstance(services, list) or not 1 <= len(services) <= 50:
        frappe.throw("Aceite incompleto.")
    for code in services:
        key = f"{proposal}:{version}:{code}"
        if frappe.db.exists(REQUEST, {"portal_conta": account, "item_proposta": key}):
            continue
        published(code)
        matches = frappe.get_all(REQUEST, filters={
            "portal_conta": account, "servico": code, "etapa": ["in", ["Recebida", "Em negociação"]],
            "item_proposta": ["is", "not set"],
        }, pluck="name", limit=2)
        if len(matches) > 1:
            frappe.throw("Há mais de uma triagem para este serviço. Confira a carteira antes de ativar.")
        if matches:
            doc = frappe.get_doc(REQUEST, matches[0], for_update=True)
            if doc.item_proposta or doc.etapa not in ("Recebida", "Em negociação"):
                frappe.throw("Atendimento alterado. Atualize a carteira.")
        else:
            doc = frappe.get_doc({"doctype": REQUEST, "portal_conta": account, "servico": code,
                                  "empresa": display_name, "solicitante": actor_name, "email": actor_email})
        doc.flags.from_office_bridge = INTERNAL_CHANGE
        doc.item_proposta = key
        doc.aceite = f"Proposta {proposal} · versão {version} · {actor_name} · {decided_at}"
        doc.save(ignore_permissions=True)
    return {"prepared": True}


def _visible_services(portal_account_id, allowed_services, allow_payroll, linked_requests=None):
    allowed = frappe.parse_json(allowed_services)
    if not isinstance(allowed, list):
        raise frappe.PermissionError
    rows = frappe.get_all(REQUEST, filters={"portal_conta": _account(portal_account_id)},
                          fields=["name", "portal_pedido", "servico", "tipo_servico", "etapa"], order_by="creation desc")
    # Vínculos do painel administrativo são resolvidos pelo BFF na conta autenticada.
    links = frappe.parse_json(linked_requests or {})
    if isinstance(links, dict) and links:
        manual = frappe.get_all(REQUEST, filters={"name": ["in", list(links)], "portal_conta": ["is", "not set"],
                                                 "roteiro": ["is", "set"]},
                                fields=["name", "servico", "tipo_servico", "etapa"])
        for row in manual:
            row.portal_pedido = links[row.name]
            rows.append(row)
    return {r.name: r for r in rows if ("*" in allowed or r.servico in allowed)
            and (r.servico != "pj-folha-pagamento" or allow_payroll is True)}


@frappe.whitelist(methods=["POST"])
def list_service_competences(portal_account_id, allowed_services, allow_payroll=False, office_id=None, site_id=None, linked_requests=None):
    from kalkulisto_br.office_catalog import RUN
    from kalkulisto_br.office_workflow import current
    attest_office_site(office_id, site_id)
    result = []
    for row in _visible_services(portal_account_id, allowed_services, allow_payroll, linked_requests).values():
        runs = []
        for key in frappe.get_all(RUN, filters={"solicitacao": row.name}, pluck="name", order_by="creation desc"):
            run = frappe.get_doc(RUN, key)
            task = current(run)
            runs.append({
                "id": key, "period": run.referencia, "state": run.estado, "modified": str(run.modified),
                "step": task.titulo if task else "Entrega publicada", "due": run.vencimento,
                "done": sum(bool(t.conclusao) for t in run.tarefas), "total": len(run.tarefas),
                "preview": run.versao if run.estado == "Aguardando cliente" else None,
                "published": bool(run.entrega and run.estado == "Concluída"),
                "documents": [{"id": d.name, "title": d.titulo, "state": d.estado, "message": d.motivo or ""}
                              for d in run.exigencias],
            })
        result.append({"id": row.name, "requestId": row.portal_pedido or None, "code": row.servico,
                       "title": row.tipo_servico, "stage": row.etapa, "runs": runs})
    return {"items": result}


def _run_for(account, allowed, payroll, name, modified=None, linked_requests=None):
    from kalkulisto_br.office_catalog import RUN
    from kalkulisto_br.office_workflow import lock
    rows = _visible_services(account, allowed, payroll, linked_requests)
    parent = frappe.db.get_value(RUN, name, "solicitacao")
    if not parent or parent not in rows:
        raise frappe.DoesNotExistError
    if modified is not None:
        return lock(name, modified, portal=True)
    return frappe.get_doc(RUN, name)


@frappe.whitelist(methods=["POST"])
def register_document_version(portal_account_id, allowed_services, allow_payroll, run_id, modified,
                              document_id, content, actor, office_id=None, site_id=None, linked_requests=None):
    from kalkulisto_br.office_workflow import persist, receive
    attest_office_site(office_id, site_id)
    run = _run_for(portal_account_id, allowed_services, allow_payroll, run_id, modified or "", linked_requests)
    receive(run, document_id, content, actor)
    persist(run)
    return {"ok": True}


@frappe.whitelist(methods=["POST"])
def submit_preview_decision(portal_account_id, allowed_services, allow_payroll, run_id, modified,
                            version, approved, comment, actor, office_id=None, site_id=None, linked_requests=None):
    from kalkulisto_br.office_workflow import decide, persist
    attest_office_site(office_id, site_id)
    run = _run_for(portal_account_id, allowed_services, allow_payroll, run_id, modified or "", linked_requests)
    decide(run, version, approved, (comment or "").strip(), actor)
    persist(run)
    return {"ok": True}


@frappe.whitelist(methods=["POST"])
def workflow_pdf(portal_account_id, allowed_services, allow_payroll, run_id, version=None, office_id=None, site_id=None, linked_requests=None):
    from kalkulisto_br.office_catalog import RUN
    attest_office_site(office_id, site_id)
    run = _run_for(portal_account_id, allowed_services, allow_payroll, run_id, linked_requests=linked_requests)
    url = None
    if version and run.estado == "Aguardando cliente" and run.versao == version:
        url = run.previa
    elif not version and run.estado == "Concluída":
        url = run.entrega
    name = url and frappe.db.get_value("File", {
        "attached_to_doctype": RUN, "attached_to_name": run.name, "file_url": url, "is_private": 1,
    })
    if not name:
        raise frappe.DoesNotExistError
    content = frappe.get_doc("File", name).get_content()
    return {"filename": "previa.pdf" if version else "entrega.pdf", "content": base64.b64encode(content).decode("ascii")}


@frappe.whitelist(methods=["POST"])
def pilot_orders(portal_account_id, entities, actor, office_id, site_id, command=None):
    from kalkulisto_br.pilot_store import portal_orders

    conf = attest_office_site(office_id, site_id)
    if not office_id or not site_id or conf.get("bridge_user") != frappe.session.user:
        raise frappe.PermissionError
    return portal_orders(_account(portal_account_id), {_account(x) for x in frappe.parse_json(entities)},
                         _account(actor), frappe.parse_json(command) if command else None)
