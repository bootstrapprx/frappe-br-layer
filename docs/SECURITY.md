# Segurança e privacidade — revisão pendente

## Dados e ameaças

O app pode lidar com CPF/CNPJ, endereço, dados financeiros de IRPF, documentos pessoais, folha, XML fiscal, evidências de auditoria e certificados. Trate esse conteúdo como sensível e aplique minimização, segregação por empresa/cliente, controle de acesso e retenção definida. Este documento não certifica conformidade com LGPD ou outra obrigação.

## Controles já presentes e limites

- `install.py` cria roles e Custom Fields idempotentemente; campos nativos duplicados são ignorados. Isso é conveniência de instalação, não autorização por registro.
- Permissões DocType estruturais derivadas das ACLs Odoo não reproduzem `ir.rule`. Algumas permissões geradas são amplas e alguns controllers expõem métodos de ação com stubs/transições sugeridas. É necessário revisar a matriz de menor privilégio antes de uso.
- Não foi implementado nem testado isolamento multiempresa abrangente. `permission_query_conditions`, `has_permission`, ownership dos filhos, APIs whitelisted, relatórios, exports, anexos e jobs precisam de revisão/implementação.
- Certificados/senhas, consultas CEP/CNPJ, SEFAZ, eSocial, inbox e IA/MCP não são considerados integrações produtivas deste pacote. Não armazenar segredos em campos comuns, parâmetros legíveis ou logs.
- O teste automatizado existente testa importabilidade dos controllers; não cobre autorização, confidencialidade, cálculos, payloads externos ou LGPD.

## Requisitos antes de produção

1. Definir papéis por função (preparador, revisor, aprovador, administrador) e permissões de leitura/escrita/exportação por empresa e por declaração/engagement.
2. Implementar controles server-side em acessos diretos e indiretos, inclusive documentos filhos, anexos, imports, métodos whitelisted, relatórios, API REST e background jobs; verificar tentativas de reatribuição entre clientes.
3. Criar testes de dois tenants: acesso permitido ao próprio escopo e negado a registros, anexos e arquivos de outra empresa. Testar também admin e acessos excecionais explicitamente aprovados.
4. Definir criptografia em repouso/trânsito, armazenamento de chaves/certificados, rotação/revogação, segregação de segredos e política de backup/restauração.
5. Limitar conteúdo de logs; manter trilha imutável/apropriada de alterações e acessos quando requerida; definir retenção, descarte e acesso a exportações.
6. Rever dependências, endpoints, proteção contra SSRF, timeout, rate-limit, retries, importação de arquivos, SQL/read-only e dados enviados a provedores externos/IA.
7. Fazer revisão independente de segurança/privacidade e aprovar juridicamente/fiscalmente o escopo aplicável antes do go-live.

## Critérios de aceite

Não considerar seguro por apenas ocultar botões ou derivar papéis do Odoo. A autorização deve ser conferida no servidor e validada em fluxos de UI, REST, jobs e arquivos. Nenhum código de certificado/integração deve ser habilitado sem modelo de segredo, contrato técnico e teste de homologação documentados.
