# Diagnóstico do Kalkulisto BR

O Kalkulisto para `kalkulisto.com.br` é o pacote `kalkulisto_br`. O ERPNext continua como fonte de verdade para cadastros, vendas, compras, estoque, pagamentos e lançamentos. Cada cliente terá seu próprio site. Os processos abaixo são hipóteses de trabalho identificadas no código convertido até serem confrontadas com casos reais.

## Primeira entrega recomendada

Começar pelo cadastro fiscal em Company, Customer e Supplier e pela classificação fiscal nos itens dos documentos nativos. Reutilizar `tax_id` onde estiver disponível e validar UF, município e código IBGE com fonte identificada. Escolher um caso real de venda e um de compra para comprovar que a classificação volta a aparecer no documento salvo, com os papéis corretos. A liberação inicial depende desses casos, da definição da responsabilidade por cada campo e catálogo e de restringir o acesso aos domínios adiados que o pacote também instala.

O app distribui 67 DocTypes em oito módulos com modelos e um nono módulo com workspace. O teste do projeto verifica a importação dos controllers. O levantamento encontrou 36 métodos com `TODO(port)`, além de outros métodos vazios. NF-e, SPED, Simples, IRPF, folha e auditoria precisam de critérios e casos próprios antes de qualquer liberação. As contagens, estados e botões gerados são pontos de inspeção no diagnóstico.

## Inventário e nomes propostos

**Manter** preserva o conceito para validação. **Renomear** propõe o novo nome técnico de DocType e exige revisar as referências. **Reutilizar** leva o fluxo ao recurso nativo indicado e depende de confirmar que ele cobre o caso. **Adiar** retira o modelo da primeira entrega candidata. A decisão sobre remoção e migração de dados fica para depois da revisão do caso de uso.

### Base brasileira e documentos fiscais

| DocType atual | Proposta | Processo ou dependência a confirmar |
|---|---|---|
| Certificado Digital Brasileiro | Adiar | Certificado por empresa. Revisar cofre, acesso, validade e rotação antes de coletar PFX. |
| Municipio Brasileiro | Manter | Cadastro de município e código IBGE. Confirmar se existe cadastro nativo de UF e revisar a chave, hoje baseada no título. |
| Endpoint SEFAZ por UF | Adiar | Configuração de integração por UF e ambiente, dependente de provedor e operação homologada. |
| Nota Fiscal Eletronica | Adiar | Documento vinculado a `Sales Invoice`. Confirmar finalidade, chave, estado e evidência de transmissão antes de expor ações. |

### Contabilidade, tributos e Simples

| DocType atual | Proposta | Processo ou dependência a confirmar |
|---|---|---|
| Anexo do Simples Nacional | Adiar | Classificação por anexo e vigência, usada na apuração. |
| Apuracao de DAS | Adiar | Simulação por empresa e período. Validar entrada, resultado e vínculo com `Payment Entry`. |
| CFOP Brasileiro | Renomear para `Codigo CFOP` | Catálogo fiscal por código e vigência. Avaliar referência nos itens de compra e venda, que hoje usam Data. |
| CST COFINS | Manter | Catálogo de CST de COFINS. Conferir fonte e reutilização nos itens. |
| CST ICMS | Manter | Catálogo de CST de ICMS. Conferir fonte e reutilização nos itens. |
| CST PIS | Manter | Catálogo de CST de PIS. Conferir fonte e reutilização nos itens. |
| Empresa no Simples Nacional | Adiar | Enquadramento e histórico por `Company`. Definir a relação com o regime fiscal da empresa. |
| Faixa de Aliquota do Simples | Adiar | Faixas por anexo, vigência e fonte. Validar valores de fronteira. |
| Log de Alteracao de Lock Date | Reutilizar fechamento e histórico do ERPNext | Verificar a necessidade de trilha adicional em mudanças de bloqueio contábil. |
| Regra Tributaria BR | Adiar | Definir casos e vigência, com `Tax Rule` e modelos de imposto do ERPNext como referências para detectar duplicação. |

### Folha e eSocial

