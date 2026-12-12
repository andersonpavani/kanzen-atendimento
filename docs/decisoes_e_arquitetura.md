# Kanzen — Decisões Técnicas e Arquitetura (Fases 1, 2, 3, 4 e 5)

Este documento complementa a especificação oficial
([`especificacao_funcional_tecnica.md`](especificacao_funcional_tecnica.md)) registrando as
**decisões de implementação não cobertas explicitamente pela especificação**. A especificação
não foi alterada.

## 1. Visão geral da arquitetura

```
Navegador ──► Vite dev server (:5173) ──proxy /api──► FastAPI (:8000) ──► PostgreSQL (5432)
             (frontend React)                          (backend Python)     (volume postgres_data)
```

- **Mesma origem no navegador**: o frontend chama `/api/...` e o Vite encaminha para o
  backend (`VITE_PROXY_TARGET`). Isso elimina problemas de CORS em desenvolvimento e faz o
  cookie `SameSite=Strict` funcionar sem exceções.
- **Rede interna do Compose**: o banco não é exposto aos outros serviços por portas públicas;
  a porta `127.0.0.1:15432` existe apenas para ferramentas do host (psql, testes locais).

## 2. Stack fixada (e por quê)

| Camada | Escolha | Observação |
| --- | --- | --- |
| Python | 3.12.9 (ASDF) | Sem pip global; venv em `.venv/` |
| Web | FastAPI + Uvicorn | Async nativo, OpenAPI automático |
| ORM | SQLAlchemy 2.x (estilo declarativo 2.0) | `Mapped[]`/`mapped_column` |
| Schema | Alembic | **Único** mecanismo de schema — `create_all` proibido |
| Validação | Pydantic 2 + pydantic-settings | Contratos de entrada/saída |
| Banco | PostgreSQL 17 (tag fixa `17.9-alpine`) | Driver `psycopg` 3 |
| Frontend | React 19 + Vite 8 + TypeScript 5.9.3 | `nodejs 22.23.3` (Vite 8 exige ≥22.12) |
| UI | Tailwind CSS 4 + shadcn/ui | Componentes copiados para `src/components/ui` |
| Estado | TanStack Query 5 | Cache/invalidação das listas |
| Formulários | React Hook Form 7 + Zod 4 | Validação espelhando as regras do backend |
| Lint/Format | Ruff (backend), ESLint 10 + Prettier (frontend) | |

## 3. Autenticação e sessão (decisões)

1. **Access token em memória**: guardado numa variável de módulo (`lib/api.ts`), nunca em
   `localStorage`/`sessionStorage`. Consequência: ao recarregar a página, a sessão é
   restaurada a partir do refresh token (endpoint `/auth/refresh` no bootstrap).
2. **Refresh token em cookie** `HttpOnly`, `SameSite=Strict`, `Path=/api/v1/auth`,
   `Secure` quando `ENVIRONMENT=production`. O cookie só é acessível às rotas de auth.
3. **Hash do refresh token no banco** (SHA-256, hex): o valor em texto puro nunca é
   persistido; a coluna é `UNIQUE`.
4. **Rotação com detecção de reuso**: cada refresh emite um novo token e revoga o anterior.
   Se um token já revogado for reapresentado, assume-se roubo e **todas as sessões do
   usuário são revogadas** (reset de segurança).
5. **CSRF por validação de `Origin`**: nas rotas que dependem do cookie (`refresh`,
   `logout`), o cabeçalho `Origin` precisa estar em `CORS_ORIGINS` (senão 403). Definido
   por `enforce_csrf_origin` em `app/core/dependencies.py`.
6. **Mesma mensagem de erro** (`Credenciais inválidas.`) para senha errada e usuário
   inexistente — evita enumeração de contas. Usuário inativo responde `401` no login
   (`Usuário inativo.`) e `403` em requisições autenticadas.
7. **Argon2id** via biblioteca `argon2-cffi` (parâmetros padrão do pacote, com rehash
   automático habilitado).

## 4. Usuários (decisões)

- Perfis: apenas `ADMIN` e `OPERATOR` (enum no banco + no Pydantic).
- **Sem exclusão física**: `DELETE` não existe; a exclusão é a desativação (`is_active=false`).
- **Proteção do último admin**: qualquer operação (desativação ou rebaixamento de perfil)
  que deixaria zero administradores ativos retorna `409`.
- CRUD restrito a `ADMIN` (`require_admin`); a listagem é permitida a ambos os perfis.
- E-mails são normalizados para minúsculas/sem espaços e validados com `email-validator`
  (domínios reservados como `.local`/`.test` são rejeitados — usado `.dev` nos testes).
- Bootstrap exclusivamente via CLI (`python -m app.cli create-admin`): sem credenciais
  fixas, senha via `getpass` (não aparece em logs/argv), única exigência de senha:
  **tamanho mínimo de 4 caracteres** (decisão do usuário — sem exigências de
  complexidade: maiúsculas/minúsculas/dígitos), **múltiplos administradores
  permitidos** (regra de "apenas 1 admin" removida por decisão do usuário — o
  CLI pode ser executado várias vezes), validação de e-mail.

## 5. Clientes (decisões)

- `cnpj` armazenado **apenas com dígitos** (14), com `UNIQUE` no banco.
- Validação **no backend** (e espelhada no frontend): normalização de formatação
  (`11.222.333/0001-81` → `11222333000181`) e **cálculo dos dígitos verificadores**
  (dois dígitos, pesos oficiais), além da regra de sequência repetida (`11111111111111`).
  Implementação própria em `app/utils/cnpj.py`.
