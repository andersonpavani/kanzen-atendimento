# Kanzen — Estado do Projeto

**Versão:** 1.1 (consolidação da Fase 6)

**Data:** 10/12/2026
**Status:** Fases 1–6 concluídas. Pesquisa global, pesquisa avançada, atendimentos recentes e
testes E2E implementados. Classificação da Fase 6: **APTO COM RESSALVAS** para uso interno.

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
| 6 | Pesquisa global, pesquisa avançada, recentes, atalhos e testes E2E | Concluída |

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
| Pytest backend | **326 testes passando** |
| Vitest frontend | **13 testes passando** |
| Playwright E2E | **14 testes passando** (16 cenários cobertos; banco `kanzen_e2e`) |
| Ruff lint/format | Sem erros |
| TypeScript (`tsc -b`) | Sem erros |
| Build de produção (`vite build`) | Sucesso; code splitting por rota |
| `npm audit` / `pip-audit` | 0 vulnerabilidades conhecidas |
| `alembic check` | Sem drift entre models e banco |
| Migrations | `0001`–`0007` aplicadas; `0007` com upgrade/downgrade/re-upgrade |
| Docker Compose (dev) | Serviços healthy, migrations automáticas |
| Docker Compose (prod) | Imagens construídas e stack healthy (Fase 5; sem alteração de infra na 6) |
| Restauração real | Executada em ambiente isolado, com validação de dados e anexo |
| Teste de carga | 40 atendimentos, 8 concorrentes, 0 erros |
| Benchmark de pesquisa | 20.000 atendimentos: quick search p50 **7,26 ms** |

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

### 4.2. Pesquisa global (Fase 6)

Massa sintética de 20.000 atendimentos (`scripts/search_benchmark.py`):

| Operação | Antes | Depois |
| --- | --- | --- |
| `quick_search` p50 / p95 | 212,70 / 218,04 ms | **7,26 / 9,55 ms** |
| `list_tickets(search=…)` p50 | 232,43 ms | **17,64 ms** |
| `EXPLAIN ANALYZE` busca seletiva | 76,73 ms (Seq Scan) | **2,52 ms** (BitmapOr trigram) |

Detalhes em [`pesquisa_global.md`](pesquisa_global.md) e
[`relatorio_fase6.md`](relatorio_fase6.md).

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

1. **Um único worker Uvicorn** em produção. O hub WebSocket e o rate limiter são em memória;
   escalar horizontalmente exigiria backend compartilhado (ex.: Redis) — fora do escopo.
2. **Sem S3**: armazenamento local em volume, atrás da interface `StorageBackend`.
3. **Senha mínima de 4 caracteres**, sem complexidade, por decisão registrada da Fase 1.
4. **Sem reabertura de Sprint** e sem datas planejadas de Sprint (regra das fases anteriores).
5. **Auditoria de Sprint excluída** permanece no banco, mas não há tela global para consultá-la.
6. **Sem dashboard, indicadores, relatórios, e-mail ou WhatsApp** (fora do escopo).
7. As listagens de backlog/Kanban ainda retornam a descrição completa de cada card para
   prévia. A **pesquisa rápida** já usa um contrato enxuto (`quick-search`); se o volume de
   cards/descrições crescer, avaliar prévia separada nas demais listagens.
8. **Testes E2E exigem PostgreSQL local e Chromium**; não há pipeline de CI no repositório.
9. **Tela “Meu perfil”** (sugestão de menu da especificação) não foi implementada por falta de
   requisito funcional definido.
10. O histórico de recentes é **local ao navegador** (por dispositivo), por decisão de
    arquitetura da Fase 6.

## 7. Pendências e riscos residuais

| Item | Severidade | Situação |
| --- | --- | --- |
| Testes E2E em pipeline de CI | MÉDIO | Implementados e executados localmente; o repositório não possui CI |
| Backup agendado por cron/systemd | BAIXO | Scripts prontos; agendamento é operacional |
| Limpeza automática de tokens/anexos | BAIXO | CLI disponível; pode ser agendada |
| Consulta global de auditoria de Sprint excluída | BAIXO | Dado preservado no banco |
| Escala horizontal do WebSocket | BAIXO | Documentado; arquitetura atual é monoprocesso |
| Dependência de proxy TLS em produção | MÉDIO | Documentado em `implantacao.md` |
| Smoke test do Compose de produção após a Fase 6 | BAIXO | Nenhuma mudança de infra; recomendado no deploy |

## 8. Documentos relacionados

- [`especificacao_funcional_tecnica.md`](especificacao_funcional_tecnica.md) — fonte oficial.
- [`decisoes_e_arquitetura.md`](decisoes_e_arquitetura.md) — decisões técnicas.
- [`diagnostico_fase5.md`](diagnostico_fase5.md) — auditoria inicial da Fase 5.
- [`relatorio_fase5.md`](relatorio_fase5.md) — relatório técnico final da Fase 5.
- [`diagnostico_fase6.md`](diagnostico_fase6.md) — auditoria inicial da Fase 6.
- [`pesquisa_global.md`](pesquisa_global.md) — pesquisa global, avançada, recentes e atalhos.
- [`relatorio_fase6.md`](relatorio_fase6.md) — relatório técnico final da Fase 6.
- [`implantacao.md`](implantacao.md) — instalação, produção e atualização.
- [`operacao.md`](operacao.md) — operação diária e administração.
- [`backup_e_restauracao.md`](backup_e_restauracao.md) — backup, retenção e restauração.
- [`../README.md`](../README.md) — visão geral e início rápido.