| DocType atual | Proposta | Processo ou dependência a confirmar |
|---|---|---|
| Evento eSocial | Adiar | Eventos por empresa, versão de leiaute, provedor e recibo. |
| Linha Tabela INSS | Adiar | Faixa filha de `Tabela INSS`, dependente de vigência. |
| Linha Tabela IRRF | Adiar | Faixa filha de `Tabela IRRF`, dependente de vigência. |
| Resumo FGTS e DARF | Adiar | Verificar se FGTS e DARF precisam de documentos ou guias distintos. |
| Tabela INSS | Adiar | Tabela anual e histórico de vigência. |
| Tabela IRRF | Adiar | Tabela vigente e relação com folha e outras retenções. |

### IRPF

| DocType atual | Proposta | Processo ou dependência a confirmar |
|---|---|---|
| Insight LM Studio da Declaracao IRPF | Adiar | Sugestão automatizada por declaração. Confirmar dados enviados, provedor e revisão humana. |
| Job MCP do IRPF | Adiar | Processamento vinculado a declaração e evidência. Confirmar idempotência, autoria e acesso. |
| Documento de Suporte do IRPF | Manter | Evidência vinculada à declaração, checklist e `File`. Conferir acesso no documento e no arquivo privado. |
| Bem e Direito do IRPF | Renomear para `Bem ou Direito do IRPF` | Registro patrimonial por declaração. Verificar se deve ser linha filha. |
| Campanha safra do IRPF | Renomear para `Campanha de IRPF` | Organização da temporada por escritório. Avaliar reaproveitamento de `Project`. |
| Checklist do IRPF | Manter | Controle de requisitos por declaração. Verificar se precisa de modelo reutilizável e histórico. |
| Declaracao IRPF | Renomear para `Declaracao de IRPF` | Registro principal do contribuinte por exercício. Validar chave, retificação, propriedade dos filhos e escopo de acesso. |
| Declaracao IRPF Anos Anteriores | Renomear para `Declaracao Anterior de IRPF` | Filho que referencia exercícios anteriores. Atualizar a tabela no registro principal. |
| Deducao de Dependente do IRPF | Manter | Filho com dados de dependentes. Conferir regras por exercício e permissões do pai. |
| Deducao de Despesa Medica Saude do IRPF | Renomear para `Despesa Medica do IRPF` | Relacionar à declaração e ao documento de suporte. Validar se o registro precisa existir fora do pai. |
| Deducao de Instrucao Educacao do IRPF | Renomear para `Despesa de Instrucao do IRPF` | Filho de despesas de instrução. Validar vínculo ao beneficiário. |
| Deducao de Pensao Alimenticia do IRPF | Renomear para `Pensao Alimenticia do IRPF` | Filho com pagamentos e beneficiário. |
| Deducao de Previdencia Privada PGBL FAPI | Renomear para `Previdencia Dedutivel do IRPF` | Filho para contribuições, com modalidade explícita no formulário. |
| Divida e Onus Real do IRPF | Manter | Filhos com dívida, credor e posição por período. |
| Doacoes Efetuadas Incentivadas e Comuns | Renomear para `Doacao Efetuada no IRPF` | Filho com tipo da doação. Conferir tratamento por exercício. |
| Faixa da Tabela Progressiva IRPF | Renomear para `Faixa Progressiva do IRPF` | Filha da regra anual. Confirmar limites e vigência. |
| Ganhos de Capital e Renda Variavel Consolidado | Adiar | Verificar se são fluxos separados antes de consolidar o modelo. |
| Historico de tempo por estagio operacional da declaraca | Renomear para `Historico de Etapa do IRPF` | Histórico de transições por declaração e usuário. Verificar se a trilha padrão cobre o cálculo de duração. |
| Log de Importacao da Declaracao IRPF | Renomear para `Importacao de Declaracao de IRPF` | Rastrear arquivo, autoria e resultado, com acesso privado. |
| Packet de revisao do contador D6b | Renomear para `Pacote de Revisao do IRPF` | Revisão pelo contador, com pendências e documentos vinculados. |
| Packet de revisao do contador D6b Documentos-Chave | Renomear para `Documento da Revisao do IRPF` | Filho do pacote de revisão e referência à evidência. |
| Packet de revisao do contador D6b Pendencias Abertas no | Renomear para `Pendencia da Revisao do IRPF` | Filho do pacote de revisão e referência à pendência. |
| Pagamentos Efetuados Informativos | Renomear para `Pagamento Declarado no IRPF` | Filho com pagamento e beneficiário. |
| Pedido de documento ao contribuinte | Renomear para `Solicitacao de Documento do IRPF` | Solicitação ligada ao contribuinte, checklist e pendência. |
| Pendencia operacional do IRPF | Renomear para `Pendencia do IRPF` | Acompanhamento da resolução por declaração e responsável. Conferir uso de `Task` ou `ToDo`. |
| Regra Anual de IRPF tabela progressiva deducoes | Renomear para `Regra Anual do IRPF` | Regras por exercício com referências a faixas e deduções. |
| Regra parametrizavel de divergencia do IRPF | Adiar | Requer exemplos reais de divergência e critérios de revisão. |
| Rendimento Isento Nao Tributavel | Renomear para `Rendimento Isento do IRPF` | Filho por fonte e categoria. Preservar a categoria regulamentar nos rótulos e validar o leiaute. |
| Rendimento Sujeito a Tributacao Exclusiva Definitiva | Renomear para `Rendimento de Tributacao Exclusiva` | Filho fiscal com categoria e fonte. |
| Rendimento Tributavel de Fonte PJ | Renomear para `Rendimento de Pessoa Juridica no IRPF` | Conferir se deve ser tabela filha e como rastrear fontes. |
| Rendimentos de PF e Exterior Carne-Leao | Renomear para `Rendimento de Pessoa Fisica ou Exterior` | Confirmar se os casos PF e exterior compartilham o mesmo ciclo. |