- Pesquisa por razão social, nome fantasia ou CNPJ (com ou sem formatação).
- Ordenação por whitelist (`legal_name`, `trade_name`, `created_at`, ...) — nunca
  interpolação de string na query.
- `trade_name` opcional; `NULL` no banco quando ausente.

## 6. Paginação e erros

- Contrato único: `GET` com `page` (≥1) e `limit` (1–100) →
  `{ items, page, limit, total, pages }` (schema `Page[T]`).
- Erros padronizados: `{"detail": "mensagem"}` (string) ou lista de erros de validação
  Pydantic; handlers globais em `app/core/exceptions.py` (404, 409, 401, 403, 500).
- A raiz `/` retorna informações da API (versão, endpoints) **sem expor segredos**.

## 7. Testes

- Banco de testes **isolado** `kanzen_test`: criado pela fixture (`psycopg` no banco
  `postgres`), schema aplicado via **Alembic** e `TRUNCATE` entre testes.
- As variáveis de ambiente (`DATABASE_URL`, `ENVIRONMENT=test`, `SECRET_KEY` de teste)
  são definidas **antes** de importar `app` (topo do `conftest.py`).
- `TestClient` do FastAPI (HTTPX) — sem porta de rede.
- Dados de CNPJ válidos gerados por implementação independente e conferidos contra
  referências conhecidas.

## 8. Docker (decisões)

- Imagens com **tags fixas**: `postgres:17.9-alpine`, `python:3.12.16-slim-bookworm`,
  `node:22.23.5-alpine` (nunca `latest`).
- Backend: `entrypoint.sh` executa `alembic upgrade head` antes do Uvicorn (migrations
  controladas no startup); bind mount do código com `--reload` para desenvolvimento.
- Frontend: `npm ci` no build; `node_modules` preservado em volume nomeado por cima do
  bind mount.
- Healthcheck do Postgres (`pg_isready`) + `depends_on: condition: service_healthy`.
- **Porta 15432** publicada no loopback: as portas 5432/5433 do loopback já estavam
  ocupadas neste host (conflito Docker Desktop/Windows). Em produção, remover o bloco
  `ports` do serviço `postgres`.
- Perfis `ADMIN`/`OPERATOR` não influenciam o compose (aplicação).

## 9. Atendimentos — modelo e decisões (Fase 2)

### 9.1. Entidades criadas

| Tabela | Papel |
| --- | --- |
| `tickets` | Atendimento (número, cliente, solicitante, descrição JSONB, etiqueta, responsável, localização, situação, datas) |
| `ticket_sequences` | Contador anual da numeração (`year` PK, `last_number`) |
| `ticket_relations` | Vínculo bidirecional entre atendimentos (`source_ticket_id`, `target_ticket_id`) |
| `ticket_events` | Linha do tempo/auditoria (tipo, usuário, data, valores antigos/novos, metadados) |

- Nomes de colunas seguem o briefing da Fase 2: `requester`, `assignee_id`, `created_by_id`,
  `completed_by_id`, `cancelled_by_id`, `cancellation_reason`.
- Enums (`ticket_label`, `ticket_status`, `ticket_location`, `ticket_event_type`) são
  armazenados como **VARCHAR** (`native_enum=False`), como `user_role` na Fase 1, com
  `CHECK` constraints equivalentes declaradas no model (`__table_args__`) e na migration.
- `sprint_id` já existe como `UUID NULL`, porém **sem FK**: a tabela `sprints` nasce na
  Fase 3; a FK será adicionada então (mudança aditiva). `location`/`status` já contemplam
  `SPRINT` e as filas do Kanban para a fase seguinte.
- Sem exclusão física de atendimentos: `DELETE /tickets/{id}` não existe (405). O
  encerramento é o cancelamento, que preserva todos os dados e a localização.

### 9.2. Numeração `ATD-AAAA-NNNNNN`

- `ticket_sequences(year PK, last_number)` consumida por
  `INSERT ... ON CONFLICT DO UPDATE ... RETURNING`:
  - a linha do ano é travada até o commit, serializando criações concorrentes;
  - **nunca** `MAX(number) + 1`;
  - o contador nunca diminui, então números de atendimentos cancelados **não** são
    reutilizados;
  - anos são independentes (cada ano começa em 1).
- Colunas `sequence_year` e `sequence_number` são gravadas junto com `number`, o que
  permite auditar/ordenar sem parsing de string.
- `number` tem `UNIQUE` no banco; o valor é sempre gerado pelo backend (`TicketCreate` não
  possui o campo; campos extras enviados no `POST`/`PUT` são ignorados).
- O ano é injetável no serviço (`next_sequence_number(db, year=...)`) para testes de
  virada de ano, sem depender do relógio.

### 9.3. Descrição rich text (Tiptap)

- Armazenada em `description JSONB` exatamente na estrutura do Tiptap (nunca HTML).
- Sanitização no backend (`app/utils/richtext.py`): lista branca de nós
  (`doc`, `paragraph`, `text`, `heading`, `bulletList`, `orderedList`, `listItem`,
  `blockquote`, `codeBlock`, `code`, `hardBreak`, `horizontalRule`) e marcas
  (`bold`, `italic`, `underline`, `strike`, `code`, `link`, `highlight`, `textStyle`),
  atributos permitidos por tipo, cores apenas em hexadecimal, links restritos a
  `http`/`https`/`mailto`/`tel`/`/`/`#`, profundidade máxima 40 e tamanho máximo 400 KB.
  Violações retornam **422**.
