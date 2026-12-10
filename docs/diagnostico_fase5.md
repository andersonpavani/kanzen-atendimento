# Kanzen — Diagnóstico inicial da Fase 5

**Data:** 10/12/2026  
**Escopo:** auditoria das Fases 1–4 antes de qualquer alteração da Fase 5.  
**Base auditada:** 296 testes de backend passando, `ruff check` sem erros, `tsc -b` e
`npm run build` sem erros. `alembic current` em `0005_comments_files_notifs`.

Este documento registra os problemas encontrados na auditoria inicial. O estado final de
cada item (corrigido, documentado ou pendente) está no relatório da Fase 5 e em
[`estado_projeto.md`](estado_projeto.md).

## Legenda de severidade

- **CRÍTICO:** perda de dados, comprometimento de segurança ou indisponibilidade grave.
- **ALTO:** compromete funcionalidade importante ou integridade dos dados.
- **MÉDIO:** prejudica experiência, confiabilidade ou manutenção.
- **BAIXO:** acabamento ou melhoria pontual.

## 1. Problemas funcionais

| # | Severidade | Problema |
| --- | --- | --- |
| F1 | MÉDIO | Reordenação no Kanban: ao arrastar um card uma posição para baixo (sobre o card imediatamente inferior), o cálculo de vizinhos podia manter o card na posição original. |
| F2 | MÉDIO | Usuário criado/atualizado com nome composto apenas por espaços era aceito pela API (o campo tinha `min_length` antes do `strip`). |
| F3 | BAIXO | Alternância de situação de usuários e clientes não exibia erro em caso de falha (nem feedback de sucesso); a lista podia parecer atualizada sem ter sido. |
| F4 | BAIXO | Não havia tratamento global de erro de renderização no React (tela branca em erro inesperado). |
| F5 | BAIXO | Atendimento cujo responsável foi desativado podia aparecer sem nome no formulário de edição, pois a lista usada no seletor contém apenas usuários ativos. |
| F6 | BAIXO | Reabertura/cancelamento dependiam apenas da interface para esconder ações inválidas; o backend já validava, mas faltavam testes explícitos de alguns casos-limite. |

## 2. Problemas de arquitetura

| # | Severidade | Problema |
| --- | --- | --- |
| A1 | ALTO | `migrations/env.py` importava apenas parte dos models. `alembic revision --autogenerate` poderia propor a remoção de `notifications`, `ticket_attachments` e `ticket_comments`. |
| A2 | ALTO | `alembic check` acusava divergência entre models e banco: nomes de índices únicos (`ix_*` nos models, `uq_*` nas migrations) e índices trigram existentes apenas nas migrations. Um autogenerate futuro tentaria remover/recriar índices. |
| A3 | MÉDIO | Regras de integridade essenciais eram garantidas só na aplicação: `IN_PROGRESS` sem responsável, `COMPLETED` sem data/usuário e `CANCELLED` sem data/usuário/justificativa não tinham constraint no banco. |
| A4 | BAIXO | A auditoria de uma Sprint excluída permanece no banco (`sprint_events.sprint_id = NULL`), mas não há consulta global para ela. O dado é preservado, porém não é navegável pela interface. |

## 3. Problemas de segurança

| # | Severidade | Problema |
| --- | --- | --- |
| S1 | ALTO | WebSocket de notificações não era encerrado quando o usuário era desativado e não expirava junto com o access token. Uma conexão já autenticada podia continuar recebendo notificações. |
| S2 | ALTO | Login não tinha limitação de tentativas (proteção contra força bruta). |
| S3 | MÉDIO | Senha alterada por administrador e usuário desativado não revogavam os refresh tokens existentes. O acesso era bloqueado pelas verificações, mas as sessões permaneciam válidas no banco. |
| S4 | MÉDIO | Rotação de refresh token não usava lock na linha; duas renovações simultâneas podiam competir e, no melhor caso, derrubar todas as sessões, ou no pior, produzir mais de um token válido. |
| S5 | MÉDIO | Logs de erro de banco usavam `logger.exception`, podendo registrar SQL e parâmetros com conteúdo de descrições/comentários. |
| S6 | MÉDIO | Ausência de identificador de requisição e de log de acesso estruturado; erros inesperados não eram correlacionáveis. |
| S7 | MÉDIO | CORS permitia qualquer método/cabeçalho. Não havia cabeçalhos de segurança no backend nem CSP/servidor de produção no frontend. |
| S8 | MÉDIO | Não havia limite de tamanho total da requisição de upload no backend (o limite era por arquivo; a lista podia somar centenas de MiB). |
| S9 | BAIXO | Login de usuário inexistente não executava verificação de hash, permitindo inferência de existência de conta por tempo de resposta. |
| S10 | BAIXO | `decode_access_token` não validava o formato do `sub` nem a presença de `exp`, podendo gerar erro interno em token assinado com payload inesperado. |
| S11 | BAIXO | Documentação OpenAPI/Swagger habilitada por padrão também em produção, sem chave de configuração para desligar. |
| S12 | BAIXO | Sem cabeçalhos de segurança/CSP no servidor de frontend (não existia servidor de produção). |

## 4. Problemas de desempenho

