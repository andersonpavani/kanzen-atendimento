# Kanzen — Relatório Técnico da Fase 5

**Data:** 10/12/2026  
**Escopo:** consolidação, qualidade, segurança e preparação para produção das Fases 1–4.  
**Resultado:** **APTO COM RESSALVAS** para uso interno controlado.

## 1. Diagnóstico inicial

O diagnóstico completo, produzido antes das alterações, está em
[`diagnostico_fase5.md`](diagnostico_fase5.md). Resumo por severidade:

| Severidade | Quantidade inicial | Situação final |
| --- | --- | --- |
| CRÍTICO | 0 | 0 |
| ALTO | 10 | Corrigidos |
| MÉDIO | 15 | Corrigidos ou documentados |
| BAIXO | 20 | Corrigidos, documentados ou aceitos |

Nenhum problema exigiu alteração de requisito funcional, remoção de funcionalidade ou troca
de tecnologia.

## 2. Problemas identificados e tratamento

### ALTO (todos corrigidos)

1. `migrations/env.py` não importava todos os models → autogenerate poderia remover tabelas.
2. Drift de índices entre models e migrations → `alembic check` falhava.
3. WebSocket não expirava com o access token nem era encerrado na desativação do usuário.
4. Login sem limitação de tentativas.
5. Ambientes de desenvolvimento e produção não estavam separados no Compose.
6. Não existiam imagens/servidor de produção (Vite dev + Uvicorn `--reload`, banco exposto).
7. Backup/restauração não automatizados e nunca testados.

### MÉDIO (principais)

- Rotação de refresh token sem lock e sem coordenação entre abas.
- Sessões não revogadas em troca de senha/desativação.
- Logs de erro de banco podendo registrar SQL/parâmetros sensíveis.
- Ausência de request ID, saúde de readiness e cabeçalhos de segurança.
- CORS amplo e ausência de CSP no frontend.
- Ausência de limite total de upload.
- Regras de integridade do ciclo de vida sem constraints no banco.
- Reordenação do Kanban falhando ao descer uma posição.
- Falta de alternativa de teclado no drag-and-drop.
- Bundle inicial sem code splitting.

### BAIXO

- Nome de usuário composto só por espaços aceito pela API.
- Erros silenciosos ao ativar/desativar usuários/clientes.
- Ausência de `ErrorBoundary` e de skip link.
- Tabelas/abas sem rolagem em telas pequenas.
- Texto acessível de fechar diálogo em inglês.
- Falta de validação de dígitos do CNPJ no formulário.
- Token expirado/usuário inativo não encerrando a sessão local em todos os caminhos.
- `purge` de tokens e verificação de integridade inexistentes na CLI.
- Documentação operacional e de produção ausente.

## 3. Correções realizadas

### Segurança e sessão

- Rate limit de login por IP+e-mail e por IP, com `429` + `Retry-After`.
- Verificação de hash descartável para e-mail inexistente (reduz enumeração por tempo).
- Validação de `sub` UUID e `exp` no access token.
- Lock de linha no refresh token (`FOR UPDATE`) e Web Locks no frontend entre abas.
- Revogação de refresh tokens em troca de senha e desativação.
- WebSocket: expira com o token (4408), fecha usuário inativo (4403), verifica atividade no
  heartbeat e encerra conexões na desativação.
- 403 de usuário inativo encerra a sessão local no frontend.
- CORS restrito, `X-Request-ID`, headers de segurança, `no-store` na API, CSP e limites no
  Nginx, limite total de corpo no backend.
- Erros de banco logados sem SQL/parâmetros.

### Integridade e banco

- `0006_integrity`: `IN_PROGRESS` exige responsável; `COMPLETED` exige data/usuário;
  `CANCELLED` exige data/usuário/justificativa; pares data/usuário consistentes.
- Models alinhados aos nomes de índices das migrations; `alembic check` limpo.
- `migrations/env.py` importa todos os models.
- Migrations testadas em banco vazio, banco existente, downgrade e re-upgrade.

### Funcional e UX

