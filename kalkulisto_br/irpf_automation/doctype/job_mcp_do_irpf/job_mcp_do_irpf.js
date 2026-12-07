frappe.ui.form.on("Job MCP do IRPF", {
  refresh(frm) {
    if (!frm.is_new()) {
      frm.add_custom_button(__("Executar"), () => {
        frm.call("action_run").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Aprovar Revisao"), () => {
        frm.call("action_mark_approved").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Rejeitar"), () => {
        frm.call("action_mark_rejected").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'done') {
      frm.add_custom_button(__("Aplicar Sugestoes"), () => {
        frm.call("action_apply_suggestions").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Abrir Documento"), () => {
        frm.call("action_open_document").then(() => frm.reload_doc());
      });
    }
  },
});
