# Cobertura estrutural e paridade — Kalkulisto BR

Gerado em 2026-11-25.

## O que foi convertido automaticamente

- 60 modelos Odoo foram analisados; 60 DocTypes e 14 tabelas filhas foram gerados estruturalmente.
- Campos e metadados gerados são scaffolding; ações, compute e constraints do Odoo podem estar representados por stubs e exigem implementação/validação manual.
- ERPNext é a fonte de verdade para contabilidade e documentos comerciais padrão quando o conceito e o alvo forem compatíveis; não se deve criar livros/fluxos paralelos.

## O que exige revisão manual

1. Métodos e ações são andaimes até port manual; não trate contagens como paridade funcional.
2. Integrações com Odoo Enterprise/OCA/serviços externos não passam automaticamente a existir no Frappe.
3. Regras fiscais brasileiras precisam de validação jurídica/técnica por período e jurisdição; nunca presumir conformidade.
4. Permissões, isolamento multiempresa, documentos, exportações e APIs precisam de revisão e testes próprios.
5. Use doctypes contábeis, vendas, compras, estoque e pagamentos ERPNext como fonte de verdade; integre áreas especializadas por campos/serviços sem duplicar o ledger.

## Campos nao convertidos

| DocType | Campos ignorados |
|---|---|
| `Achado de Auditoria` | severity (Selection) |
| `Campanha safra do IRPF` | declaracao_ids (One2many) |
| `Declaracao IRPF` | rendimento_pj_ids (One2many), deducao_saude_ids (One2many), bem_ids (One2many), checklist_ids (One2many), resultado_modelo_recomendado_tipo (Selection), resultado_efetivo_tipo (Selection) |
| `Documento de Suporte do IRPF` | knowledge_page_id (Many2one) |
| `Engagement de Auditoria` | state (Selection), wp_ids (One2many), finding_ids (One2many) |
| `Historico de tempo por estagio operacional da declaraca` | company_id (Many2one), stage (Selection) |
| `Insight LM Studio da Declaracao IRPF` | provider_id (Many2one), question_template (Selection) |
| `Job MCP do IRPF` | review_state (Selection), provider_id (Many2one), suggested_document_type (Selection) |
| `Log de Importacao da Declaracao IRPF` | source_type (Selection), state (Selection) |
| `Matriz de Riscos e Controles` | design_eff (Selection), operating_eff (Selection) |
| `Packet de revisao do contador D6b` | company_id (Many2one) |
| `Papel de Trabalho` | version_ids (One2many), evidence_ids (One2many) |
| `Pedido de documento ao contribuinte` | company_id (Many2one) |
| `Pendencia operacional do IRPF` | company_id (Many2one) |
| `Procedimento de Auditoria` | procedure_type (Selection), finding_ids (One2many) |
| `Risco de Auditoria ISA 315` | risk_level (Selection), procedure_ids (One2many), control_ids (One2many) |
| `Template Risco Procedimento` | procedure_type (Selection) |

## Metodos por DocType

| DocType | Acoes | Computados | Restricoes |
|---|---|---|---|
| `Engagement de Auditoria` | 8 | 1 | 0 |
| `Achado de Auditoria` | 3 | 0 | 0 |
| `Calculo de Materialidade ISA 320` | 1 | 1 | 0 |
| `Procedimento de Auditoria` | 3 | 0 | 0 |
| `Risco de Auditoria ISA 315` | 3 | 1 | 0 |
| `Papel de Trabalho` | 6 | 1 | 0 |
| `Certificado Digital Brasileiro` | 0 | 1 | 0 |
| `Nota Fiscal Eletronica` | 7 | 0 | 0 |
| `Apuracao de DAS` | 0 | 1 | 0 |
| `Bem e Direito do IRPF` | 0 | 1 | 0 |
| `Campanha safra do IRPF` | 0 | 2 | 0 |
| `Declaracao IRPF` | 13 | 9 | 1 |
| `Log de Importacao da Declaracao IRPF` | 1 | 0 | 0 |
| `Insight LM Studio da Declaracao IRPF` | 2 | 0 | 0 |
| `Historico de tempo por estagio operacional da declaraca` | 0 | 1 | 1 |
| `Deducao de Instrucao Educacao do IRPF` | 0 | 1 | 0 |
| `Deducao de Pensao Alimenticia do IRPF` | 0 | 1 | 0 |
| `Deducao de Previdencia Privada PGBL FAPI` | 0 | 1 | 0 |
| `Deducao de Despesa Medica Saude do IRPF` | 0 | 1 | 0 |
| `Doacoes Efetuadas Incentivadas e Comuns` | 0 | 1 | 0 |
| `Pedido de documento ao contribuinte` | 2 | 0 | 0 |
| `Documento de Suporte do IRPF` | 3 | 0 | 0 |
| `Job MCP do IRPF` | 6 | 0 | 0 |
| `Pendencia operacional do IRPF` | 2 | 1 | 0 |
| `Rendimentos de PF e Exterior Carne-Leao` | 0 | 1 | 0 |
| `Packet de revisao do contador D6b` | 3 | 0 | 0 |
| `Regra Anual de IRPF tabela progressiva deducoes` | 1 | 2 | 2 |
| `Faixa da Tabela Progressiva IRPF` | 0 | 1 | 1 |

## Ajustes automaticos de integridade

| DocType | Campo | Problema | Acao |
|---|---|---|---|
| `Apuracao de DAS` | currency_id | fetch_from invalido (company_id.currency_id) | fetch_from removido |
| `Empresa no Simples Nacional` | currency_id | fetch_from invalido (company_id.currency_id) | fetch_from removido |
| `Municipio Brasileiro` | state_id | link para State inexistente | convertido em Data |
| `Municipio Brasileiro` | country_id | fetch_from invalido (state_id.country_id) | fetch_from removido |
| `Documento de Suporte do IRPF` | company_id | fetch_from invalido (declaracao_id.company_id) | fetch_from removido |
| `Resumo FGTS e DARF` | currency_id | fetch_from invalido (company_id.currency_id) | fetch_from removido |
| `Insight LM Studio da Declaracao IRPF` | company_id | fetch_from invalido (declaracao_id.company_id) | fetch_from removido |

## Lacunas conhecidas

- `mail.thread`, atividades, regras de registro Odoo e fluxos de portal não são equivalentes por simples conversão.
- Campos de modelos externos ou dependências ausentes podem ser descartados ou tornar-se Data; revisar `MAPPING.md` e `PARITY.md`.
- Validar funcionalidade, segurança/LGPD, dados oficiais, calendários legais e integrações externas em ambiente e competência fiscal reais.
