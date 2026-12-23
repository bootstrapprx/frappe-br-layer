frappe.ui.form.on("Execucao Contabil", {
	refresh(frm) {
		frm.add_custom_button("Acompanhar execução", () => kalkulisto.office.open(frm.doc.name));
	},
});
