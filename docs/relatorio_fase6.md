# Kanzen — Relatório Técnico da Fase 6

**Data:** 10/12/2026  
**Escopo:** pesquisa global, pesquisa avançada, atendimentos recentes, produtividade,
auditoria de lacunas e testes E2E.  
**Resultado:** **APTO COM RESSALVAS** para uso interno.

## 1. Resumo executivo

A Fase 6 evoluiu a experiência de uso sem reescrever o domínio existente:

- Pesquisa global acessível em qualquer tela, por campo no cabeçalho e por **Ctrl/⌘+K**,
  com resultados em tempo real, navegação por teclado e destaque do termo.
- Endpoint enxuto de resultados rápidos (`/tickets/quick-search`), com trecho da descrição,
  limite de 10 itens e sem payload de descrição completa/anexos.
- Página de pesquisa avançada (`/search`) com filtros combináveis, URL compartilhável,
  paginação, ordenação e adaptação para telas pequenas.
- Filtros que faltavam: **Sprint**, **número** e **solicitante** independentes.
- Pesquisa **sem diferenciação de acentos**, com índices GIN/trigram normalizados.
- Atendimentos recentes no cabeçalho (limite 8, sem duplicidade, por dispositivo).
- Atalhos globais documentados e botão de novo atendimento no cabeçalho.
- 14 testes E2E com Playwright em banco isolado, cobrindo os cenários prioritários.
- Correção de uma falha de sessão no bootstrap (refresh duplicado em StrictMode).

Nenhuma funcionalidade existente foi removida e nenhuma regra de negócio foi criada por
inferência.

## 2. Diagnóstico inicial

O diagnóstico completo está em [`diagnostico_fase6.md`](diagnostico_fase6.md). Resumo:

| Severidade | Quantidade | Situação final |
| --- | --- | --- |
| CRÍTICO | 0 | — |
| ALTO | 5 | Corrigidos |
| MÉDIO | 12 | Corrigidos |
| BAIXO | 12 | Corrigidos ou documentados |

Principais achados:

1. A pesquisa global **já existia no backend**, mas não havia experiência global no frontend.
2. A busca com `OR` misturando `tickets` e `clients` não usava os índices trigram
   (Seq Scan em 20 mil registros).
3. Faltavam filtros de Sprint, número e solicitante independentes.
4. Resultados rápidos exigiam o contrato completo (`TicketRead`) com JSONB da descrição.
5. Não havia página avançada, recentes, atalhos nem testes E2E.
6. A busca era sensível a acentos.
7. O bootstrap de sessão duplicava o refresh em StrictMode, podendo revogar a sessão.

## 3. Funcionalidades implementadas

### 3.1. Pesquisa global

- `features/search/global-search.tsx` no cabeçalho de todas as telas autenticadas.
- Debounce de 250 ms; mínimo de 2 caracteres.
- Enter, ↑/↓, Esc, clique e “Ver todos”.
- Estados de carregamento, vazio e erro.
- Destaque visual do termo (inclusive com acentos).
- Informa número, cliente, solicitante, etiqueta, situação, responsável, Sprint e trecho da
  descrição.
- Atendimentos concluídos e cancelados aparecem com a situação correta.

### 3.2. Pesquisa avançada

- Rota `/search` e item “Pesquisa” no menu.
- Filtros: número, cliente, solicitante, etiqueta, Sprint, responsável, local, situação,
  criação de/até e conclusão de/até.
- Combinação de vários filtros, chips de filtros ativos e limpeza.
- Paginação (20 por página) e ordenação por criação, atualização e número.
- Parâmetros preservados na URL (inclusive página e ordenação).
- Tabela responsiva com acesso direto ao atendimento.

### 3.3. Atendimentos recentes

- Histórico local (`localStorage`) com limite de 8.
- Sem duplicidade; reabrir move para o topo.
- Exibe número, cliente, solicitante, trecho e horário.
- Botão de limpar; atualização entre abas.
- Nenhum token, anexo ou descrição completa é armazenado.

### 3.4. Produtividade e navegação

- Atalhos: `Ctrl/⌘+K`, `Alt+N`, `Alt+B`, `Alt+S`, `Alt+P`.
- Diálogo “Atalhos de teclado” no menu do usuário.
- Botão de novo atendimento no cabeçalho.
- Retorno à tela anterior já existente foi mantido.
- Navegação responsiva preservada.

### 3.5. Backend

- `GET /tickets/quick-search` (autenticado, `q` 2–120, `limit` 1–10).
- Novos parâmetros em `GET /tickets`: `number`, `requester`, `sprint_id`.
- Busca textual normalizada (`unaccent` + `lower`) e índices funcionais.
- Busca dividida em `UNION` indexada, evitando Seq Scan.
- Contagem e listagem no mesmo padrão; quick search sem N+1.
- `search_like` compartilhado entre atendimentos e clientes.

