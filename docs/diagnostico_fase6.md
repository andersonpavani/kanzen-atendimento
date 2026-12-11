# Kanzen — Diagnóstico inicial da Fase 6

**Data:** 10/12/2026  
**Escopo:** auditoria das Fases 1–5 antes das alterações da Fase 6, com foco em pesquisa
global, navegação, produtividade, desempenho, segurança e cobertura de testes.  
**Base auditada:** 307 testes de backend e 6 testes Vitest passando, Ruff/ESLint/`tsc -b`
sem erros, `alembic check` limpo, migrations `0001`–`0006`, Docker Compose de
desenvolvimento ativo.

> **Conclusão da auditoria:** a pesquisa global **já existia** no backend (`GET /tickets`
> com `search` e filtros) e havia uma pesquisa local na tela de Backlog. O que faltava era
> uma experiência global (acessível de qualquer tela), resultados rápidos enxutos, página
> de pesquisa avançada, filtros combináveis completos, acesso a recentes e testes E2E.

## Legenda de severidade

- **CRÍTICO:** perda de dados, comprometimento de segurança ou indisponibilidade grave.
- **ALTO:** compromete funcionalidade importante, integridade ou desempenho em uso real.
- **MÉDIO:** prejudica experiência, confiabilidade ou manutenção.
- **BAIXO:** acabamento ou melhoria pontual.

## 1. Pesquisa e navegação

| # | Severidade | Problema | Onde ocorre | Comportamento atual (auditoria) | Comportamento esperado | Solução proposta/implementada |
| --- | --- | --- | --- | --- | --- | --- |
| P1 | **ALTO** | Pesquisa não acessível de qualquer tela | `layouts/app-layout.tsx`; `features/tickets/backlog-page.tsx` | Só era possível pesquisar dentro do Backlog (ou no combobox de relacionamentos). | Campo/palette global em todas as telas autenticadas. | Palette `GlobalSearch` no cabeçalho + atalho `Ctrl/⌘+K`. |
| P2 | **ALTO** | Resultado rápido carregava o atendimento completo | `GET /tickets` (`TicketRead`) | Payload incluía JSONB completo da descrição e relacionamentos. | Payload enxuto com trecho da descrição e limite de itens. | Novo `GET /tickets/quick-search` (`TicketSearchItem`, limite 8, máx. 10). |
| P3 | **MÉDIO** | Filtros da especificação incompletos | `GET /tickets`; `ticket_service._build_conditions` | Faltava filtro por Sprint; número e solicitante só existiam dentro do `search` (OR), sem combinar com cliente/label. | Filtros combináveis de número, solicitante, cliente, Sprint, etiqueta, responsável, local, situação e datas. | Novos parâmetros `number`, `requester` e `sprint_id`. |
| P4 | **MÉDIO** | Sem página de pesquisa avançada | Frontend | Não havia tabela de resultados com filtros na URL, paginação e ordenação completa. | Página dedicada `/search`, com URL compartilhável. | `features/search/search-page.tsx` e rota `/search`. |
| P5 | **MÉDIO** | Sem acesso a atendimentos recentes | Frontend | Nenhum histórico de consulta. | Lista limitada, sem duplicidade, reabrindo o atendimento. | Dropdown no cabeçalho + `localStorage` (`lib/recent-tickets.ts`). |
| P6 | **BAIXO** | Sem atalhos de teclado/documentação | Layout global | Apenas navegação por mouse. | Atalhos não conflitantes, com ajuda acessível. | `Ctrl/⌘+K`, `Alt+N/B/S/P` e diálogo “Atalhos de teclado”. |
| P7 | **BAIXO** | Sem destaque do termo e de filtros ativos | Pesquisa | Nenhum realce visual. | Destacar correspondências e exibir/remover filtros ativos. | `highlightParts` (frontend) e chips de filtros. |
| P8 | **BAIXO** | Filtros não sobreviviam a reload/compartilhamento | Frontend | Estado local apenas. | URL preservando filtros, página e ordenação. | `useSearchParams` na página avançada. |

