# Kanzen — Estado do Projeto

**Versão:** 1.0 (consolidação da Fase 5)  
**Data:** 10/12/2026  
**Status:** funcionalidades das Fases 1–4 consolidadas, auditadas e preparadas para operação
interna. Fase 6 **não iniciada**.

## 1. Visão geral

Aplicação web interna da Kanzen Informática para gestão de atendimentos técnicos, com
backlog global, Sprints, quadro Kanban de cinco filas, comentários, anexos, notificações
em tempo real e auditoria completa.

Stack mantida (sem troca de tecnologia):

- Backend: Python 3.12, FastAPI, SQLAlchemy 2.x, Pydantic 2, Alembic, PostgreSQL 17.
- Frontend: React 19, TypeScript, Vite, Tailwind, shadcn/ui, TanStack Query, dnd-kit,
  Tiptap.
- Infraestrutura: Docker Compose, volumes persistentes para PostgreSQL e anexos.

## 2. Fases concluídas

| Fase | Entrega | Situação |
| --- | --- | --- |
| 1 | Fundação, autenticação, usuários, clientes | Concluída |
| 2 | Atendimentos, numeração, backlog, auditoria, pesquisa, relacionamentos | Concluída |
| 3 | Sprints, Kanban, movimentações, conclusão/reabertura | Concluída |
| 4 | Comentários, anexos, notificações e WebSocket | Concluída |
| 5 | Auditoria, segurança, qualidade, backup/restauração, Docker de produção e documentação | Concluída |

## 3. Arquitetura

```
Navegador ──► Nginx/Vite ──/api──► FastAPI ──► PostgreSQL
                              │         │
                              │         └──► volume de anexos (fora do banco)
                              └──WebSocket /api/v1/ws/notifications
```

- Backend monolítico modular; nenhum microserviço.
- Migrations são o único mecanismo de schema (`alembic upgrade head`).
- Anexos ficam em volume persistente e só são servidos por rotas autenticadas.
- WebSocket é apenas canal de entrega; as notificações são persistidas no PostgreSQL.
- Ambiente de produção: frontend estático em Nginx com proxy da API e do WebSocket.

## 4. Qualidade e testes

| Verificação | Resultado |
| --- | --- |
| Pytest backend | **307 testes passando** |
| Vitest frontend | **6 testes passando** |
| Ruff lint/format | Sem erros |
| TypeScript (`tsc -b`) | Sem erros |
| Build de produção (`vite build`) | Sucesso; code splitting por rota |
| `npm audit` / `pip-audit` | 0 vulnerabilidades conhecidas |
| `alembic check` | Sem drift entre models e banco |
| Migrations | `0001`–`0006` aplicadas em banco vazio e existente; `0006` reversível |
| Docker Compose (dev) | Serviços healthy, migrations automáticas |
| Docker Compose (prod) | Imagens construídas e stack healthy |
| Restauração real | Executada em ambiente isolado, com validação de dados e anexo |
| Teste de carga | 40 atendimentos, 8 concorrentes, 0 erros |

Resultados detalhados de carga e restauração:
[`backup_e_restauracao.md`](backup_e_restauracao.md).

### 4.1. Teste de carga registrado

Ambiente isolado (`kanzen_load`), 40 atendimentos com 8 concorrentes, cada fluxo criando
atendimento, movendo para Sprint, iniciando desenvolvimento, comentando, pesquisando e
abrindo o quadro:

| Operação | p50 | p95 | p99 | máx. |
| --- | --- | --- | --- | --- |
| Criar atendimento | 26,79 ms | 67,66 ms | 86,19 ms | 86,19 ms |
| Backlog → Sprint | 92,81 ms | 124,38 ms | 126,37 ms | 126,37 ms |
| Iniciar desenvolvimento | 98,26 ms | 127,96 ms | 139,83 ms | 139,83 ms |
| Comentário | 22,98 ms | 46,38 ms | 55,58 ms | 55,58 ms |
| Pesquisa | 42,01 ms | 51,29 ms | 51,29 ms | 51,29 ms |
| Quadro | 43,27 ms | 46,87 ms | 46,87 ms | 46,87 ms |