- A descrição precisa conter texto não vazio (documento/parágrafo vazio é rejeitado).
- No frontend, o editor usa Tiptap 3 (StarterKit + Underline + Highlight + TextStyle/Color
  + Placeholder) e a leitura usa o mesmo schema em modo somente leitura (sem `innerHTML`).

### 9.4. Pesquisa na descrição (sem busca ingênua no JSON)

- Função SQL imutável `kanzen_tiptap_text(jsonb)` percorre recursivamente o documento e
  concatena os nós `text`.
- Coluna **gerada** `tickets.description_text` (`GENERATED ALWAYS AS (...) STORED`) expõe
  esse texto para consulta.
- Índices **GIN trigram** (`pg_trgm`): `description_text`, `number`, `requester`,
  `clients.legal_name`, `clients.trade_name` e `clients.cnpj` (migration `0003`); índices
  B-tree para filtros
  (`client_id`, `assignee_id`, `created_at`, `completed_at`, `(status, location)`) e
  `UNIQUE` em `number`.
- A pesquisa (`search`) combina `ILIKE` com escape de curingas sobre número, solicitante,
  razão social, nome fantasia e `description_text`; CNPJ é comparado por dígitos (aceita
  máscara). Chaves internas do JSON (ex.: `"type":"paragraph"`) não são encontradas.

### 9.5. Edição (`PUT /tickets/{id}`)

- `TicketUpdate` estende `TicketCreate` (todos os campos editáveis obrigatórios;
  `assignee_id` anulável). `number`, `location`, `status` e `created_at` não fazem parte do
  schema — não são alteráveis.
- Eventos são gerados **somente para campos que realmente mudaram**:
  - `TICKET_LABEL_CHANGED` para etiqueta;
  - `TICKET_ASSIGNEE_CHANGED` para responsável (inclui remoção);
  - `TICKET_UPDATED` (com apenas os campos alterados) para cliente/solicitante/descrição.
- Sem mudanças: nenhum evento e `updated_at` não é alterado.
- Cliente e responsável são validados como **ativos** apenas quando mudam.
- Edição de atendimento cancelado é permitida (a situação não é alterada); os eventos
  registram a alteração.

### 9.6. Cancelamento

- `POST /tickets/{id}/cancel` exige justificativa (`reason`, 1–2000 caracteres).
- Grava `status=CANCELLED`, `cancelled_at`, `cancelled_by_id` e `cancellation_reason`,
  **preservando** `location`, dados e vínculos.
- Cancelar duas vezes retorna **409** (sem evento duplicado).
- Evento `TICKET_CANCELLED` com `old_values.status`, `new_values.status` e metadados
  (`reason`, `previous_status`, `previous_location`).

### 9.7. Relacionamentos

- Tabela `ticket_relations` com direção de criação (`source`/`target`), mas semântica
  **simétrica**: a listagem considera `source = id OR target = id`.
- `CHECK (source_ticket_id <> target_ticket_id)` impede autorrelacionamento (422 na API).
- `UNIQUE` sobre `(LEAST(source, target), GREATEST(source, target))` impede duplicidade nos
  dois sentidos (409 na API), mesmo sob concorrência.
- Criação e remoção gravam **dois eventos** (um em cada atendimento), com
  `related_ticket_id` e `related_ticket_number` nos metadados.
- Remover um vínculo não altera nem exclui os atendimentos.

### 9.8. Linha do tempo e auditoria

- Tipos nesta fase: `TICKET_CREATED`, `TICKET_UPDATED`, `TICKET_LABEL_CHANGED`,
  `TICKET_ASSIGNEE_CHANGED`, `TICKET_CANCELLED`, `TICKET_RELATION_CREATED`,
  `TICKET_RELATION_REMOVED`.
- `record_event` **não** faz commit: o evento entra na mesma transação da operação
  (falha na operação → nenhum evento; falha no evento → nenhuma operação). Teste dedicado
  cobre a atomicidade com `record_event` instrumentado.
- `created_at` usa `clock_timestamp()` (e não `now()`), garantindo instantes distintos para
  eventos gravados na mesma transação e ordem cronológica estável.
- Datas em UTC (`timestamptz`); o frontend converte para o horário local.
- Não existem endpoints de edição/exclusão de eventos — imutabilidade pela aplicação.
- `GET /tickets/{id}/events` é paginado e aceita `order=asc|desc` (padrão `asc`).
- Cada tipo de evento tem ícone e frase próprios no frontend (`src/lib/timeline.ts`).

### 9.9. Solicitantes e histórico do cliente

- Não há entidade de contatos: as sugestões vêm de `tickets.requester` do próprio cliente.
- `GET /clients/{id}/requesters?q=&limit=` pesquisa parcial (`ILIKE`, sem diferenciar
  maiúsculas), deduplica **case-insensitive** (`GROUP BY lower(requester)`) e limita o
  resultado.
- `GET /clients/{id}/tickets` aceita pesquisa/filtros/ordenação; por padrão **exclui
  cancelados** (`include_cancelled=true` para incluí-los; filtro explícito
  `status=CANCELLED` também os retorna).

### 9.10. API da Fase 2

- `GET/POST /tickets`, `GET/PUT /tickets/{id}`, `POST /tickets/{id}/cancel`
- `GET /tickets/{id}/events`
- `GET/POST /tickets/{id}/relations`, `DELETE /tickets/{id}/relations/{relation_id}`
- `GET /backlog`
- `GET /clients/{id}/tickets`, `GET /clients/{id}/requesters`

