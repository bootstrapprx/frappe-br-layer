# Verificação de códigos do piloto

`kalkulisto_br.pilot_code.verify_code` verifica a assinatura Ed25519 de um código KPC1, validade, escritório, payer e finalidade. A chave pública é fornecida pelo ambiente do site; a chave privada permanece no Karitas.

Esta função ainda não credita um ledger. Crédito geral precisa vincular o código a um pagamento confirmado no Frappe e manter devoluções e conciliação; cortesia/teste requer origem contábil própria. Nenhuma referência digitada pelo emissor prova recebimento. A integração deve aplicar a chave do código uma única vez dentro da transação do ledger e só então completar o claim no Karitas.

## Verificação local

```sh
python -m unittest kalkulisto_br.tests.test_pilot_code -v
```