### 3.6. Correções

- Bootstrap de autenticação passou a usar `refreshAccessToken()` (single-flight + Web
  Locks), eliminando refresh duplicado/revogação de sessão em StrictMode e reduzindo risco
  entre abas.
- Escape de curingas de `LIKE` também na pesquisa de clientes.
- Ajuste de layout do cabeçalho: o campo de pesquisa global não fica mais sob o bloco da
  marca do menu lateral; há teste E2E de regressão comparando as coordenadas dos elementos.
- Correção de corrida no `RichTextView` (Tiptap somente leitura): durante o ciclo de
  montagem/desmontagem do popover, o editor podia ser destruído e o acesso a `commands`
  quebrava a árvore React. O componente agora ignora editores nulos/destruídos e há teste
  E2E cobrindo o hover na descrição do card.

## 4. Arquivos e módulos alterados

### Backend

- `app/models/client.py`, `app/models/ticket.py` — índices normalizados.
- `app/schemas/ticket.py` — `TicketSearchItem`, `TicketQuickSearchResponse`.
- `app/services/ticket_service.py` — `UNION` indexada, filtros novos, `quick_search`,
  snippet.
- `app/services/client_service.py` — busca sem acentos.
- `app/api/v1/endpoints/tickets.py` — endpoint rápido e parâmetros.
- `app/utils/search.py` — normalização, escape, dobra e snippet.
- `migrations/versions/0007_search_improvements.py` — extensão/função/índices.
- `tests/test_tickets_quick_search.py` — 10 testes novos.
- `tests/test_security_hardening.py` — teste de montagem/codificação da URL do banco.

### Frontend

- `src/App.tsx`, `src/layouts/app-layout.tsx` — rota, palette, atalhos, recentes, ajuda.
- `src/features/search/{global-search,search-page,recent-tickets-menu}.tsx`.
- `src/lib/{search,recent-tickets}.ts` + testes.
- `src/services/{tickets,auth}.service.ts`, `src/types/index.ts`.
- `src/features/tickets/ticket-detail-page.tsx` — registra recente.
- `playwright.config.ts`, `vitest.config.ts`, `e2e/*.spec.ts`, `e2e/helpers.ts`.
- `package.json` / `package-lock.json` — `@playwright/test` e scripts.

### Scripts e documentação

- `scripts/e2e.sh`, `scripts/e2e_prepare.py`, `scripts/search_benchmark.py`.
- `docs/diagnostico_fase6.md`, `docs/pesquisa_global.md`, `docs/relatorio_fase6.md`.
- `.gitignore`, `README.md`, `docs/estado_projeto.md`, `docs/decisoes_e_arquitetura.md`,
  `docs/operacao.md`.

## 5. Migrations

**`0007_search_improvements`** (`down_revision = 0006_integrity`):

- `CREATE EXTENSION IF NOT EXISTS unaccent`;
- `kanzen_unaccent(text)` imutável;
- índices GIN trigram funcionais em `clients.legal_name`, `clients.trade_name`,
  `tickets.requester` e `tickets.description_text`;
- remoção dos índices antigos substituídos (recriados no downgrade);
- nenhum dado alterado/removido.

Validada em banco vazio e populado, com `upgrade → downgrade → upgrade` e
`alembic check` sem drift. `tickets.number` e `clients.cnpj` mantiveram seus índices.

## 6. Resultados dos testes

| Verificação | Resultado |
| --- | --- |
| Pytest | **324 passed** (307 anteriores + 17 novos) |
| Vitest | **14 passed** (6 anteriores + 7 novos) |
| Playwright E2E | **14 passed** |
| Ruff lint | Sem erros |
| Ruff format check | 102 arquivos formatados |
| ESLint | 0 erros, 4 warnings de fast-refresh (padrão shadcn) |
| TypeScript `tsc -b` | Sem erros |
| Build Vite | Sucesso (code splitting por rota mantido) |
| `alembic check` | Sem drift |
| Migrations | `0007` upgrade/downgrade/upgrade OK |
| `npm audit` | 0 vulnerabilidades |

Cenários cobertos (agrupados em 14 testes):

1. Login.
2. Abertura da pesquisa global.
3. Pesquisa por número.
4. Pesquisa por cliente (com acento).
5. Pesquisa por solicitante.
6. Pesquisa por descrição.
7. Abertura de atendimento a partir do resultado.
8. Pesquisa avançada com filtros combinados.
9. Limpeza de filtros.
10. Navegação pelos recentes.
11. Criação de atendimento.
12. Movimentação no Kanban.
13. Acesso negado à administração para OPERATOR.
14. Hover na descrição do card abre o popover de rich text sem erro de renderização.
15. Contadores de comentários, anexos e relacionamentos exibidos nas abas do atendimento.
16. Troca da própria senha pelo usuário, com encerramento da sessão e novo login.