### Auditoria

| DocType atual | Proposta | Processo ou dependência a confirmar |
|---|---|---|
| Achado de Auditoria | Manter | Achado, responsável e evidência no trabalho de auditoria. |
| Assercao de Auditoria ISA 315 | Renomear para `Assercao de Auditoria` | Catálogo ligado a riscos e procedimentos. Registrar a referência normativa em campo próprio. |
| Calculo de Materialidade ISA 320 | Renomear para `Materialidade de Auditoria` | Base de cálculo, premissas, revisão e fonte normativa por trabalho. |
| Conector ERP Externo | Adiar | Conexão externa com escopo, autenticação e leitura controlada. |
| Engagement de Auditoria | Renomear para `Trabalho de Auditoria` | Registro principal do trabalho, equipe, cliente e materialidade. |
| Engagement de Auditoria Equipe | Renomear para `Membro da Equipe de Auditoria` | Filho do trabalho ligado a `User`. |
| Evidencia de Auditoria | Manter | Evidência vinculada ao papel de trabalho, com controles sobre anexos. |
| Matriz de Riscos e Controles | Manter | Relação entre risco, controle e avaliação no trabalho de auditoria. |
| Papel de Trabalho | Renomear para `Papel de Trabalho de Auditoria` | Registro de execução, evidências, versões e revisão. |
| Papel de Trabalho Assercoes | Renomear para `Assercao do Papel de Trabalho` | Filho que vincula uma asserção ao papel de trabalho. |
| Procedimento de Auditoria | Manter | Procedimento ligado ao risco e papel de trabalho. |
| Procedimento de Auditoria Assercoes | Renomear para `Assercao do Procedimento de Auditoria` | Filho do procedimento com referência a asserção. |
| Risco de Auditoria ISA 315 | Renomear para `Risco de Auditoria` | Risco ligado ao trabalho e às asserções, com referência normativa. |
| Risco de Auditoria ISA 315 Assercoes | Renomear para `Assercao do Risco de Auditoria` | Filho do risco e referência a asserção. |
| Staging de Dados para Testes Substantivos | Adiar | Área de preparação para dados de terceiros. Definir origem, volume, acesso e descarte. |
| Template Risco Procedimento | Renomear para `Modelo de Procedimento por Risco` | Modelo reutilizável associado a riscos e asserções. |

Os renomes de pais e filhos devem ser tratados em conjunto. `Municipio Brasileiro` é alvo de Customer e Supplier. `Declaracao IRPF` também é alvo de `Task.irpf_declaracao_id` e de DocTypes de documentos e automação. `Engagement de Auditoria` é alvo de equipe, achados, risco, materialidade, papel de trabalho e procedimento. Em cada caso, revisar o nome JSON, a pasta e a classe do controller, os Links e Tables, o workspace e os papéis. Se houver dados em outro ambiente, verificar também referências por nome e preparar a migração antes de ativar qualquer renome.

<details>
<summary>Referências encontradas por renome</summary>

