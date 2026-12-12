# Kanzen — Guia de Implantação

Este guia cobre instalação de desenvolvimento, implantação em produção, atualização,
migrações e verificação de saúde. Operação diária está em [`operacao.md`](operacao.md);
backup e restauração em [`backup_e_restauracao.md`](backup_e_restauracao.md).

## 1. Pré-requisitos

- Docker Engine + Docker Compose v2.
- (Desenvolvimento) ASDF com as versões de [`.tool-versions`](../.tool-versions):
  Python 3.12.9 e Node 22.23.3.
- Porta pública para o frontend (padrão de produção: `8080`; desenvolvimento: `5173`).
- Um proxy reverso com TLS (recomendado: Nginx, Caddy ou Traefik) para HTTPS em produção.

## 2. Variáveis de ambiente

O arquivo `.env` na raiz é lido pelo Docker Compose e pelo backend. **Nunca versionar**
esse arquivo (já está no `.gitignore`). Em produção, restrinja: `chmod 600 .env`.

| Variável | Obrigatória | Descrição |
| --- | --- | --- |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Sim | Credenciais do PostgreSQL. Use senha forte. |
| `SECRET_KEY` | Sim | Assinatura JWT; mínimo 32 caracteres (`openssl rand -hex 32`). Em produção o placeholder do exemplo é rejeitado. |
| `ENVIRONMENT` | Sim | `development` ou `production`. O Compose de produção força `production`. |
| `SECURE_COOKIES` | Não | `true` por padrão em produção; `false` só para smoke test HTTP local. |
| `CORS_ORIGINS` | Sim | Origens exatas separadas por vírgula. Em produção use a URL pública HTTPS. |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Não | Padrão 15. |
| `REFRESH_TOKEN_EXPIRE_DAYS` | Não | Padrão 14. |
| `LOG_LEVEL` | Não | Padrão `INFO`. |
| `DOCS_ENABLED` | Não | `true` em dev; `false` por padrão no Compose de produção. |
| `MAX_REQUEST_BODY_BYTES` | Não | Limite total da requisição (padrão 120 MiB). |
| `LOGIN_RATE_LIMIT_ATTEMPTS` | Não | Falhas por IP+e-mail na janela (padrão 10). |
| `LOGIN_RATE_LIMIT_IP_ATTEMPTS` | Não | Falhas por IP na janela (padrão 60). |
| `LOGIN_RATE_LIMIT_WINDOW_SECONDS` | Não | Janela em segundos (padrão 60). |
| `ATTACHMENTS_DIR` | Não | No Docker: `/data/attachments`. Fora do Docker: `data/attachments`. |
| `ATTACHMENTS_MAX_SIZE_BYTES` | Não | Limite por arquivo (padrão 25 MiB). |
| `ATTACHMENTS_MAX_FILES_PER_REQUEST` | Não | Máximo por upload (padrão 20). |
| `ATTACHMENTS_RETENTION_DAYS` | Não | Retenção do arquivo físico após exclusão lógica (padrão 30). |
| `WS_AUTH_TIMEOUT_SECONDS` | Não | Prazo da autenticação inicial do WebSocket (padrão 10). |
| `WS_HEARTBEAT_TIMEOUT_SECONDS` | Não | Timeout de heartbeat (padrão 75). |
| `HTTP_PORT` | Não | Porta pública do frontend no Compose de produção (padrão 8080). |
| `BACKUP_RETENTION_DAYS` | Não | Retenção de backups em dias (padrão 30). |

## 3. Desenvolvimento

```bash
cp .env.example .env
# edite POSTGRES_PASSWORD e SECRET_KEY
docker compose up -d --build
```

| Serviço | Endereço |
| --- | --- |
| Frontend (Vite) | http://localhost:5173 |
| API / Swagger | http://localhost:8000/docs |
| PostgreSQL | 127.0.0.1:15432 (somente loopback; uso de ferramentas) |

