"""Server-side Keycloak SSO configuration and legacy credential cleanup for Frappe Desk."""

import json
import re
from urllib.parse import urlsplit

import frappe

PROTECTED_USERS = frozenset({"administrator", "guest"})
PROVIDER_RE = re.compile(r"^[a-z0-9_-]{2,40}$")


def _validate_issuer(issuer_url):
    if not isinstance(issuer_url, str) or not issuer_url.strip():
        raise ValueError("URL do emissor OIDC inválida.")
    parsed = urlsplit(issuer_url.strip())
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.username
        or parsed.password
        or not parsed.path.strip("/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("O emissor OIDC deve usar HTTPS sem credenciais, query ou fragmento.")
    return parsed, issuer_url.strip().rstrip("/")


def _validate_redirect_url(desk_public_url, provider_name):
    rel_path = f"/api/method/frappe.integrations.oauth2_logins.custom/{provider_name}"
    if not desk_public_url:
        return rel_path
    parsed = urlsplit(str(desk_public_url).strip())
    if (
        parsed.scheme not in ("https", "http")
        or not parsed.netloc
        or parsed.username
        or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise ValueError("URL pública do Desk inválida.")
    return f"{parsed.scheme}://{parsed.netloc}{rel_path}"


def _clear_user_sessions(user_name):
    sessions_mod = getattr(frappe, "sessions", None)
    clear_fn = getattr(sessions_mod, "clear_sessions", None)
    if callable(clear_fn):
        clear_fn(user=user_name)


def _resolve_user(identifier, *, enabled_only=False):
    clean = str(identifier or "").strip().lower()
    if not clean or clean in PROTECTED_USERS:
        return None
    base_filters = {"enabled": 1} if enabled_only else {}
    return frappe.db.get_value(
        "User", {"name": clean, **base_filters}, "name"
    ) or frappe.db.get_value("User", {"email": clean, **base_filters}, "name")


def configure_keycloak_sso(
    issuer_url,
    client_id,
    client_secret,
    *,
    provider_name="kalkulisto",
    desk_public_url=None,
    disable_local_passwords_for=None,
    revoke_obsolete_api_keys_for=None,
):
    """Provisiona Social Login Key (Keycloak) com bloqueio de autocadastro e limpa credenciais obsoletas."""
    if not isinstance(provider_name, str) or not PROVIDER_RE.fullmatch(provider_name):
        raise ValueError("Nome do provedor Social Login inválido.")
    if not isinstance(client_id, str) or not 0 < len(client_id.strip()) <= 128:
        raise ValueError("Client ID OIDC inválido.")
    if not isinstance(client_secret, str) or not 0 < len(client_secret.strip()) <= 512:
        raise ValueError("Client Secret OIDC inválido.")

    parsed_issuer, issuer_base = _validate_issuer(issuer_url)
    base_url = f"{parsed_issuer.scheme}://{parsed_issuer.netloc}"
    redirect_url = _validate_redirect_url(desk_public_url, provider_name)

    fields = {
        "provider_name": provider_name,
        "social_login_provider": "Keycloak",
        "enable_social_login": 1,
        "sign_ups": "Deny",
        "base_url": base_url,
        "authorize_url": f"{issuer_base}/protocol/openid-connect/auth",
        "access_token_url": f"{issuer_base}/protocol/openid-connect/token",
        "api_endpoint": f"{issuer_base}/protocol/openid-connect/userinfo",
        "redirect_url": redirect_url,
        "client_id": client_id.strip(),
        "client_secret": client_secret.strip(),
        "auth_url_data": json.dumps(
            {"response_type": "code", "scope": "openid profile email"}
        ),
        "user_id_property": "email",
    }

    if frappe.db.exists("Social Login Key", provider_name):
        doc = frappe.get_doc("Social Login Key", provider_name)
        for key, value in fields.items():
            setattr(doc, key, value)
        doc.save(ignore_permissions=True)
    else:
        doc = frappe.get_doc({"doctype": "Social Login Key", **fields})
        doc.insert(ignore_permissions=True)

    # Preserve local break-glass login for Administrator while migrating team accounts to SSO.
    frappe.db.set_value(
        "System Settings", "System Settings", "disable_user_pass_login", 0
    )

    passwords_cleared = []
    for raw_user in disable_local_passwords_for or ():
        user_name = _resolve_user(raw_user, enabled_only=True)
        if not user_name:
            continue
        frappe.db.delete(
            "__Auth", {"doctype": "User", "name": user_name, "fieldname": "password"}
        )
        _clear_user_sessions(user_name)
        passwords_cleared.append(user_name)

    api_keys_revoked = []
    for raw_user in revoke_obsolete_api_keys_for or ():
        user_name = _resolve_user(raw_user, enabled_only=False)
        if not user_name:
            continue
        user_doc = frappe.get_doc("User", user_name)
        user_doc.api_key = None
        user_doc.api_secret = None
        user_doc.save(ignore_permissions=True)
        frappe.db.delete(
            "__Auth", {"doctype": "User", "name": user_name, "fieldname": "api_secret"}
        )
        _clear_user_sessions(user_name)
        api_keys_revoked.append(user_name)

    frappe.db.commit()
    return {
        "provider_name": provider_name,
        "client_id": client_id.strip(),
        "redirect_url": redirect_url,
        "sign_ups": "Deny",
        "break_glass_preserved": True,
        "passwords_cleared": passwords_cleared,
        "api_keys_revoked": api_keys_revoked,
    }