As referências abaixo são os alvos exatos em Links, Tables, Custom Fields e workspaces do código atual. Conferir também classe, pasta e módulo do controller de origem em cada renome.

- **Assercao de Auditoria ISA 315 → Assercao de Auditoria**. `Papel de Trabalho Assercoes` (`target_link`) · `Procedimento de Auditoria Assercoes` (`target_link`) · `Risco de Auditoria ISA 315 Assercoes` (`target_link`) · `Template Risco Procedimento` (`assertion_id`) · workspaces `Auditoria APT`
- **Bem e Direito do IRPF → Bem ou Direito do IRPF**. workspaces `Operações IRPF`
- **Calculo de Materialidade ISA 320 → Materialidade de Auditoria**. `Engagement de Auditoria` (`materiality_id`) · workspaces `Auditoria APT`
- **Campanha safra do IRPF → Campanha de IRPF**. workspaces `Operações IRPF`
- **CFOP Brasileiro → Codigo CFOP**. workspaces `Contabilidade e Tributos Brasileiros`
- **Declaracao IRPF → Declaracao de IRPF**. `Bem e Direito do IRPF` (`declaracao_id`) · `Checklist do IRPF` (`declaracao_id`) · `Declaracao IRPF` (`previous_declaracao_id`) · `Declaracao IRPF Anos Anteriores` (`parent_link`, `target_link`) · `Deducao de Dependente do IRPF` (`declaracao_id`) · `Deducao de Despesa Medica Saude do IRPF` (`declaracao_id`) · `Deducao de Instrucao Educacao do IRPF` (`declaracao_id`) · `Deducao de Pensao Alimenticia do IRPF` (`declaracao_id`) · `Deducao de Previdencia Privada PGBL FAPI` (`declaracao_id`) · `Divida e Onus Real do IRPF` (`declaracao_id`) · `Doacoes Efetuadas Incentivadas e Comuns` (`declaracao_id`) · `Documento de Suporte do IRPF` (`declaracao_id`) · `Ganhos de Capital e Renda Variavel Consolidado` (`declaracao_id`) · `Historico de tempo por estagio operacional da declaraca` (`declaracao_id`) · `Insight LM Studio da Declaracao IRPF` (`declaracao_id`) · `Job MCP do IRPF` (`declaracao_id`) · `Log de Importacao da Declaracao IRPF` (`declaracao_id`, `source_declaracao_id`) · `Packet de revisao do contador D6b` (`declaracao_id`) · `Pagamentos Efetuados Informativos` (`declaracao_id`) · `Pedido de documento ao contribuinte` (`declaracao_id`) · `Pendencia operacional do IRPF` (`declaracao_id`) · `Rendimento Isento Nao Tributavel` (`declaracao_id`) · `Rendimento Sujeito a Tributacao Exclusiva Definitiva` (`declaracao_id`) · `Rendimento Tributavel de Fonte PJ` (`declaracao_id`) · `Rendimentos de PF e Exterior Carne-Leao` (`declaracao_id`) · `Task` (`irpf_declaracao_id`) · workspaces `Operações IRPF`
- **Declaracao IRPF Anos Anteriores → Declaracao Anterior de IRPF**. `Declaracao IRPF` (`historical_declaracao_ids`)
- **Deducao de Despesa Medica Saude do IRPF → Despesa Medica do IRPF**. workspaces `Operações IRPF`
- **Deducao de Instrucao Educacao do IRPF → Despesa de Instrucao do IRPF**. `Declaracao IRPF` (`deducao_instrucao_ids`)
- **Deducao de Pensao Alimenticia do IRPF → Pensao Alimenticia do IRPF**. `Declaracao IRPF` (`pensao_ids`)
- **Deducao de Previdencia Privada PGBL FAPI → Previdencia Dedutivel do IRPF**. `Declaracao IRPF` (`previdencia_ids`)
- **Doacoes Efetuadas Incentivadas e Comuns → Doacao Efetuada no IRPF**. `Declaracao IRPF` (`doacao_ids`)
- **Engagement de Auditoria → Trabalho de Auditoria**. `Achado de Auditoria` (`engagement_id`) · `Calculo de Materialidade ISA 320` (`engagement_id`) · `Conector ERP Externo` (`engagement_id`) · `Engagement de Auditoria Equipe` (`parent_link`) · `Matriz de Riscos e Controles` (`engagement_id`) · `Papel de Trabalho` (`engagement_id`) · `Procedimento de Auditoria` (`engagement_id`) · `Risco de Auditoria ISA 315` (`engagement_id`) · `Staging de Dados para Testes Substantivos` (`engagement_id`) · workspaces `Auditoria APT`
- **Engagement de Auditoria Equipe → Membro da Equipe de Auditoria**. `Engagement de Auditoria` (`team_ids`)
- **Faixa da Tabela Progressiva IRPF → Faixa Progressiva do IRPF**. `Regra Anual de IRPF tabela progressiva deducoes` (`bracket_ids`)
- **Historico de tempo por estagio operacional da declaraca → Historico de Etapa do IRPF**. workspaces `Operações IRPF`
- **Log de Importacao da Declaracao IRPF → Importacao de Declaracao de IRPF**. workspaces `Operações IRPF`
- **Packet de revisao do contador D6b → Pacote de Revisao do IRPF**. `Packet de revisao do contador D6b Documentos-Chave` (`parent_link`) · `Packet de revisao do contador D6b Pendencias Abertas no` (`parent_link`) · workspaces `Operações IRPF`
- **Packet de revisao do contador D6b Documentos-Chave → Documento da Revisao do IRPF**. `Packet de revisao do contador D6b` (`documento_ids`)
- **Packet de revisao do contador D6b Pendencias Abertas no → Pendencia da Revisao do IRPF**. `Packet de revisao do contador D6b` (`pendencia_ids`)
- **Pagamentos Efetuados Informativos → Pagamento Declarado no IRPF**. `Declaracao IRPF` (`pagamento_ids`)
- **Papel de Trabalho → Papel de Trabalho de Auditoria**. `Achado de Auditoria` (`wp_id`) · `Evidencia de Auditoria` (`wp_id`) · `Matriz de Riscos e Controles` (`wp_id`) · `Papel de Trabalho` (`parent_id`) · `Papel de Trabalho Assercoes` (`parent_link`) · `Procedimento de Auditoria` (`wp_id`) · `Staging de Dados para Testes Substantivos` (`wp_id`) · workspaces `Auditoria APT`
- **Papel de Trabalho Assercoes → Assercao do Papel de Trabalho**. `Papel de Trabalho` (`assertion_ids`)
- **Pedido de documento ao contribuinte → Solicitacao de Documento do IRPF**. workspaces `Operações IRPF`
- **Pendencia operacional do IRPF → Pendencia do IRPF**. `Packet de revisao do contador D6b Pendencias Abertas no` (`target_link`) · `Pedido de documento ao contribuinte` (`pendencia_id`) · workspaces `Operações IRPF`
- **Procedimento de Auditoria Assercoes → Assercao do Procedimento de Auditoria**. `Procedimento de Auditoria` (`assertion_ids`)
- **Regra Anual de IRPF tabela progressiva deducoes → Regra Anual do IRPF**. `Faixa da Tabela Progressiva IRPF` (`rule_id`) · workspaces `Operações IRPF`
- **Rendimento Isento Nao Tributavel → Rendimento Isento do IRPF**. `Declaracao IRPF` (`rendimento_isento_ids`)
- **Rendimento Sujeito a Tributacao Exclusiva Definitiva → Rendimento de Tributacao Exclusiva**. `Declaracao IRPF` (`rendimento_exclusivo_ids`)
- **Rendimento Tributavel de Fonte PJ → Rendimento de Pessoa Juridica no IRPF**. workspaces `Operações IRPF`
- **Rendimentos de PF e Exterior Carne-Leao → Rendimento de Pessoa Fisica ou Exterior**. `Declaracao IRPF` (`rendimento_pf_ids`)
- **Risco de Auditoria ISA 315 → Risco de Auditoria**. `Matriz de Riscos e Controles` (`risk_id`) · `Procedimento de Auditoria` (`risk_id`) · `Risco de Auditoria ISA 315 Assercoes` (`parent_link`) · workspaces `Auditoria APT`
- **Risco de Auditoria ISA 315 Assercoes → Assercao do Risco de Auditoria**. `Risco de Auditoria ISA 315` (`assertion_ids`)
- **Template Risco Procedimento → Modelo de Procedimento por Risco**. workspaces `Auditoria APT`

