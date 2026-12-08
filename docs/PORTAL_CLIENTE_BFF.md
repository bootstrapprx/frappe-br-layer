# Kalkulisto — Produto, perfis e contrato do BFF

**Kalkulisto** é o sistema que o cliente usa para operar a empresa. O ERPNext/Frappe é a retaguarda contábil, acessível ao contador. Cada novo cliente recebe um site Frappe próprio, configurado para sua atividade, porte, regime e operação. A empresa e seus colaboradores entram no Kalkulisto para vender, acompanhar obrigações e cuidar das rotinas que lhes cabem.

O primeiro cenário usa, como exemplo de demonstração, **uma microempresa de comércio varejista optante pelo Simples Nacional, com loja física e empregados**. As jornadas iniciais são emitir ou solicitar o DAS, registrar uma venda no ponto de venda, acompanhar a folha e consultar o eSocial. Solicitações e documentos apoiam essas jornadas.

Este documento especifica o frontend para o Manus e as rotas propostas do BFF. O protótipo usa dados fictícios. A implantação real depende dos adaptadores, do provisionamento e da validação de cada operação.

## Perfis, parâmetros e capacidades

| Conceito | Como funciona |
|---|---|
| Produto | **Kalkulisto** é a marca, a sessão e a interface em todos os cenários. |
| Perfil | Define a família de operação, como **BR** ou **Gov**. O primeiro cenário usa BR. Gov pode ter seus próprios modelos, módulos e rotinas com a mesma interface do produto. |
| Modelo de implantação | Configuração versionada para um recorte de atividade, porte e regime. Exemplo interno `br-simples-varejo`. Um contador valida os parâmetros específicos antes da ativação. |
| Site do cliente | Site Frappe dedicado à empresa atendida, com dados, parâmetros e credenciais de integração próprios. Uma pessoa vinculada a várias empresas pode alternar via Kalkulisto. |
| Capacidade | Função disponível no perfil e confirmada no site, como DAS, PDV, Folha ou eSocial. O BFF informa o modo de operação e as ações liberadas para a pessoa. |
| Permissão | Autorização por empresa, função e ação. O responsável da empresa vê o que lhe foi delegado. Um operador de caixa pode vender com acesso restrito ao PDV. O acesso a contracheques e dados pessoais exige permissão própria. |

`kalkulisto_br` é o app técnico da retaguarda que fornece extensões brasileiras. BR, Gov e perfis futuros aparecem no Kalkulisto por configuração e capacidades. O perfil comercial pode usar um ou mais apps da retaguarda conforme a necessidade. Os nomes dos apps ficam nos registros técnicos de implantação.

### Provisionar um novo cliente

1. O contador registra a empresa, atividade, porte, regime, estabelecimento e o modelo de implantação aplicável. Confirma parâmetros que exigem revisão, como enquadramento fiscal, contas, regras de folha e integrações.
2. Um job interno provisiona o site e os apps, aplica a versão do modelo e configura `Company`, plano de contas, cadastros iniciais, depósitos, preços, caixa, meios de pagamento, calendário e folha, conforme o escopo. Credenciais têm configuração por site no servidor.
3. O job valida os pré-requisitos de cada capacidade. As capacidades aprovadas passam a ficar disponíveis. O painel do contador acompanha falhas e permite retomar a preparação do mesmo site. Reexecuções preservam registros da operação e ajustes aprovados.
4. O BFF vincula os usuários da empresa ao site e às permissões. Durante a preparação, o Kalkulisto mostra o estado **Em preparação** com orientação da equipe. Quando estiver pronto, abre as rotinas liberadas.

Criação do site, instalação de apps, revisão fiscal e publicação de parâmetros pertencem à retaguarda. O Manus deve representar o estado de preparação com dados fictícios.

### Automação por modelo

O modelo define os gatilhos, as regras aplicáveis e quem valida cada etapa. No exemplo do Simples, o calendário abre a competência fiscal, a retaguarda reúne os movimentos para conferência e o fluxo prepara a próxima ação do DAS. Na folha, o calendário abre a coleta de insumos. Depois da aprovação no processo definido pelo contador, o backend prepara os eventos aplicáveis do eSocial e acompanha o retorno da integração.

