import re

import frappe
from frappe.model.document import Document


class ServicodoEscritorio(Document):
    def validate(self):
        if not re.fullmatch("[a-z0-9-]{2,80}", self.codigo) or len(self.resumo) > 400:
            frappe.throw(
                "Use um código em minúsculas com hífen e um resumo de até 400 caracteres."
            )
        if not self.is_new() and any(
            self.has_value_changed(k) for k in ("codigo", "frequencia", "publico")
        ):
            frappe.throw(
                "Cadastre outro serviço para alterar código, frequência ou público."
            )