- Cálculo de vizinhos no Kanban corrigido para movimento de uma posição para baixo.
- Sensores de teclado no dnd-kit; foco/aria/skip link; tabelas e abas com rolagem.
- Feedback de sucesso/erro em ativação/desativação de usuários e clientes.
- Validação de CNPJ no formulário.
- `ErrorBoundary` global.
- Filtro de situação do histórico do cliente inclui todas as filas do Kanban.
- Responsável inativo aparece identificado no formulário de edição.
- Editor Tiptap carregado sob demanda no popover; code splitting por rota.
- Botão de fechar diálogo em português.

### Operação

- `check-integrity`, `purge-refresh-tokens` e `purge-attachments` na CLI.
- Health `live`/`ready` e healthchecks nos containers.
- Logs JSON com request ID e rotação de logs.

## 4. Arquivos e módulos alterados

**Backend:** `app/core/{config,security,exceptions,middleware,rate_limit}.py`,
`app/api/v1/endpoints/{auth,health,notifications_ws}.py`, `app/main.py`,
`app/models/{client,user,refresh_token,ticket,notification}.py`,
`app/schemas/user.py`, `app/services/{auth_service,user_service}.py`,
`app/realtime/hub.py`, `app/cli.py`, `migrations/env.py`,
`migrations/versions/0006_integrity_constraints.py`, testes e formatação.

**Frontend:** `App.tsx`, `main.tsx`, `lib/{api,utils}.ts`, `components/error-boundary.tsx`,
`components/{rich-text-preview,ui/dialog}.tsx`, `layouts/app-layout.tsx`,
`features/auth/auth-context.tsx`, `features/notifications/notification-bell.tsx`,
`features/sprints/sprint-board-page.tsx`, `features/users/users-page.tsx`,
`features/clients/{clients-page,client-detail-page}.tsx`,
`features/tickets/{ticket-detail-page,ticket-form}.tsx`,
`services/attachments.service.ts`, `vite.config.ts`, `package.json` e testes Vitest.

**Infraestrutura/scripts/docs:** `backend/Dockerfile.prod`, `frontend/Dockerfile.prod`,
`frontend/nginx.conf`, `docker-compose.yml`, `docker-compose.prod.yml`,
`backend/entrypoint.sh`, `scripts/backup.sh`, `scripts/restore.sh`,
`scripts/load_test.py`, `.env.example`, `README.md` e documentos em `docs/`.

## 5. Resultados dos testes

| Verificação | Resultado |
| --- | --- |
| Pytest | **307 passed** |
| Vitest | **6 passed** |
| Ruff lint | Sem erros |
| Ruff format | 97 arquivos formatados |
| ESLint | 0 erros, 4 warnings de fast-refresh (padrão shadcn) |
| TypeScript `tsc -b` | Sem erros |
| Build Vite | Sucesso; bundle inicial ~522 kB (167 kB gzip), Tiptap em chunk separado |
| `npm audit` / `pip-audit` | 0 vulnerabilidades |
| `alembic check` | Sem drift |
| Migrations | upgrade/downgrade/re-upgrade em banco vazio e existente |
| Docker dev | 3 serviços healthy |
| Docker prod | 3 serviços healthy; Uvicorn como UID 10001 |
| WebSocket via Nginx | autenticou e respondeu `pong` |
| Anexo via Nginx | download autenticado com bytes corretos |
| Restauração real | checksums OK, integridade OK, dados e anexo recuperados |

## 6. Teste de carga

Cenário isolado: 40 atendimentos, concorrência 8, cada iteração com criação, backlog → Sprint,
início de desenvolvimento, comentário, pesquisa e quadro.

- Tempo total: **1,398 s** (~28,6 atendimentos/s no fluxo completo).
- Erros: **0**.
- Numeração: 40 números distintos, sequência 1–40.
- p95: criar 67,66 ms; mover para Sprint 124,38 ms; iniciar desenvolvimento 127,96 ms;
  comentar 46,38 ms; pesquisar 51,29 ms; quadro 46,87 ms.
- Gargalo observado: serialização pelo lock da Sprint nas movimentações — comportamento
  intencional para preservar ordem/consistência. Não foi identificado gargalo de banco.

