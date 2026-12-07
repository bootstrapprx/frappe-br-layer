frappe.ui.form.on("Risco de Auditoria ISA 315", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'identified') {
      frm.add_custom_button(__("Avaliar + Auto-vincular Procedimentos"), () => {
        frm.call("action_assess").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'assessed') {
      frm.add_custom_button(__("Mitigar"), () => {
        frm.call("action_mitigate").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state === 'residual') {
      frm.add_custom_button(__("Risco Residual"), () => {
        frm.call("action_residual").then(() => frm.reload_doc());
      });
    }
  },
});
