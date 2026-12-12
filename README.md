# Kanzen — Sistema de Gestão de Atendimentos

Aplicação web interna para a **Kanzen Informática Ltda.** — cadastro de clientes e gestão de
atendimentos técnicos. Este repositório contém as **Fases 1 (Fundação)**, **2 (Núcleo de
Atendimentos e Backlog)**, **3 (Sprints e quadro Kanban)**, **4 (Comentários, Anexos e
Notificações)**, **5 (Consolidação, Qualidade, Segurança e Preparação para Produção)** e
**6 (Pesquisa Global, Produtividade e Evolução Funcional)** concluídas: auditoria funcional,
endurecimento de autenticação/WebSocket/uploads, logging estruturado, health checks,
constraints de integridade, imagens Docker de produção, scripts de backup/restauração
testados, pesquisa global/avançada com índices normalizados, atendimentos recentes, atalhos
e testes E2E com Playwright.

> Fonte oficial de requisitos: [`docs/especificacao_funcional_tecnica.md`](docs/especificacao_funcional_tecnica.md)
> — não alterar; decisões técnicas complementares em [`docs/decisoes_e_arquitetura.md`](docs/decisoes_e_arquitetura.md).
>
> **Documentação:** [estado do projeto](docs/estado_projeto.md) ·
> [pesquisa global](docs/pesquisa_global.md) · [implantação](docs/implantacao.md) ·
> [operação](docs/operacao.md) · [backup e restauração](docs/backup_e_restauracao.md) ·
> [diagnóstico Fase 5](docs/diagnostico_fase5.md) · [relatório Fase 5](docs/relatorio_fase5.md) ·
> [diagnóstico Fase 6](docs/diagnostico_fase6.md) · [relatório Fase 6](docs/relatorio_fase6.md).

## Escopo entregue

### Fase 1 — Fundação

| Item | Status |
| --- | --- |
| Estrutura do projeto + Docker Compose | ✅ |
| PostgreSQL (volume, healthcheck, porta não exposta em produção) | ✅ |
| FastAPI + SQLAlchemy 2.x + Pydantic 2 + Uvicorn | ✅ |
| Alembic (único mecanismo de criação de schema) | ✅ |
| Autenticação JWT (login, refresh em cookie HttpOnly, rotação, logout, CSRF) | ✅ |
| Usuários (CRUD restrito a ADMIN, proteção do último admin) | ✅ |
| Clientes (CRUD, validação de CNPJ, pesquisa, filtro, paginação, ordenação) | ✅ |

### Fase 2 — Núcleo de atendimentos e backlog

| Item | Status |
| --- | --- |
| Atendimentos: criação, consulta, edição e cancelamento (sem exclusão física) | ✅ |
| Numeração automática `ATD-AAAA-NNNNNN`, anual, transacional e à prova de concorrência | ✅ |
| 7 etiquetas fixas com cor e ícone padronizados (Lucide) | ✅ |
| Responsável opcional (usuário ativo, sem restrição de propriedade) | ✅ |
| Descrição rich text (Tiptap) em JSONB, com sanitização no backend | ✅ |
| Backlog global independente de sprints (pesquisa, filtros, ordenação) | ✅ |
| Relacionamentos bidirecionais entre atendimentos (inclusive de clientes diferentes) | ✅ |
| Linha do tempo/auditoria imutável, na mesma transação da operação | ✅ |
| Pesquisa global (número, cliente, CNPJ, solicitante e texto da descrição) | ✅ |
| Sugestões de solicitantes por cliente (autocomplete) | ✅ |
| Histórico de atendimentos na tela do cliente | ✅ |
| Testes automatizados | ✅ |
| README + documentação técnica | ✅ |

### Fase 3 — Sprints e quadro Kanban