Não foram implementados `PATCH /tickets/{id}/label`, `PATCH /tickets/{id}/assignee`,
`POST /tickets/{id}/move`, `POST /tickets/{id}/reopen` nem `GET /tickets/search`: as
alterações de etiqueta/responsável acontecem no `PUT` (com eventos dedicados) e a pesquisa
global é o próprio `GET /tickets?search=...` (com paginação/filtros). Movimentação e
reabertura pertencem às fases seguintes.

### 9.11. Frontend da Fase 2

- Rotas: `/backlog`, `/tickets/new`, `/tickets/:id`, `/tickets/:id/edit`, `/clients/:id`
  (a raiz redireciona para `/backlog`).
- Catálogo único de etiquetas (cor + ícone Lucide) em `src/lib/labels.ts`; chips
  reutilizáveis em `src/components/chips.tsx`.
- `Combobox` (Popover + pesquisa) reutilizado para cliente e para escolher atendimento a
  relacionar; `RequesterInput` consome as sugestões do backend.
- Backlog em cards com número, cliente, solicitante, etiqueta, responsável, data e resumo;
  estados de carregamento (skeleton), vazio e erro; paginação.
- Detalhe com abas (linha do tempo e relacionamentos), descrição renderizada com o schema
  do editor (sem HTML), confirmação para cancelamento e remoção de vínculo.
- Tela do cliente com histórico paginado, pesquisa, filtros, ordenação e acesso direto.
- Sem recarregamento total de página: navegação por React Router e invalidação de cache do
  TanStack Query.

### 9.12. Migrations e testes

- `0002_tickets_events_relations` cria `pg_trgm`, a função `kanzen_tiptap_text`, as quatro
  tabelas, constraints e índices. Reversível e validada em banco vazio e em banco da
  Fase 1 (`upgrade 0001 → head`, `downgrade 0001`, `upgrade head`).
- `0003_client_cnpj_trgm_index` adiciona o índice trigram de `clients.cnpj` (aditiva,
  reversível).
- `migrations/env.py` importa os novos models para o autogenerate.
- Testes da Fase 2: `test_tickets.py`, `test_ticket_numbering.py`,
  `test_ticket_relations.py`, `test_ticket_events.py`, `test_tickets_search.py`,
  `test_clients_tickets.py`, `test_richtext.py` (+ fábricas em `tests/factories.py`).
  O `TRUNCATE` entre testes inclui as novas tabelas. Suíte completa: **199 testes**.

## 10. Sprints e quadro Kanban (Fase 3)

### 10.1. Modelo de dados

| Tabela/coluna | Papel |
| --- | --- |
| `sprints` | Sprint (`name`, `description`, `status` OPEN/CLOSED, criador, timestamps, encerramento) |
| `tickets.sprint_id` | FK para `sprints` (`ON DELETE RESTRICT`); nula no backlog |
| `tickets.board_position` | Posição fracionária do card na fila (somente em SPRINT) |
| `ticket_completions` | Um registro por ciclo de conclusão; a reabertura preenche `reopened_*` sem apagar a conclusão |
| `sprint_events` | Auditoria de Sprint (criação/edição/encerramento/exclusão), com FK anulável para preservar a exclusão |
| `ticket_events` (novas colunas) | `source_sprint_id`, `target_sprint_id`, `old_status`, `new_status`, `old_location`, `new_location` |

- As filas são os próprios valores de `ticket_status`: `TODO`, `IN_PROGRESS`, `BLOCKED`,
  `HOMOLOGATION` e `COMPLETED`. `BACKLOG` e `CANCELLED` ficam fora do quadro.
- Check constraint garante consistência: backlog sem Sprint/posição; Sprint sempre com
  Sprint e posição; cancelado pode estar no backlog ou numa Sprint até ser retirado.
- Nenhuma Sprint pode ser reaberta nesta versão; Sprints encerradas continuam consultáveis
  (somente leitura).

### 10.2. Ordenação persistente

- `board_position` é `double precision`; novos cards entram com passo `1024`.
- Inserir entre dois cards usa a média dos vizinhos; apenas o card movimentado é atualizado.
- Se o intervalo fracionário se esgotar (`< 1e-6`), somente a fila afetada é reindexada.
- O frontend envia `before_ticket_id`/`after_ticket_id` (vizinhos imediatos); o backend
  valida que pertencem à fila e calcula a posição. O cliente nunca informa a posição.
- Empates são desfeitos por `created_at`/`id`, mas o lock da Sprint serializa o cálculo.

### 10.3. Regras de movimentação

- **Backlog → Sprint**: Sprint aberta, atendimento ativo no backlog, entra em `TODO`,
  preserva responsável e grava `TICKET_ADDED_TO_SPRINT`.
- **Sprint → backlog**: Sprint aberta, não concluído; remove Sprint/fila e preserva
  responsável/dados; grava `TICKET_REMOVED_FROM_SPRINT`. Cancelados também podem sair
  (situação `CANCELLED` preservada) para permitir o encerramento.
- **Sprint → Sprint**: ambas abertas, atendimento não concluído/cancelado; destino `TODO`,
  preserva responsável; grava `TICKET_TRANSFERRED_BETWEEN_SPRINTS`.
- **Fila → fila / reordenação**: Sprint aberta, atendimento não cancelado; grava
  `TICKET_MOVED` ou `TICKET_POSITION_CHANGED`. Não há sequência rígida entre filas.
