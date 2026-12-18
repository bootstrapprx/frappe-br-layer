"""Shared private site identity attestation for operational Kalkulisto endpoints."""

import frappe

CONTRACT_SCHEMA_VERSION = 1
CURRENCY = "BRL"
OPERATIONAL_SITE_ROLE = "operational"
COMMERCIAL_SITE_ROLE = "office"


class BadRequest(frappe.ValidationError):
    http_status_code = 400


class Unavailable(frappe.ValidationError):
    http_status_code = 503


def _identifier(value, maximum=140):
    return (
        isinstance(value, str)
        and 0 < len(value) <= maximum
        and value.strip() == value
        and all(character.isprintable() for character in value)
    )


def _is_commercial_site(settings):
    finance_conf = frappe._dict(frappe.conf.get("kalkulisto_finance") or {})
    return (
        frappe.conf.get("kalkulisto_site_role") == COMMERCIAL_SITE_ROLE
        or finance_conf.get("site_role") == COMMERCIAL_SITE_ROLE
        or settings.get("site_role") == COMMERCIAL_SITE_ROLE
    )


def attest_site_identity(
    settings,
    site_id,
    company_ref,
    actor_id,
    *,
    for_update=False,
    require_brl=True,
    require_explicit_role=False,
    label="integração",
):
    frappe.flags.disable_traceback = True
    if _is_commercial_site(settings):
        raise frappe.PermissionError(
            "Site comercial do escritório não pode operar endpoints operacionais."
        )
    if settings.get("enabled") is False:
        raise Unavailable(f"Integração de {label} desativada neste site.")

    site_role = settings.get("site_role")
    if require_explicit_role:
        if site_role != OPERATIONAL_SITE_ROLE:
            raise frappe.PermissionError(
                "Papel operacional explícito obrigatório para este site."
            )
    elif site_role is not None and site_role != OPERATIONAL_SITE_ROLE:
        raise frappe.PermissionError(
            "Papel do site inválido para endpoints operacionais."
        )

    if (
        not settings.user
        or frappe.session.user in ("Guest", "Administrator")
        or frappe.session.user != settings.user
    ):
        raise frappe.PermissionError(f"Conta de integração de {label} inválida.")
    if not all(_identifier(value) for value in (site_id, company_ref, actor_id)):
        raise BadRequest(f"Identificação de {label} inválida.")
    if (
        settings.site_name != frappe.local.site
        or settings.site_id != site_id
        or settings.company != company_ref
        or frappe.db.get_value("Company", company_ref, "name", for_update=for_update)
        != company_ref
    ):
        raise frappe.PermissionError(f"Site ou empresa de {label} inválidos.")
    if (
        require_brl
        and frappe.db.get_value("Company", company_ref, "default_currency") != CURRENCY
    ):
        raise Unavailable("A moeda padrão da empresa no ERPNext deve ser BRL.")
    return settings


def attest_operational_site(
    site_id,
    company_ref,
    actor_id,
    *,
    for_update=False,
    require_explicit_role=False,
):
    settings = frappe._dict(frappe.conf.get("kalkulisto_finance") or {})
    return attest_site_identity(
        settings,
        site_id,
        company_ref,
        actor_id,
        for_update=for_update,
        require_brl=True,
        require_explicit_role=require_explicit_role,
        label="financeira",
    )


def attest_pos_site(site_id, company_ref, actor_id, *, for_update=False):
    frappe.flags.disable_traceback = True
    if frappe.conf.get("kalkulisto_site_role") == COMMERCIAL_SITE_ROLE:
        raise frappe.PermissionError(
            "Site comercial do escritório não pode operar endpoints do PDV."
        )

    raw_finance = frappe.conf.get("kalkulisto_finance")
    if raw_finance is not None:
        finance_settings = frappe._dict(raw_finance or {})
        if finance_settings.get("site_role") == COMMERCIAL_SITE_ROLE:
            raise frappe.PermissionError(
                "Site comercial do escritório não pode operar endpoints do PDV."
            )
        if finance_settings.get("enabled") is False:
            raise Unavailable("Integração operacional desativada neste site.")
        fin_role = finance_settings.get("site_role")
        if fin_role is not None and fin_role != OPERATIONAL_SITE_ROLE:
            raise frappe.PermissionError(
                "Papel do site inválido para endpoints do PDV."
            )
        if (
            finance_settings.site_name != frappe.local.site
            or finance_settings.site_id != site_id
            or finance_settings.company != company_ref
        ):
            raise frappe.PermissionError(
                "Identidade comum do site diverge da configuração do PDV."
            )

    pos_settings = frappe._dict(frappe.conf.get("kalkulisto_pdv") or {})
    return attest_site_identity(
        pos_settings,
        site_id,
        company_ref,
        actor_id,
        for_update=for_update,
        require_brl=True,
        require_explicit_role=False,
        label="PDV",
    )


def _has_valid_payment_mode(settings):
    configured = settings.get("allowed_payment_modes")
    if not isinstance(configured, (list, tuple)) or not configured:
        return False
    for raw_mode in configured:
        if not _identifier(raw_mode, 140):
            continue
        mop = frappe.db.get_value(
            "Mode of Payment",
            {"name": raw_mode, "enabled": 1},
            ["name", "type"],
            as_dict=True,
        )
        if not mop or mop.type not in ("Cash", "Bank"):
            continue
        account = frappe.db.get_value(
            "Mode of Payment Account",
            {"parent": mop.name, "company": settings.company},
            "default_account",
        )
        if account and frappe.db.exists(
            "Account",
            {
                "name": account,
                "company": settings.company,
                "account_currency": CURRENCY,
                "account_type": mop.type,
                "is_group": 0,
                "disabled": 0,
            },
        ):
            return True
    return False


def _has_pos_capability(settings):
    pos_settings = frappe._dict(frappe.conf.get("kalkulisto_pdv") or {})
    if not pos_settings or pos_settings.get("enabled") is False:
        return False
    pos_role = pos_settings.get("site_role")
    if pos_role is not None and pos_role != OPERATIONAL_SITE_ROLE:
        return False
    if (
        pos_settings.site_name != settings.site_name
        or pos_settings.site_id != settings.site_id
        or pos_settings.company != settings.company
        or not pos_settings.pos_profile
    ):
        return False
    return bool(
        frappe.db.exists(
            "POS Profile",
            {
                "name": pos_settings.pos_profile,
                "company": settings.company,
                "disabled": 0,
            },
        )
    )


@frappe.whitelist(methods=["POST"])
def identity(siteId, companyRef, actorId):
    """Return neutral operational site identity and verified capabilities without requiring POS."""
    settings = attest_operational_site(
        siteId,
        companyRef,
        actorId,
        require_explicit_role=True,
    )
    return {
        "schemaVersion": CONTRACT_SCHEMA_VERSION,
        "siteId": settings.site_id,
        "siteName": settings.site_name,
        "siteRole": OPERATIONAL_SITE_ROLE,
        "companyRef": settings.company,
        "integrationUser": settings.user,
        "currency": CURRENCY,
        "capabilities": {
            "chartOfAccounts": True,
            "trialBalance": settings.get("trial_balance_enabled") is True,
            "receivables": _has_valid_payment_mode(settings),
            "pos": _has_pos_capability(settings),
        },
    }