| Item | Status |
| --- | --- |
| Sprints (criação/edição/encerramento/exclusão restritos a ADMIN) | ✅ |
| Múltiplas Sprints abertas simultaneamente | ✅ |
| Backlog → Sprint, Sprint → backlog e Sprint → Sprint (transacionais) | ✅ |
| Quadro Kanban com as cinco filas fixas, uma por Sprint | ✅ |
| Drag-and-drop com `dnd-kit` e ordenação persistente por fila | ✅ |
| Cards com prévia formatada do rich text + popover com a descrição completa | ✅ |
| Responsável obrigatório para entrar em Em desenvolvimento (modal + backend) | ✅ |
| Conclusão com data/usuário do backend e histórico de ciclos (`ticket_completions`) | ✅ |
| Reabertura para backlog ou A fazer de uma Sprint aberta | ✅ |
| Encerramento somente sem atendimentos pendentes (cancelados precisam sair) | ✅ |
| Exclusão somente de Sprint sem atendimentos | ✅ |
| Atendimentos cancelados fora do fluxo operacional | ✅ |
| Auditoria de movimentações (`ticket_events`) e de Sprints (`sprint_events`) | ✅ |
| Testes automatizados (250 testes, incluindo concorrência) | ✅ |

### Fase 4 — Comentários, anexos e notificações

| Item | Status |
| --- | --- |
| Comentários por atendimento, com autor, edição pelo próprio autor e exclusão lógica | ✅ |
| Auditoria atômica de criação/edição/exclusão de comentários | ✅ |
| Anexos múltiplos com metadados no PostgreSQL e binário fora do banco | ✅ |
| Armazenamento local persistente em volume Docker, atrás de interface substituível | ✅ |
| Validação de extensão, MIME declarado e magic bytes; limite configurável | ✅ |
| Nomes físicos aleatórios, proteção contra path traversal e sobrescrita | ✅ |
| Visualização inline de imagens/PDF/áudio/vídeo e download dos demais formatos | ✅ |
| Exclusão lógica de anexos + retenção configurável e CLI de limpeza física | ✅ |
| Notificações persistentes de atribuição e novo comentário (sem eventos extras) | ✅ |
| Central de notificações com contador, leitura individual/total e navegação | ✅ |
| WebSocket autenticado por primeira mensagem (token fora da URL), com heartbeat | ✅ |
| Sincronização por API após reconexão e entrega após commit | ✅ |
| Testes automatizados da Fase 4 (296 no total naquele momento) | ✅ |

Fora do escopo desta fase: notificações por e-mail/SMS, portal externo para clientes,
comentários encadeados, anexos em comentários, menções, integração S3 e dashboard gerencial.

### Fase 5 — Consolidação, segurança e produção

| Item | Status |
| --- | --- |
| Auditoria funcional, de banco, segurança, desempenho e UX | ✅ |
| `alembic check` sem drift; models alinhados às migrations | ✅ |
| Constraints de banco para responsável/conclusão/cancelamento | ✅ (`0006_integrity`) |
| Rate limit de login (IP+e-mail e IP) + timing de usuário inexistente | ✅ |
| Revogação de sessão em troca de senha/desativação | ✅ |
| WebSocket expira com o token e fecha usuário desativado | ✅ |
| Logs JSON com request ID; erros de banco sem SQL/parâmetros | ✅ |
| Cabeçalhos de segurança, `no-store` na API, CORS restrito | ✅ |
| Health checks `live`/`ready` e Docker healthchecks encadeados | ✅ |
| Limite total de requisição e limite de upload no Nginx | ✅ |
| Docker de produção (backend não-root, Nginx, HTTPS-ready) | ✅ |
| Backup consistente (banco + anexos), checksums, retenção | ✅ |
| Restauração real testada em ambiente isolado | ✅ |
| Code splitting por rota e carregamento tardio do editor | ✅ |
| Correções de Kanban, acessibilidade e erros silenciosos | ✅ |
| Testes backend (307) + frontend unitário (Vitest) | ✅ |
| Teste de carga interno registrado | ✅ |
| README + documentação de implantação/operação/backup | ✅ |

### Fase 6 — Pesquisa global, produtividade e evolução funcional

