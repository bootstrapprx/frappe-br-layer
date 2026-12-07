frappe.ui.form.on("Pendencia operacional do IRPF", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state in ('resolvida','descartada')) {
      frm.add_custom_button(__("Marcar resolvida"), () => {
        frm.call("action_resolve").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state in ('resolvida','descartada')) {
      frm.add_custom_button(__("Descartar"), () => {
        frm.call("action_discard").then(() => frm.reload_doc());
      });
    }
  },
});