- **A fazer → Em desenvolvimento**: exige responsável. O `assignee_id` pode vir na mesma
  requisição; atribuição e movimento são gravados na mesma transação (eventos
  `TICKET_ASSIGNEE_CHANGED` + `TICKET_MOVED`).
- **Conclusão**: somente via Kanban; `completed_at`/`completed_by_id` são definidos pelo
  backend, um novo `ticket_completions` é criado e `TICKET_COMPLETED` é auditado. Concluir
  novamente sem reabrir retorna `409`.
- **Reabertura**: operação própria, apenas para `COMPLETED`; destino obrigatório
  backlog ou `TODO` de Sprint aberta; limpa a conclusão atual, preserva ciclos anteriores,
  atualiza o ciclo aberto com `reopened_*` e audita `TICKET_REOPENED`.
- **Cancelados**: não aparecem nas filas, não movimentam, não concluem e não reabrem.

### 10.4. Encerramento e exclusão

- **Encerrar** exige que todos os atendimentos associados estejam `COMPLETED`. Qualquer
  outro estado (inclusive `CANCELLED`) bloqueia com `409` e a lista `pending_tickets`.
  Nenhuma transferência automática é feita. A operação grava `SPRINT_CLOSED` com usuário e
  data/hora.
- **Excluir** só é permitido sem nenhum atendimento associado (a FK `RESTRICT` também
  protege no banco). A auditoria `SPRINT_DELETED` guarda um snapshot da Sprint e sobrevive
  à exclusão (`sprint_id` nulo).

### 10.5. Concorrência

- Operações que alteram um atendimento travam **primeiro o ticket** (`SELECT ... FOR UPDATE`)
  e depois as Sprints envolvidas, em ordem determinística de UUID.
- Encerramento/exclusão travam apenas a linha da Sprint. Como não adquirem locks de
  atendimento, não formam ciclo com as movimentações.
- O lock da Sprint serializa encerramento, movimentação, cálculo de posição e reordenação.
- Consequências testadas: duas tentativas de encerramento → uma vence; movimentação
  concorrente com encerramento → nunca deixa card pendente em Sprint encerrada; duas
  movimentações do mesmo card são serializadas; duas transferências para Sprints diferentes
  → apenas uma associação; reordenações concorrentes mantêm posições únicas.

### 10.6. Auditoria

- `ticket_events` registra origem/destino (Sprint e localização), fila anterior/nova,
  valores antigos/novos, usuário e metadados (nomes de Sprint, motivo, alvo da reabertura).
- `sprint_events` registra operações sem atendimento associado.
- Eventos e operação são gravados na mesma transação (`record_event` não faz commit).
- A linha do tempo do frontend (`src/lib/timeline.ts`) traduz todos os novos tipos, com
  ícones e textos legíveis.

### 10.7. API e permissões

- `GET/POST /sprints`, `GET/PUT/DELETE /sprints/{id}`, `POST /sprints/{id}/close`,
  `GET /sprints/{id}/board`, `GET /sprints/{id}/events`.
- `POST /tickets/{id}/move-to-sprint`, `/move-to-backlog`, `/transfer-sprint`, `/move`,
  `/complete`, `/reopen`.
- ADMIN cria/edita/encerra/exclui Sprints; ADMIN e OPERATOR consultam Sprints/quadros,
  transferem, movimentam, reordenam, concluem e reabrem atendimentos. A autorização é
  sempre verificada no backend (`require_admin`).

### 10.8. Frontend

- `dnd-kit` (`@dnd-kit/core`, `@dnd-kit/sortable`, `@dnd-kit/utilities`) no quadro.
- Rotas `/sprints` (listagem/gerenciamento) e `/sprints/:id` (Kanban com cinco colunas,
  contadores, rolagem, reordenação e overlay de arraste).
- Sem atualização otimista: o card só sai da coluna de origem após a confirmação do
  backend; erros restauram o quadro e exibem mensagem.
- Modal de responsável intercepta A fazer → Em desenvolvimento sem responsável.
- Cards abrem o detalhe já existente; o detalhe ganhou ações de fluxo e a aba de linha do
  tempo exibe os novos eventos.
- A descrição nos cards do backlog/Kanban usa uma prévia com formatação inline (negrito,
  itálico, links, cores, destaque e código) e um popover com o documento rico completo.
  Títulos e listas são achatados na prévia para manter o card compacto; o conteúdo completo
  continua disponível no popover e no detalhe do atendimento. Nada é renderizado via HTML
  arbitrário: o JSON do Tiptap é convertido em elementos React.
- Backlog permite seleção múltipla e transferência explícita para Sprint, com atalho para
  abrir o quadro de destino.

### 10.9. Testes e migrations

- Novos arquivos: `test_sprints.py`, `test_kanban.py`, `test_completion_reopen.py` e
  `test_sprint_concurrency.py`, além das fábricas de Sprint em `tests/factories.py`.
- O `TRUNCATE` entre testes inclui `sprint_events`, `ticket_completions` e `sprints`.
- A `0004_sprints_kanban` foi validada em `upgrade → downgrade 0003 → upgrade head` e é
  reversível. A Fase 2 permanece intacta (atendimentos antigos continuam no backlog).
- Suíte completa da Fase 3: **250 testes**.

## 11. Fase 4 — comentários, anexos e notificações

### 11.1. Comentários

- `ticket_comments` guarda autor, conteúdo e `deleted_at`; a exclusão é **lógica** e o
  conteúdo permanece no banco para a auditoria.