</details>

## Campos, workspaces e autorização

| Alvo | Campos no setup | Encaminhamento |
|---|---:|---|
| Company | 5 | Conferir o `tax_id` nativo, regime e inscrição estadual. Separar certificado e marcador de sincronização do cadastro inicial. |
| Customer e Supplier | 8 cada | Conferir identificador fiscal, tipo de pessoa, inscrições e município. Adiar contadores de IRPF e sincronização até existir fluxo que os atualize. |
| Sales Invoice e Purchase Invoice | 2 cada | Validar natureza e finalidade com um documento real de cada tipo. |
| Sales Invoice Item e Purchase Invoice Item | 5 cada | Confirmar fonte e vigência de CFOP, CST e NCM. Definir o vínculo com os catálogos BR. |
| Sales Taxes and Charges e Purchase Taxes and Charges | 3 cada | Examinar se CFOP, CST e tipo de imposto pertencem ao item, à linha tributária ou a ambos no caso real. |
| Task | 2 | Rever se a ligação com IRPF é necessária e se preserva o acesso da declaração. |
| State | 1 | Ausente na base v16 de homologação. Avaliar `Address.state` com valores controlados ou um cadastro de UF antes de introduzir um Link. |

Os nove workspaces exportados estão públicos e sem papéis declarados. Revisar sua exposição por público antes de disponibilizar módulos incompletos. O setup declara oito papéis. Quatro são papéis especializados (`BR Administrator`, `BR Audit Partner`, `BR Manager`, `BR User`) e quatro coincidem com papéis padrão (`Accounts Manager`, `Accounts User`, `HR Manager`, `System Manager`). A instalação pula papéis já existentes.

