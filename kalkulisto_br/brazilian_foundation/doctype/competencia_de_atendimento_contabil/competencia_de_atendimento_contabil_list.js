frappe.listview_settings["Competencia de Atendimento Contabil"] = {
	add_fields: ["estado", "responsavel", "prazo"],
	onload(list) {
		list.page.add_inner_button(__("Carteira e serviços"), () => frappe.set_route("escritorio-contabil"));
	},
	get_indicator(doc) {
		const stage = doc.estado;
		const colors = {
			"Recebida": "orange", "Em negociação": "yellow", "Contratada": "blue", "Em implantação": "purple",
			"Em execução": "green", "Suspensa": "red", "Encerrada": "grey",
			"Aberta": "orange", "Em andamento": "blue", "Concluída": "green",
		};
		if (stage) return [stage, colors[stage], "estado,=," + stage];
	},
};
