# Mapa de conversão Odoo 19 → Frappe v16

Gerado em 2026-11-25 por `tools/odoo2frappe`.

- Modelos Odoo analisados: **60**
- DocTypes gerados: **60**
- Tabelas filhas (One2many): **14**
- Campos mapeados: **623**
- Metodos de acao portados: **64**

## Modulos

| Módulo Odoo | Módulo Frappe |
|---|---|
| br_account | Brazilian Tax and Accounting |
| br_audit_apt | Audit APT |
| br_audit_apt_analytics | Audit APT |
| br_audit_apt_report | Audit APT |
| br_audit_apt_risk | Audit APT |
| br_audit_apt_ui | Audit APT |
| br_base | Brazilian Foundation |
| br_esocial | Brazilian HR Compliance |
| br_hr_payroll | Brazilian HR Compliance |
| br_irpf | IRPF Operations |
| br_irpf_documents | IRPF Documents |
| br_irpf_mcp | IRPF Automation |
| br_irpf_project | IRPF Operations |
| br_irpf_secure_inbox | IRPF Documents |
| br_irpf_workflow | IRPF Operations |
| br_nfe | Brazilian Fiscal Documents |
| br_simples | Brazilian Tax and Accounting |
| br_simples_apuracao | Brazilian Tax and Accounting |
| br_simples_suite | Brazilian Tax and Accounting |
| br_sped | Brazilian Fiscal Compliance |
| br_suite | Brazilian Foundation |
| br_tax_engine | Brazilian Tax and Accounting |

## DocTypes

| Modelo Odoo | DocType Frappe | Modulo | Tipo | Campos | Acoes |
|---|---|---|---|---|---|
| `audit.finding` | `Achado de Auditoria` | Audit APT | documento | 14 | 3 |
| `audit.assertion` | `Assercao de Auditoria ISA 315` | Audit APT | documento | 6 | 0 |
| `audit.materiality` | `Calculo de Materialidade ISA 320` | Audit APT | documento | 13 | 1 |
| `audit.erp.connector` | `Conector ERP Externo` | Audit APT | documento | 11 | 0 |
| `audit.engagement` | `Engagement de Auditoria` | Audit APT | documento | 12 | 8 |
| `audit.evidence` | `Evidencia de Auditoria` | Audit APT | documento | 11 | 0 |
| `audit.rcm` | `Matriz de Riscos e Controles` | Audit APT | documento | 9 | 0 |
| `audit.working.paper` | `Papel de Trabalho` | Audit APT | documento | 19 | 6 |
| `audit.procedure` | `Procedimento de Auditoria` | Audit APT | documento | 14 | 3 |
| `audit.risk` | `Risco de Auditoria ISA 315` | Audit APT | documento | 9 | 3 |
| `audit.data.staging` | `Staging de Dados para Testes Substantivos` | Audit APT | documento | 8 | 0 |
| `audit.risk.procedure.template` | `Template Risco Procedimento` | Audit APT | documento | 6 | 0 |
| `br.nfe.endpoint` | `Endpoint SEFAZ por UF` | Brazilian Fiscal Documents | documento | 4 | 0 |
| `br.nfe` | `Nota Fiscal Eletronica` | Brazilian Fiscal Documents | documento | 16 | 7 |
| `br.certificado` | `Certificado Digital Brasileiro` | Brazilian Foundation | documento | 8 | 0 |
| `br.municipio` | `Municipio Brasileiro` | Brazilian Foundation | documento | 5 | 0 |
| `br.esocial.evento` | `Evento eSocial` | Brazilian HR Compliance | documento | 8 | 0 |
| `br.inss.tabela.linha` | `Linha Tabela INSS` | Brazilian HR Compliance | tabela filha | 4 | 0 |
| `br.irrf.tabela.linha` | `Linha Tabela IRRF` | Brazilian HR Compliance | tabela filha | 5 | 0 |
| `br.fgts.darf` | `Resumo FGTS e DARF` | Brazilian HR Compliance | documento | 9 | 0 |
| `br.inss.tabela` | `Tabela INSS` | Brazilian HR Compliance | documento | 3 | 0 |
| `br.irrf.tabela` | `Tabela IRRF` | Brazilian HR Compliance | documento | 4 | 0 |
| `br.simples.anexo` | `Anexo do Simples Nacional` | Brazilian Tax and Accounting | documento | 5 | 0 |
| `br.simples.das` | `Apuracao de DAS` | Brazilian Tax and Accounting | documento | 12 | 0 |
| `br.cfop` | `CFOP Brasileiro` | Brazilian Tax and Accounting | documento | 6 | 0 |
| `br.cst.cofins` | `CST COFINS` | Brazilian Tax and Accounting | documento | 5 | 0 |
| `br.cst.icms` | `CST ICMS` | Brazilian Tax and Accounting | documento | 5 | 0 |
| `br.cst.pis` | `CST PIS` | Brazilian Tax and Accounting | documento | 5 | 0 |
| `br.simples.empresa` | `Empresa no Simples Nacional` | Brazilian Tax and Accounting | documento | 7 | 0 |
| `br.simples.aliquota` | `Faixa de Aliquota do Simples` | Brazilian Tax and Accounting | documento | 5 | 0 |
| `br.lock.date.log` | `Log de Alteracao de Lock Date` | Brazilian Tax and Accounting | documento | 6 | 0 |
| `br.tax.rule` | `Regra Tributaria BR` | Brazilian Tax and Accounting | documento | 7 | 0 |
| `irpf.declaracao.insight` | `Insight LM Studio da Declaracao IRPF` | IRPF Automation | documento | 19 | 2 |
| `irpf.mcp.job` | `Job MCP do IRPF` | IRPF Automation | documento | 23 | 6 |
| `irpf.documento` | `Documento de Suporte do IRPF` | IRPF Documents | documento | 17 | 3 |
| `irpf.bem.direito` | `Bem e Direito do IRPF` | IRPF Operations | documento | 8 | 0 |
| `irpf.campaign` | `Campanha safra do IRPF` | IRPF Operations | documento | 10 | 0 |
| `irpf.checklist` | `Checklist do IRPF` | IRPF Operations | documento | 7 | 0 |
| `irpf.declaracao` | `Declaracao IRPF` | IRPF Operations | documento | 90 | 13 |
| `irpf.deducao.dependente` | `Deducao de Dependente do IRPF` | IRPF Operations | tabela filha | 7 | 0 |
| `irpf.deducao.saude` | `Deducao de Despesa Medica Saude do IRPF` | IRPF Operations | documento | 9 | 0 |
| `irpf.deducao.instrucao` | `Deducao de Instrucao Educacao do IRPF` | IRPF Operations | tabela filha | 8 | 0 |
| `irpf.deducao.pensao` | `Deducao de Pensao Alimenticia do IRPF` | IRPF Operations | tabela filha | 9 | 0 |
| `irpf.deducao.previdencia` | `Deducao de Previdencia Privada PGBL FAPI` | IRPF Operations | tabela filha | 7 | 0 |
| `irpf.divida` | `Divida e Onus Real do IRPF` | IRPF Operations | tabela filha | 10 | 0 |
| `irpf.doacao` | `Doacoes Efetuadas Incentivadas e Comuns` | IRPF Operations | tabela filha | 8 | 0 |
| `irpf.tax.rule.bracket` | `Faixa da Tabela Progressiva IRPF` | IRPF Operations | tabela filha | 7 | 0 |
| `irpf.ganho.capital` | `Ganhos de Capital e Renda Variavel Consolidado` | IRPF Operations | tabela filha | 6 | 0 |
| `irpf.declaracao.stage.history` | `Historico de tempo por estagio operacional da declaraca` | IRPF Operations | documento | 6 | 0 |
| `irpf.declaracao.import.log` | `Log de Importacao da Declaracao IRPF` | IRPF Operations | documento | 13 | 1 |
| `irpf.review.packet` | `Packet de revisao do contador D6b` | IRPF Operations | documento | 11 | 3 |
| `irpf.pagamento.informacao` | `Pagamentos Efetuados Informativos` | IRPF Operations | tabela filha | 7 | 0 |
| `irpf.document.request` | `Pedido de documento ao contribuinte` | IRPF Operations | documento | 9 | 2 |
| `irpf.pendencia` | `Pendencia operacional do IRPF` | IRPF Operations | documento | 13 | 2 |
| `irpf.tax.rule` | `Regra Anual de IRPF tabela progressiva deducoes` | IRPF Operations | documento | 11 | 1 |
| `irpf.divergence.rule` | `Regra parametrizavel de divergencia do IRPF` | IRPF Operations | documento | 11 | 0 |
| `irpf.rendimento.isento` | `Rendimento Isento Nao Tributavel` | IRPF Operations | tabela filha | 7 | 0 |
| `irpf.rendimento.exclusivo` | `Rendimento Sujeito a Tributacao Exclusiva Definitiva` | IRPF Operations | tabela filha | 7 | 0 |
| `irpf.rendimento.pj` | `Rendimento Tributavel de Fonte PJ` | IRPF Operations | documento | 10 | 0 |
| `irpf.rendimento.pf` | `Rendimentos de PF e Exterior Carne-Leao` | IRPF Operations | tabela filha | 12 | 0 |