O backend aguarda o PostgreSQL ficar `healthy`, aplica `alembic upgrade head` e sobe o
Uvicorn com reload. O Vite faz proxy de `/api` e do WebSocket para o backend.

### Bootstrap do administrador

```bash
docker compose exec backend python -m app.cli create-admin
```

O comando pede nome, e-mail e senha (sem eco), ou aceita `ADMIN_NAME`, `ADMIN_EMAIL` e
`ADMIN_PASSWORD`. No Docker Compose essas variáveis são repassadas ao container do backend,
mas **não criam o administrador automaticamente no startup**: execute o CLI uma vez. Pode
ser executado várias vezes (múltiplos administradores são permitidos). A senha nunca é
impressa.

## 4. Produção

### 4.1. Preparação

```bash
cp .env.example .env
# Edite:
#   POSTGRES_PASSWORD  (senha forte)
#   SECRET_KEY         (openssl rand -hex 32)
#   CORS_ORIGINS=https://atendimento.suaempresa.com.br
#   HTTP_PORT=8080
#   SECURE_COOKIES=true
#   DOCS_ENABLED=false
chmod 600 .env
```

O `docker-compose.prod.yml`:

- não publica portas do PostgreSQL nem do backend;
- sobe o frontend em Nginx com SPA, proxy `/api` e WebSocket;
- executa o backend como usuário sem privilégios (UID/GID 10001);
- usa `depends_on` com `service_healthy` para banco e backend;
- aplica limites de log e healthchecks;
- executa migrations no startup de forma controlada (uma instância).

```bash
docker compose -f docker-compose.prod.yml up -d --build
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml exec backend python -m app.cli create-admin
```

Acesse `http://servidor:8080` (ou a URL do proxy TLS).

### 4.2. HTTPS e proxy reverso

O Compose entrega HTTP na porta `HTTP_PORT`. Para produção real, coloque um proxy TLS à
frente (ou configure certificados no Nginx do frontend) e:

1. aponte `CORS_ORIGINS` para a URL pública HTTPS exata;
2. mantenha `SECURE_COOKIES=true` (cookie de refresh só trafega por HTTPS);
3. encaminhe os cabeçalhos `Host`, `X-Forwarded-For` e `X-Forwarded-Proto`;
4. preserve o upgrade de WebSocket em `/api/v1/ws/notifications`;
5. mantenha o limite de corpo do proxy coerente com `MAX_REQUEST_BODY_BYTES`
   (o Nginx do projeto já usa `client_max_body_size 130m`);
6. configure `Strict-Transport-Security` (HSTS) no terminador TLS.

Sem HTTPS, o navegador não envia o cookie `Secure` e a sessão não é renovada.

### 4.3. Health checks

| Endpoint | Uso |
| --- | --- |
| `GET /api/v1/health/live` | processo da API está respondendo |
| `GET /api/v1/health/ready` | banco e volume de anexos disponíveis |
| `GET /api/v1/health` | versão + banco + armazenamento (compatibilidade) |

Os endpoints não exigem autenticação e não expõem hosts, caminhos ou credenciais.

## 5. Migrations e atualização

Alembic é o único mecanismo de schema. `create_all` não é utilizado.

### 5.1. Aplicar manualmente

```bash
docker compose -f docker-compose.prod.yml exec backend alembic current
docker compose -f docker-compose.prod.yml exec backend alembic upgrade head
```

O entrypoint já executa `alembic upgrade head` antes do Uvicorn. Não execute múltiplas
réplicas do backend simultaneamente: o projeto é dimensionado para **uma instância**.

### 5.2. Procedimento de atualização

1. Gere backup consistente: `scripts/backup.sh --consistent`.
2. Registre a versão atual (`git rev-parse HEAD`, `alembic current`).
3. Atualize o código/imagens.
4. Suba a stack: `docker compose -f docker-compose.prod.yml up -d --build`.
5. Aguarde `healthy` e verifique logs/health:
   `docker compose -f docker-compose.prod.yml logs --tail=100 backend`.
