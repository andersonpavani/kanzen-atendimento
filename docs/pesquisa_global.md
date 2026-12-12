# Kanzen — Pesquisa global e produtividade (Fase 6)

Documento de referência da pesquisa global, da pesquisa avançada, dos atendimentos recentes
e dos atalhos de teclado.

## 1. Visão geral

A pesquisa global está disponível em **todas as telas autenticadas**:

- pelo campo no cabeçalho (“Pesquisar atendimentos...”);
- pelo atalho **Ctrl+K** (Windows/Linux) ou **⌘+K** (macOS);
- os resultados rápidos aparecem enquanto o usuário digita (debounce de 250 ms);
- **Enter** abre o resultado selecionado;
- **↑/↓** navegam pelos resultados;
- **Esc** fecha;
- “Ver todos os resultados” (ou Enter sem seleção) abre a página de pesquisa avançada com o
  termo preservado na URL.

Atendimentos **concluídos e cancelados** permanecem pesquisáveis e exibem a situação atual.

## 2. Campos pesquisados

| Campo | Origem |
| --- | --- |
| Número (`ATD-AAAA-NNNNNN`) | `tickets.number` (completo ou parcial) |
| Razão social | `clients.legal_name` |
| Nome fantasia | `clients.trade_name` |
| CNPJ | `clients.cnpj` (com ou sem pontuação) |
| Solicitante | `tickets.requester` |
| Descrição | `tickets.description_text` (texto plano extraído do JSONB do Tiptap) |

Regras:

- **Sem diferenciar maiúsculas/minúsculas** (`lower`).
- **Sem diferenciar acentos**: `João` encontra `Joao` e `joao` (extensão `unaccent`).
- Espaços excedentes são normalizados (`"  joão   silva "` → `"joão silva"`).
- Pesquisa **parcial** por qualquer campo (`%termo%`).
- CNPJ é reduzido a dígitos antes da comparação.
- A descrição é pesquisada sobre o texto puro, nunca sobre as chaves do JSON (`"type"`,
  `"paragraph"` etc.).