## 7. Desempenho da pesquisa

Massa sintética de **20.000 atendimentos** (`scripts/search_benchmark.py`), PostgreSQL 17,
ambiente local:

| Operação | Antes | Depois | Ganho |
| --- | --- | --- | --- |
| `quick_search("danfe")` p50 | 212,70 ms | **7,26 ms** | ~29× |
| `quick_search("danfe")` p95 | 218,04 ms | **9,55 ms** | ~23× |
| `list_tickets(search="relatório financeiro")` p50 | 232,43 ms | **17,64 ms** | ~13× |
| `list_tickets(status=CANCELLED)` p50 | 4,42 ms | **4,49 ms** | estável |
| `EXPLAIN ANALYZE` busca seletiva | 76,73 ms (Seq Scan) | **2,52 ms** (BitmapOr) | ~30× |

O plano passou a usar `Bitmap Index Scan` de `ix_tickets_number_trgm`,
`ix_tickets_requester_search` e `ix_tickets_description_search`; a busca por cliente usa os
índices de cliente + `ix_tickets_client_id`. Consultas de filtros/ordenação continuam usando
os índices existentes (`status/location`, `created_at`, `completed_at`, etc.).

## 8. Pendências e riscos conhecidos

| Item | Severidade | Situação |
| --- | --- | --- |
| E2E depende do PostgreSQL local em `localhost:15432` e do Chromium instalado | MÉDIO | Documentado; script valida o banco `_e2e`. Não há pipeline CI no repositório. |
| Benchmark sintético (20 mil), não carga de produção | BAIXO | Script reproduzível; repetir com massa real se necessário. |
| Docker Compose de produção não foi reconstruído nesta fase | BAIXO | Nenhuma alteração de imagem/infra; recomenda-se smoke test no deploy. |
| Extensão `unaccent` precisa existir | BAIXO | Incluída na imagem oficial do PostgreSQL; migration/documentação preveem. |
| Tela “Meu perfil” (sugestão da especificação) | BAIXO | Não implementada por falta de requisito funcional; decisão registrada. |
| Escala horizontal do WebSocket/rate limit em memória | BAIXO | Limitação herdada da Fase 5, fora do escopo. |

## 9. Como executar a nova versão

### Desenvolvimento

```bash
# Na raiz
docker compose up -d --build
# O backend aplica as migrations (inclui 0007) no startup.
```

Ou localmente:

```bash
cd backend
../.venv/bin/alembic upgrade head
../.venv/bin/uvicorn app.main:app --reload --port 8000

cd ../frontend
npm install
npm run dev
```

### Testes

```bash
# Backend (banco isolado kanzen_test)
cd backend && ../.venv/bin/python -m pytest

# Frontend
cd frontend && npm test

# E2E (recria kanzen_e2e, sobe backend 8001 e Vite 5174)
cd frontend && npm run test:e2e:install && npm run test:e2e

# Benchmark de pesquisa (banco isolado kanzen_perf)
.venv/bin/python scripts/search_benchmark.py --rows 20000
```

### Produção

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml exec backend alembic current
```

A migration `0007` é aplicada automaticamente pelo entrypoint; confirme `0007_search (head)`
e faça backup antes da atualização, conforme [`implantacao.md`](implantacao.md).

## 10. Critérios de aceite

| # | Critério | Situação |
| --- | --- | --- |
| 1 | Pesquisa global em todas as telas autenticadas | ✅ |
| 2 | Pesquisa rápida pelos campos especificados | ✅ |
| 3 | Resultado abre diretamente o atendimento | ✅ |
| 4 | Pesquisa avançada combina filtros | ✅ |
| 5 | Paginação funcional | ✅ |
| 6 | Concluídos e cancelados pesquisáveis | ✅ |
| 7 | Desempenho adequado | ✅ (7 ms p50 em 20 mil) |
| 8 | Atendimentos recentes funcionando | ✅ |
| 9 | Atalhos sem conflito | ✅ |
| 10 | Testes E2E prioritários implementados/executados | ✅ |
| 11 | Funcionalidades originais auditadas | ✅ |
| 12 | Sem regressões nas Fases 1–5 | ✅ (324 testes) |
| 13 | Migrations consistentes | ✅ |
| 14 | Documentação atualizada | ✅ |

## 11. Classificação final

**APTO COM RESSALVAS.**

Todos os critérios funcionais e de qualidade foram atendidos e validados localmente. As
ressalvas são operacionais: os testes E2E não estão conectados a um pipeline de CI (o
repositório não possui CI), o benchmark é sintético e o deploy de produção deve ser
acompanhado de backup e smoke test. Nenhuma ressalva bloqueia o uso interno.
