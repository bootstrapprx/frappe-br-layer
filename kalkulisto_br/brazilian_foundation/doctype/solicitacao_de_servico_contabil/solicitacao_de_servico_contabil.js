frappe.ui.form.on("Solicitacao de Servico Contabil", {
	setup(frm) {
		frm.set_query("responsavel", () => ({ filters: { enabled: 1, user_type: "System User" } }));
		frm.set_query("cliente", () => ({ filters: { disabled: 0 } }));
		frm.set_query("pj_constituida", () => ({ filters: { disabled: 0, customer_type: "Company" } }));
		frm.set_query("servico", () => ({ filters: { ativo: 1 } }));
	},
	async servico(frm) {
		if (frm.doc.roteiro) return;
		await frm.set_value("respostas", "{}");
		frm.set_df_property("periodicidade", "read_only", !!frm.doc.servico);
		if (frm.doc.servico) {
			const code = frm.doc.servico;
			const r = await frappe.db.get_value("Servico do Escritorio", code, "frequencia");
			if (frm.doc.servico === code) await frm.set_value("periodicidade", r.message.frequencia);
		}
		await kalkulisto.office.triage(frm);
	},
	refresh(frm) {
		frm.add_custom_button(__("Carteira e serviços"), () => frappe.set_route("escritorio-contabil"));
		frm.set_df_property("servico", "read_only", !!frm.doc.roteiro);
		frm.set_df_property("periodicidade", "read_only", !!frm.doc.servico);
		if (frm.doc.servico) kalkulisto.office.triage(frm);
		if (frm.is_new()) {
			frm.add_custom_button(__("Atendimento guiado"), () =>
				kalkulisto.office.newRequest({
					empresa: frm.doc.empresa || "",
					solicitante: frm.doc.solicitante || "",
					email: frm.doc.email || "",
					cliente: frm.doc.cliente || "",
					empresa_contabil: frm.doc.empresa_contabil || "",
				})
			);
			return;
		}
		if (location.hostname.endsWith(".localhost") && frm.doc.portal_pedido && frappe.user.has_role("Kalkulisto Contador")) {
			frm.add_custom_button(__("Conferir simulação"), async () => {
				const r = await frappe.xcall("kalkulisto_br.office_desk.pilot_review", { request: frm.doc.name });
				const money = (n) => (n / 100).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
				frappe.msgprint({
					title: __("Conciliação do atendimento"),
					message: [
						"Reservado " + money(r.reserved), "Consumido " + money(r.consumed),
						"Apropriado " + money(r.recognized), "A devolver " + money(r.refund),
						r.requested ? "Devolução solicitada" : "",
						"Marcos pendentes " + frappe.utils.escape_html(r.pending.join(", ")),
					].filter(Boolean).join("<br>"),
				});
			});
		}
		if (frm.doc.roteiro) {
			frm.add_custom_button(__("Execuções"), async () => {
				const rows = await frappe.xcall("kalkulisto_br.office_desk.operations", { request: frm.doc.name });
				if (!rows.length) return frappe.msgprint("A execução começa após a ativação ou abertura da competência.");
				if (rows.length === 1) return kalkulisto.office.open(rows[0].name);
				frappe.prompt(
					{
						fieldname: "run",
						fieldtype: "Select",
						label: "Execução",
						options: rows.map((r) => r.name).join("\n"),
					},
					(v) => kalkulisto.office.open(v.run)
				);
			});
		}
		if (frm.doc.periodicidade === "Mensal")
			frm.add_custom_button(__("Competências"), () => {
				frappe.route_options = { solicitacao: frm.doc.name };
				frappe.set_route("List", "Competencia de Atendimento Contabil");
			});
		if (!frm.doc.cliente && frm.doc.etapa !== "Encerrada") {
			frm.dashboard.set_headline_alert(
				__("Confira o cliente comercial antes de iniciar o atendimento."),
				"orange"
			);
		}
	},
});
