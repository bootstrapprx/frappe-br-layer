# Integração Financeira Kalkulisto ↔ ERPNext (Homologação)

Este guia documenta a configuração, migrações e permissões necessárias em **homologação** para operar faturas (`Sales Invoice`), recebimentos (`Payment Entry`) e saldos usando o ERPNext como fonte autoritativa única.

> **Aviso:** Não execute migrações, alterações de `site_config.json` ou testes de integração em produção a partir deste documento.

---

## 1. Versão, módulos e artefatos no app `kalkulisto_br`

- **Revisão observada anteriormente instalada nos sites:** `07ee686` (anterior aos módulos de atendimento, PDV e financeiro).
- **Módulos necessários para o fluxo financeiro e PDV:**
  - `Brazilian Tax and Accounting` (contém `Kalkulisto Portal Payment` e os Custom Fields financeiros)
  - `Brazilian Fiscal Documents` (contém `Kalkulisto PDV Sale` para vendas no caixa)
- **DocTypes e Custom Fields introduzidos/exigidos:**
  - DocType privado `Kalkulisto Portal Payment` (`permissions: []`) — armazena chave de idempotência, hash do payload, autor humano (`actor_id`, `actor_name`), `site_id`, `company`, `invoice_ref` e `payment_entry_ref`.
  - Custom Fields em `Payment Entry` (definidos em `kalkulisto_br/setup/custom_fields.json`):
    - `kalkulisto_portal_actor_id` (`Data`, `read_only: 1`, `no_copy: 1`)
    - `kalkulisto_portal_actor_name` (`Data`, `read_only: 1`, `no_copy: 1`)
    - `kalkulisto_idempotency_key` (`Data`, `read_only: 1`, `no_copy: 1`, `unique: 1`)
- **Endpoints expostos pelo app (`kalkulisto_br/finance.py`):**
  - `POST /api/method/kalkulisto_br.finance.list_invoices`
  - `POST /api/method/kalkulisto_br.finance.get_invoice`
  - `POST /api/method/kalkulisto_br.finance.list_customers`
  - `POST /api/method/kalkulisto_br.finance.list_accounts`
  - `POST /api/method/kalkulisto_br.finance.receivables_summary`
  - `POST /api/method/kalkulisto_br.finance.record_payment`
  - Todos retornam `meta.integrationUser` para registro explícito da conta técnica separada da autoria humana (`actorId`/`actorName`).

---

### Leitura do plano de contas

`list_accounts` usa a mesma identificação de empresa, site e ator das faturas. Retorna a árvore de `Account` ordenada por `lft`, com grupos, contas analíticas, contas inativas e contas sem movimento. A referência é o nome do documento, pois o número contábil pode estar em branco. Acima de 5.000 registros, a consulta falha explicitamente para evitar um plano parcial. A leitura não consulta partidas nem concede acesso à prévia de fechamento.

## 2. Separação entre `Customer` do escritório e `Company` operacional

- **Site do escritório (`accountant.kalkulisto.com.br`):** a empresa atendida é um **`Customer`** (ligado em `kalkulisto.office_client_bindings` / `kalkulisto.office_accounts` para atendimento contábil e honorários).
- **Site operacional da empresa (ex.: Loja A em homologação):** a empresa é uma **`Company`** no ERPNext, vinculada 1:1 no PostgreSQL do BFF em `kalkulisto.company_sites` pela chave **`site_id + company_ref`**.
- Os endpoints de `kalkulisto_br.finance.*` validam explicitamente `siteId`, `companyRef` e `frappe.local.site` contra o bloco `kalkulisto_finance` do próprio site, bloqueando acesso cruzado entre empresas ou ao site do escritório.

---

## 3. Configuração do `site_config.json` em homologação

Configure o bloco `kalkulisto_finance` no `site_config.json` do site operacional da empresa (não reutilize valores de produção):

```json
{
  "kalkulisto_finance": {
    "site_id": "<UUID_DO_SITE_EM_COMPANY_SITES>",
    "site_name": "<NOME_INTERNO_DO_SITE_FRAPPE_HML>",
    "company": "<NOME_EXATO_DA_COMPANY_NO_ERPNEXT>",
    "user": "<EMAIL_DA_CONTA_TECNICA_INTEGRACAO>",
    "allowed_payment_modes": [
      "Dinheiro",
      "PIX"
    ]
  }
}
```

