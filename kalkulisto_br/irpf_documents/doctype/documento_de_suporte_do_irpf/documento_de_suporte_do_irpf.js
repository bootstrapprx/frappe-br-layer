frappe.ui.form.on("Documento de Suporte do IRPF", {
  refresh(frm) {
    if (!frm.is_new()) {
      frm.add_custom_button(__("Baixar Arquivo"), () => {
        frm.call("action_download").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Promover ao Knowledge"), () => {
        frm.call("action_promote_to_knowledge").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && not knowledge_page_id) {
      frm.add_custom_button(__("Abrir Pagina Knowledge"), () => {
        frm.call("action_open_knowledge_page").then(() => frm.reload_doc());
      });
    }
  },
});
