# Kanzen — Backup e Restauração

A aplicação usa **dois armazenamentos independentes**:

- PostgreSQL: usuários, clientes, atendimentos, Sprints, eventos, comentários e metadados
  dos anexos.
- Volume de anexos (`/data/attachments`): conteúdo binário dos arquivos.

Um backup só é completo quando contém **os dois** e quando ambos correspondem ao mesmo
instante. O script da Fase 5 faz isso e registra a consistência no manifesto.

## 1. Scripts

| Script | Função |
| --- | --- |
| `scripts/backup.sh` | Gera dump custom do PostgreSQL + `tar.gz` dos anexos, checksums, manifesto, retenção. |
| `scripts/restore.sh` | Valida checksums, (opcionalmente) gera backup de segurança, recria o banco, restaura anexos, sobe a stack e executa `check-integrity`. |

Os scripts:

- não contêm senhas; leem `.env`/Compose;
- usam `pg_dump -Fc` (restaurável por `pg_restore`);
- criam diretórios `700` e arquivos `600`;
- salvam fora dos volumes originais;
- falham com código diferente de zero em caso de erro;
- reiniciam backend/frontend se um backup consistente os parou.

## 2. Backup

### 2.1. Backup consistente (recomendado)

```bash
# Desenvolvimento
scripts/backup.sh --consistent

# Produção
COMPOSE_FILE=docker-compose.prod.yml \
  scripts/backup.sh --consistent --retention-days 30
```

`--consistent` para backend e frontend durante a cópia. O PostgreSQL continua ativo; o dump
é transacional e os anexos não são alterados nesse intervalo. É o procedimento indicado para
produção ou janela de manutenção.

### 2.2. Backup a quente

```bash
scripts/backup.sh
```

O dump do banco é consistente internamente, mas os anexos podem mudar durante o `tar`.
Use apenas se uma pequena divergência for aceitável; o manifesto registra
`consistency=hot`.

### 2.3. Opções

| Opção | Descrição |
| --- | --- |
| `--output-dir DIR` | Diretório de destino (padrão: `./backups`). |
| `--retention-days N` | Remove backups com mais de N dias após sucesso (mínimo 1). |
| `COMPOSE_FILE` | Compose usado (dev ou `docker-compose.prod.yml`). |
| `BACKUP_DIR` | Alternativa ao `--output-dir`. |
| `BACKUP_HELPER_IMAGE` | Imagem usada para ler o volume (padrão `python:3.12.16-slim-bookworm`). |

### 2.4. Estrutura gerada

```
backups/
└── 20261210T175148Z/
    ├── database.dump        # pg_dump custom
    ├── attachments.tar.gz   # volume /data/attachments (sem .staging)
    ├── checksums.sha256
    ├── manifest.txt         # data, consistência, revisão Alembic, commit, banco
    └── sizes.txt
```

O nome do diretório é UTC (`AAAAMMDDTHHMMSSZ`). O backup não fica dentro dos volumes
originais.

### 2.5. Retenção

- Padrão: 30 dias (`BACKUP_RETENTION_DAYS`).
- A remoção acontece **somente após** um backup bem-sucedido.
- Apenas diretórios com o padrão de timestamp são considerados.
- Ajuste conforme a política da empresa e o espaço disponível.

### 2.6. Agendamento (exemplo)

Cron diário às 02:00, com log:

```cron
0 2 * * * cd /opt/kanzen && COMPOSE_FILE=docker-compose.prod.yml ./scripts/backup.sh --consistent >> /var/log/kanzen-backup.log 2>&1
```

Recomenda-se copiar os backups periodicamente para outro host/mídia. Backup apenas no mesmo
servidor não protege contra perda do servidor.

## 3. Restauração

> **Atenção:** a restauração apaga o banco atual e substitui o volume de anexos. Execute em
> janela de manutenção.

### 3.1. Procedimento

