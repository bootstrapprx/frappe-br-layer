if (!frappe.kalkulisto_office_links) {
	frappe.kalkulisto_office_links = true;
	for (const doctype of ["Customer", "Company"]) {
		frappe.ui.form.on(doctype, {
			refresh(frm) {
				if (frm.is_new() || !frappe.user.has_role(["Kalkulisto Contador", "System Manager"])) return;
				const request = "Solicitacao de Servico Contabil";
				const isCustomer = frm.doctype === "Customer";
				const link = isCustomer ? "cliente" : "empresa_contabil";
				frm.add_custom_button(__("Ver serviços"), () => {
					frappe.route_options = { [link]: frm.doc.name };
					frappe.set_route("List", request);
				}, __("Escritório contábil"));
				frm.add_custom_button(__("Nova solicitação"), () => {
					kalkulisto.office.newRequest({
						[link]: frm.doc.name,
						empresa: isCustomer ? frm.doc.customer_name : frm.doc.company_name,
					});
				}, __("Escritório contábil"));
			},
		});
	}
}
