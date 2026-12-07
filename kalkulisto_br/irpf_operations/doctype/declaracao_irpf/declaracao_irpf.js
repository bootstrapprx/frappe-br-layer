frappe.ui.form.on("Declaracao IRPF", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'rascunho') {
      frm.add_custom_button(__("Iniciar Revisao"), () => {
        frm.call("action_iniciar_revisao").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'em_revisao') {
      frm.add_custom_button(__("Marcar como Pronta"), () => {
        frm.call("action_marcar_pronta").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'pronta') {
      frm.add_custom_button(__("Registrar Entrega"), () => {
        frm.call("action_registrar_entrega").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state === 'rascunho') {
      frm.add_custom_button(__("Voltar a Rascunho"), () => {
        frm.call("action_voltar_rascunho").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Recalcular"), () => {
        frm.call("action_recalcular").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new()) {
      frm.add_custom_button(__("Aplicar Recomendado"), () => {
        frm.call("action_aplicar_modelo_recomendado").then(() => frm.reload_doc());
      });
    }
  },
});
