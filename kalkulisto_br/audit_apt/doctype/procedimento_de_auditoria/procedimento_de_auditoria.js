frappe.ui.form.on("Procedimento de Auditoria", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'planned') {
      frm.add_custom_button(__("Iniciar Execucao"), () => {
        frm.call("action_start").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'in_progress') {
      frm.add_custom_button(__("Concluir"), () => {
        frm.call("action_complete").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state === 'not_applicable') {
      frm.add_custom_button(__("N/A"), () => {
        frm.call("action_na").then(() => frm.reload_doc());
      });
    }
  },
});
