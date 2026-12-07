frappe.ui.form.on("Packet de revisao do contador D6b", {
  refresh(frm) {
    if (!frm.is_new() && frm.doc.state !== 'draft') {
      frm.add_custom_button(__("Entregar para revisao"), () => {
        frm.call("action_submit_for_review").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'entregue_revisao') {
      frm.add_custom_button(__("Aprovar"), () => {
        frm.call("action_approve").then(() => frm.reload_doc());
      });
    }
    if (!frm.is_new() && frm.doc.state !== 'entregue_revisao') {
      frm.add_custom_button(__("Devolver"), () => {
        frm.call("action_return").then(() => frm.reload_doc());
      });
    }
  },
});