Vários registros de IRPF dão leitura, edição e exportação ao papel amplo `BR User`. O pacote não declara filtros de consulta ou verificações por documento em `hooks.py`. Um site por cliente protege a fronteira entre clientes. Se equipes do mesmo site tiverem carteiras distintas, é necessário verificar a autorização por contribuinte, declaração ou trabalho também dentro do site, inclusive em anexos e exportações. O formulário de certificado recebe PFX por anexo e guarda `senha` em campo `Data`. O papel `BR Manager` pode ler, exportar, imprimir e compartilhar o registro. O conector de ERP tem `password_key` também como `Data`. Bloquear a entrada de PFX, senhas reais e credenciais antes de definir armazenamento protegido, acesso e rotação.

Na declaração de IRPF, `_check_cpf_formato` retorna sem validar e as quatro ações de estado chamam uma transição com `allowed="*"`. O fluxo aceita registrar entrega a partir de rascunho no controller. Antes de abrir o IRPF, definir transições, requisitos de cada etapa e responsabilidades de preparação, revisão e aprovação. Nas versões iniciais de cadastro e documentos, restringir o acesso aos módulos sensíveis ou incompletos que vêm no mesmo pacote.

<details>
<summary>Identificadores dos campos e workspaces</summary>

- Company tem `regime_tributario`, `tax_id`, `inscricao_estadual`, `br_cnpj_last_sync` e `certificado_id`.
- Customer e Supplier têm `tax_id`, `tipo_pessoa`, `ie`, `im`, `municipio_id`, `br_cnpj_last_sync`, `irpf_declaracao_count` e `irpf_task_count`, em cada cadastro.
- Sales Invoice e Purchase Invoice têm `natureza_operacao` e `finalidade_emissao`, em cada documento.
- Sales Invoice Item e Purchase Invoice Item têm `cfop`, `cst_icms`, `cst_pis`, `cst_cofins` e `ncm`, em cada tabela filha.
- Sales Taxes and Charges e Purchase Taxes and Charges têm `tipo_imposto`, `cst` e `cfop`, em cada tabela filha.
- Task tem `irpf_declaracao_id` e `irpf_declaracao_count`. State tem `br_ibge_code`.
- Os workspaces no código são Base Brasileira, Contabilidade e Tributos Brasileiros, Documentos Fiscais Brasileiros, Conformidade Fiscal Brasileira, Folha e eSocial, Operações IRPF, Documentos IRPF, Automação IRPF (integrações opcionais) e Auditoria APT.

</details>

## Evidências da homologação

Execução em 6 de dezembro de 2026 no bench local `kalkulisto-br-hml.localhost`, registrado no Frappe Manager. Os sites A (`kalkulisto-br-hml.localhost`) e B (`kalkulisto-br-hml-b.localhost`) usaram bancos distintos. O segundo banco partiu de um backup da base ERPNext limpa do primeiro site, anterior à instalação do BR. A homologação usou somente dados sintéticos.