- Criação/edição/exclusão exigem autenticação; edição e exclusão são restritas ao autor
  (sem exceção administrativa, como pede a especificação).
- Cada operação grava `ticket_events` na mesma transação (`TICKET_COMMENT_CREATED`,
  `_UPDATED`, `_DELETED`). A edição preserva conteúdo antigo e novo; a exclusão preserva o
  antigo na auditoria, mas a linha do tempo não o reapresenta.
- Comentários e auditoria são seções distintas na interface (abas próprias).

### 11.2. Anexos e armazenamento

- `ticket_attachments` contém apenas metadados; o binário nunca entra no PostgreSQL.
- Interface `StorageBackend` (`services/storage_service.py`) com `save/open/delete/exists`,
  temporários e chave opaca. A implementação atual é `LocalStorage` em volume Docker;
  a troca por S3 fica isolada nessa camada.
- Chave física: `{2 primeiros hex do ticket}/{ticket}/{uuid}.{ext}`. O nome original só é
  exibido/servido; nunca vira caminho. Toda chave é validada contra path traversal e o
  staging fica dentro da raiz.
- Upload é lido em blocos (1 MiB), gravado em temporário, validado por extensão + MIME
  declarado + magic bytes, e só então promovido para a chave definitiva. Falhas após a
  gravação disparam compensação (remoção dos arquivos) antes de propagar o erro.
- Limites e formatos são centralizados em `core/attachments.py` e configurações
  `ATTACHMENTS_*`. SVG/HTML são aceitos, mas sempre baixados como octet-stream.
- Exclusão é lógica. `ATTACHMENTS_RETENTION_DAYS` define a retenção; o comando
  `python -m app.cli purge-attachments [--dry-run]` remove apenas arquivos físicos de
  anexos já excluídos e marca `file_removed_at`.
- Visualização/download são sempre autenticados e validam `ticket_id + attachment_id`;
  `Range` é suportado para áudio/vídeo. `nosniff` em todas as respostas.

### 11.3. Notificações e WebSocket

- `notifications` é a fonte oficial. A notificação é criada na mesma transação da operação
  (atribuição ou novo comentário) e publicada **somente após o commit** por um listener
  `after_commit` da sessão (`app/db/session.py` → `notification_service.publish_pending`).
  Sem conexão, permanece persistida para sincronização.
- Regras estritas: atribuição notifica o novo responsável (exceto mesmo responsável,
  remoção ou auto-atribuição); comentário notifica o responsável atual (exceto autor ou
  ausência de responsável). Nenhum outro evento gera notificação.
- `NotificationHub` mantém múltiplas conexões por usuário em memória, com remoção de
  conexões mortas. O event loop é associado no `lifespan` do FastAPI; a publicação é
  thread-safe (`call_soon_threadsafe`) porque os endpoints síncronos rodam em threadpool.
- Autenticação do WebSocket: primeira mensagem `{"type":"auth","token":...}`; o token
  nunca vai na URL. Origem validada contra `CORS_ORIGINS`; heartbeat `ping/pong` e timeout.
- Frontend: central no cabeçalho com contador e lista, leitura individual/total, reconexão
  com espera exponencial (limite de 30s + jitter), deduplicação por `id` e reconsulta da API
  após `auth_ok` para fechar a corrida entre leitura inicial e conexão.

### 11.4. Testes, migrations e infraestrutura

- Migration incremental `0005_comments_files_notifs` (tabelas, índices e constraints),
  reversível; não altera migrations anteriores.
- Testes novos: `test_comments.py`, `test_attachments.py`, `test_notifications.py` e
  `test_notifications_ws.py`, com armazenamento temporário isolado.
- `python-multipart` foi adicionado para uploads multipart.
- Compose ganhou o volume `attachments_data` montado em `/data/attachments` e variáveis
  `ATTACHMENTS_*`/`WS_*`. O Vite faz proxy de WebSocket (`ws: true`).
- Suíte completa da Fase 4: **296 testes**.

## 12. Pendências naturais para as próximas fases

- Reativação de atendimentos cancelados, datas planejadas de Sprint, filas
  personalizáveis e dashboard gerencial (fora do escopo atual).
- Evolução do armazenamento para S3 (interface já preparada) e política de retenção
  agendada por infraestrutura.
- Testes E2E de navegador (Playwright) e métricas/observabilidade externas.

## 13. Fase 5 — consolidação, segurança e produção

A Fase 5 não introduziu funcionalidade de negócio. As decisões abaixo endurecem e
documentam o que já existia.

### 13.1. Sessão e autenticação

- Login tem limitador em memória de janela deslizante, por **IP + e-mail** (padrão 10
  falhas/60s) e por **IP** (padrão 60/60s). Somente falhas contam; sucesso limpa a chave da
  conta. Resposta `429` com `Retry-After`.
- Usuário inexistente executa uma verificação Argon2id descartável, reduzindo inferência de
  contas por tempo.
- `decode_access_token` exige `sub` UUID, `type=access` e `exp`.
- Refresh token é buscado com `SELECT ... FOR UPDATE`; renovações concorrentes são
  serializadas. O frontend usa Web Locks (`kanzen-auth-refresh`) para coordenar abas e
  reduzir rotação duplicada.
- Desativação de usuário revoga refresh tokens e encerra WebSockets abertos. Troca de senha
  por administrador também revoga os refresh tokens.
- `SECURE_COOKIES` permite override consciente de `Secure` em smoke tests HTTP; o padrão em
  produção continua `true`.

### 13.2. WebSocket

