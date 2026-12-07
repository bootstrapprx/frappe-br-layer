frappe.ui.form.on("Regra Anual de IRPF tabela progressiva deducoes", {
  refresh(frm) {
    if (!frm.is_new()) {
      frm.add_custom_button(__("Recalcular Declaracoes Afetadas"), () => {
        frm.call("action_recompute_affected_declarations").then(() => frm.reload_doc());
      });
    }
  },
});