| Item | Status |
| --- | --- |
| Pesquisa global em todas as telas (campo no cabeçalho + `Ctrl/⌘+K`) | ✅ |
| Resultados rápidos com debounce, teclado, destaque e limite de 8–10 | ✅ |
| Busca por número, razão/fantasia, CNPJ, solicitante e descrição | ✅ |
| Busca sem diferença de caixa/acentos (extensão `unaccent`) | ✅ |
| Inclui atendimentos concluídos e cancelados com a situação | ✅ |
| Endpoint enxuto `GET /tickets/quick-search` (sem JSONB completo) | ✅ |
| Página de pesquisa avançada `/search` com filtros combináveis | ✅ |
| Filtros de Sprint, número e solicitante independentes | ✅ |
| Paginação, ordenação e filtros preservados na URL | ✅ |
| Atendimentos recentes no cabeçalho (limite 8, sem duplicidade) | ✅ |
| Atalhos `Ctrl+K`, `Alt+N/B/S/P` e diálogo de ajuda | ✅ |
| Índices GIN/trigram normalizados + consulta com `UNION` indexada | ✅ (`0007_search`) |
| Benchmark de pesquisa (20 mil atendimentos) | ✅ p50 7,26 ms |
| Testes E2E Playwright (login, pesquisa, filtros, recentes, criação, Kanban, autorização) | ✅ 13 testes (15 cenários) |
| Correção do refresh duplicado no bootstrap (StrictMode/abas) | ✅ |
| README + `docs/pesquisa_global.md` + relatório da fase | ✅ |

## Pré-requisitos