## 7. Backup e restauração

- Backup consistente de banco + anexos, com checksums, manifesto, revisão Alembic,
  retenção configurável e permissões restritas.
- Retenção não remove backups dentro dos volumes originais; destino configurável.
- Teste real em projeto Compose isolado: backup `20261210T175022Z`, `docker compose down -v`,
  restauração, healthcheck, `check-integrity` e validação de dados.
- Dados recuperados: 2 atendimentos, 1 anexo PNG (48 bytes, assinatura correta), 1 comentário,
  6 eventos e 1 card em desenvolvimento na Sprint.
- Evidência completa em [`backup_e_restauracao.md`](backup_e_restauracao.md).

## 8. Alterações de infraestrutura Docker

- Backend de produção sem reload, um worker, não-root (UID/GID 10001), healthcheck e
  `no-new-privileges`.
- Frontend multi-stage com Nginx fixado, SPA fallback, proxy `/api`/WS, CSP, gzip,
  `client_max_body_size 130m`.
- Compose de produção sem portas públicas de PostgreSQL/backend; dependências healthy.
- Healthchecks de backend/frontend; rotação de logs em todos os serviços.
- Entrypoint prepara o volume e aplica migrations antes do Uvicorn.

## 9. Documentação criada/atualizada

- `docs/diagnostico_fase5.md`
- `docs/estado_projeto.md`
- `docs/implantacao.md`
- `docs/operacao.md`
- `docs/backup_e_restauracao.md`
- `docs/decisoes_e_arquitetura.md` (seção da Fase 5)
- `README.md`
- Este relatório.

## 10. Pendências e riscos conhecidos

| Item | Severidade | Observação |
| --- | --- | --- |
| Testes E2E de navegador | MÉDIO | Não há Playwright; fluxos cobertos por API/unitários e validação manual. |
| TLS em produção | MÉDIO | Deve ser configurado no proxy reverso; cookie `Secure` exige HTTPS. |
| Backup agendado | BAIXO | Scripts prontos; agendamento por cron/systemd é operacional. |
| Limpeza agendada de tokens/anexos | BAIXO | CLI pronta; agendar conforme política. |
| Escala horizontal | BAIXO | Hub WS e rate limiter em memória; uma instância. |
| Auditoria de Sprint excluída sem tela | BAIXO | Dado preservado no banco. |
| Descrição completa nas listagens | BAIXO | Payload pode crescer com descrições grandes; documentado. |
| Git sem commit inicial | BAIXO | Estado atual não versionado; recomenda-se commit antes da Fase 6. |

## 11. Recomendações para produção

1. Usar `docker-compose.prod.yml` com `.env` próprio, permissões `600` e segredos fortes.
2. Publicar apenas o Nginx, atrás de proxy TLS; configurar HSTS no terminador.
3. Definir `CORS_ORIGINS` com a URL pública exata e manter `SECURE_COOKIES=true`.
4. Agendar `scripts/backup.sh --consistent` e testar restauração mensalmente.
5. Agendar `check-integrity`, `purge-attachments` e `purge-refresh-tokens`.
6. Monitorar logs JSON, health/ready, espaço dos volumes e idade dos backups.
7. Não escalar múltiplas réplicas do backend sem evoluir o hub/rate limiter.
8. Versionar o código (commit inicial) antes da Fase 6.

## 12. Classificação final

### APTO COM RESSALVAS

**Justificativa:** não há problemas críticos ou altos sem solução. As funcionalidades das
Fases 1–4 continuam funcionando (307 testes de backend, 6 de frontend, build e smoke tests),
as regras de autorização e integridade foram reforçadas, uploads/WebSocket foram revisados,
o backup foi implementado e a restauração foi comprovada em ambiente isolado.

As ressalvas são de natureza operacional/cobertura: ausência de E2E de navegador, TLS a
configurar no proxy, backup/limpezas ainda não agendados por infraestrutura, arquitetura
monoprocesso e repositório Git sem commit inicial. Nenhuma delas impede o uso interno
controlado, desde que os itens da seção 11 sejam seguidos.
