frappe.ui.form.on("Roteiro Contabil", {
	refresh(frm) {
		if (frm.doc.docstatus !== 1 || !frappe.model.can_create(frm.doctype)) return;
		frm.add_custom_button(__("Nova versão"), () => {
			const draft = frappe.model.copy_doc(frm.doc);
			draft.versao = frm.doc.versao + 1;
			draft.docstatus = 0;
			frappe.set_route("Form", draft.doctype, draft.name);
		});
	},
});
