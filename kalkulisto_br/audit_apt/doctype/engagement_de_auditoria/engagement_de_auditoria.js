frappe.ui.form.on("Engagement de Auditoria", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'draft') {
      frm.add_custom_button(__("Iniciar Planejamento"), () => {
        frm.call("action_start_planning").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'planning') {
      frm.add_custom_button(__("Iniciar Execucao"), () => {
        frm.call("action_start_fieldwork").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'fieldwork') {
      frm.add_custom_button(__("Iniciar Revisao"), () => {
        frm.call("action_start_review").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'review') {
      frm.add_custom_button(__("Emitir Relatorio"), () => {
        frm.call("action_start_reporting").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'reporting') {
      frm.add_custom_button(__("Encerrar"), () => {
        frm.call("action_close").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state === 'draft') {
      frm.add_custom_button(__("Redefinir para Rascunho"), () => {
        frm.call("action_reset_draft").then(() => frm.reload_doc());
      });
    }
  },
});
