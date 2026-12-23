frappe.provide("kalkulisto.office");
(() => {
	const office = kalkulisto.office;
	const esc = (s) => frappe.utils.escape_html(String(s ?? ""));
	const request = "Solicitacao de Servico Contabil";
	const execution = "Execucao Contabil";
	const catalog = () => frappe.xcall("kalkulisto_br.office_desk.get_catalog");
	const api = "kalkulisto_br.office_workflow.change";
	const button = (action, text) =>
		'<button type="button" class="btn btn-default btn-sm" data-do="' + action + '">' + text + "</button>";
	const field = (fieldname, label, fieldtype = "Data", options, reqd = 1) => ({
		fieldname,
		label,
		fieldtype,
		options,
		reqd,
	});
	const pdf = {
		fieldtype: "HTML",
		fieldname: "pdf",
		options: '<label>PDF privado · até 2 MiB <input type="file" accept="application/pdf"></label>',
	};

	function triage(item, answers, disabled = false) {
		return item.questions
			.map((q) => {
				const label = esc(q.label) + (q.required ? " *" : "");
				const attr = ' class="form-control" data-q="' + esc(q.id) + '" ' + (disabled ? "disabled" : "");
				const v = answers[q.id] ?? "";
				const opts =
					q.type === "boolean"
						? [
								{ value: "true", label: "Sim" },
								{ value: "false", label: "Não" },
						  ]
						: q.options;
				const input = opts
					? "<select" +
					  attr +
					  '><option value="">Selecione</option>' +
					  opts
							.map(
								(o) =>
									'<option value="' +
									esc(o.value) +
									'" ' +
									(String(v) === o.value ? "selected" : "") +
									">" +
									esc(o.label) +
									"</option>"
							)
							.join("") +
					  "</select>"
					: q.type === "textarea"
					? '<textarea rows="2"' + attr + ">" + esc(v) + "</textarea>"
					: '<input type="' + (q.type === "number" ? "number" : "text") + '" value="' + esc(v) + '"' + attr + ">";
				return '<label class="mb-3 w-100">' + label + input + "</label>";
			})
			.join("");
	}
	function answer(item, node, values) {
		const key = node.dataset.q,
			q = item.questions.find((o) => o.id === key);
		if (!node.value.trim()) delete values[key];
		else
			values[key] =
				q.type === "boolean" ? node.value === "true" : q.type === "number" ? Number(node.value) : node.value;
	}
	office.triage = async (frm) => {
		const block = frm.fields_dict.triagem.$wrapper.empty();
		if (!frm.doc.servico) return;
		const item = await frappe.xcall("kalkulisto_br.office_desk.triage", {
			service: frm.doc.servico,
			request: frm.is_new() ? "" : frm.doc.name,
		});
		if (frm.doc.servico !== item.code) return;
		const answers = JSON.parse(frm.doc.respostas || "{}");
		block
			.html(triage(item, answers))
			.off(".kl")
			.on("change.kl", "[data-q]", function () {
				answer(item, this, answers);
				frm.set_value("respostas", JSON.stringify(answers));
			});
	};
	office.newRequest = async (preset = {}) => {
		const { services, audiences } = await catalog();
		const form = { responsavel: frappe.session.user, ...preset };
		let item,
			step = 0,
			answers = {},
			term = "",
			audience = "";
		const labels = ["Cadastro", "Serviço", "Triagem", "Equipe", "Conferência"];
		const d = new frappe.ui.Dialog({
			title: __("Novo atendimento"),
			size: "large",
			fields: [
				{ fieldname: "progress", fieldtype: "HTML" },
				field(
					"perfil",
					"Quem vamos atender?",
					"Select",
					["Interessado", "Pessoa física", "Empresa", "Empreendedor em constituição"].join("\n")
				),
				field("empresa", "Nome da pessoa ou empresa"),
				field("solicitante", "Solicitante"),
				field("email", "E-mail", "Data", "Email"),
				field("cliente", "Cliente comercial já cadastrado", "Link", "Customer", 0),
				{ fieldname: "panel", fieldtype: "HTML" },
				field("responsavel", "Responsável", "Link", "User"),
				field("prazo", "Prazo interno", "Date", null, 0),
				field("exercicio", "Exercício do IRPF", "Int", null, 0),
				field("descricao", "Observações", "Small Text", null, 0),
			],
			primary_action_label: __("Continuar"),
			primary_action: async () => {
				const keys =
					step === 0
						? ["empresa", "solicitante", "email", "cliente"]
						: step === 3
						? ["responsavel", "prazo", "descricao", "exercicio"]
						: [];
				for (const k of keys) {
					form[k] = d.get_value(k);
					if (d.fields_dict[k].df.reqd && !form[k])
						return frappe.msgprint("Preencha " + d.fields_dict[k].df.label + ".");
				}
				if (step === 0) {
					const nextAudience =
						{ "Pessoa física": "pf", Empresa: "pj", "Empreendedor em constituição": "empreendedor" }[
							d.get_value("perfil")
						] || "";
					if (audience !== nextAudience) {
						audience = nextAudience;
						item = null;
						answers = {};
						term = "";
					}
				}
				if (step === 1 && !item) return frappe.msgprint("Escolha o serviço.");
				if (step === 2 && item.questions.some((q) => q.required && answers[q.id] === undefined))
					return frappe.msgprint("Complete as respostas obrigatórias.");
				if (step < 4) {
					step++;
					render();
					return;
				}
				d.disable_primary_action();
				try {
					const doc = await frappe.xcall("frappe.client.insert", {
						doc: {
							...form,
							doctype: request,
							servico: item.code,
							respostas: JSON.stringify(answers),
							periodicidade: item.frequencyHint === "monthly" ? "Mensal" : "Pontual",
						},
					});
					d.hide();
					frappe.set_route("Form", request, doc.name);
				} finally {
					d.enable_primary_action();
				}
			},
		});
		const panel = d.fields_dict.panel.$wrapper;
		function list() {
			panel.find(".kl-options").html(
				services
					.filter(
						(s) =>
							(!audience || s.audience === audience) &&
							(s.title + " " + s.summary).toLowerCase().includes(term.toLowerCase())
					)
					.map(
						(s) =>
							`<button type="button" class="btn btn-${
								item?.code === s.code ? "primary" : "default"
							} text-left p-3" style="height:auto;white-space:normal" data-service="${esc(s.code)}"><strong>${esc(
								s.title
							)}</strong><br><small>${esc(s.summary)}</small></button>`
					)
					.join("") || "Nenhum serviço encontrado."
			);
		}
		function render() {
			d.fields_dict.progress.$wrapper.html(
				'<div class="d-flex flex-wrap mb-3" style="gap:8px">' +
					labels
						.map((s, i) => `<span class="indicator-pill ${i === step ? "green" : "grey"}">${i + 1} · ${s}</span>`)
						.join("") +
					"</div>"
			);
			for (const k of ["perfil", "empresa", "solicitante", "email", "cliente"])
				d.set_df_property(k, "hidden", step !== 0);
			for (const k of ["responsavel", "prazo", "descricao", "exercicio"])
				d.set_df_property(k, "hidden", step !== 3 || (k === "exercicio" && item?.code !== "pf-irpf"));
			d.set_btn_label(d.get_primary_btn(), step === 4 ? "Abrir atendimento" : "Continuar");
			d.set_secondary_action_label("Voltar");
			d.set_secondary_action(() => {
				if (step > 0) {
					step--;
					render();
				}
			});
			d.get_secondary_btn().toggle(step > 0);
			panel.empty();
			if (step === 1) {
				panel.html(
					'<input class="form-control mb-2" placeholder="Buscar serviço" type="search"><select class="form-control mb-3"><option value="">Todos os públicos</option>' +
						audiences.map((a) => `<option value="${esc(a.id)}">${esc(a.title)}</option>`).join("") +
						'</select><div class="kl-options" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,240px),1fr));gap:8px"></div>'
				);
				panel
					.find("input")
					.val(term)
					.on("input", function () {
						term = this.value;
						list();
					});
				panel
					.find("select")
					.val(audience)
					.on("change", function () {
						audience = this.value;
						list();
					});
				list();
			}
			if (step === 2) panel.html("<h4>" + esc(item.title) + "</h4>" + triage(item, answers));
			if (step === 4)
				panel.html(`<h4>${esc(item.title)}</h4><p>${esc(form.empresa)} · ${esc(form.email)}</p>
				<p>${esc(form.responsavel)} · ${esc(form.prazo || "Prazo a definir")}</p>${triage(item, answers, true)}`);
		}
		panel
			.on("click", "[data-service]", function () {
				if (item?.code !== this.dataset.service) answers = {};
				item = services.find((s) => s.code === this.dataset.service);
				list();
			})
			.on("input change", "[data-q]", function () {
				answer(item, this, answers);
			});
		d.show();
		for (const key of Object.keys(form)) if (d.fields_dict[key]) d.set_value(key, form[key]);
		render();
	};

	office.action = (rows, action, done, value = "", kind = "") => {
		const fields = [];
		const labels = {
			receive: "Receber PDF",
			accept: "Aceitar documento",
			return: "Devolver documento",
			complete: "Concluir etapa",
			preview: "Enviar prévia",
			external: "Registrar aprovação externa",
			schedule: "Confirmar vencimento",
			assign: "Atribuir tarefa",
			revise: "Reabrir revisão",
		};
		if (action === "assign") fields.push(field("value", "Responsável", "Link", "User"));
		if (action === "schedule") fields.push(field("value", "Vencimento oficial confirmado", "Date"));
		if (["receive", "preview", "external"].includes(action) || kind === "Entrega") fields.push(pdf);
		if (["return", "external", "complete", "revise"].includes(action))
			fields.push(
				field("note", action === "return" ? "Orientação ao cliente" : "Evidência ou parecer", "Small Text")
			);
		if (kind === "Revisão")
			fields.push(
				field("value", "Justificativa em caso de autorrevisão", "Small Text", null, 0),
				field("extra", "Solicitar prévia ao cliente", "Check", null, 0)
			);
		if (!fields.length) fields.push({ fieldtype: "HTML", options: "Confirma a conferência do documento?" });
		const d = new frappe.ui.Dialog({
			title: labels[action],
			fields,
			primary_action_label: "Confirmar",
			primary_action: async (values) => {
				d.disable_primary_action();
				try {
					let content = "";
					if (d.fields_dict.pdf) {
						const file = d.fields_dict.pdf.$wrapper.find("input")[0].files[0];
						if (!file || file.size > 2097152) return frappe.msgprint("Selecione um PDF de até 2 MiB.");
						content = await new Promise((resolve, reject) => {
							const r = new FileReader();
							r.onload = () => resolve(r.result.split(",")[1]);
							r.onerror = reject;
							r.readAsDataURL(file);
						});
					}
					await frappe.xcall(api, {
						rows,
						action,
						value: values.value || value,
						note: values.note || "",
						request_preview: values.extra || 0,
						content,
					});
					d.hide();
					await done();
				} finally {
					d.enable_primary_action();
				}
			},
		});
		d.show();
	};
	office.open = async (name) => {
		const run = await frappe.db.get_doc(execution, name);
		const task = run.tarefas.find((t) => !t.conclusao);
		const service = (await frappe.db.get_value(request, run.solicitacao, ["etapa", "tipo_servico", "empresa"]))
			.message;
		const can = task && service.etapa === "Em execução";
		const d = new frappe.ui.Dialog({
			title: esc(service.tipo_servico) + " · " + esc(service.empresa),
			size: "large",
			fields: [{ fieldname: "panel", fieldtype: "HTML" }],
		});
		const panel = d.fields_dict.panel.$wrapper;
		const link = (url) =>
			url?.startsWith("/private/files/")
				? `<a target="_blank" rel="noopener" href="${esc(url)}">Abrir PDF ↗</a>`
				: "";
		panel.html(`<div class="mb-3">${esc(run.referencia)} · <span class="indicator-pill green">${esc(
			run.estado
		)}</span> · ${run.tarefas.filter((t) => t.conclusao).length}/${run.tarefas.length} etapas</div>
			${run.tarefas
				.map(
					(t) => `<div class="py-2 border-bottom"><b>${t.conclusao ? "✓" : t === task ? "●" : "○"} ${esc(
						t.titulo
					)}</b>
			<small>${esc(t.autor || t.responsavel || "")} ${esc(t.prazo || "")}</small>
			${t === task ? "<p>" + esc(t.instrucao) + "</p>" : ""}</div>`
				)
				.join("")}
			<h5 class="mt-4">Documentos</h5>${run.exigencias
				.map(
					(e) => `<div class="py-2" data-doc="${esc(e.name)}">${esc(e.titulo)} · ${esc(e.estado)} ${link(
						e.arquivo
					)}
			${
				!can || e.estado === "Aceito"
					? ""
					: e.estado === "Recebido"
					? button("accept", "Aceitar") + " " + button("return", "Devolver")
					: button("receive", "Receber PDF")
			}</div>`
				)
				.join("")}
			<div class="my-3">${link(run.entrega || run.previa)} ${esc(run.vencimento || "")}</div>
			<div class="d-flex flex-wrap mb-4" style="gap:6px">${
				can
					? button("assign", "Atribuir") +
					  button("schedule", "Vencimento") +
					  (["Revisão", "Em andamento", "Entrega"].includes(run.estado)
							? button("complete", run.estado === "Entrega" ? "Publicar entrega" : "Concluir etapa")
							: "") +
					  (task.tipo === "Prévia" ? button("preview", "Enviar prévia") : "") +
					  (run.estado === "Aguardando cliente" ? button("external", "Aceite externo") : "") +
					  (run.aprovada ? button("revise", "Reabrir revisão") : "")
					: ""
			}${button("record", "Ficha completa")}</div>
			<details><summary>Histórico de decisões</summary>${[...(run.historico || [])]
				.reverse()
				.map(
					(h) => `<p>${esc(h.acao)} · ${esc(h.autor)} · ${esc(h.data)}<br>${esc(h.detalhe)} ${link(h.arquivo)}</p>`
				)
				.join("")}</details>`);
		panel.on("click", "[data-do]", function () {
			const action = this.dataset.do;
			if (action === "record") {
				d.hide();
				frappe.set_route("Form", execution, name);
				return;
			}
			office.action(
				[{ name, modified: run.modified }],
				action,
				async () => {
					d.hide();
					await office.open(name);
					frappe.ui.klRefresh?.();
				},
				$(this).closest("[data-doc]").attr("data-doc"),
				action === "complete" ? task.tipo : ""
			);
		});
		d.show();
	};
})();