## 2. Experiência do usuário

| # | Severidade | Problema | Onde ocorre | Comportamento atual (auditoria) | Comportamento esperado | Solução proposta/implementada |
| --- | --- | --- | --- | --- | --- | --- |
| U1 | **MÉDIO** | Sessão podia cair ao recarregar | `services/auth.service.ts` / bootstrap | O bootstrap chamava `/auth/refresh` diretamente; em StrictMode (dev) o efeito duplo apresentava o mesmo token duas vezes e a rotação por reuso revogava a sessão. | Uma única renovação por aba e coordenação entre abas. | Bootstrap passa a usar `refreshAccessToken()` (single-flight + Web Locks). |
| U2 | **MÉDIO** | Sem estados visuais de pesquisa | Pesquisa | Não havia loading/erro/vazio padronizados no contexto global. | Estados claros e acessíveis. | Loading, vazio, erro e “Ver todos” no palette; estados na página avançada. |
| U3 | **BAIXO** | Abertura de novo atendimento dependia do Backlog | Layout | Sem ação global. | Ação rápida no cabeçalho e atalho. | Botão “Novo atendimento” + `Alt+N`. |
| U4 | **BAIXO** | Navegação em telas pequenas escondia ações | Layout | Cabeçalho só tinha menu e usuário. | Pesquisa, recentes e novo atendimento acessíveis também no mobile. | Cabeçalho responsivo; resultados/tabela adaptáveis. |

## 3. Funcionalidades da especificação ainda ausentes

| # | Severidade | Funcionalidade | Situação na auditoria | Decisão na Fase 6 |
| --- | --- | --- | --- | --- |
| F1 | **ALTO** | Pesquisa global em todas as telas | Backend existia; UI apenas local | Implementada (palette + página). |
| F2 | **MÉDIO** | Filtros combináveis completos (incluindo Sprint) | Parcial | Implementados. |
| F3 | **MÉDIO** | Pesquisa com acentos/variações | Não suportada (`ILIKE` sensível a acentos) | Implementada com `unaccent` + índices normalizados. |
| F4 | **MÉDIO** | Atendimentos recentes | Ausente | Implementado (localStorage, por dispositivo). |
| F5 | **MÉDIO** | Testes E2E de navegador | Ausente (ressalva da Fase 5) | Implementados com Playwright (12 testes / 14 cenários). |
| F6 | — | Histórico de atendimentos por cliente | Implementado na Fase 2 (`/clients/{id}/tickets`) | Mantido. |
| F7 | — | Relacionamentos, linha do tempo, comentários, anexos, notificações | Implementados nas Fases 2–4 | Mantidos. |
| F8 | — | Gestão de usuários/permissões | Implementada na Fase 1/5 | Mantida. |
| F9 | BAIXO | “Meu perfil” no menu (sugestão da especificação) | Não existe tela dedicada | Não implementado: não há requisito funcional/regra definida. Registrado como decisão pendente. |

Nenhuma lacuna encontrada exigiu nova regra de negócio, novo status/fila ou mudança
arquitetural. A única sugestão sem requisito (tela “Meu perfil”) ficou de fora para não criar
comportamento por inferência.

## 4. Desempenho