- [ASDF](https://asdf-vm.com/) (ou qualquer gerenciador de versões) com as versões do arquivo
  [`.tool-versions`](.tool-versions):
  - `python 3.12.9`
  - `nodejs 22.23.3`
- [Docker + Docker Compose](https://docs.docker.com/)
- `psql` (opcional, para inspeção manual do banco)

```bash
asdf install          # instala as versões fixadas no projeto
python --version      # deve ser 3.12.9
node --version        # deve ser 22.23.3
```

## Configuração (`.env`)

```bash
cp .env.example .env
# Edite os valores obrigatórios:
#   POSTGRES_PASSWORD  — senha forte do banco
#   SECRET_KEY         — gere com: openssl rand -hex 32
```

O arquivo `.env` é ignorado pelo Git (`.gitignore`) e **nunca** deve ser versionado.

### Configuração de anexos e notificações (Fase 4)

| Variável | Padrão | Descrição |
| --- | --- | --- |
| `ATTACHMENTS_DIR` | `data/attachments` (raiz do repositório; no Docker `/data/attachments`) | Diretório raiz do armazenamento local |
| `ATTACHMENTS_MAX_SIZE_BYTES` | `26214400` (25 MiB) | Limite por arquivo |
| `ATTACHMENTS_MAX_FILES_PER_REQUEST` | `20` | Máximo de arquivos por upload |
| `ATTACHMENTS_RETENTION_DAYS` | `30` | Retenção do arquivo físico após exclusão lógica |
| `ATTACHMENTS_EXTRA_EXTENSIONS` | vazio | Extensões adicionais (vírgula), tratadas como binário genérico |
| `WS_AUTH_TIMEOUT_SECONDS` | `10` | Prazo para a autenticação inicial do WebSocket |
| `WS_HEARTBEAT_TIMEOUT_SECONDS` | `75` | Tempo máximo sem mensagem antes de encerrar o socket |

A lista central de extensões/MIME/magic bytes fica em
[`backend/app/core/attachments.py`](backend/app/core/attachments.py). Formatos ativos (SVG,
HTML) são aceitos, mas sempre servidos como download (`application/octet-stream` +
`Content-Disposition: attachment` + `nosniff`), nunca renderizados na origem da aplicação.

## Subindo com Docker (recomendado)

```bash
docker compose up -d --build
```

| Serviço | Endereço | Observação |
| --- | --- | --- |
| Frontend (Vite) | http://localhost:5173 | Proxy `/api` → backend na rede interna |
| Backend (FastAPI) | http://localhost:8000/docs | OpenAPI/Swagger |
| PostgreSQL | `127.0.0.1:15432` | Somente loopback; não expor em produção |

- O backend **aguarda o banco ficar healthy** antes de subir e aplica as migrations
  automaticamente no startup (`entrypoint.sh` → `alembic upgrade head`).
- Dados persistidos no volume `postgres_data`; **anexos** no volume `attachments_data`
  montado em `/data/attachments` (nunca no PostgreSQL e fora de diretório público).
  `docker compose down` preserva ambos; `docker compose down -v` apaga os dois (cuidado).
- Logs: `docker compose logs -f backend` / `frontend` / `postgres`.
- Health: `GET /api/v1/health/live`, `GET /api/v1/health/ready` e `GET /api/v1/health`.
- Ao adicionar dependências npm, rode `docker compose exec frontend npm install` (o
  `node_modules` do container vive em volume próprio).
- Ao alterar dependências Python, reconstrua o backend: `docker compose build backend`.

### Produção (Nginx + backend sem privilégios)

```bash
# Ajuste .env (SECRET_KEY, POSTGRES_PASSWORD, CORS_ORIGINS, HTTP_PORT, SECURE_COOKIES)
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml exec backend python -m app.cli create-admin
```

- Frontend em `http://servidor:${HTTP_PORT:-8080}`; PostgreSQL e backend **não** publicam
  portas.
- Backend roda como UID/GID 10001, com um único worker (hub WebSocket/rate limiter em
  memória).
- O frontend Nginx faz SPA fallback, proxy `/api`/WebSocket, CSP e
  `client_max_body_size 130m`.
- Para HTTPS real, use um proxy reverso TLS à frente e mantenha `SECURE_COOKIES=true`.
- Detalhes, atualização e rollback: [`docs/implantacao.md`](docs/implantacao.md).

### Criando administradores

Apesar de o backend estar rodando, o CLI roda no mesmo container:

```bash
docker compose exec backend python -m app.cli create-admin
```

Ou fora do Docker (com o banco acessível na porta 15432):

```bash
cd backend
../.venv/bin/python -m app.cli create-admin
```

- Pede **nome, e-mail e senha de forma interativa** (senha com `getpass`, sem eco).
- Também aceita variáveis de ambiente `ADMIN_NAME`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`
  (útil para automação; a senha nunca aparece em logs). No Compose, essas variáveis são
  repassadas ao container, mas o administrador **não é criado automaticamente**: rode o
  comando `create-admin` uma vez.
- Exige senha com no mínimo 4 caracteres (única exigência de complexidade) e valida o e-mail.
- Pode ser executado **quantas vezes quiser**: cada execução cria um novo
  administrador (vários administradores são permitidos).

## Telas disponíveis

| Rota | Tela |
| --- | --- |
| `/backlog` | Backlog global em cards (pesquisa, filtros, seleção múltipla, transferência para Sprint) |
| `/sprints` | Listagem/gerenciamento de Sprints (criação, edição, encerramento e exclusão) |
| `/sprints/:id` | Quadro Kanban da Sprint (cinco filas, drag-and-drop, reordenação e reabertura) |
| `/tickets/new` | Criação de atendimento (cliente, solicitante, etiqueta, rich text, responsável) |
| `/tickets/:id` | Detalhe: descrição, dados, Sprint/fila, ações de fluxo, comentários, anexos, relacionamentos e linha do tempo |
| `/tickets/:id/edit` | Edição dos campos permitidos |
| `/clients` | Cadastro de clientes |
| `/clients/:id` | Dados do cliente + histórico de atendimentos |
| `/users` | Usuários (somente ADMIN) |

## API (Fases 2–5)

Prefixo `/api/v1`; todas as rotas de negócio exigem autenticação.

### Saúde (sem autenticação)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/health/live` | processo da API respondendo |
| `GET` | `/health/ready` | banco e armazenamento de anexos disponíveis |
| `GET` | `/health` | versão + banco + armazenamento (compatibilidade) |

### Atendimentos

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/tickets` | Pesquisa global paginada (filtros combináveis e ordenação) |
| `GET` | `/tickets/{id}` | Detalhe do atendimento |
| `POST` | `/tickets` | Cria atendimento no backlog (número gerado pelo backend) |
| `PUT` | `/tickets/{id}` | Edita cliente, solicitante, descrição, etiqueta e responsável |
| `POST` | `/tickets/{id}/cancel` | Cancela com justificativa obrigatória |
| `GET` | `/tickets/{id}/events` | Linha do tempo (paginada; `order=asc|desc`) |
| `GET` | `/tickets/{id}/relations` | Atendimentos relacionados |
| `POST` | `/tickets/{id}/relations` | Cria vínculo bidirecional |
| `DELETE` | `/tickets/{id}/relations/{relation_id}` | Remove vínculo (sem excluir atendimentos) |

### Backlog e clientes

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/backlog` | Atendimentos ativos do backlog global |
| `GET` | `/clients/{id}/tickets` | Histórico do cliente (`include_cancelled=true` opcional) |
| `GET` | `/clients/{id}/requesters` | Sugestões de solicitantes (`q`, `limit`) |

### Sprints (Fase 3)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/sprints` | Lista Sprints (`status=OPEN|CLOSED`, pesquisa, paginação) com contadores |
| `POST` | `/sprints` | Cria Sprint aberta (**ADMIN**) |
| `GET` | `/sprints/{id}` | Detalhe da Sprint |
| `PUT` | `/sprints/{id}` | Edita nome/descrição de Sprint aberta (**ADMIN**) |
| `POST` | `/sprints/{id}/close` | Encerra Sprint sem pendências (**ADMIN**) |
| `DELETE` | `/sprints/{id}` | Exclui Sprint sem atendimentos (**ADMIN**) |
| `GET` | `/sprints/{id}/board` | Quadro com as cinco filas, cards ordenados e pendências |
| `GET` | `/sprints/{id}/events` | Auditoria da Sprint (somente leitura) |

### Movimentações de atendimentos (Fase 3)

| Método | Rota | Descrição |
| --- | --- | --- |
| `POST` | `/tickets/{id}/move-to-sprint` | Backlog → Sprint aberta (entra em TODO) |
| `POST` | `/tickets/{id}/move-to-backlog` | Sprint aberta → backlog (preserva responsável/dados) |
| `POST` | `/tickets/{id}/transfer-sprint` | Sprint aberta → outra Sprint aberta (recomeça em TODO) |
| `POST` | `/tickets/{id}/move` | Move/reordena card (`target_status`, vizinhos, `assignee_id` opcional) |
| `POST` | `/tickets/{id}/complete` | Conclui com data/usuário definidos pelo backend |
| `POST` | `/tickets/{id}/reopen` | Reabre para backlog ou TODO de Sprint aberta |

Regras aplicadas no backend: Sprint encerrada não recebe movimentações; cancelados não
participam do Kanban; `IN_PROGRESS` exige responsável; conclusão duplicada é rejeitada; a
reabertura é a única saída de `COMPLETED`; toda movimentação grava auditoria na mesma
transação.

### Comentários (Fase 4)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/tickets/{id}/comments` | Comentários ativos, ordem cronológica e paginação |
| `POST` | `/tickets/{id}/comments` | Cria comentário (texto obrigatório, sem vazio/espaços) |
| `PUT` | `/comments/{comment_id}` | Edita o **próprio** comentário |
| `DELETE` | `/comments/{comment_id}` | Exclui logicamente o **próprio** comentário |

### Anexos (Fase 4)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/tickets/{id}/attachments` | Lista anexos ativos (metadados) |
| `POST` | `/tickets/{id}/attachments` | Upload multipart (`files`, múltiplos) |
| `GET` | `/tickets/{id}/attachments/{attachment_id}` | Metadados do anexo |
| `GET` | `/tickets/{id}/attachments/{attachment_id}/view` | Visualização (inline só para tipos seguros; suporta `Range`) |
| `GET` | `/tickets/{id}/attachments/{attachment_id}/download` | Download com o nome original (`attachment`) |
| `DELETE` | `/tickets/{id}/attachments/{attachment_id}` | Exclusão lógica |

### Notificações e WebSocket (Fase 4)

| Método | Rota | Descrição |
| --- | --- | --- |
| `GET` | `/notifications` | Notificações do usuário autenticado (`page`, `limit`, `is_read`) |
| `GET` | `/notifications/unread-count` | Contador de não lidas |
| `POST` | `/notifications/{id}/read` | Marca uma notificação própria como lida |
| `POST` | `/notifications/read-all` | Marca todas as não lidas do usuário |
| `WS` | `/api/v1/ws/notifications` | Entrega em tempo real autenticada por primeira mensagem |

Regras de notificação: somente **atribuição de responsável** e **novo comentário**. Não há
notificação para etiqueta, Sprint, fila, conclusão, reabertura, cancelamento ou etiquetas
urgentes/emergenciais.

**Autenticação do WebSocket:** o cliente abre `/api/v1/ws/notifications` e envia como
primeira mensagem `{"type":"auth","token":"<access token>"}`. O servidor valida o JWT,
carrega o usuário ativo e associa a conexão a ele; a origem é conferida contra
`CORS_ORIGINS`. Tokens nunca aparecem na URL. O cliente envia `{"type":"ping"}` periodicamente
e o servidor responde `pong`.

**Sincronização:** ao abrir/reconectar, o frontend consulta `/notifications` e
`/notifications/unread-count` via API persistente. A consulta é refeita após o `auth_ok`,
fechando a corrida entre a leitura inicial e o estabelecimento do socket; duplicatas são
descartadas por `id`.

**Teste rápido de upload (autenticado):**

```bash
curl -X POST "http://localhost:8000/api/v1/tickets/<ticket_id>/attachments" \
  -H "Authorization: Bearer <access_token>" \
  -F "files=@arquivo.pdf;type=application/pdf"
```

### Parâmetros de pesquisa e filtros (`GET /tickets` e `/backlog`)

- `search`: número, razão social, nome fantasia, CNPJ (com/sem máscara), solicitante e
  **texto** da descrição (extraído do JSONB — não é busca no JSON serializado).
- `client_id`, `label`, `assignee_id`, `status`, `location`,
  `created_from`/`created_to`, `completed_from`/`completed_to`.
- `sort`: whitelist (`number`, `created_at`, `updated_at`, `label`, `status`, `requester`,
  `client`), com prefixo `-` para decrescente. Padrão: `-created_at`.
- `page` (≥1) e `limit` (1–100).

## Desenvolvimento local (sem Docker no backend)

```bash
# 1) Só o banco em Docker:
docker compose up -d postgres

# 2) Ambiente Python:
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -e "backend[dev]"        # ou: cd backend && pip install -e ".[dev]"

# 3) Migrations:
cd backend
alembic upgrade head

# 4) Servidor:
uvicorn app.main:app --reload --port 8000

# 5) Frontend em outro terminal:
cd frontend
npm install
npm run dev                          # http://localhost:5173 (proxy /api → :8000)
```

## Migrations (Alembic)

Alembic é o **único** mecanismo de criação/alteração de schema (nunca `create_all`).

```bash
cd backend
alembic upgrade head                     # aplica todas as migrations
alembic downgrade -1                     # reverte a última
alembic revision --autogenerate -m "..." # gera nova migration a partir dos models
alembic current                          # versão atual do banco
```

| Revisão | Conteúdo |
| --- | --- |
| `0001_initial` | `users`, `clients`, `refresh_tokens` |
| `0002_tickets` | `pg_trgm`, função `kanzen_tiptap_text`, `ticket_sequences`, `tickets`, `ticket_relations`, `ticket_events` + índices |
| `0003_client_cnpj_trgm` | Índice GIN trigram em `clients.cnpj` (pesquisa parcial por CNPJ) |
| `0004_sprints_kanban` | `sprints`, FK/posição em `tickets`, `ticket_completions`, colunas de auditoria em `ticket_events` e `sprint_events` |
| `0005_comments_files_notifs` | `ticket_comments`, `ticket_attachments`, `notifications` + índices e constraints |
| `0006_integrity` | Constraints de ciclo de vida (responsável/conclusão/cancelamento) |
| `0007_search` | Extensão `unaccent`, função `kanzen_unaccent`, índices GIN normalizados de pesquisa |

Todas são reversíveis (`downgrade`); a `0002` foi validada em banco vazio e em banco já
existente da Fase 1. A `0001` **nunca** é alterada. A `0007` substitui índices trigram de
texto cru por índices sobre `kanzen_unaccent(lower(coluna))`; a extensão `unaccent` já vem
na imagem oficial do PostgreSQL e é criada pela migration.

## Testes

```bash
# Backend (banco isolado kanzen_test; migrations automáticas)
cd backend
../.venv/bin/pytest

# Frontend (Vitest)
cd ../frontend
npm test

# E2E (Playwright; recria o banco isolado kanzen_e2e e sobe portas 8001/5174)
npm run test:e2e:install   # primeira vez (Chromium)
npm run test:e2e

# Verificação de drift de schema (usa o banco de desenvolvimento)
cd ../backend
../.venv/bin/alembic check
```

- Backend: **318 testes** cobrindo health/OpenAPI, headers/request ID, autenticação e
  rate limit, usuários, clientes, criação e validação de atendimentos, numeração
  (formato, sequencialidade, independência por ano, concorrência com 10 threads,
  atomicidade), edição, cancelamento, relacionamentos, linha do tempo, pesquisa/filtros
  (incluindo acentos, quick search e novos filtros), histórico do cliente/sugestões de
  solicitantes, sanitização do rich text, Sprints (CRUD/permissões/encerramento/exclusão),
  backlog ⇄ Sprint, filas do Kanban, reordenação, responsável obrigatório,
  conclusão/reabertura com histórico de ciclos, concorrência, comentários, anexos
  (extensão/MIME/magic bytes, limite, path traversal, sobrescrita, acesso por atendimento,
  view/download/range, exclusão lógica, compensação de falhas), notificações (regras,
  privacidade, leitura e persistência), WebSocket (autenticação, múltiplas conexões,
  isolamento, reconexão e desativação de usuário) e constraints de banco.
- Frontend: **13 testes** Vitest (CNPJ, rich text, destaque de pesquisa e recentes).
- E2E: ***13 testes** Playwright (15 cenários cobertos: login, acesso negado a ADMIN por
  OPERATOR, pesquisa por
  número/cliente/CNPJ/solicitante/descrição, abertura de resultado, recentes, concluídos e
  cancelados, filtros combinados + URL + limpeza, paginação, criação de atendimento e
  movimentação no Kanban). Requer PostgreSQL local em `localhost:15432`; detalhes em
  [`docs/pesquisa_global.md`](docs/pesquisa_global.md).
- Benchmark de pesquisa: `.venv/bin/python scripts/search_benchmark.py --rows 20000`
  (banco isolado `kanzen_perf`). Resultado atual: quick search p50 7,26 ms.
- Teste de carga interno: `python scripts/load_test.py --base-url ... --email ... --password ...`.
  Execute sempre contra banco/volume descartáveis. Resultado registrado: 40 atendimentos,
  8 concorrentes, 0 erros; detalhes em [`docs/backup_e_restauracao.md`](docs/backup_e_restauracao.md).

## Qualidade de código

```bash
# Backend (Python)
cd backend
../.venv/bin/ruff check .        # lint
../.venv/bin/ruff format .       # formatação

# Frontend (TypeScript/React)
cd frontend
npm test                         # Vitest
npm run lint                     # ESLint
npm run format                   # Prettier
npx tsc -b                       # checagem de tipos
npm run build                    # build de produção
```

## Estrutura do projeto

```
kanzen-atendimento/
├── backend/
│   ├── app/
│   │   ├── core/          # config, segurança (Argon2id/JWT), erros, etiquetas, formatos de anexo, dependências
│   │   ├── db/            # engine, sessão (com publicação pós-commit), Base
│   │   ├── models/        # User, Client, Sprint, Ticket, TicketComment, TicketAttachment, Notification, eventos...
│   │   ├── schemas/       # Pydantic (entrada/saída), referências e paginação
│   │   ├── services/      # auth, tickets, fluxo/Kanban, comentários, anexos, armazenamento, notificações
│   │   ├── realtime/      # hub de conexões WebSocket
│   │   ├── utils/         # CNPJ, sanitização de rich text e normalização de pesquisa
│   │   ├── api/v1/        # endpoints (health, auth, users, clients, tickets, comments, attachments, notifications, ws)
│   │   ├── cli.py         # create-admin e purge-attachments
│   │   └── main.py        # FastAPI app + lifespan do hub
│   ├── migrations/        # Alembic (0001–0007)
│   ├── tests/             # pytest (banco isolado kanzen_test + armazenamento temporário)
│   ├── Dockerfile         # desenvolvimento
│   ├── Dockerfile.prod    # produção (não-root, sem reload)
│   └── entrypoint.sh      # prepara volume, alembic upgrade head → uvicorn
├── frontend/
│   ├── src/
│   │   ├── components/    # UI compartilhada (shadcn/ui em components/ui, combobox, editor)
│   │   ├── features/      # auth, users, clients, tickets, sprints/Kanban, notifications, search
│   │   ├── layouts/       # layout com menu lateral/cabeçalho, pesquisa global e recentes
│   │   ├── services/      # camada centralizada de API (inclui upload com progresso e WebSocket)
│   │   ├── lib/           # cliente HTTP, etiquetas, timeline, rich text, utilitários
│   │   └── types/         # tipos espelhados dos contratos da API
│   ├── e2e/               # Playwright (ambiente isolado kanzen_e2e)
│   ├── playwright.config.ts
│   ├── vitest.config.ts
│   ├── Dockerfile         # desenvolvimento (Vite)
│   ├── Dockerfile.prod    # build estático + Nginx
│   ├── nginx.conf         # SPA, proxy, CSP, uploads
│   └── package.json
├── scripts/
│   ├── backup.sh          # banco + anexos, checksums, retenção
│   ├── restore.sh         # restauração + integridade
│   ├── e2e.sh             # prepara kanzen_e2e e executa Playwright
│   ├── e2e_prepare.py     # recria banco/migrations e usuários de teste
│   ├── search_benchmark.py# benchmark isolado da pesquisa (kanzen_perf)
│   └── load_test.py       # teste de carga interno
├── docs/                  # especificação, decisões, implantação, operação, backup, diagnóstico
├── docker-compose.yml     # desenvolvimento
├── docker-compose.prod.yml
├── .env.example
└── .tool-versions
```

## Backup e restauração

A restauração consistente exige **banco + anexos**. O PostgreSQL guarda os metadados; o
volume `attachments_data` guarda os binários. Um backup apenas do banco deixa anexos
inacessíveis, e um backup apenas dos arquivos perde a associação com os atendimentos.

```bash
# Backup consistente (para backend/frontend durante a cópia)
scripts/backup.sh --consistent

# Produção
COMPOSE_FILE=docker-compose.prod.yml scripts/backup.sh --consistent --retention-days 30

# Restauração (exige confirmação; gera backup de segurança antes)
COMPOSE_FILE=docker-compose.prod.yml scripts/restore.sh --yes

# Restauração de um backup específico, sem backup prévio (ambiente descartável)
COMPOSE_FILE=docker-compose.prod.yml scripts/restore.sh /caminho/backup --yes --skip-pre-backup
```

- Cada backup contém `database.dump`, `attachments.tar.gz`, checksums e manifesto com
  revisão Alembic e consistência.
- A restauração recria o banco, substitui o volume, sobe a stack, aguarda healthcheck e
  executa `python -m app.cli check-integrity`.
- Retenção configurável por `BACKUP_RETENTION_DAYS` ou `--retention-days`.
- Procedimento completo, política e evidência do teste real:
  [`docs/backup_e_restauracao.md`](docs/backup_e_restauracao.md).

Rotinas opcionais de manutenção (executar no container para acessar o volume real):

```bash
docker compose exec backend python -m app.cli check-integrity
docker compose exec backend python -m app.cli purge-attachments --dry-run
docker compose exec backend python -m app.cli purge-attachments
docker compose exec backend python -m app.cli purge-refresh-tokens --dry-run
```

## Segurança (resumo)

- Senhas com **Argon2id**; access token JWT curto (15 min) mantido **em memória** no frontend
  (nunca em `localStorage`).
- Refresh token em **cookie HttpOnly + SameSite=Strict** (Secure em produção), armazenado em
  banco apenas como **hash SHA-256**, com **rotação** em cada uso e detecção de reuso
  (roubo de token → revogação de todas as sessões do usuário).
- **CSRF** por validação do cabeçalho `Origin` nas rotas de refresh/logout.
- Usuários inativos não autenticam e não executam operações protegidas.
- **Rich text sanitizado no backend**: apenas nós/marcas/atributos da lista branca são
  aceitos (sem HTML arbitrário); cores em hexadecimal e links restritos a
  `http(s)`, `mailto:`, `tel:`, `/` ou `#`.
- Erros padronizados, sem vazamento de detalhes internos; logs em JSON com request ID.
- Login com rate limit por IP+e-mail e por IP; usuário inexistente executa verificação de
  hash descartável. Senha alterada/usuário desativado revogam refresh tokens; desativação
  encerra WebSockets.
- WebSocket expira junto com o access token, valida origem e encerra usuário inativo.
- CORS restrito, cabeçalhos de segurança, `Cache-Control: no-store` na API e CSP no Nginx.
- Porta do PostgreSQL publicada apenas no loopback no compose de desenvolvimento; no
  `docker-compose.prod.yml` banco e backend não publicam portas.
- **Anexos**: extensão + MIME declarado + magic bytes; limite configurável; nome físico
  aleatório; chave validada contra path traversal; sem sobrescrita; binário fora do banco e
  fora de diretório público; download sempre autenticado e associado ao atendimento; SVG/HTML
  nunca renderizados inline; `X-Content-Type-Options: nosniff` e CSP `sandbox` para conteúdo
  ativo.
- **Notificações**: persistidas antes da entrega; WebSocket autenticado na primeira mensagem
  (token nunca na URL), origem validada contra `CORS_ORIGINS`, heartbeat e reconexão com
  espera progressiva; a sincronização sempre usa a API persistente.
