# Kalkulisto

App Frappe v16+ / ERPNext para uma localização brasileira modular e fluxos especializados.

> **Estado:** conversão estrutural inicial validada em Frappe 16.61.0 / ERPNext 16.60.0. Não declarar paridade funcional, conformidade fiscal/legal, emissão/transmissão fiscal ou prontidão de produção. Métodos Odoo gerados podem ser stubs; recursos externos permanecem fora do app ou sem implementação comprovada.

## Princípio de coexistência

O ERPNext continua sendo a fonte canônica para Company, Customer/Supplier, Contact, Address, Item, estoque, Sales/Purchase Invoice, impostos genéricos, contas, Journal Entry, GL Entry, pagamentos e períodos fiscais. O app adiciona semântica brasileira especializada ligada a esses registros. Não cria um livro contábil paralelo nem substitui invoices ou pagamentos padrão.

A matriz de decisões está em [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md); os riscos, dados sensíveis e controles recomendados estão em [docs/SECURITY.md](docs/SECURITY.md). A cobertura automatizada e os itens pendentes de revisão estão em [docs/PARITY.md](docs/PARITY.md) e [docs/MAPPING.md](docs/MAPPING.md).

## Módulos incluídos

- Fundação brasileira: atributos/regras de cadastro e suporte a consultas externas planejadas.
- Contabilidade/tributos, documentos fiscais e compliance: cadastros e scaffolding fiscal especializado, sem cálculo, assinatura ou transmissão NF-e/SPED de produção demonstrados.
- Folha/eSocial: modelos estruturais condicionais; HRMS não está instalado no bench de validação.
- IRPF: declaração, estruturas operacionais e integrações complementares representadas estruturalmente; cálculos/leiautes precisam revisão por exercício.
- Auditoria APT: engagement, risco, procedimentos, analytics e relatórios como domínio especializado; conectores/UI avançada não comprovados.

O app foi empacotado como um pacote único por ora, embora os módulos/domínios sejam separados por módulo Frappe. Apps opcionais (HRMS, SISAPRI, Kalkulisto Licitante, inbox seguro, IA/MCP ou localização OCA) não são dependências obrigatórias.

## Ambiente e instalação

Versões verificadas na validação original: Frappe 16.61.0 e ERPNext 16.60.0.
O identificador técnico do app é `kalkulisto_br`.
No bench, o checkout fica em `apps/kalkulisto_br/` e o pacote Python fica no subdiretório `kalkulisto_br/`. O `pyproject.toml` declara essa estrutura para a instalação editável e inclui os arquivos de workspaces e dados de instalação no pacote.

Com o app disponível no bench e o ERPNext instalado no site:

```bash
bench build --app kalkulisto_br
bench --site <site> install-app kalkulisto_br
bench --site <site> migrate
bench --site <site> run-tests --app kalkulisto_br
```

A instalação cria papéis e campos customizados de forma idempotente quando os DocTypes-alvo existem.
Revise `kalkulisto_br/setup/custom_fields.json` antes de aplicar as personalizações no site.

A instalação e a migração também aplicam a identidade do Kalkulisto ao site, à tela de login e ao Desk, preservando as configurações de marca já personalizadas. Se o app Whitelabel estiver instalado no site, seus campos de nome e logo também recebem os valores padrão. No lançador do Frappe, a entrada Kalkulisto abre o workspace Base Brasileira.

## Evidência de validação

- Build: 60 modelos Odoo lidos; 60 DocTypes convertidos, incluindo tabelas filhas; 7 DocTypes auxiliares Many-to-Many (67 DocTypes no pacote final).
- Verificação estrutural: 67 DocTypes / 129 campos Link/Table; passou com `Payment Entry` e `State` declarados como doctypes externos padrão.
- Sintaxe Python: 0 erros nos controllers gerados na última verificação; nomes de classe e de DocType foram ajustados para os requisitos de importação e tabelas MariaDB.
- Frappe: `install-app` e `migrate` passaram no site de teste; teste de smoke de imports carregou os controllers próprios do app para os DocTypes registrados (1 teste passou).
- Escopo do teste: valida importabilidade, instalação e sincronização estrutural somente. Não valida cálculos, permissões multiempresa completas, dados oficiais, cenários fiscais, arquivos oficiais, assinaturas, transmissão ou integração externa.

## Licença e origem

Os manifests Odoo declaram `LGPL-3`. Preserve os avisos, atribuições e obrigações de licença ao redistribuir; não foi encontrado arquivo de licença no snapshot. A licença declarada no pacote Frappe não substitui revisão de proveniência/avisos das fontes e contribuições.
# frappe-br-layer