| # | Severidade | Problema |
| --- | --- | --- |
| P1 | MÉDIO | Bundle inicial de 1,27 MB (393 kB gzip), sem code splitting por rota; Tiptap e dnd-kit entravam no carregamento inicial. |
| P2 | BAIXO | Notificações recentes eram consultadas no carregamento da aplicação mesmo com o painel fechado (custo pequeno, mas evitável). |
| P3 | BAIXO | `refresh_tokens` cresce indefinidamente (tokens expirados/revogados) sem rotina de limpeza. |
| P4 | BAIXO | Uploads são sequenciais por requisição (comportamento aceitável), mas não havia limite total de corpo nem teste de carga registrado. |

Consultas revisadas: listagens usam paginação, joins e índices existentes; relacionamentos
usam `selectin` (quantidade constante de consultas por página) e não foi identificado N+1
crítico com os dados atuais. `EXPLAIN ANALYZE` das listagens em base pequena não mostrou
gargalo. O gargalo real de carga só pode ser medido com volume sintético — feito na Fase 5.

## 5. Problemas de usabilidade e acessibilidade

| # | Severidade | Problema |
| --- | --- | --- |
| U1 | MÉDIO | Kanban só aceitava drag-and-drop por ponteiro; não havia alternativa por teclado. |
| U2 | BAIXO | Tabelas de clientes/usuários e a lista de abas do detalhe podiam estourar a largura em telas pequenas sem rolagem explícita. |
| U3 | BAIXO | Linhas clicáveis da tabela de Sprints não eram acessíveis por teclado (o nome não era link). |
| U4 | BAIXO | Botão de fechar diálogo tinha texto acessível em inglês (“Close”). |
| U5 | BAIXO | Não havia link “pular para o conteúdo” nem `aria-expanded` no botão do menu mobile. |
| U6 | BAIXO | Mensagens de erro de operações de status (usuários/clientes) não eram exibidas. |

## 6. Problemas de infraestrutura

| # | Severidade | Problema |
| --- | --- | --- |
| I1 | ALTO | Não existia configuração de produção: o Compose atual sobe Vite dev server, Uvicorn com `--reload`, `ENVIRONMENT=development` fixo e publica a porta do PostgreSQL. |
| I2 | ALTO | Não existiam imagens/Dockerfiles de produção com usuário não-root, sem reload e com frontend estático. |
| I3 | MÉDIO | Backend e frontend não tinham healthcheck no Compose; `depends_on` do frontend não aguardava o backend saudável. |
| I4 | MÉDIO | Sem `client_max_body_size` no servidor web de produção, uploads acima de 1 MB seriam rejeitados pelo Nginx. |
| I5 | MÉDIO | Sem rotação/limite de logs dos containers. |
| I6 | BAIXO | Sem política de reinício/limpeza para o volume de anexos e sem verificação de integridade banco ↔ arquivos. |
| I7 | BAIXO | Repositório Git ainda sem nenhum commit (todos os arquivos não rastreados). |

## 7. Problemas de documentação

| # | Severidade | Problema |
| --- | --- | --- |
| D1 | ALTO | Não existia `docs/estado_projeto.md`. |
| D2 | ALTO | Não existia documentação de implantação de produção, atualização e rollback. |
| D3 | ALTO | Não existia documentação operacional (operação diária, administração, manutenção). |
| D4 | ALTO | Backup/restauração estavam apenas esboçados no README, sem script, retenção, consistência ou teste de restauração. |
| D5 | MÉDIO | README não refletia as decisões/limitações da Fase 5 nem o procedimento de produção. |
| D6 | BAIXO | Não havia documento específico de diagnóstico/relatório da Fase 5. |

## 8. Cobertura de testes

| Área | Situação inicial |
| --- | --- |
| Backend | 296 testes passando; boa cobertura de regras de negócio, concorrência, uploads, notificações e WebSocket. |
| Autorização | Coberta em grande parte; faltavam testes de revogação por senha/desativação, rate limit, expiração/desativação do WebSocket e constraints de banco. |
| Frontend | Nenhum teste automatizado; sem infraestrutura de testes instalada. |
| Migrações | Testadas por execução em banco vazio; não havia verificação automática de drift (`alembic check`). |
| Restauração | Nenhum teste real de restauração. |
| Carga | Nenhum teste de carga/concorrência HTTP registrado além dos testes de concorrência do pytest. |
| E2E | Não há infraestrutura de navegador (Playwright) no projeto. |

## 9. Itens que exigem decisão ou autorização

Nenhum dos problemas acima exige mudança de requisito funcional, remoção de
funcionalidade, novo módulo de negócio ou troca de tecnologia. As correções propostas são
de consolidação, segurança, integridade, observabilidade, infraestrutura e documentação.

Duas decisões permanecem conscientemente mantidas por serem regras já aprovadas:

1. **Senha mínima de 4 caracteres**, sem exigência de complexidade (decisão registrada na
   Fase 1). Não foi alterada.
2. **Refresh token reutilizado revoga todas as sessões** (detecção de roubo). A correção de
   concorrência preserva essa regra e adiciona serialização; o frontend passa a coordenar
   renovações entre abas para reduzir falsos positivos.
