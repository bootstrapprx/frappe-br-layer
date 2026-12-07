frappe.ui.form.on("Achado de Auditoria", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'draft') {
      frm.add_custom_button(__("Confirmar"), () => {
        frm.call("action_confirm").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'confirmed') {
      frm.add_custom_button(__("Management Letter"), () => {
        frm.call("action_to_management_letter").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state === 'resolved') {
      frm.add_custom_button(__("Resolver"), () => {
        frm.call("action_resolve").then(() => frm.reload_doc());
      });
    }
  },
});
