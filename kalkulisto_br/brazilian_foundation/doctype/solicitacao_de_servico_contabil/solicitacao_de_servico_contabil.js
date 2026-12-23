frappe.ui.form.on("Solicitacao de Servico Contabil", {
	setup(frm) {
		frm.set_query("responsavel", () => ({ filters: { enabled: 1, user_type: "System User" } }));
		frm.set_query("cliente", () => ({ filters: { disabled: 0 } }));
	},
	refresh(frm) {
		frm.add_custom_button(__("Carteira e serviços"), () => frappe.set_route("escritorio-contabil"));
		if (frm.is_new()) return;
		frm.add_custom_button(__("Competências"), () => {
			frappe.route_options = { solicitacao: frm.doc.name };
			frappe.set_route("List", "Competencia de Atendimento Contabil");
		});
		if (!frm.doc.cliente && frm.doc.etapa !== "Encerrada") {
			frm.dashboard.set_headline_alert(__("Confira o cliente comercial antes de iniciar o atendimento."), "orange");
		}
	},
});