Cada execução registra empresa, competência, versão dos parâmetros, estado e referência ao resultado. Quando faltarem dados ou uma integração rejeitar o pedido, a tarefa volta ao responsável com o motivo e a ação cabível. O modo assistido encaminha a tarefa ao contador. O modo integrado executa o passo validado e publica o resultado depois da confirmação. A configuração comercial de uma capacidade pode ser comum a vários clientes, com parâmetros e credenciais próprios por site.

## Arquitetura

```mermaid
flowchart LR
    U["Empresa e colaboradores"] --> K["Kalkulisto Web"]
    K -->|"HTTPS /api/v1"| B["BFF · sessão e capacidades"]
    B -->|"site resolvido no servidor"| F["Site da empresa · Frappe / ERPNext"]
    C["Contador"] --> D["Desk da retaguarda"]
    D --> F
    P["Provisionamento · modelo versionado"] --> F
    F --> I["Integrações fiscais e trabalhistas"]
```

Como no Trivia, a interface e o BFF têm sua própria sessão, e a integração com o Frappe ocorre no servidor. As contas da empresa usam o Kalkulisto. Acesso ao Desk e credenciais de integração ficam restritos à retaguarda. O BFF resolve `companyId` usando um vínculo autenticado com o site e a empresa. Menus, ações e acesso a registros dependem dessa resolução em cada chamada.

O ERPNext mantém os registros de vendas, estoque, pagamentos e contabilidade. O Frappe HR mantém os registros de folha quando instalado e configurado. Extensões brasileiras e integrações complementam os processos. O BFF projeta os dados para o frontend e encaminha comandos validados. O adaptador de demonstração reproduz os formatos e estados do contrato com dados fictícios em memória.

## Jornadas do primeiro modelo

