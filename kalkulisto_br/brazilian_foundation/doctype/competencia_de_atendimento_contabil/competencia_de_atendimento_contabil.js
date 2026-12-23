frappe.ui.form.on("Competencia de Atendimento Contabil", {
	setup(frm) {
		frm.set_query("solicitacao", () => ({ filters: { etapa: "Em execução" } }));
		frm.set_query("responsavel", () => ({ filters: { enabled: 1, user_type: "System User" } }));
	},
	onload(frm) {
		if (frm.is_new() && !frm.doc.competencia)
			frm.set_value("competencia", frappe.datetime.get_today().slice(0, 7));
	},
	refresh(frm) {
		if (!frm.is_new())
			frappe.db.exists("Execucao Contabil", frm.doc.name).then((exists) => {
				if (!exists) return;
				for (const key of ["estado", "arquivo_publicado", "tipo_entrega"])
					frm.set_df_property(key, "read_only", 1);
				frm.add_custom_button(__("Executar roteiro"), () => kalkulisto.office.open(frm.doc.name));
			});
		frm.add_custom_button(__("Carteira e serviços"), () => frappe.set_route("escritorio-contabil"));
	},
});