### Pré-requisitos contábeis no ERPNext da empresa
1. A `Company` deve ter `default_currency = "BRL"`.
2. Cada item de `allowed_payment_modes` deve existir em `Mode of Payment` com `enabled = 1` e `type` igual a `Cash` ou `Bank`.
3. Cada `Mode of Payment` deve ter `default_account` configurado para a respectiva `Company` em `Mode of Payment Account`, apontando para uma `Account` ativa (`is_group = 0`, `disabled = 0`, `account_currency = "BRL"`, `account_type` compatível com `Cash` ou `Bank`).
4. O cliente não envia conta contábil, empresa, site ou moeda: o servidor resolve tudo a partir de `kalkulisto_finance` e da `Sales Invoice` travada.

---

## 4. Permissões mínimas da conta técnica e limitações no ERPNext

- A conta configurada em `kalkulisto_finance.user` deve ser uma conta dedicada de integração (preferencialmente sem acesso interativo ao Desk quando possível, nunca `Administrator`, `Guest` ou `System Manager`), autenticada via `token <api_key>:<api_secret>` armazenado exclusivamente no servidor (selado em AES-256-GCM por `company_id + site_id` em `kalkulisto.company_sites`).
- **Verificação real de permissões no `get_payment_entry` (ERPNext v16.63.0):**
  - Na geração do pagamento, `erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry` verifica permissões de `Sales Invoice` (`read`) e `Payment Entry` (`create`) **antes** que `finance.py` defina `pe.flags.ignore_permissions = True` no momento de inserir/submeter.
  - Portanto, o papel mínimo da conta técnica precisa conter:
    - `Sales Invoice`: `read` (sem `write`/`submit`/`cancel`/`delete`)
    - `Payment Entry`: `read`, `create`, `submit` (sem `cancel`/`delete` em massa)
    - `Customer`, `Company`, `Mode of Payment`, `Account`: `read`
    - **User Permission obrigatória:** `allow = "Company"`, `for_value = <Company da operação>`, `apply_to_all_doctypes = 1`.
  - Bloqueios aplicados por `finance.py`:
    - Rejeita `Guest`, `Administrator`, qualquer usuário diferente de `kalkulisto_finance.user`, `kalkulisto_finance.enabled = false` e `kalkulisto_finance.site_role = "office"`.
    - `Kalkulisto Portal Payment` possui `permissions: []` (não acessível via `/api/resource`).
    - **Limitação documentada do ERPNext:** `Customer` é um cadastro compartilhado no nível do site ERPNext (não possui coluna `company`). O isolamento entre empresas operacionais depende da arquitetura **1 site ERPNext por empresa operacional** combinada com os filtros obrigatórios `company = settings.company` em `Sales Invoice` e `Payment Entry`.
- **Autoria humana:** o BFF envia `actorId` (UUID interno do usuário no Kalkulisto) e `actorName`. O `Payment Entry` grava `kalkulisto_portal_actor_id`, `kalkulisto_portal_actor_name`, `kalkulisto_idempotency_key` e `remarks`, enquanto o BFF grava a trilha completa em `kalkulisto.financial_operation_logs` (incluindo `actor_id`, `actor_name` e `integration_actor`).

---

## 5. Migração e verificação em homologação (NÃO executar em produção)

```sh
# No ambiente Bench de homologação:
bench --site <site-hml> migrate
bench --site <site-hml> clear-cache
bench --site <site-hml> run-tests --app kalkulisto_br

# No BFF de homologação (após migração SQL 010.sql):
MIGRATION_DATABASE_URL=<dsn-hml-migrator> node apps/bff/src/scripts/migrate.js
```

## Livros da empresa no portal

A leitura dos detalhes do Diário e do Razão tem autorização própria por site. Na ação de vínculo financeiro do Karitas, envie `ledger_enabled: true` dentro de `kalkulisto_finance` para a empresa operacional autorizada. Uma vinculação nova começa com a leitura desativada quando o campo é omitido. Em uma revinculação, a omissão mantém o valor existente. Use `false` para retirar a autorização. A prévia de balancete continua independente.

O método privado `kalkulisto_br.finance.ledger_movements` recebe `siteId`, `companyRef`, `actorId`, `period` no formato AAAA-MM e opcionalmente `accountId`. Ele retorna as aberturas por conta e as partidas confirmadas até a data do site, em centavos de reais. O saldo é devedor quando positivo e credor quando negativo. A consulta exige livro padrão, exclui cancelamentos e falha se a precisão, o escopo ou o limite de 2.000 partidas forem incompatíveis. Para restringir o volume, abra uma conta analítica pelo plano.

Na homologação, compare a abertura, os débitos, os créditos e o saldo final de uma conta com o mesmo período do razão da empresa. Confira também uma conta sem movimentos e uma partida cancelada. Verifique que os comandos de conciliação e cadastro local só aparecem no controle interno. O método não altera documentos, nomes de conta, saldos ou conciliações.