- Os curingas de `LIKE` (`%`, `_`, `\`) digitados pelo usuário são escapados.

## 3. Backend

### 3.1. Endpoints

**Pesquisa rápida (palette)**

```
GET /api/v1/tickets/quick-search?q=<termo>&limit=8
Authorization: Bearer <access token>
```

- `q`: 2–120 caracteres (obrigatório).
- `limit`: 1–10 (padrão 8).
- Requer autenticação; qualquer perfil autenticado pode pesquisar.
- Resposta:

```json
{
  "items": [
    {
      "id": "…",
      "number": "ATD-2026-000123",
      "client": { "id": "…", "legal_name": "…", "trade_name": "…", "cnpj": "…" },
      "requester": "…",
      "label": "DUVIDA",
      "status": "IN_PROGRESS",
      "location": "SPRINT",
      "assignee": { "id": "…", "name": "…", "email": "…" },
      "sprint": { "id": "…", "name": "…", "status": "OPEN" },
      "description_snippet": "…trecho ao redor do termo…",
      "created_at": "…",
      "updated_at": "…",
      "completed_at": null,
      "cancelled_at": null
    }
  ],
  "total": 12
}
```

Observações de desempenho/contrato:

- Não retorna a descrição JSONB completa nem anexos.
- O `description_snippet` é calculado no backend (texto puro, até ~180 caracteres ao redor da
  correspondência; se o termo só existir em outro campo, retorna o início da descrição).
- A consulta é **única** (cliente/responsável/Sprint por `JOIN`/`LEFT JOIN`), sem N+1.
- Prioriza número exato e prefixo de número; depois ordena por `updated_at` desc.

**Listagem/pesquisa avançada**

```
GET /api/v1/tickets?search=…&number=…&requester=…&client_id=…&sprint_id=…
    &label=…&assignee_id=…&location=BACKLOG|SPRINT&status=…
    &created_from=AAAA-MM-DD&created_to=AAAA-MM-DD
    &completed_from=AAAA-MM-DD&completed_to=AAAA-MM-DD
    &sort=-created_at|number|updated_at|…&page=1&limit=20
```

- `search`: termo livre (mesma semântica da pesquisa global).
- `number` e `requester`: filtros parciais independentes, combináveis com os demais.
- `sprint_id`: filtra atendimentos vinculados à Sprint.
- `status` (alias de `status_filter`): inclui `BACKLOG`, `TODO`, `IN_PROGRESS`, `BLOCKED`,
  `HOMOLOGATION`, `COMPLETED` e `CANCELLED`.
- `location`: `BACKLOG` ou `SPRINT`.
- Paginação: `page ≥ 1`, `limit` entre 1 e 100.
- Ordenação por whitelist (`number`, `created_at`, `updated_at`, `label`, `status`,
  `requester`, `client`); valores inválidos voltam ao padrão.
- Intervalos de data são inclusivos no dia inicial e exclusivos no início do dia seguinte,
  em UTC.

### 3.2. Como a consulta usa índices

A migration `0007_search_improvements`:

1. habilita a extensão `unaccent` (incluída na imagem oficial do PostgreSQL);
2. cria a função imutável:

```sql
CREATE OR REPLACE FUNCTION kanzen_unaccent(value text)
RETURNS text LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, value) $$;
```

3. cria índices GIN/trigram sobre a expressão exata usada nas consultas:

| Índice | Tabela | Expressão |
| --- | --- | --- |
| `ix_tickets_description_search` | `tickets` | `kanzen_unaccent(lower(description_text))` |
| `ix_tickets_requester_search` | `tickets` | `kanzen_unaccent(lower(requester))` |
| `ix_clients_legal_name_search` | `clients` | `kanzen_unaccent(lower(legal_name))` |
| `ix_clients_trade_name_search` | `clients` | `kanzen_unaccent(lower(trade_name))` |

4. mantém `ix_tickets_number_trgm` e `ix_clients_cnpj_trgm` (não precisam de normalização de
   acentos) e remove os índices antigos de texto cru que foram substituídos.

A busca é montada como `ID IN (SELECT ... UNION SELECT ...)`:

- ramificação 1: número, solicitante e descrição (BitmapOr dos índices trigram);
- ramificação 2: razão social, nome fantasia e CNPJ (índices do cliente + `client_id`).

Isso evita o *seq scan* que ocorria quando o `OR` misturava colunas de `tickets` e `clients`
no mesmo nível. `EXPLAIN` com 20 mil atendimentos passou de ~76 ms (Seq Scan) para ~2,5 ms
(BitmapOr).

## 4. Pesquisa avançada (`/search`)

Acessível pelo menu lateral (“Pesquisa”), pelo palette (“Ver todos os resultados”) ou por
`Alt+P`.

Filtros combináveis:

- número, cliente, solicitante, etiqueta, Sprint, responsável, local (backlog/Sprint),
  situação, período de criação e período de conclusão;
- texto livre (número/cliente/CNPJ/solicitante/descrição).

Comportamentos:

- filtros ativos são exibidos como chips removíveis;
- “Limpar filtros” remove todos (a ordenação escolhida é preservada);
- paginação e ordenação (criação, atualização e número);
- **todos os filtros, a página e a ordenação ficam na URL** — o link pode ser compartilhado
  ou recarregado sem perda de contexto;
- clicar na linha (ou no número) abre o atendimento;
- a tabela adapta colunas em telas pequenas e usa rolagem horizontal quando necessário.

## 5. Atendimentos recentes

- Armazenados no **navegador** (`localStorage`, chave `kanzen.recent-tickets.v1`), não no
  backend.
- Justificativa: é conveniência de navegação por dispositivo; uma tabela nova criaria dados
  de negócio sem requisito e sem sincronização entre dispositivos.
- Limite de **8** itens; sem duplicidade; reabrir move o item para o topo.
- Conteúdo armazenado: `id`, número, nome do cliente, solicitante, trecho curto (120
  caracteres) e instante de acesso. **Não** são armazenados tokens, anexos, descrição
  completa, comentários ou dados sensíveis desnecessários.
- Acesso pelo ícone de histórico no cabeçalho; há ação “Limpar”.

## 6. Atalhos de teclado

| Atalho | Ação |
| --- | --- |
| `Ctrl+K` / `⌘+K` | Abrir a pesquisa global |
| `↑` / `↓` | Navegar nos resultados rápidos |
| `Enter` | Abrir o resultado selecionado (sem seleção: ver todos) |
| `Esc` | Fechar a pesquisa |
| `Alt+N` | Novo atendimento |
| `Alt+B` | Backlog |
| `Alt+S` | Sprints |
| `Alt+P` | Pesquisa avançada |

Os atalhos são documentados no menu do usuário → “Atalhos de teclado”. Não são usados
`Ctrl+B/I/U` nem outras combinações reservadas pelo editor Tiptap ou pelo navegador.

## 7. Frontend

| Arquivo | Função |
| --- | --- |
| `features/search/global-search.tsx` | Palette (debounce, teclado, estados, destaque). |
| `features/search/search-page.tsx` | Página avançada com URL, filtros, tabela e paginação. |
| `features/search/recent-tickets-menu.tsx` | Dropdown de recentes no cabeçalho. |
| `lib/recent-tickets.ts` | Persistência local, deduplicação e hook reativo. |
| `lib/search.ts` | Dobra de acentos/destaque do termo. |
| `services/tickets.service.ts` | `quickSearch`, parâmetros novos e listagem. |

Os resultados usam `LabelChip`/`StatusChip` e o mesmo padrão visual do restante da aplicação.
O palette é um `Dialog` acessível (título/descrição ocultos, `role=combobox/listbox/option`,
`aria-activedescendant`).

## 8. Testes

### 8.1. Backend

```bash
cd backend
../.venv/bin/python -m pytest tests/test_tickets_search.py tests/test_tickets_quick_search.py -q
```

Cobrem: número completo/parcial, razão social, fantasia, CNPJ com/sem máscara, solicitante,
descrição, acentos, snippet, limite, total, cancelados, filtros combinados, Sprint, escape de
curingas, autenticação e validação de parâmetros.

### 8.2. Frontend (Vitest)

```bash
cd frontend
npm test
```

Cobrem destaque com acentos/múltiplos termos e a lógica de recentes (limite, deduplicação,
payload mínimo).

### 8.3. E2E (Playwright)

```bash
# Pré-requisitos: Docker Compose com PostgreSQL local, .venv e npm instalados
cd frontend
npm run test:e2e:install   # primeira vez: baixa o Chromium
npm run test:e2e           # recria o banco kanzen_e2e e executa os 14 testes
```

Detalhes em [`../frontend/e2e/helpers.ts`](../frontend/e2e/helpers.ts) e
[`relatorio_fase6.md`](relatorio_fase6.md). O banco usado é **sempre** `kanzen_e2e`
(validado por `scripts/e2e_prepare.py`); nunca o de desenvolvimento/produção.

## 9. Diagnóstico de desempenho

### 9.1. Benchmark reproduzível

```bash
.venv/bin/python scripts/search_benchmark.py --rows 20000
# opcional: --keep para inspecionar o banco kanzen_perf depois
```

O script cria um banco isolado `kanzen_perf`, aplica migrations, gera atendimentos sintéticos
e executa:

- medições p50/p95 dos serviços `quick_search` e `list_tickets`;
- `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)` da busca rápida (descrição e número) e de duas
  combinações da pesquisa avançada;
- resumo do plano (nós e índices usados).

Nunca execute sobre o banco da equipe: o script recria um banco cujo nome termina em
`_perf`.

### 9.2. Diagnosticando uma consulta lenta

1. Confirme que a migration `0007` está aplicada:

   ```bash
   cd backend && ../.venv/bin/alembic current
   ```

2. Confirme que a extensão e os índices existem:

   ```sql
   SELECT extname FROM pg_extension WHERE extname = 'unaccent';
   SELECT indexname FROM pg_indexes WHERE indexname LIKE '%_search';
   ```

3. Rode `EXPLAIN (ANALYZE, BUFFERS)` sobre a consulta problemática. O esperado para busca
   textual seletiva é `Bitmap Index Scan` em `ix_tickets_*_search`; `Seq Scan` em volume
   grande indica expressão divergente do índice ou estatísticas desatualizadas.
4. Atualize estatísticas: `ANALYZE tickets; ANALYZE clients;`.
5. Verifique se a expressão usada na consulta é idêntica à do índice
   (`kanzen_unaccent(lower(coluna))`). Funções diferentes (por exemplo `lower` só de um lado)
   impedem o uso do índice.
6. Verifique o volume de resultados: termos muito genéricos (1–2 caracteres) são bloqueados
   no palette (mínimo 2) e a listagem tem paginação máxima.

### 9.3. Custos esperados

- Busca rápida: uma consulta de itens + uma de contagem, ambas com `UNION` indexada.
- Listagem: consulta paginada + contagem; ordenação por whitelist.
- Sem N+1: relacionamentos da listagem usam `selectin`; quick search usa joins explícitos.

## 10. Segurança e privacidade

- Todos os endpoints de pesquisa exigem autenticação (`get_current_user`).
- A política existente de visibilidade é mantida: usuários autenticados veem todos os
  atendimentos; não há filtro por responsável.
- Termos de busca não são persistidos em logs (o middleware registra rota/status/duração,
  não a query string).
- O palette não carrega a descrição completa, anexos ou comentários.
- O histórico de recentes é local, limitado e não contém tokens nem conteúdo integral.
- Consultas são parametrizadas pelo ORM; não há interpolação de termo/ordenação em SQL.
