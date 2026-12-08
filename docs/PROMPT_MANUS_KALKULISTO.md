# Prompt para o Manus — Kalkulisto

Crie o frontend web responsivo do **Kalkulisto**, o sistema que o cliente usa para tocar a rotina da empresa. Cada cliente tem um site de retaguarda já parametrizado para sua atividade, porte e regime. O contador trabalha no ERPNext/Frappe. A empresa, seus gestores e os operadores usam o Kalkulisto. Entregue a experiência em português do Brasil. Use `PORTAL_CLIENTE_BFF.md` como contrato e `kalkulisto.svg` como logo e favicon.

## Cenário da demonstração

Use uma microempresa varejista fictícia, com uma loja e empregados, optante pelo Simples Nacional. A empresa começa com as capacidades **Fiscal e DAS**, **Ponto de venda**, **Folha** e **eSocial**. Solicitações e documentos apoiam a operação. O usuário vê o nome da empresa, o regime, a competência relevante e as ações que pode executar.

O produto se chama **Kalkulisto** em todas as telas. **BR**, **Gov** e perfis futuros são configurações de negócio. O menu nasce das capacidades que o BFF libera para a empresa e para a pessoa. Demonstre isso com uma segunda empresa com outras capacidades e com um operador que pode atuar apenas no PDV.

## Experiência que precisa funcionar

| Área | O que construir |
|---|---|
| **Entrada e empresa** | Login, sessão e escolha de empresa. Se houver só uma, abrir direto. Apresente um caso de empresa **Em preparação** para representar a configuração do novo site. |
| **Visão geral** | Mostre **O que precisa da sua atenção** com ações de hoje e da competência, por exemplo **Gerar DAS**, **Abrir caixa** e **Enviar dados da folha**. Cada item leva à rotina correspondente. |
| **Fiscal e DAS** | Selecionar competência, ler a receita registrada e acionar **Simular geração de DAS** no demo. Exibir o pedido recebido, o processamento e o PDF disponível. Demonstre também o modo assistido com **Solicitar emissão** e **Aguardando contador**. |
| **Ponto de venda** | Abrir o caixa, buscar itens por nome ou SKU, ajustar quantidades, registrar pagamento simulado em dinheiro ou cartão externo, confirmar a venda, ver o comprovante e fechar o caixa com o valor contado. |
| **Folha** | Abrir a competência, ver pendências, encaminhar insumos via solicitações e pedir revisão. Apresente o estado de folha publicada com contracheque fictício disponível à pessoa autorizada. |
| **eSocial** | Mostrar eventos por competência, com estados **Pendente**, **Em processamento**, **Aceito** e **Rejeitado**. No detalhe, exibir orientação e disponibilizar o recibo de exemplo somente para um evento aceito que tenha recibo. |
| **Solicitações e arquivos** | Abrir uma solicitação da rotina, enviar um documento, ver a confirmação e acompanhar a revisão. Inclua um caso de novo envio. Os arquivos relacionados devem aparecer no detalhe e em **Documentos**. |

Siga os caminhos definidos no contrato, incluindo `/entrar`, `/empresas` e as áreas sob `/empresas/:companyId`. Garanta atualização e acesso direto às rotas. Na troca de empresa, recarregue capacidades e dados. Ao sair, limpe a sessão e os dados da empresa da interface.

## Design

Use verde `#173D32`, marfim `#F6F2E9` e superfícies claras. Faça uma área de trabalho compacta, com navegação lateral no desktop, menu acessível no celular, seletor de empresa no cabeçalho e a próxima ação junto ao estado da rotina. No PDV, dê espaço à busca e ao carrinho, com a ação de concluir venda sempre acessível. Em Fiscal, Folha e eSocial, priorize competência, status, prazo quando informado e a ação disponível.

Formate BRL e datas em pt-BR. Use textos curtos como **Aguardando contador**, **Caixa aberto** e **Recibo disponível**, com ícone e texto além da cor. Garanta navegação por teclado, foco visível, rótulos de campos, estados vazios e mensagens de erro junto à ação.

## Integração

- Use React e TypeScript, com Vite se começar do zero. Centralize as rotas e a navegação. Modele as telas com uma interface tipada de dados, com adaptador HTTP em `/api/v1` e adaptador de demonstração.
- Consulte `/api/v1/session` e `/api/v1/companies/{companyId}/bootstrap` para montar a sessão e o menu. Use as rotas de Fiscal, PDV, Folha, eSocial e Documentos especificadas no contrato. Os dados, preços, prazos e estados operacionais vêm do adaptador. Use capacidades, permissões e o estado do recurso para liberar ações.
- Configure o modo demo explicitamente e use apenas dados e arquivos fictícios. Faça as ações operarem de ponta a ponta no demo, com transições e downloads reais de arquivos de exemplo marcados como **Demonstração**. Valores no demo são ilustrativos. Os PDFs de exemplo devem conter apenas referências fictícias, sem código de pagamento utilizável.
- No modo integrado, use o cookie da sessão do BFF, envie CSRF nas mutações autenticadas e mantenha a chave de idempotência quando repetir a mesma operação. Apresente as falhas da integração na tela. O navegador usa o BFF para dados, autenticação e downloads. O Desk é o ambiente do contador.
- Para o envio de documentos, use PDF, JPG ou PNG até 20 MiB e o campo `file` em `multipart/form-data`. Guarde os arquivos enviados no demo só em memória. Informe que são descartados ao recarregar.

## Entrega

Entregue o código-fonte, o build local e um README com os comandos para rodar, testar e alternar os modos. Demonstre o fluxo principal de cada área, a troca de empresa, o papel restrito de caixa, uma tentativa de venda repetida sem duplicação, um erro recuperável e a expiração da sessão. O escopo de implementação é o **frontend com adaptador de demonstração**. As rotas do BFF são o contrato para a etapa de integração com os sites da empresa.