## Mapeamento de tipos de campo

| Odoo | Frappe | Observacao |
|---|---|---|
| Char | Data |  |
| Text | Text |  |
| Html | Text Editor | sanitizado pelo Frappe |
| Integer | Int |  |
| Float | Float | `digits` -> `precision` |
| Monetary | Currency | `options = currency_id` |
| Boolean | Check |  |
| Date / Datetime | Date / Datetime |  |
| Binary | Attach | armazenado como File |
| Selection | Select | chaves preservadas |
| Many2one | Link | Mapeado para DocType interno ou referência ERPNext conforme allowlist |
| One2many | Table | modelo alvo vira `istable=1` |
| Many2many | Table MultiSelect | gera DocType de vinculo |
| related | fetch_from | quando o caminho e simples |
| compute/store | campo read-only + controller | recalculado em `validate` |
| _inherit (extensão) | Custom Field | somente para modelos padrão mapeados; revisar conflitos de conceito |
| ir.sequence | naming_series | séries para documentos do licitante |
| res.groups | Role | nomes convertidos; revisar matriz de acesso |
| ir.model.access.csv | DocPerm | por Role |
| ir.cron | scheduler_events | traduzido em hooks.py |
| ir.actions.act_window | Workspace / Shortcut |  |

## Dependencias externas

| Modelo Odoo | Doctype ERPNext/Frappe |
|---|---|
| `account.move` | `Sales Invoice` |
| `account.payment` | `Payment Entry` |
| `br.fiscal.year` | `Fiscal Year` |
| `ir.attachment` | `File` |
| `product.category` | `Item Group` |
| `product.product` | `Item` |
| `product.template` | `Item` |
| `project.project` | `Project` |
| `project.task` | `Task` |
| `res.company` | `Company` |
| `res.country` | `Country` |
| `res.country.state` | `State` |
| `res.currency` | `Currency` |
| `res.partner` | `Customer` |
| `res.users` | `User` |
| `uom.uom` | `UOM` |
