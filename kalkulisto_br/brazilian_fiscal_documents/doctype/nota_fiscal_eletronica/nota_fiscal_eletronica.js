frappe.ui.form.on("Nota Fiscal Eletronica", {
  refresh(frm) {
    if (!frm.is_new() && estado !== 'rascunho') {
      frm.add_custom_button(__("Validar"), () => {
        frm.call("action_validar").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && estado !== 'validando') {
      frm.add_custom_button(__("Enviar a SEFAZ"), () => {
        frm.call("action_enviar").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Consultar"), () => {
        frm.call("action_consultar").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && estado !== 'autorizado') {
      frm.add_custom_button(__("Cancelar"), () => {
        frm.call("action_cancelar").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && estado !== 'rascunho') {
      frm.add_custom_button(__("Contingencia"), () => {
        frm.call("action_contingencia").then(() => frm.reload_doc());
      });
    }
  },
});