| Área | O que a empresa faz | Origem e pré-requisitos |
|---|---|---|
| **Fiscal e DAS** | Consulta a competência, a receita registrada e o andamento. Aciona **Gerar DAS** com integração habilitada ou **Solicitar emissão** quando o contador opera o processo. Baixa a guia oficial quando disponibilizada. | `Empresa no Simples Nacional` e `Apuracao de DAS` são referências locais. Há trabalho de apuração, conciliação, autorização e integração com o PGDAS-D. A guia oficial vem do fluxo autorizado ou de publicação pelo contador. Receita registrada no ERP é um dado de origem para conferência. [Serviços oficiais do PGDAS-D](https://www8.receita.fazenda.gov.br/simplesnacional/Servicos/Grupo.aspx?grp=5) |
| **Ponto de venda** | Abre o caixa, seleciona itens, registra uma venda com o meio de pagamento habilitado, consulta o comprovante e fecha o caixa. | Reutilizar ERPNext `POS Profile`, `Item`, abertura e fechamento de caixa e a fatura correspondente à configuração do PDV. A autorização de um documento fiscal de venda tem seu próprio fluxo e evidência. [POS Profile](https://docs.frappe.io/erpnext/pos-profile) · [Fluxos de PDV](https://docs.frappe.io/erpnext/pos-workflows) |
| **Folha** | Consulta a competência e o andamento, envia os insumos solicitados e solicita a revisão. Consulta contracheques publicados, conforme sua permissão. | Frappe HR `Employee`, `Payroll Entry` e `Salary Slip`, com componentes e regras brasileiras validados. Preparação, revisão, contabilização e pagamento têm estados próprios. [Payroll Entry](https://docs.frappe.io/hr/payroll-entry) |
| **eSocial** | Acompanha eventos, vê ocorrências que requerem ação e consulta o recibo quando confirmado. | `Evento eSocial` é o registro especializado inicial. A operação exige integração, validação de leiaute e homologação. O estado aceito depende do retorno oficial do evento. [Documentação técnica do eSocial](https://www.gov.br/esocial/pt-br/documentacao-tecnica) |
| **Solicitações e documentos** | Envia documentos solicitados para uma rotina, acompanha a revisão e baixa os arquivos permitidos. | Usar arquivos privados e vínculo explícito entre pedido, rotina e empresa. Os DocTypes existentes de pedidos e documentos do IRPF são específicos de IRPF e podem servir de referência para a modelagem. |

Para o uso real, a ativação de cada capacidade depende de teste no site da empresa. O checkout atual contém modelos estruturais de Simples e eSocial, e a integração operacional desses fluxos faz parte do trabalho de backend. O protótipo demonstra as jornadas com recibos e guias marcados como **Demonstração**, sem dados nem códigos de pagamento utilizáveis.

## Rotas da interface

| Caminho | Página |
|---|---|
| `/`, `/entrar` | Entrada, autenticação e encaminhamento à empresa autorizada. |
| `/empresas` | Seleção quando a conta tiver várias empresas. Com uma só, abrir sua visão geral. Com nenhuma, orientar a pessoa a falar com o responsável. |
| `/empresas/:companyId/visao-geral` | Ações da empresa, situação das competências e atalhos operacionais. Mostra preparação quando o site ainda está sendo configurado. |
| `/empresas/:companyId/fiscal`, `/empresas/:companyId/fiscal/:competence` | Competências, receita de referência, geração ou solicitação de DAS e download da guia. |
| `/empresas/:companyId/pdv` | Interface de caixa, catálogo, venda, comprovante e fechamento. |
| `/empresas/:companyId/folha`, `/empresas/:companyId/folha/:competence` | Competências de folha, revisão e contracheques publicados. |
| `/empresas/:companyId/esocial` | Eventos por competência, detalhe na própria tela e download de recibo quando disponível. |
| `/empresas/:companyId/solicitacoes`, `/empresas/:companyId/solicitacoes/:requestId`, `/empresas/:companyId/documentos` | Pendências, envio em resposta a pedido e lista de arquivos. |

Visão Geral organiza o trabalho por rotina e urgência. O menu mostra as áreas autorizadas. Um link direto para área indisponível apresenta o motivo que o BFF pode compartilhar. Trocar de empresa descarta o estado e os dados do contexto anterior.

## Rotas propostas do BFF v1

`{empresa}` equivale a `/api/v1/companies/{companyId}`. Rotas de dados devolvem `{ "data": ... }`. Listas paginadas devolvem `{ items, nextCursor }`. Consulte competências com `?year=YYYY` e eventos com `?competence=YYYY-MM`. Listas de catálogo, eventos, solicitações e arquivos aceitam `limit` (padrão 20, máximo 50) e `cursor` opaco. O download usa binário com `Content-Disposition: attachment` e `Cache-Control: private, no-store`.

| Método e rota | Entrada e resultado |
|---|---|
| `POST /api/v1/auth/login` | `{ email, password }` → `200 Session` e cookie de sessão novo. |
| `GET /api/v1/session` | Cookie → `200 Session` ou `401 UNAUTHENTICATED`. |
| `POST /api/v1/auth/logout` | Cookie e CSRF para sessão ativa → `204`, com revogação da sessão. |
| `GET {empresa}/bootstrap` | `200 Bootstrap` com identidade da empresa, estado do site e capacidades por usuário. |
| `GET {empresa}/overview` | `200 { actions, summaries }`. Itens disponíveis à pessoa, com título, estado, prazo quando disponível e referência tipada à área e ao recurso. |
| `GET {empresa}/fiscal/periods` | `200 { items: FiscalPeriod[] }`. |
| `GET {empresa}/fiscal/periods/{competence}` | `200 FiscalPeriod`, com receita de referência e situação do DAS. |
| `POST {empresa}/fiscal/periods/{competence}/das-requests` | Solicita geração ao adaptador autorizado ou abre tarefa para o contador → `202 { operationId, period: FiscalPeriod }`. Atualizar a tela consultando a competência. |
| `GET {empresa}/fiscal/periods/{competence}/das/download` | Guia disponível → `200` com PDF. |
| `GET {empresa}/pos/catalog` | `query`, cursor e limite → `200` com itens, SKU, preço de referência e disponibilidade para aquele caixa. |
| `GET {empresa}/pos/register` | `200 Register`, com situação e meios permitidos ao operador. |
| `POST {empresa}/pos/register/open` | `{ openingCashMinor }` → `201 Register`. O servidor resolve o caixa do operador. |
| `POST {empresa}/pos/sales` | `{ registerId, items: [{ itemId, quantity }], tender, expectedTotalMinor }` → `201 Sale`. |
| `GET {empresa}/pos/sales/{saleId}` | `200 Sale` para consulta do comprovante de venda. |
| `POST {empresa}/pos/register/close` | `{ registerId, countedCashMinor }` → `200 Register` com total e diferença de caixa. |
| `GET {empresa}/payroll/periods` | `200 { items: PayrollPeriod[] }`. |
| `GET {empresa}/payroll/periods/{competence}` | `200 PayrollPeriod` com contracheques publicados que a pessoa pode ver. |
| `POST {empresa}/payroll/periods/{competence}/review-requests` | `{ note? }` → `202 { operationId, period: PayrollPeriod }`. |
| `GET {empresa}/payroll/periods/{competence}/payslips/{payslipId}/download` | Contracheque publicado e autorização específica → `200` com PDF. |
| `GET {empresa}/esocial/events` | Competência, cursor e limite → `200` com `ESocialEvent[]` em `items`. |
| `GET {empresa}/esocial/events/{eventId}/receipt` | Recibo disponibilizado → `200` com PDF. |
| `GET {empresa}/requests`, `GET {empresa}/requests/{requestId}` | Lista com filtro `status` ou detalhe da solicitação, com instruções e histórico de arquivos. |
| `POST {empresa}/requests/{requestId}/submissions` | `multipart/form-data` com um campo `file` → `201 { document, request }`. PDF, JPG ou PNG até 20 MiB. |
| `GET {empresa}/documents`, `GET {empresa}/documents/{documentId}/download` | Lista de arquivos autorizados ou arquivo privado em binário. |

### Dados e estados

- **Session** contém `user: { id, displayName }`, `companies: [{ id, displayName }]` e `csrfToken`. IDs externos são opacos e o vínculo é validado no servidor.
- **Bootstrap** contém `company: { id, displayName, timeZone }`, `profile: { code, activityLabel, sizeLabel, taxRegimeLabel }`, `siteStatus: preparing | ready | needs_attention` e `capabilities: [{ code, mode, actions }]`. Códigos iniciais `fiscal.das`, `sales.pos`, `hr.payroll`, `hr.esocial` e `documents`. Modos `assisted`, `integrated`, `unavailable`. `actions` lista as permissões concedidas, como `view`, `request`, `download`, `open_register`, `record_sale` e `close_register`. O estado do recurso e as permissões definem a ação válida naquele momento.
- **Visão geral** retorna `actions: [{ id, capability, title, statusLabel, competence, dueDate, requestId }]` e `summaries: [{ capability, title, statusLabel }]`. Competência, prazo e referência a uma solicitação podem ser `null`. O frontend transforma essas referências em rotas internas.
- **FiscalPeriod** contém `competence`, `registeredRevenueMinor`, `revenueSourceLabel`, `updatedAt` e `das: { status, amountMinor, dueDate, downloadAvailable, allowedActions }`. Estados `not_requested`, `awaiting_review`, `processing`, `available` e `failed`. Valores e vencimento desconhecidos são `null`. Download, declaração e pagamento são acontecimentos distintos.
- **Register** contém `id`, `status: closed | open`, `tenderOptions`, saldo de abertura e totais conforme permissão. **Sale** contém `id`, `registerId`, `soldAt`, itens, `totalMinor`, `tender` e referência ao comprovante. No piloto, simule dinheiro e cartão registrado externamente, com `tender` igual a `cash` ou `card_external`. Use centavos inteiros em BRL e quantidade inteira na demonstração. O servidor confirma os preços, itens, total e sessão de caixa.
- **PayrollPeriod** contém `competence`, `status: awaiting_inputs | in_review | published`, `allowedActions` e `payslips: [{ id, employeeDisplayName, downloadAvailable }]`. O resumo da folha contém apenas os dados pertinentes ao papel.
- **ESocialEvent** contém `id`, `competence`, `eventCode`, `title`, `status: pending | processing | accepted | rejected`, `updatedAt`, `customerMessage` e `receiptAvailable`. Protocolo de lote e recibo de evento têm significados próprios.
- **Solicitação** contém `id`, `title`, `area`, `competence`, `dueDate`, `status`, `instructions`, `reviewNote`, `canUpload` e `documents` no detalhe. Estados `awaiting_upload`, `in_review`, `changes_requested`, `completed` e `waived`. **Documento** contém `id`, `requestId`, `fileName`, `mimeType`, `sizeBytes` e `submittedAt`. Cada reenvio tem seu próprio documento.

Competência usa `YYYY-MM`, datas sem horário usam `YYYY-MM-DD`, e instantes usam ISO 8601. Prazos e estados apresentados vêm do BFF. O frontend formata BRL, datas e horários em português do Brasil.

### Operações, segurança e erros

- Cookie opaco com `HttpOnly`, `Secure` em produção e `SameSite=Lax`. BFF valida a origem de login e o token CSRF nas mutações autenticadas. O servidor mantém a sessão e verifica empresa, capacidade, ação e vínculo do registro em cada acesso.
- Envie `Idempotency-Key` ao solicitar DAS, abrir ou fechar caixa, registrar venda, solicitar revisão da folha e enviar arquivo. A mesma chave e conteúdo recuperam o resultado original. O servidor protege as mutações contra concorrência e rejeita o reuso da chave com conteúdo diferente.
- Para venda com preço ou caixa alterado, devolva `409` e atualize os dados antes de confirmar de novo. Para operações assíncronas, `202` indica pedido recebido. Publicação, processamento, aceite e transmissão devem ter estados distintos.
- Use `{ error: { code, message, requestId } }`. Casos principais `401 UNAUTHENTICATED` para sessão expirada, `403 FORBIDDEN` para ação proibida em empresa vinculada, `404 NOT_FOUND` para item inexistente ou fora do escopo, `409 CONFLICT` para estado alterado e `503 SERVICE_UNAVAILABLE` para falha temporária. Use `413 FILE_TOO_LARGE` e `415 UNSUPPORTED_FILE_TYPE` no upload. `requestId` aqui identifica a chamada HTTP.
- Mantenha anexos privados e valide tamanho, conteúdo e vínculo. Use somente dados autorizados na resposta. Salários, documentos, segredos, tokens de sessão e payloads oficiais ficam fora dos logs. O navegador consome o BFF da mesma origem com respostas autenticadas sem cache compartilhado.

## Aceite

- Uma empresa fictícia de comércio no Simples tem DAS, PDV, Folha e eSocial no menu. Um usuário fictício de caixa vê só sua operação, e a troca de empresa aplica as capacidades do novo site.
- As telas demonstram os fluxos de gerar ou solicitar DAS, abrir caixa e registrar venda, acompanhar a folha e consultar um evento de eSocial. Estados mudam após as ações. Guias, recibos e comprovantes de exemplo têm marca de demonstração.
- O frontend usa o contrato em modo demo ou integrado. Falhas no modo integrado permanecem visíveis. A interface oferece o próximo passo em preparação, falta de permissão, lista vazia, carregamento e erro.
- Antes de usar dados reais, validar com duas empresas provisionadas, papéis distintos, documentos privados e três resultados do backend: pedido recebido, operação concluída e operação recusada. Confirmar as integrações e a contabilização exigidas para liberar cada capacidade.

Referências locais. [Arquitetura e fronteiras do ERPNext](ARCHITECTURE.md) · [Diagnóstico dos DocTypes brasileiros](DIAGNOSTICO_BR.md) · [Segurança dos dados](SECURITY.md)
