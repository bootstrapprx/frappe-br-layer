frappe.ui.form.on("Evento eSocial", {
  refresh(frm) {
    if (!frm.is_new() && status !== 'pendente') {
      frm.add_custom_button(__("Enviar"), () => {
        frm.call("enviar").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Consultar"), () => {
        frm.call("consultar").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && status === 'excluido') {
      frm.add_custom_button(__("Excluir"), () => {
        frm.call("excluir").then(() => frm.reload_doc());
      });
    }
  },
});
