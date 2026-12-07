frappe.ui.form.on("Papel de Trabalho", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'draft') {
      frm.add_custom_button(__("Concluir"), () => {
        frm.call("action_complete").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'completed') {
      frm.add_custom_button(__("Revisar"), () => {
        frm.call("action_review").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'reviewed') {
      frm.add_custom_button(__("Aprovar"), () => {
        frm.call("action_approve").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Bloquear (Final)"), () => {
        frm.call("action_lock").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'locked') {
      frm.add_custom_button(__("Criar Revisao"), () => {
        frm.call("action_create_revision").then(() => frm.reload_doc());
      });
    }
  },
});