6. Execute `python -m app.cli check-integrity` no backend.
7. Valide login, atendimento, Kanban e download de um anexo.

### 5.3. Rollback

- Prefira restaurar o backup pré-atualização (banco + anexos) e a imagem/commit anterior.
- As migrations recentes são **aditivas** (`0006_integrity` adiciona constraints;
  `0007_search` adiciona extensão/função/índices). O downgrade existe, mas deve ser usado
  apenas com backup e com a aplicação parada.
- A `0007_search` recria índices trigram; em bases grandes a criação pode levar alguns
  segundos e bloquear escrita durante a migration. Faça a atualização em janela de
  manutenção e com backup.
- Nunca use `docker compose down -v` em produção: isso apaga PostgreSQL e anexos.

### 5.4. Migrations existentes

| Revisão | Conteúdo |
| --- | --- |
| `0001_initial` | usuários, clientes, refresh tokens |
| `0002_tickets` | atendimentos, sequência, eventos, relacionamentos, índices |
| `0003_client_cnpj_trgm` | índice trigram de CNPJ |
| `0004_sprints_kanban` | Sprints, posição, ciclos de conclusão, auditoria |
| `0005_comments_files_notifs` | comentários, anexos, notificações |
| `0006_integrity` | constraints de ciclo de vida (responsável/conclusão/cancelamento) |
| `0007_search` | `unaccent`, função `kanzen_unaccent`, índices normalizados de pesquisa |

A `0007_search` exige a extensão `unaccent`, incluída na imagem oficial do PostgreSQL e
criada automaticamente pela migration. Confirme com `alembic current` (deve mostrar
`0007_search (head)`) após a atualização.

## 6. Volumes e dados persistentes

| Volume | Conteúdo | Observação |
| --- | --- | --- |
| `postgres_data` | banco PostgreSQL | `down` preserva; `down -v` apaga |
| `attachments_data` | binários dos anexos | montado em `/data/attachments` |

Os nomes recebem o prefixo do projeto Compose (ex.: `kanzen-atendimento_attachments_data`).
Não armazene backup apenas dentro desses volumes.

## 7. Diagnóstico rápido

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs --tail=200 backend
docker compose -f docker-compose.prod.yml exec backend python -m app.cli check-integrity
docker compose -f docker-compose.prod.yml exec backend python -m app.cli purge-attachments --dry-run
docker compose -f docker-compose.prod.yml exec backend python -m app.cli purge-refresh-tokens --dry-run
```

Problemas comuns:

| Sintoma | Causa provável |
| --- | --- |
| `failed to resolve host '...@postgres'` | Senha com `@`, `:`, `/`, `#` ou `%` interpolada cruamente em uma URL. O Compose atual envia `POSTGRES_*` separados e o backend codifica a URL; atualize os arquivos e recrie o backend. |
| Login funciona, mas recarrega e perde sessão | `SECURE_COOKIES=true` sem HTTPS, ou `CORS_ORIGINS` incorreto. |
| Upload rejeitado com 413 | `client_max_body_size` do proxy ou `MAX_REQUEST_BODY_BYTES` menor que o arquivo. |
| WebSocket fica em “Reconectando” | O proxy TLS externo não encaminha `Upgrade`/`Connection`, ou o host acessado difere do host encaminhado. O backend registra `origin` e `host` recusados em `logs backend`. |
| WebSocket fecha com 4403 | Origem cross-site não permitida ou usuário desativado. |
| Anexo não abre | Arquivo ausente no volume; rode `check-integrity`. |
| Backend reinicia em loop | Erro de migration/credencial; veja `logs backend`. |

> Dentro dos containers, `DATABASE_URL` é montada pelo backend a partir de
> `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_USER`, `POSTGRES_PASSWORD` e `POSTGRES_DB`.
> A senha pode conter caracteres especiais sem precisar de codificação manual no `.env`.
> Fora do Docker (execução local), continue usando `DATABASE_URL` com a senha codificada
> quando necessário (ex.: `@` → `%40`).