- A conexão guarda o `exp` do access token e é encerrada quando ele expira (código 4408); o
  cliente reconecta e renova pela API.
- Cada `ping` verifica se o usuário continua ativo; inativo → código 4403.
- Desativação via API fecha as conexões imediatamente (`notification_hub.close_user_threadsafe`).
- O frontend trata 4403 como sessão inválida e volta ao login; 4408 reconecta.

### 13.3. Integridade no banco

- Migration `0006_integrity` adiciona constraints: `IN_PROGRESS` exige responsável;
  `COMPLETED` exige data/usuário; `CANCELLED` exige data/usuário/justificativa; pares
  data/usuário andam juntos.
- `migrations/env.py` importa o pacote inteiro de models, e os models declaram os mesmos
  nomes de índices das migrations. `alembic check` fica limpo.
- Nenhuma migration destrutiva; `0006` é reversível.

### 13.4. Observabilidade e borda

- `RequestContextMiddleware` gera/propaga `X-Request-ID`, adiciona cabeçalhos de segurança,
  aplica `Cache-Control: no-store` na API, limita o corpo total da requisição e registra
  método/rota/status/duração/IP em JSON.
- Logs de erro de banco registram apenas o tipo, sem SQL/parâmetros.
- Health: `/health/live`, `/health/ready` (banco + armazenamento) e `/health`.
- CORS restrito a métodos/cabeçalhos usados; OpenAPI pode ser desligado em produção
  (`DOCS_ENABLED=false`).
- Frontend de produção em Nginx com SPA fallback, proxy `/api` e WebSocket, CSP,
  `nosniff`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, gzip e
  `client_max_body_size 130m`.

### 13.5. Frontend

- Code splitting por rota e carregamento tardio do editor Tiptap no popover de descrição.
- Correção do cálculo de vizinhos ao arrastar um card uma posição para baixo.
- Sensores de teclado no dnd-kit; melhorias de foco, skip link, tabelas com rolagem,
  `aria-expanded` no menu mobile e textos acessíveis em português.
- Erros de status de usuário/cliente agora exibem toast; validação de dígitos do CNPJ também
  no formulário.
- `ErrorBoundary` global evita tela branca.
- 403 de usuário inativo e WebSocket 4403 encerram a sessão local.
- Testes unitários com Vitest (utilitários de CNPJ e rich text).

### 13.6. Infraestrutura, backup e documentação

- `Dockerfile.prod` do backend instala dependências de produção, roda como UID/GID 10001 e
  usa `setpriv` após preparar o volume; Uvicorn com **um worker**, sem reload e sem access
  log duplicado.
- `Dockerfile.prod` do frontend faz build multi-stage e serve com Nginx fixado.
- `docker-compose.prod.yml` não expõe banco/backend, usa healthchecks encadeados, limites de
  log e `no-new-privileges` no backend.
- Scripts `scripts/backup.sh` e `scripts/restore.sh` cobrem banco + anexos, consistência,
  checksums, manifesto, retenção, restauração com backup de segurança e verificação de
  integridade. O teste real de restauração está documentado.
- CLI ganhou `check-integrity` e `purge-refresh-tokens`.
- Documentação consolidada em `estado_projeto.md`, `implantacao.md`, `operacao.md`,
  `backup_e_restauracao.md` e `diagnostico_fase5.md`.
- Decisão mantida: aplicação monoprocesso para preservar o hub WebSocket e o rate limiter
  em memória. Escala horizontal exigiria backend compartilhado e fica fora do escopo.

## 14. Fase 6 — pesquisa global e produtividade

### 14.1. Pesquisa textual normalizada

- A busca é **case-insensitive** e **accent-insensitive**. A migration `0007` habilita a
  extensão `unaccent` e cria a função imutável `kanzen_unaccent(text)` (o `unaccent` nativo
  é `STABLE`, portanto não pode indexar).
- Foram substituídos os índices trigram de texto cru por índices GIN sobre
  `kanzen_unaccent(lower(coluna))` em `clients.legal_name`, `clients.trade_name`,
  `tickets.requester` e `tickets.description_text`. A consulta usa exatamente a mesma
  expressão do índice.
- `tickets.number` e `clients.cnpj` mantêm índices trigram próprios (não precisam de
  normalização de acentos).
- A extensão é instalada no schema `public` (padrão da imagem oficial do PostgreSQL). A
  função referencia `public.unaccent` explicitamente para funcionar durante a criação de
  índices (DDL restringe o `search_path`).

### 14.2. Consulta com `UNION`

- Um `OR` envolvendo colunas de `tickets` e `clients` no mesmo nível impedia o uso dos
  índices (Seq Scan). A busca foi dividida em:
  1. `SELECT id FROM tickets` para número/solicitante/descrição;
  2. `SELECT id FROM tickets JOIN clients` para razão/fantasia/CNPJ;
  3. `UNION` deduplicado, usado em `tickets.id IN (...)`.
- O `UNION` mantém a semântica original (OR entre todos os campos) e permite BitmapOr dos
  índices trigram. A contagem usa o mesmo subselect.
- `number` e `requester` ganharam filtros independentes para permitir combinações que o
  termo livre (OR) não permitia.

### 14.3. Pesquisa rápida

- `GET /tickets/quick-search` retorna `TicketSearchItem`: identificação, cliente,
  solicitante, etiqueta, situação, local, responsável, Sprint e um trecho da descrição.
- Nunca retorna o JSONB completo da descrição nem anexos; limite padrão 8 (máximo 10).
- O trecho é calculado no backend com dobra de acentos e janela ao redor da correspondência.
- A consulta é única, com joins explícitos — sem N+1.

