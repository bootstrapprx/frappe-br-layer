frappe.pages["escritorio-contabil"].on_page_load = function (wrapper) {
	const page = frappe.ui.make_app_page({ parent: wrapper, title: __("Escritório contábil"), single_column: true });
	const request = "Solicitacao de Servico Contabil";
	const competence = "Competencia de Atendimento Contabil";
	const api = "kalkulisto_br.office_desk.";
	const esc = (text) => frappe.utils.escape_html(String(text ?? ""));
	const date = (value) => value ? value.split("-").reverse().join("/") : "Sem prazo";
	const active = (row) => !["Suspensa", "Encerrada", "Concluída"].includes(row.etapa || row.estado);
	const root = $('<section class="kl-desk"></section>').appendTo(page.main);
	let data, sequence = 0, view = "overview", scope = "", stage = "", group = "", term = "", index = 0;
	let month = frappe.datetime.get_today().slice(0, 7);
	const size = 50;
	const selected = new Set();
	const monthLabel = () => new Intl.DateTimeFormat("pt-BR", { month: "long", year: "numeric" })
		.format(new Date(month + "-01T12:00:00"));
	const labels = { overview: "Visão geral", clients: "Clientes", services: "Serviços", mine: "Minha fila", periods: "Competências", pending: "Pendências", reviews: "Revisões", catalog: "Catálogo" };
	const late = (row) => active(row) && row.prazo && row.prazo < data.today;
	const due = (a, b) => (a.prazo || "9999").localeCompare(b.prazo || "9999");
	const title = (row) => row.tipo_servico || "Atendimento contábil";
	const status = (row) => row.etapa || row.estado;
	const badge = (text) => {
		const tone = ["Ativa", "Em execução", "Concluída"].includes(text) ? "green" :
			["Suspensa", "Encerrada"].includes(text) ? "grey" : ["Recebida", "Interessada", "Aberta"].includes(text) ? "orange" : "blue";
		return `<span class="indicator-pill ${tone}">${esc(text)}</span>`;
	};
	const icon = (name) => frappe.utils.icon(name, "sm");
	const action = (id, label) => `<button type="button" class="btn btn-default btn-sm" data-action="${id}">${label}</button>`;
	const normalize = (s) => String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

	page.set_primary_action(__("Nova solicitação"), () => kalkulisto.office.newRequest(), "add");
	page.add_inner_button(__("Atualizar"), () => load());
	page.add_menu_item(__("Lista de solicitações"), () => frappe.set_route("List", request));
	page.add_menu_item(__("Lista de competências"), () => frappe.set_route("List", competence));

	async function load() {
		const ticket = ++sequence;
		root.attr("aria-busy", "true");
		try {
			const [result, runs, catalog] = await Promise.all([
                frappe.xcall(api + "portfolio", { period: month }),
                frappe.xcall(api + "operations"), frappe.xcall(api + "get_catalog"),
            ]);
            result.runs = runs;
            result.catalog = catalog;
			if (ticket !== sequence) return;
			data = result;
			month = data.period;
			data.byId = new Map(data.services.map(s => [s.name, s]));
			selected.clear();
			draw();
		} catch (error) {
			if (ticket === sequence) root.html('<div class="kl-empty">Não foi possível carregar a carteira. Use Atualizar para tentar novamente.</div>');
		} finally {
			if (ticket === sequence) root.attr("aria-busy", "false");
		}
	}
	function draw() {
		const clients = new Set(data.services.filter(s => s.cliente).map(s => s.cliente));
		const stats = [
			["clients", "", "Clientes vinculados", clients.size, "Contratos e solicitações", "users"],
			["services", "pending", "A vincular", data.services.filter(s => !s.cliente).length, "Conferir cadastro comercial", "link"],
			["services", "live", "Em execução", data.services.filter(s => s.etapa === "Em execução").length, "Serviços ativos", "play"],
			["periods", "late", "Entregas em atraso", data.periods.filter(late).length, "Competência " + month.split("-").reverse().join("/"), "clock"],
		];
		root.html(`
			<div class="kl-stats">${stats.map(([target, filter, label, count, note, symbol]) =>
				`<button type="button" data-view="${target}" data-scope="${filter}" class="kl-stat">
					<span><i>${icon(symbol)}</i> ${label}</span><b>${count}</b><small>${esc(note)}</small></button>`).join("")}</div>
			<div class="kl-bar">
				<nav aria-label="Visão da carteira">${Object.entries(labels).map(([key, label]) =>
					`<button type="button" data-view="${key}" aria-pressed="${view === key}">${label}</button>`).join("")}</nav>
				<label>Competência <span class="kl-month">${esc(monthLabel())} ${icon("calendar")}
					<input type="month" aria-label="Competência" value="${esc(month)}"></span></label>
			</div>
			<div class="kl-box">
				<div class="kl-stages" aria-label="Filtrar por etapa"></div>
				<div class="kl-tools">
					<input type="search" class="form-control" aria-label="Buscar na carteira" placeholder="Buscar empresa ou serviço…" value="${esc(term)}">
					${[["mine","Meus itens"],["late","Em atraso"],["unassigned","Sem responsável"]].map(([key,label]) =>
						`<button type="button" class="btn btn-default btn-sm" data-filter="${key}" aria-pressed="${scope === key}">${label}</button>`).join("")}
					<button type="button" class="btn btn-xs btn-default" data-clear>Limpar filtros</button>
				</div>
				<div class="kl-context"></div><div class="kl-selected"></div><div class="kl-results"></div>
			</div>`);
		renderRows();
	}
	function operations() {
		const catalog = view === "catalog";
		const all = data.runs.filter(r => data.byId.get(r.request)?.etapa === "Em execução" && r.state !== "Concluída");
		const rows = all.filter(r => {
			if (view === "mine" && r.owner !== frappe.session.user) return false;
			if (view === "reviews" && r.state !== "Revisão") return false;
			if (view === "pending" && !["Documentos","Aguardando cliente"].includes(r.state)) return false;
			const s = data.byId.get(r.request);
			return normalize([s.empresa,s.tipo_servico,r.title,r.owner,r.state].join(" ")).includes(normalize(term));
		}).sort((a,b) => (a.due || "9999").localeCompare(b.due || "9999"));
		const box = root.find(".kl-box");
        root.find(".kl-bar label").hide();
		box.find(".kl-tools button").hide();
		box.find(".kl-stages").remove();
		const results = box.find(".kl-results");
		if (catalog) {
			const cards = data.catalog.services.filter(s=>normalize(s.title+" "+s.summary).includes(normalize(term)));
			results.html(`<div class="kl-cards">${cards.map(s=>`<article><small>${esc(data.catalog.audiences.find(a=>a.id===s.audience)?.title)} · ${s.frequencyHint==="monthly"?"Mensal":s.frequencyHint==="once"?"Pontual":"Sob demanda"}</small>
			<h4>${esc(s.title)}</h4><p>${esc(s.summary)}</p>
			<div><button class="btn btn-default btn-sm" data-item="${esc(s.code)}">Cadastro</button>
			<button class="btn btn-default btn-sm" data-model="${esc(s.template)}">Roteiro ${esc(s.template.split("-").pop())} ↗</button></div></article>`).join("")}</div>`);
			return;
		}
		if (view==="overview") {
			const inbox = data.services.filter(s => active(s) && (!s.servico || s.etapa !== "Em execução")
                && normalize([s.empresa,title(s),s.solicitante,s.etapa].join(" ")).includes(normalize(term)));
            const intake = inbox.length ? `<section><b>Entrada · ${inbox.length}</b>${inbox.map(s =>
                `<button data-request="${esc(s.name)}"><small>${esc(s.etapa)}</small><strong>${esc(s.empresa)}</strong>
                <span>${esc(title(s))}</span><small>${!s.servico ? "Classificar serviço" : !s.cliente ? "Vincular cliente" : "Conferir atendimento"} →</small></button>`
            ).join("")}</section>` : "";
            results.html(`<div class="kl-board">${intake}${["Documentos","Em andamento","Revisão","Prévia","Aguardando cliente","Entrega"].map(state=>{
				const list=rows.filter(r=>r.state===state);
				return `<section><b>${state} · ${list.length}</b>${list.map(r=> {
					const s=data.byId.get(r.request);
					return `<button data-run="${esc(r.name)}"><small>${esc(s.tipo_servico)} · ${esc(r.period)}</small><strong>${esc(s.empresa)}</strong>
					<span>${esc(r.title)}</span><progress max="${r.total}" value="${r.done}"></progress>
					<small class="${r.due < data.today?"kl-late":""}">${esc(date(r.due))} · ${esc(s.prioridade||"Normal")}</small></button>`;
				}).join("")}</section>`;
			}).join("")}</div>`);
			return;
		}
		results.html(!rows.length ? '<div class="kl-empty">Fila em dia. Nenhuma tarefa nesta seleção.</div>' :
			`<div class="kl-scroll"><table><thead><tr><th></th><th>Cliente e serviço</th><th>Etapa</th><th>Responsável</th><th>Prazo interno</th><th></th></tr></thead><tbody>
			${rows.map(r=>{const s=data.byId.get(r.request);return `<tr><td><input type="checkbox" data-task="${esc(r.name)}" aria-label="Selecionar ${esc(s.empresa)}"></td>
			<td>${esc(s.empresa)}<small>${esc(s.tipo_servico)} · ${esc(r.period)}</small></td><td>${badge(r.state)}<small>${esc(r.title)}</small></td>
			<td>${esc(r.owner||"A definir")}</td><td class="${r.due < data.today?"kl-late":""}">${date(r.due)}</td><td><button class="btn btn-default btn-sm" data-run="${esc(r.name)}">Executar</button></td></tr>`}).join("")}
			</tbody></table></div>`);
		box.find(".kl-selected").empty();
	}
	function checkedTasks() {
		const ids = new Set(root.find("[data-task]:checked").map((_,b)=>b.dataset.task).get());
		return data.runs.filter(r=>ids.has(r.name));
	}
	root.on("change","[data-task]",()=>{
		const rows = checkedTasks();
		root.find(".kl-selected").html(rows.length ? '<button class="btn btn-default btn-sm" data-batch="assign">Atribuir tarefas</button>'+
			(rows.every(r=>r.reviewNext && r.state==="Em andamento")?'<button class="btn btn-default btn-sm" data-batch="complete">Encaminhar à revisão</button>':"") : "");
	}).on("click","[data-batch]",function(){
		kalkulisto.office.action(checkedTasks().map(({name,modified})=>({name,modified})),this.dataset.batch,load);
	}).on("click","[data-item]",function(){frappe.set_route("Form","Servico do Escritorio",this.dataset.item);})
	.on("click","[data-model]",function(){frappe.set_route("Form","Roteiro Contabil",this.dataset.model);})
	.on("click","[data-request]",function(){frappe.set_route("Form",request,this.dataset.request);})
	.on("click","[data-run]",function(){kalkulisto.office.open(this.dataset.run);});

	function stages() {
		if (view === "clients") return ["Interessada", "Em negociação", "Contratada", "Em implantação", "Ativa", "Suspensa", "Encerrada"];
		return view === "services" ? Object.keys(data.transitions) : ["Aberta", "Em andamento", "Concluída"];
	}
	function pipeline() {
		const counts = new Map();
		const counted = new Set();
		for (const row of view === "periods" ? data.periods : data.services) {
			if (!matches(row, true)) continue;
			if (view === "clients" && counted.has(row.group)) continue;
			counted.add(row.group);
			const key = view === "clients" ? row.client_stage : status(row);
			counts.set(key, (counts.get(key) || 0) + 1);
		}
		const total = [...counts.values()].reduce((sum, count) => sum + count, 0);
		root.find(".kl-stages").html(stages().map(label => {
			const n = counts.get(label) || 0;
			return `<button type="button" aria-pressed="${label === stage}" data-stage="${label}">
				<span>${label}</span><b>${n}</b><i style="width:${total ? n * 100 / total : 0}%"></i>
			</button>`;
		}).join(""));
	}
	function matches(row, ignoreStage = false) {
		const parent = view === "periods" ? data.byId.get(row.solicitacao) : row;
		if (group && parent.group !== group) return false;
		if (!ignoreStage && stage && (view === "clients" ? parent.client_stage : status(row)) !== stage) return false;
		if (scope === "pending" && parent.cliente) return false;
		if (scope === "linked" && !parent.cliente) return false;
		if (scope === "live" && parent.etapa !== "Em execução") return false;
		if (scope === "late" && !late(row)) return false;
		if (scope === "mine" && row.responsavel !== frappe.session.user) return false;
		if (scope === "unassigned" && row.responsavel) return false;
		return normalize([row.name, row.responsavel, parent.empresa, parent.cliente, parent.empresa_contabil,
			parent.solicitante, parent.tipo_servico, parent.proxima_acao].join(" ")).includes(normalize(term.trim()));
	}
	function renderRows() {
        if (!["clients","services","periods"].includes(view)) return operations();
		root.find("[data-clear]").toggle(Boolean(group || scope || stage || term));
		pipeline();
		const context = group ? data.services.find(s => s.group === group)?.empresa :
			({ pending: "Solicitações sem cliente comercial", live: "Serviços em execução", linked: "Clientes vinculados" })[scope];
		root.find(".kl-context").text(context || "");
		let rows = (view === "periods" ? data.periods : data.services).filter(r => matches(r)).sort(due);
		if (view === "clients") {
			const groups = new Map();
			for (const row of rows) {
				if (!groups.has(row.group)) groups.set(row.group, []);
				groups.get(row.group).push(row);
			}
			rows = [...groups.values()];
		}
		index = Math.min(index, Math.max(0, Math.ceil(rows.length / size) - 1));
		const slice = rows.slice(index * size, (index + 1) * size);
		const client = view === "clients";
		const headers = client ? ["Cliente ou interessado", "Etapa do cliente", "Serviços", "Próxima ação", "Prazo"] :
			[view === "services" ? "Empresa e serviço" : "Empresa e entrega", "Situação", "Responsável", view === "services" ? "Próxima ação" : "Competência", "Prazo"];
		const selectAll = '<th><input type="checkbox" data-all aria-label="Selecionar página"></th>';
		root.find(".kl-results").html(rows.length ? `
			<div class="kl-scroll"><table>
				<thead><tr>${client ? "" : selectAll}${headers.map(h => `<th>${h}</th>`).join("")}<th></th></tr></thead>
				<tbody>${slice.map(client ? clientRow : serviceRow).join("")}</tbody>
			</table></div><div class="kl-footer"><span aria-live="polite">${index * size + 1}–${index * size + slice.length} de ${rows.length}</span>
			<div><button class="btn btn-default btn-sm" data-step="-1" ${!index ? "disabled" : ""}>Anterior</button>
			<button class="btn btn-default btn-sm" data-step="1" ${(index+1)*size >= rows.length ? "disabled" : ""}>Próxima</button></div></div>`
			: '<div class="kl-empty">Nenhum registro nesta seleção. Confira os filtros e a competência.</div>');
		selectionBar();
	}
	function deadline(row) {
		return `<td class="${late(row) ? "kl-late" : ""}">${late(row) ? "Em atraso · " : ""}${esc(date(row.prazo))}</td>`;
	}
	function clientRow(rows) {
		const row = rows.find(active) || rows[0];
		const go = `data-group="${esc(row.group)}"`;
		return `<tr><td><button class="kl-link" ${go}>${esc(row.empresa)}</button>
			<small>${esc(row.cliente ? (row.cliente !== row.empresa ? row.cliente : row.empresa_contabil || title(row)) : "A vincular · " + row.solicitante)}</small></td><td>${badge(row.client_stage)}</td>
			<td>${rows.filter(s => s.etapa === "Em execução").length} de ${rows.length} em execução</td>
			<td>${esc(row.proxima_acao || title(row))}</td>${deadline(row)}
			<td><button class="btn btn-default btn-sm" ${go}>Ver serviços</button></td></tr>`;
	}
	function serviceRow(row) {
		const service = view === "services" ? row : data.byId.get(row.solicitacao);
        const run = data.runs.find(r => view === "services" ? r.request === row.name && r.state !== "Concluída" : r.name === row.name);
		return `<tr><td><input type="checkbox" data-record="${esc(row.name)}" aria-label="Selecionar ${esc(row.empresa)}"></td>
			<td><button class="kl-link" data-open="${esc(row.name)}">${esc(row.empresa)}</button>
			<small>${esc(view === "services" ? title(service) : row.tipo_entrega + " · " + title(service))}</small></td>
			<td>${badge(status(row))}</td><td>${esc(row.responsavel || "A definir")}</td>
			<td>${esc(view === "services" ? row.proxima_acao || row.periodicidade : row.competencia)}</td>
			${deadline(row)}<td>${run ? `<button class="btn btn-default btn-sm" data-run="${esc(run.name)}">Executar</button>` : ""} <button class="btn btn-default btn-sm" data-open="${esc(row.name)}">Abrir</button></td></tr>`;
	}
	function selectionBar() {
		const total = root.find("[data-record]").length;
		root.find("[data-all]").prop("checked", selected.size === total).prop("indeterminate", selected.size > 0 && selected.size < total);
		root.find(".kl-selected").html(selected.size ? `
			<strong>${selected.size} na seleção</strong>
			${action("assign", "Atribuir")}${action("deadline", "Definir prazo")}${action("stage", "Alterar etapa")}
            ${view === "services" ? action("priority","Prioridade") : ""}
            ${view === "services" && data.services.every(s=>!selected.has(s.name)||s.item_proposta) ? action("activate","Ativar plano") : ""}
			${view === "services" && data.services.every(s => !selected.has(s.name) || !s.cliente) ? action("link", "Vincular cliente") : ""}
			${view === "services" && data.services.every(s => !selected.has(s.name) || (s.etapa === "Em execução" && (!s.servico || s.periodicidade === "Mensal"))) ? action("open_period", "Abrir competência") : ""}` : "");
	}
	function edit(actionId) {
		const kind = view;
		const batch = data[view].filter(row => selected.has(row.name));
		const rows = batch.map(({name, modified}) => ({name, modified}));
		const options = kind === "services" ? stages().filter(next => batch.every(r => data.transitions[r.etapa].includes(next))) : stages();
		if (actionId === "stage" && !options.length) return frappe.msgprint(__("Selecione serviços com uma próxima etapa em comum."));
		const fields = {
            priority: {fieldtype:"Select",label:"Prioridade",options:"Normal\nAlta\nUrgente"},
            activate: {fieldtype:"Select",label:"Confirmar ativação dos serviços conferidos",options:"\nAtivar"},
			link: { fieldtype: "Link", options: "Customer", label: "Vincular os serviços selecionados a este cliente",
				description: "Confira cada solicitação antes de confirmar o vínculo.", get_query: () => ({filters: {disabled: 0}}) },
			assign: { fieldtype: "Link", options: "User", label: "Responsável", default: frappe.session.user,
				get_query: () => ({ filters: { enabled: 1, user_type: "System User" } }) },
			deadline: { fieldtype: "Date", label: "Novo prazo" },
			stage: { fieldtype: "Select", label: "Nova etapa", options: ["", ...options].join("\n") },
			open_period: { fieldtype: "Data", label: "Competência (AAAA-MM)", default: month },
		};
		const dialog = new frappe.ui.Dialog({
			title: `Atualizar seleção (${rows.length})`,
			fields: [{ ...fields[actionId], fieldname: "value", reqd: 1 },
				...(actionId === "stage" && kind === "services" ? [{fieldname: "reason", fieldtype: "Small Text", label: "Motivo",
					depends_on: "eval:['Suspensa','Encerrada'].includes(doc.value)", mandatory_depends_on: "eval:['Suspensa','Encerrada'].includes(doc.value)"}] : []),
				{fieldtype: "HTML", options: "<small>" + batch.map(r => esc(r.empresa + " · " + (r.tipo_servico || r.tipo_entrega || r.name))).join("<br>") + "</small>"}],
			primary_action_label: __("Confirmar"),
			primary_action: async (values) => {
				dialog.disable_primary_action();
				try {
					const result = await frappe.xcall(api + "update_rows", { rows, kind, action: actionId, ...values });
					dialog.hide();
					frappe.show_alert({message: `${result.changed} registro(s) atualizado(s). ${result.existing ? result.existing + " já existente(s)." : ""}`, indicator: "green"});
					if (actionId === "open_period") { month = values.value; reset("periods"); }
					await load();
				} finally { dialog.enable_primary_action(); }
			},
		});
		dialog.show();
	}
	function reset(next, filter = "", key = "") {
		view = next; scope = filter; group = key; stage = term = ""; index = 0; selected.clear();
	}
	root.on("click", "input[type=month]", function () {
		if (this.showPicker) this.showPicker();
	}).on("click", "[data-view]", function () {
		reset(this.dataset.view, this.dataset.scope || (this.classList.contains("kl-stat") ? "linked" : "")); draw();
	}).on("click", "[data-group]", function () {
		reset("services", "", this.dataset.group); draw();
	}).on("click", "[data-open]", function () {
		frappe.set_route("Form", view === "services" ? request : competence, this.dataset.open);
	}).on("click", "[data-filter]", function () {
		scope = scope === this.dataset.filter ? "" : this.dataset.filter; index = 0; selected.clear(); draw();
	}).on("click", "[data-clear]", () => { reset(view); draw(); })
	.on("input", "input[type=search]", function () { term = this.value; index = 0; selected.clear(); renderRows(); })
	.on("change", "input[type=month]", function () { if (/^\d{4}-\d{2}$/.test(this.value)) { month = this.value; index = 0; load(); } })
	.on("click", "[data-stage]", function () { stage = stage === this.dataset.stage ? "" : this.dataset.stage; index = 0; selected.clear(); draw(); })
	.on("change", "[data-all]", function () {
		selected.clear();
		const boxes = root.find("[data-record]").prop("checked", this.checked);
		if (this.checked) boxes.each((_, box) => selected.add(box.dataset.record));
		selectionBar();
	}).on("change", "[data-record]", function () {
		if (this.checked) selected.add(this.dataset.record); else selected.delete(this.dataset.record);
		selectionBar();
	}).on("click", "[data-action]", function () { edit(this.dataset.action); })
	.on("click", "[data-step]", function () { index += Number(this.dataset.step); selected.clear(); renderRows(); });
	wrapper.loadOffice = load;
	frappe.ui.klRefresh = load;
};
frappe.pages["escritorio-contabil"].on_page_show = wrapper => wrapper.loadOffice();