Total: 1,398 s (~28,6 atendimentos/s completos no cenário), **0 erros**. Numeração:
40 atendimentos, 40 números distintos, sequência 1–40 sem duplicidade. O gargalo observado
é o lock da Sprint nas movimentações (esperado e serializado), não o banco.

## 5. Segurança consolidada

- Access token em memória; refresh token em cookie `HttpOnly`, `SameSite=Strict`, `Secure`
  em produção, com rotação e detecção de reuso.
- Renovação coordenada entre abas no frontend (Web Locks) e linha travada no backend.
- Senhas com Argon2id; login com limitação de tentativas por IP+e-mail e por IP.
- Usuário desativado: operações autenticadas bloqueadas, refresh tokens revogados e
  conexões WebSocket encerradas.
- Troca de senha por administrador revoga sessões existentes.
- WebSocket autenticado por primeira mensagem (token nunca na URL), origem validada,
  expira junto com o access token, heartbeat e encerramento de usuários desativados.
- Uploads: extensão + MIME + magic bytes, limite por arquivo e total, nome físico opaco,
  proteção contra path traversal/sobrescrita, SVG/HTML forçados para download.
- CORS restrito, cabeçalhos de segurança, CSP no Nginx, `no-store` nas respostas da API.
- Logs JSON com request ID; erros de banco não expõem SQL/parâmetros.
- Health checks de liveness/readiness (aplicação, banco e armazenamento).

## 6. Limitações conhecidas (aceitas nesta versão)

1. **Sem testes E2E de navegador** (não há Playwright no projeto). Os fluxos são cobertos
   por testes de API e testes unitários de frontend; a interface foi validada manualmente
   e via build.
2. **Um único worker Uvicorn** em produção. O hub WebSocket e o rate limiter são em memória;
   escalar horizontalmente exigiria backend compartilhado (ex.: Redis) — fora do escopo.
3. **Sem S3**: armazenamento local em volume, atrás da interface `StorageBackend`.
4. **Senha mínima de 4 caracteres**, sem complexidade, por decisão registrada da Fase 1.
5. **Sem reabertura de Sprint** e sem datas planejadas de Sprint (regra das fases anteriores).
6. **Auditoria de Sprint excluída** permanece no banco, mas não há tela global para consultá-la.
7. **Sem dashboard, indicadores, relatórios, e-mail ou WhatsApp** (fora do escopo).
8. O repositório Git ainda não possui commit inicial; recomenda-se versionar o estado atual
   antes de iniciar a Fase 6.
9. As listagens (backlog/Kanban/pesquisa) retornam a descrição completa de cada card para
   prévia/popover. Com descrições próximas do limite de 400 KB e lotes grandes, o payload
   pode crescer. O cenário medido não apresentou gargalo; se o uso real crescer, avaliar um
   campo de prévia separado (mudança de contrato) ou busca da descrição sob demanda.

## 7. Pendências e riscos residuais

| Item | Severidade | Situação |
| --- | --- | --- |
| Testes E2E de navegador | MÉDIO | Pendente; requer infraestrutura Playwright |
| Backup agendado por cron/systemd | BAIXO | Scripts prontos; agendamento é operacional |
| Limpeza automática de tokens/anexos | BAIXO | CLI disponível; pode ser agendada |
| Consulta global de auditoria de Sprint excluída | BAIXO | Dado preservado no banco |
| Escala horizontal do WebSocket | BAIXO | Documentado; arquitetura atual é monoprocesso |
| Dependência de proxy TLS em produção | MÉDIO | Documentado em `implantacao.md` |

## 8. Documentos relacionados

- [`especificacao_funcional_tecnica.md`](especificacao_funcional_tecnica.md) — fonte oficial.
- [`decisoes_e_arquitetura.md`](decisoes_e_arquitetura.md) — decisões técnicas.
- [`diagnostico_fase5.md`](diagnostico_fase5.md) — auditoria inicial da Fase 5.
- [`relatorio_fase5.md`](relatorio_fase5.md) — relatório técnico final e classificação.
- [`implantacao.md`](implantacao.md) — instalação, produção e atualização.
- [`operacao.md`](operacao.md) — operação diária e administração.
- [`backup_e_restauracao.md`](backup_e_restauracao.md) — backup, retenção e restauração.
- [`../README.md`](../README.md) — visão geral e início rápido.