### 14.4. Pesquisa avançada

- Página `/search` com filtros combináveis, URL como fonte de verdade (compartilhável e
  recarregável), paginação (20/página) e ordenação por criação/atualização/número.
- Texto livre usa debounce de 300 ms; a URL é atualizada com `replace` para não poluir o
  histórico do navegador.
- A tabela oculta colunas menos prioritárias em telas pequenas e permite rolagem horizontal.

### 14.5. Atendimentos recentes

- Persistidos em `localStorage` (chave `kanzen.recent-tickets.v1`), limite 8, sem
  duplicidade, com atualização entre abas via evento + `storage`.
- Guarda apenas id, número, cliente, solicitante, trecho de 120 caracteres e instante.
- Não foi criada tabela: é conveniência de navegação por dispositivo, não dado de negócio.
  Sincronização entre dispositivos exigiria decisão de produto e nova entidade.

### 14.6. Atalhos

- `Ctrl/⌘+K` (pesquisa global), `Alt+N` (novo), `Alt+B` (backlog), `Alt+S` (sprints),
  `Alt+P` (pesquisa avançada).
- Evitados atalhos do Tiptap (`Ctrl+B/I/U`) e combinações nativas comuns. O `Ctrl+K` é
  interceptado com `preventDefault` por ser o padrão de command palette.
- A lista é exibida no menu do usuário (“Atalhos de teclado”).

### 14.7. Bootstrap de sessão

- O bootstrap passou a usar `refreshAccessToken()` (single-flight + Web Locks) em vez de
  chamar `/auth/refresh` diretamente. Isso evita que o efeito duplo do React StrictMode
  apresente o mesmo refresh token duas vezes; com rotação + detecção de reuso, a segunda
  chamada revogaria todas as sessões. Depois da renovação, o usuário é obtido em `/auth/me`.

### 14.8. Testes E2E

- Playwright em `frontend/e2e`, com `workers: 1` para determinismo.
- `scripts/e2e.sh` recria o banco **`kanzen_e2e`** (guarda que exige sufixo `_e2e`), aplica
  migrations, cria ADMIN/OPERATOR e sobe backend (8001) + Vite (5174) isolados.
- Nunca usa o banco de desenvolvimento/produção. Dados de teste são criados via API com
  nomes/CNPJs únicos.
- A massa de benchmark usa banco separado `kanzen_perf` e é removida ao final (opcional
  `--keep`).

### 14.9. Tema visual (paleta Arctic reflection)

- A identidade visual passou a usar a paleta **Arctic reflection**:
  `#5289AD` (primário), `#243C4C` (menu/cabeçalho e texto forte), `#ACBCBF`
  (secundário/bordas), `#F4FCFB` (fundo) e `#698696` (texto secundário).
- As cores foram aplicadas apenas pelos tokens CSS em `frontend/src/index.css`
  (`--background`, `--primary`, `--sidebar`, `--border`, `--muted`, etc.), sem alteração de
  layout, espaçamento ou componentes.
- Variações claras/escuras foram derivadas da paleta para manter contraste e legibilidade
  (texto secundário, bordas, estados de hover e tema escuro).
- Cores semânticas de etiquetas/situações (dúvida, correção, urgência etc.) foram mantidas
  para preservar o significado definido na especificação.

### 14.10. Credenciais do PostgreSQL no Docker Compose

- O Compose **não** interpola mais a senha diretamente em `DATABASE_URL`. Ele envia
  `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD` e `POSTGRES_DB`
  separadamente.
- O backend monta a URL com `sqlalchemy.engine.URL.create`, que percent-encoda `@`, `:`,
  `/`, `#`, `%` e outros caracteres especiais da senha. Sem isso, uma senha como `...@7`
  fazia o parser interpretar `7@postgres` como host (`failed to resolve host '7@postgres'`).
- Fora do Docker, `DATABASE_URL` continua sendo a forma preferencial; se a senha tiver
  caracteres especiais, ela deve ser codificada na URL (ex.: `@` → `%40`).
- A alteração de `POSTGRES_PASSWORD` no `.env` **não** altera a senha de um volume
  PostgreSQL já inicializado; nesse caso é necessário `ALTER ROLE` ou recriar o volume
  conscientemente.

### 14.11. Troca de senha pelo próprio usuário

- Endpoint autenticado `POST /auth/change-password`; não exige perfil ADMIN.
- Exige a **senha atual** mesmo com sessão válida, evitando troca por sessão deixada aberta.
- Reutiliza a política existente: mínimo de 4 caracteres, sem exigência de complexidade.
- Rejeita nova senha igual à atual.
- Após a troca, revoga **todos** os refresh tokens do usuário, limpa o cookie da sessão e o
  frontend encerra o estado local, exigindo novo login. Access tokens já emitidos seguem a
  política existente de curta duração (15 min).

### 14.12. Origem do WebSocket de notificações

- Além das origens explícitas em `CORS_ORIGINS`, o WebSocket aceita a **mesma origem do
  host** que serviu a aplicação (`Origin` com mesmo `netloc` do header `Host`).
- Isso evita que uma divergência de configuração (HTTP/HTTPS, porta ou domínio do proxy)
  derrube apenas o WebSocket, mantendo a proteção contra cross-site WebSocket hijacking.
- O Nginx de produção encaminha `Host` com `$http_host` (preserva a porta quando houver).
- Origens recusadas são registradas em log com `origin` e `host`, sem expor tokens.
