# Arquitetura e fronteira ERPNext

## Regra de ownership

ERPNext é o registro de autoridade para entidades, endereços, contatos, itens, documentos comerciais, estoque, contabilização, pagamentos e calendários fiscais genéricos. DocTypes BR devem manter apenas atributos, referências, processos, catálogos ou evidências específicos do domínio brasileiro. Vincular a documentos padrão por Link; não copiar seus estados/saldos nem criar um ledger alternativo.

Antes de instalar em cada cliente, comparar `custom_fields.json` com DocTypes/campos efetivos. CPF/CNPJ devem usar identificador fiscal nativo quando sua semântica e cardinalidade forem adequadas; não criar campo concorrente nem assumir validação brasileira nativa. Regras de endereço/UF/município devem respeitar Country, State e Address existentes.

## Matriz de decisões da conversão

| Família de addons | Decisão | Reutilizar do ERPNext | Portar/estender especificamente | Adiar ou não assumir |
|---|---|---|---|---|
| `br_base` | Portar seletivamente e estender cadastros | Company, Customer/Supplier, Address/Contact, Country/State, Tax ID | validação CPF/CNPJ, atributos BR, município/códigos IBGE se lacuna confirmada; provedores CEP/CNPJ como adaptadores opcionais | certificado/assinatura/A3 e atualizações externas automáticas até definir segurança, contrato e caso de uso |
| `br_account`, `br_tax_engine` | Apenas atributos e cadastros fiscais versionados | Sales/Purchase Invoice, Account, Tax/Tax Category, Journal Entry, GL Entry, Fiscal Year/fechamentos | CFOP/CST, natureza/finalidade e parâmetros com fonte/vigência/aprovador | motor de cálculo produtivo, catálogos parciais e anos/exercícios não verificados |
| `br_nfe`, `br_sped` | Módulos especializados futuros ligados a documentos nativos | Company, Sales Invoice/itens/impostos, File, relatórios e jobs | registro NF-e ligado a Sales Invoice; obrigação/arquivo SPED por empresa/período | geração integral, assinatura, XSD, transmissão SEFAZ, cancelamento, contingência e SPED completo não foram demonstrados |
| `br_simples*` | Preservar apenas preview não mutável como primeira fase | Company, período, invoices, ledger, Journal Entry e Payment Entry | serviço de preview/regras versionadas após revisão fiscal | DAS oficial, emissão/pagamento, captura de receita/RBT12 automática; bundle `br_simples_suite` não tem função própria demonstrada |
| `br_hr_payroll`, `br_esocial` | Futuro condicionado à decisão sobre HRMS | HRMS, se instalado, para Employee/Salary Slip/Payroll Entry; ERPNext para contabilização | tabelas/regras Brasil vigentes e eventos eSocial especializados | folha paralela, transmissão eSocial e guias; bench alvo não tinha HRMS |
| `br_irpf` | App especializado de PF, independente de invoice PJ | Contact, Company, File, Roles/Permissions, Workflow/ToDo/Report | Declaração IRPF e itens filhos tipados; serviços de cálculo/importação após validar exercício/leiaute | Gov.br/e-CAC, declaração oficial, tabela anual sem revisão; dados vistos chegam até 2025 |
| complementos IRPF (documents/workflow/project/inbox/MCP) | Portar semântica fiscal, reaproveitar infraestrutura | File, Project, Task, Workflow, atividades e notificações | checklist/pendências/pedidos/pacote de revisão versionado quando necessários | inbox seguro, Knowledge, IA/MCP/Gov export até validar provedores; sugestão automatizada deve exigir aprovação humana |
| `br_audit_apt*` | Portar domínio especializado modular | Company/Customer, GL/Invoices como fontes read-only, File, Workflow, ToDo, Currency e Fiscal Year | engagement, working paper, evidência, achado, materialidade, risk/RCM/procedure | conectores de terceiros/SQL, alegações ISA, escala de milhão de registros, dashboard OWL/drag-and-drop sem prova |

## Apps e dependências

O artefato atual é um app instalável só, organizado em nove módulos Frappe. Isso não significa que cada uma das nove famílias tenha funcionalidade concluída. HRMS, localização OCA, SISAPRI, Kalkulisto Licitante, provedores fiscais, inbox, Knowledge e serviços de IA são opcionais e não são requisitados pelo `hooks.py`.

Os addons Odoo declaram dependências OCA/Enterprise e provedores ausentes, incluindo `l10n_br`, `l10n_br_sales`, `l10n_br_base`, `l10n_br_coa_simple`, `l10n_br_fiscal`, `document_knowledge`, `kodoo_ai_center`, `kodoo_secure_inbox` e `project_todo`. Não são módulos Frappe automaticamente equivalentes.

## Dados e integrações

- Fonte canônica, transformações e proveniência precisam estar explícitas em cada processo.
- Catálogos tributários, tabelas legais e códigos devem ser versionados por jurisdição/exercício, acompanhados por fonte primária, vigência e responsável pela revisão.
- Integrações devem ser adaptadores isolados, com timeout, autenticação protegida, retry idempotente, rate-limit, logs sem segredos e fila/background job para operações longas.
- Mudança de estado não equivale a transmissão externa: botões e estados só devem indicar operação comprovada.
- Não escrever automaticamente em SISAPRI ou Kalkulisto Licitante sem contrato de integração específico.

## Fases sugeridas

1. Consolidar nomenclatura, ownership de campos, dados existentes e papéis de usuário por cliente.
2. Validar `br_base` com CPF/CNPJ, estados/municípios e migrações idempotentes; consultar dados externos apenas sob ação/revisão humana.
3. Selecionar catálogos fiscais com fontes atualizadas e testar integração ao cálculo de impostos ERPNext sem duplicar documentos/ledger.
4. Tratar Simples, IRPF e auditoria como serviços/domínios separados e testar invariantes/permissões antes de ativar.
5. Implementar NF-e/SPED e eSocial somente após contratação/seleção de provedores, schemas/leiautes vigentes, certificados, segurança e homologação.
6. Revisar resultados com responsáveis fiscais/contábeis/jurídicos e aprovar go-live. Este documento não é declaração de conformidade.