As revisões conferidas foram Frappe **16.63.1** (`042b58972f7c9292cbf629e4fbac336d29391195`), ERPNext **16.62.0** (`76df2a3f07707d8741862b28f2dfa18078763580`) e Python **3.14.2**, iguais às do site raiz. Após falta de espaço durante o primeiro build, o bench de teste foi movido para o Toshiba. A compilação concluída usou os serviços e o Compose da homologação.

| Verificação | Site A | Site B |
|---|---|---|
| Instalação limpa do BR e duas migrações consecutivas | Passou | Passou |
| Comparação entre primeira e segunda migração | Metadados iguais | Metadados iguais |
| Registro e importação dos controllers | 67 de 67 | 67 de 67 |
| Referências verificadas nos DocTypes | 108 Links, 14 Tables e 7 Table MultiSelect com alvos válidos | Mesmo resultado |
| Campos customizados aplicados | 40 de 44 | 40 de 44 |
| Desk autenticado e carregamento dos workspaces | HTTP 200 e 9 de 9 | HTTP 200 e 9 de 9 |
| Operador BR User lendo município e anexo privado do próprio site | HTTP 200 em ambos, conteúdo confirmado | Mesmo resultado |
| Operador BR User tentando listar Nota Fiscal Eletronica | HTTP 403 | HTTP 403 |
| Consulta ao documento e ao arquivo privado do outro site | HTTP 404 e HTTP 403, respectivamente | Mesmo resultado |
| Reutilização do cookie de sessão do outro site | HTTP 403 | HTTP 403 |

O teste automatizado existente passou no site A com `bench --site kalkulisto-br-hml.localhost run-tests --app kalkulisto_br`. A conferência adicional comparou o inventário com o registro do Bench, importou cada controller e inspecionou as referências dos metadados efetivos. A comparação das migrações cobriu DocTypes, controllers, referências, workspaces, papéis e propriedades dos campos do setup. Os testes HTTP usaram o backend local com sessões temporárias e arquivos privados sintéticos. As sessões de teste foram removidas ao final. O proxy local também serviu o bundle do Desk com HTTP 200.

O instalador reutilizou `Company.tax_id`, `Customer.tax_id` e `Supplier.tax_id`, já nativos no ambiente, e pulou `State.br_ibge_code` porque o alvo `State` não existe nessa base. O resultado foi o mesmo nos dois sites. Os oito papéis declarados estavam presentes após a instalação.

### Comportamento observado e pendências por fluxo

| Área | Resultado | Encaminhamento |
|---|---|---|
| Cadastro brasileiro | Falhou para municípios homônimos. Dois códigos e UFs sintéticos com o mesmo título colidiram na chave `field:title`. | Usar uma chave estável baseada no identificador oficial e preservar o nome para exibição. Validar dados, vínculos de UF e casos reais de cadastros antes da liberação. |
| Classificação fiscal em compras e vendas | Campos e metadados comprovados. | Pendente um caso real de venda e um de compra, incluindo catálogos, vigência e persistência no documento salvo. |
| NF-e, SPED e Simples | Pendente de caso real e implementação das operações identificadas. | Definir fontes e critérios próprios. Revisar o suporte a segredos antes de habilitar integrações. |
| Folha e eSocial | Pendente de caso real, HRMS e leiaute quando aplicáveis. | Validar a divisão de responsabilidades entre cálculo de folha, registros BR e contabilização. |
| IRPF | Falhou na validação do fluxo. A aplicação aceitou um CPF sintético inválido e deixou um operador BR User gravar `entregue` diretamente de `rascunho`. | Implementar a validação e a transição com papéis e pré-condições explícitos. Exercitar a separação entre preparador e revisor. O registro sintético desse teste foi revertido. |
| Auditoria | Pendente de caso real e revisão de autorização. | Confirmar ciclo do trabalho, equipe, evidência, aprovações e acesso às exportações. |

O resultado comprova instalação e parte da integração estrutural com o ERPNext. A próxima entrega proposta é sanear a base de cadastro e validar os dois casos de documentos fiscais. A definição da primeira versão liberável fica condicionada aos resultados desses casos, à correção dos bloqueios do escopo escolhido e à restrição dos módulos adiados.

