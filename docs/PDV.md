# API do PDV

A API recebe chamadas do BFF com a credencial de uma conta dedicada do Frappe. Antes de atender qualquer operação, ela verifica a conta, o site efetivo e o nome exato da Company. O BFF fornece o identificador do usuário autenticado em `actorId`.

## Configuração por site

Em cada ambiente de homologação, instale ou migre o app e configure o objeto `kalkulisto_pdv` no `site_config.json` do próprio site.

```json
{
  "kalkulisto_pdv": {
    "site_id": "identificador-do-site-no-freddo",
    "site_name": "pdv-hml.localhost",
    "company": "Empresa de Homologação",
    "user": "pdv-integracao@example.invalid",
    "pos_profile": "PDV Homologação",
    "cash_mode": "Dinheiro"
  }
}
```

- Use uma conta dedicada com chave e segredo de API, sem papéis de vendas, estoque, contas ou administração. O BFF conserva as credenciais no servidor.
- Configure a Company e a lista de preços da operação em BRL. Defina um consumidor padrão no POS Profile. O perfil indica o depósito, se há movimento de estoque e as regras fiscais do documento contábil. O modo de pagamento selecionado precisa ter tipo `Cash` e conta `Cash` em BRL na Company.
- Configure `POS Settings → Invoice Type` como `Sales Invoice`. Um operador autorizado abre o caixa diário atribuindo a POS Opening Entry à conta dedicada e ao perfil configurado. Informe um saldo inicial para o modo em dinheiro.
- O catálogo usa a lista de preços que o ERPNext seleciona para o consumidor do perfil. Disponibilize itens vendáveis no próprio UOM de estoque, sem lote, número de série ou conversão de unidade, com preço positivo em centavos. A soma dos preços apresentados precisa coincidir com o total final calculado pelo ERPNext.
- Mantenha o scheduler e um worker da fila padrão ativos. A confirmação do comprovante acontece em outra transação. O scheduler recupera vendas ainda pendentes após falhas de enfileiramento.

As permissões padrão bloqueiam a conta de integração nos endpoints genéricos de Sales Invoice e no registro privado `Kalkulisto PDV Sale`. O serviço grava a fatura com `ignore_permissions` somente depois de verificar a Company do site, o caixa aberto da conta, o perfil, os itens, os preços e a conta de pagamento configurada. Ele monta o documento no servidor e mantém as validações e a submissão do ERPNext. A conta de integração não recebe permissão de gravar documentos arbitrários pelo REST do Frappe.

## Contrato

Envie um POST JSON a `/api/method/kalkulisto_br.pos.<operação>`. Inclua `siteId`, `companyRef` e `actorId` em cada chamada. O Frappe envolve a resposta de sucesso em `message`.

| Operação | Campos adicionais | Resposta |
| --- | --- | --- |
| `identity` | | `siteId`, `companyRef` |
| `register` | | `registerId`, `status` (`open` ou `closed`) |
| `catalog` | `query` opcional | Até 100 `items`, cada um com `itemCode`, `name`, `unitPriceMinor`, `currency` |
| `create_sale` | `registerId`, `idempotencyKey`, `items` com `itemCode` e `quantity`, `paymentMethod: "cash"`, `expectedTotalMinor` | Estado da venda e `replayed` |
| `get_sale` | `saleId` | Estado da venda |
| `download` | `saleId` | `filename`, `contentType`, `contentBase64` |

O estado da venda inclui `saleId`, `invoiceRef`, `totalMinor`, `currency`, `fiscalStatus` (`pending` ou `simulated`) e `receiptAvailable`. Uma criação retorna 201 e um reenvio idêntico retorna 200. O fechamento do caixa após uma criação não impede seu reenvio. Um carrinho alterado com a mesma chave, um caixa indisponível ou um total divergente retorna 409. Para baixar o comprovante, consulte a venda até `receiptAvailable` tornar-se verdadeiro. O download exige o mesmo site, Company e `actorId` da venda.

A venda confirma uma Sales Invoice no ERPNext. O comprovante de texto é privado e traz a marca **SEM VALOR FISCAL**. O fluxo de homologação não emite documento fiscal nem transmite dados a autoridades fiscais.