```bash
# Mais recente em ./backups
COMPOSE_FILE=docker-compose.prod.yml scripts/restore.sh --yes

# Backup específico, com backup de segurança automático do estado atual
COMPOSE_FILE=docker-compose.prod.yml \
  scripts/restore.sh /caminho/backups/20261210T175148Z --yes
```

Sem `--yes`, o script exige digitar `RESTAURAR`. Para pular o backup de segurança (somente
em ambiente descartável): `--skip-pre-backup`.

> Use o `pg_restore` da mesma versão do servidor. Os scripts executam o comando
> **dentro do container PostgreSQL 17** justamente para evitar incompatibilidade entre o
> cliente instalado no host e o formato custom do dump.

O que o script faz:

1. valida `database.dump`, `attachments.tar.gz` e checksums;
2. gera backup consistente do estado atual (salvo `--skip-pre-backup`);
3. para backend/frontend;
4. recria o banco vazio com o owner correto;
5. executa `pg_restore --no-owner --no-privileges --exit-on-error`;
6. limpa e extrai o `tar` no volume de anexos;
7. ajusta a posse para o UID/GID da aplicação (10001);
8. sobe a stack e aguarda o backend ficar `healthy`;
9. executa `python -m app.cli check-integrity`.

### 3.2. Verificação pós-restauração

```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml exec backend python -m app.cli check-integrity
```

Valide manualmente:

- login com um usuário conhecido;
- quantidade/abertura de atendimentos;
- quadros de Sprint;
- comentários e linha do tempo;
- download de ao menos um anexo de cada tipo relevante;
- notificações persistidas.

## 4. Consistência entre banco e arquivos

- Banco e volume não compartilham transação.
- `--consistent` elimina escritas durante a cópia, garantindo correspondência.
- Backup a quente pode capturar um anexo recém-enviado cujo metadado ainda não foi
  commitado (arquivo órfão no backup) ou um metadado cujo binário foi removido pela
  retenção — por isso não é o modo recomendado para produção.
- `check-integrity` detecta metadados ativos sem arquivo físico. Arquivos sem metadado
  (órfãos) podem ser investigados manualmente; a aplicação não os referencia.

## 5. Teste real de restauração (evidência da Fase 5)

Ambiente isolado: projeto Compose `kanzen-prodtest`, imagens de produção, portas sem
conflito com o ambiente de desenvolvimento.

| Etapa | Resultado |
| --- | --- |
| Stack de produção construída e iniciada | PostgreSQL, backend e frontend `healthy` |
| Dados semeados | cliente, 2 atendimentos, 1 anexo PNG, 1 comentário, 1 Sprint com card em desenvolvimento, 1 cancelado |
| Backup consistente | `20261210T175022Z`; `consistency=quiesced`; revisão `0006_integrity` |
| Checksums | `database.dump: OK`, `attachments.tar.gz: OK` |
| Destruição do ambiente | `docker compose down -v` removeu banco e volume do projeto de teste |
| Ambiente vazio | `users = 0` antes da restauração |
| Restauração | banco recriado, dump e anexos restaurados, backend `healthy` |
| Integridade | `INTEGRIDADE: ok` |
| Dados | 2 atendimentos preservados (`IN_PROGRESS` e `CANCELLED`) |
| Comentários/eventos | 1 comentário e 6 eventos no atendimento principal |
| Kanban | 1 card em `IN_PROGRESS` na Sprint restaurada |
| Anexo | `restore.png` baixado com 48 bytes e assinatura PNG (`\x89PNG...`) |

Um segundo backup após a restauração confirmou manifesto `git_commit=unknown` (repositório
ainda sem commit), revisão `0006_integrity`, `.staging` excluído do tar e checksums válidos.

## 6. Recomendações operacionais

- RPO sugerido: 24 horas (backup diário); ajuste conforme criticidade.
- RTO depende do tamanho do banco/volume; teste periodicamente para medir.
- Mantenha ao menos uma cópia off-site.
- Teste a restauração em ambiente isolado pelo menos uma vez por mês.
- Antes de qualquer atualização de schema, gere backup consistente.
- Nunca use `docker compose down -v` em produção.
