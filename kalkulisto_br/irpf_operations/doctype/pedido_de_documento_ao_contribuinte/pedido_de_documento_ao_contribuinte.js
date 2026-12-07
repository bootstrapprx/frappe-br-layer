frappe.ui.form.on("Pedido de documento ao contribuinte", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'rascunho') {
      frm.add_custom_button(__("Marcar enviado"), () => {
        frm.call("action_mark_sent").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Marcar recebido"), () => {
        frm.call("action_mark_received").then(() => frm.reload_doc());
      });
    }
  },
});