| # | Severidade | Problema | Onde ocorre | Comportamento atual (auditoria) | Comportamento esperado | Solução proposta/implementada |
| --- | --- | --- | --- | --- | --- | --- |
| D1 | **ALTO** | Índices trigram não eram usados na busca com `JOIN` | `ticket_service.list_tickets` | O `OR` envolvia colunas de `tickets` e `clients` no mesmo nível; o planejador escolhia *seq scan*. | Usar índices na parte seletiva e evitar varredura completa. | Busca dividida em `UNION`: campos do atendimento (BitmapOr trigram) + campos do cliente. |
| D2 | **MÉDIO** | Contagem duplicava o custo da busca | `_order_and_paginate` / quick search | Duas consultas com o mesmo `OR`/join. | Contagem eficiente no mesmo padrão indexado. | A contagem usa o mesmo subselect `IN (UNION)`; quick search não faz join desnecessário. |
| D3 | **MÉDIO** | Busca sensível a acentos | `ILIKE` puro | “comercio” não encontrava “Comércio”. | Busca normalizada. | `unaccent` + `kanzen_unaccent(lower(...))` e índices GIN funcionais. |
| D4 | **BAIXO** | Índices antigos de texto ficariam redundantes | `tickets`/`clients` | Índices sobre texto cru. | Manter apenas índices usados. | `0007` substitui os índices de requester/descrição/razão/fantasia por equivalentes normalizados. Número e CNPJ foram mantidos. |

Medições com 20.000 atendimentos sintéticos (Antes → Depois):

| Operação | Antes | Depois |
| --- | --- | --- |
| Serviço `quick_search("danfe")` (p50) | 212,70 ms | **7,26 ms** |
| Serviço `list_tickets(search="relatório financeiro")` (p50) | 232,43 ms | **17,64 ms** |
| `EXPLAIN ANALYZE` da busca seletiva por descrição | 76,73 ms (Seq Scan) | **2,52 ms** (BitmapOr dos índices trigram) |

## 5. Segurança

| # | Severidade | Problema | Onde ocorre | Comportamento atual (auditoria) | Comportamento esperado | Solução proposta/implementada |
| --- | --- | --- | --- | --- | --- | --- |
| S1 | **BAIXO** | Novo endpoint poderia ampliar superfície | `/tickets/quick-search` | Não existia. | Exigir autenticação, limitar termo/paginação e não retornar dados desnecessários. | `get_current_user`, `q` 2–120, `limit` 1–10, payload enxuto. Teste de 401 e 422. |
| S2 | **BAIXO** | Consultas poderiam ser abusadas | API de pesquisa | Sem limite específico. | Paginação máxima e limite de resultados rápidos. | `limit ≤ 100` na listagem; `≤ 10` no quick search; debounce no frontend. |
| S3 | **BAIXO** | Termos de busca em logs | Middleware | Logs registram método/rota/status, não a query string. | Não registrar termos/dados pessoais. | Mantido (a rota é logada sem parâmetros). |
| S4 | — | Autorização por atendimento | Sistema | Todos os usuários autenticados veem todos os atendimentos (regra existente). | Manter a política atual. | Nenhuma alteração; endpoints continuam autenticados. |

## 6. Cobertura de testes

| # | Severidade | Problema | Situação inicial | Solução |
| --- | --- | --- | --- | --- |
| T1 | **ALTO** | Sem testes E2E de navegador | Ausente (ressalva da Fase 5) | Playwright com 12 testes e banco isolado `kanzen_e2e`. |
| T2 | **MÉDIO** | Sem testes de acentos, quick search e filtros novos | Ausente | 10 testes de backend adicionados (`test_tickets_quick_search.py`). |
| T3 | **BAIXO** | Frontend com poucos testes | 6 testes de utilitários | +7 testes de destaque/recentes (13 no total). |
| T4 | **BAIXO** | Sem validação de downgrade da nova migration | — | `0007` testada em downgrade/re-upgrade e `alembic check` limpo. |

## 7. Observações sobre itens não implementados

- Não foi criado dashboard, indicador, relatório, integração externa, novo status, nova fila
  ou nova regra de Sprint (fora do escopo).
- O histórico de recentes ficou no navegador (localStorage) por ser conveniência de
  navegação por dispositivo, sem justificar tabela nova nem replicação de dados sensíveis.
- Não foi adicionada autorização por atendimento porque a regra existente é “todos os
  usuários autenticados visualizam todos os atendimentos”; alterá-la exigiria decisão de
  negócio.
