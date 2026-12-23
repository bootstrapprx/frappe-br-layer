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

## Escritório contábil no Desk

Abra **Kalkulisto BR → Escritório contábil** ou acesse `/desk/escritorio-contabil`. A carteira reúne as solicitações e competências que o usuário pode consultar no site atual. O acesso requer o papel **Kalkulisto Contador** ou **System Manager**. Para vincular cadastros, conceda também as permissões de leitura ou seleção necessárias no ERPNext. A identidade de entrada do portal continua restrita à criação de pedidos.

1. Em **A vincular**, confira o solicitante e a empresa. Selecione os serviços de um mesmo cliente e use **Vincular cliente**. O vínculo com o cliente comercial (`Customer`) reúne os serviços na carteira. Nomes iguais, por si só, mantêm solicitações separadas. Indique a empresa contábil (`Company`) somente se a escrituração ocorrer no próprio site.
2. Em **Clientes**, abra **Ver serviços**. A etapa do cliente reflete a relação mais ativa entre os serviços visíveis. Um cliente com serviço em execução continua ativo mesmo quando outro serviço é encerrado.
3. Em **Serviços**, acompanhe o pedido desde o recebimento e a negociação até a contratação, a implantação e a execução. A contratação exige um cliente vinculado. A suspensão e o encerramento exigem motivo. É possível retomar um serviço suspenso. Para um novo contrato após o encerramento, abra outra solicitação.
4. Em **Competências**, escolha o mês e filtre por responsável ou atraso. A rotina diária abre a competência do mês para serviços mensais em execução a partir da data de início. A ação **Abrir competência** também permite abrir um mês específico. Repetir a ação preserva o registro existente e seu histórico.

Para distribuir a fila, selecione vários serviços ou competências e use **Atribuir**, **Definir prazo** ou **Alterar etapa**. Confira a seleção antes de confirmar. Se alguém tiver alterado um registro, atualize a carteira e refaça a seleção.

Em sites existentes, a atualização pelo Karitas deve incluir a migração do site e a atualização dos assets. A migração preserva protocolos e competências, interpreta solicitações antigas aceitas como serviços em execução e deixa a confirmação de vínculos com o escritório. Confira a data de início dos serviços antigos para a rotina mensal. A carteira usa os registros do site comercial atual. O portal consulta as etapas publicadas pelo escritório com o vínculo da conta autenticada.

### Catálogo e execução

Em **Nova solicitação**, escolha o perfil, pesquise o serviço e preencha a triagem. Na ficha, confira o cliente, o responsável e o aceite. Para contratos externos, salve a solicitação antes de anexar o comprovante privado. Na abertura de empresa, mantenha a pessoa contratante e confirme o novo cadastro empresarial em **Cliente PJ constituído e conferido**. Na declaração do IRPF, informe o exercício antes de contratar.

Ao aceitar um plano pelo portal, o titular autoriza a preparação dos itens. O escritório confere as respostas e os vínculos e usa **Ativar plano** na seleção de serviços. Uma triagem compatível em aberto na mesma conta é reaproveitada. Havendo mais de uma candidata, resolva a ambiguidade na carteira antes de sincronizar. Serviços antigos continuam disponíveis sem a criação automática de novos contratos.

Em **Visão geral**, abra o cartão para conferir documentos e registrar evidências. **Minha fila**, **Pendências** e **Revisões** permitem distribuir tarefas. Use **Encaminhar à revisão** quando todas as tarefas selecionadas antecederem a revisão. O prazo interno inicial de cada etapa é de dois dias corridos. O contador registra o vencimento oficial separadamente.

O contador registra o parecer da revisão. Se participou da execução, também justifica a autorrevisão. IRPF, abertura, alterações, encerramento e folha exigem prévia. Nos demais serviços, o revisor pode solicitá-la. Uma solicitação de ajustes reabre a revisão e invalida a prévia. A aprovação externa exige comprovante privado. A publicação do PDF final conclui a execução. Encerrar ou suspender o relacionamento é uma decisão separada do escritório.

Em **Catálogo**, abra um roteiro publicado e use **Nova versão**. O papel System Manager ou BR Manager cria e envia o documento. O contador consulta o modelo publicado. As perguntas seguem a estrutura de `setup/service_catalog.json`. A versão fica vinculada à solicitação desde a triagem e acompanha as suas competências. Novas solicitações usam a versão mais recente. Os roteiros organizam e documentam o trabalho humano. Cálculos oficiais, transmissões e consultas externas dependem do operador.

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
