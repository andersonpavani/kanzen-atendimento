# Kanzen — Manual de Operação

Aplicação interna para atendimentos técnicos e demandas de clientes. Este documento
descreve a operação diária, as regras visíveis ao usuário e a administração do sistema.

## 1. Perfis

| Perfil | Permissões |
| --- | --- |
| **ADMIN** | Todas as operações de operador + criar/editar/encerrar/excluir Sprints. |
| **OPERATOR** | Consultar todos os atendimentos, criar/editar, movimentar cards, atribuir responsável, comentar, anexar arquivos, vincular atendimentos, reabrir, concluir e cancelar. |

Todos os usuários autenticados visualizam todos os atendimentos. Não há restrição por
responsável. Usuários inativos não autenticam; se forem desativados durante uma sessão,
perdem acesso e as conexões de notificação são encerradas.

## 2. Login e sessão

- Acesse a URL da aplicação e informe e-mail e senha.
- O access token fica em memória; o refresh token fica em cookie `HttpOnly`.
- Recarregar a página restaura a sessão enquanto o refresh token for válido (padrão: 14
  dias). A sessão é renovada automaticamente.
- “Sair” no menu do usuário revoga a sessão.
- Em **Menu do usuário → Alterar senha**, o próprio usuário troca a senha informando a
  senha atual. A troca encerra todas as sessões (inclusive em outros dispositivos) e exige
  um novo login.
- Após 10 falhas de login para o mesmo IP+e-mail em 60 segundos, novas tentativas são
  bloqueadas temporariamente (HTTP 429). O mesmo vale para excesso de falhas por IP.
- Sessão expirada ou usuário desativado direcionam para o login.

## 3. Navegação

Menu lateral:

- **Backlog** — atendimentos pendentes de planejamento.
- **Pesquisa** — pesquisa avançada de qualquer atendimento (inclusive concluídos/cancelados).
- **Sprints** — listagem/gerenciamento e acesso ao quadro Kanban.
- **Clientes** — cadastro e histórico.
- **Usuários** — somente ADMIN.
- **Notificações** — sino no cabeçalho, com contador e lista.

O cabeçalho mostra a pesquisa global, atendimentos recentes, botão de novo atendimento, o
usuário autenticado e o botão de sair.

### 3.1. Pesquisa global

- Campo “Pesquisar atendimentos...” em todas as telas ou atalho **Ctrl/⌘+K**.
- Pesquisa número, cliente (razão/fantasia/CNPJ), solicitante e descrição, sem diferenciar
  maiúsculas/minúsculas ou acentos.
- Resultados aparecem enquanto digita (mínimo 2 caracteres); ↑/↓ navegam, Enter abre, Esc
  fecha.
- “Ver todos os resultados” abre a pesquisa avançada.

### 3.2. Pesquisa avançada

- Filtros combináveis por número, cliente, solicitante, etiqueta, Sprint, responsável, local,
  situação, criação e conclusão.
- Filtros ativos aparecem como chips; “Limpar filtros” remove todos.
- Paginação, ordenação e parâmetros na URL (link compartilhável).
- Tabela responsiva; clique na linha abre o atendimento.

### 3.3. Atendimentos recentes

- Ícone de histórico no cabeçalho; guarda os últimos 8 atendimentos abertos neste navegador.
- Reabrir move o item para o topo; “Limpar” apaga o histórico local.
- Não é sincronizado entre dispositivos (decisão de arquitetura).

### 3.4. Atalhos de teclado

| Atalho | Ação |
| --- | --- |
| `Ctrl+K` / `⌘+K` | Pesquisa global |
| `↑`/`↓` | Navegar resultados |
| `Enter` | Abrir resultado selecionado |
| `Esc` | Fechar pesquisa |
| `Alt+N` | Novo atendimento |
| `Alt+B` | Backlog |
| `Alt+S` | Sprints |
| `Alt+P` | Pesquisa avançada |

A lista também está no menu do usuário → “Atalhos de teclado”.

## 4. Clientes

- **Novo cliente**: razão social, nome fantasia (opcional) e CNPJ.
- O CNPJ é normalizado (somente dígitos) e validado pelos dígitos verificadores; não pode
  haver duplicidade.
- A pesquisa encontra por razão social, nome fantasia ou CNPJ (com/sem máscara).
- Um cliente pode ser **ativado/desativado**; não há exclusão física. Clientes inativos não
  podem ser usados em novos atendimentos.
- A tela do cliente exibe o histórico paginado, com pesquisa, filtros, ordenação, opção de
  incluir cancelados e acesso direto a cada atendimento.

## 5. Atendimentos

### 5.1. Criação

- Cliente ativo, solicitante, descrição rich text, exatamente uma etiqueta e responsável
  opcional.
- O número `ATD-AAAA-NNNNNN` é gerado pelo backend, é único e não pode ser alterado.
- Todo atendimento nasce no **backlog**.
- O solicitante aceita nome novo ou sugestões de nomes já usados **no mesmo cliente**.

### 5.2. Etiquetas fixas

Dúvida, Correção, Correção urgente, Correção emergencial, Evolução, Evolução urgente e
Evolução emergencial. Cada atendimento tem exatamente uma etiqueta; ela pode ser alterada
e a mudança fica auditada.

### 5.3. Edição

Podem ser alterados cliente, solicitante, descrição, etiqueta e responsável. Número,
localização, fila e situação **não** são editáveis por esse formulário; mudam apenas pelas
operações de fluxo. Toda alteração relevante gera evento na linha do tempo.

### 5.4. Detalhe

Abas:

- **Linha do tempo** — auditoria completa (criação, edições, movimentações, comentários,
  anexos, relacionamentos, conclusão, reabertura, cancelamento).
- **Comentários** — conversa interna.
- **Anexos** — upload, visualização, download e exclusão.
- **Relacionamentos** — vínculos com outros atendimentos.

Também mostra descrição formatada, dados do cliente, responsável, Sprint/fila, datas,
cancelamento (quando houver) e ações de fluxo.

## 6. Backlog

- Lista os atendimentos ativos que não estão em Sprint.
- Pesquisa por número, cliente, CNPJ, solicitante ou texto da descrição.
- Filtros por etiqueta, responsável e período de criação; ordenação por data, número,
  solicitante ou cliente; paginação.
- Permite selecionar vários atendimentos e movê-los para uma Sprint (entram em **A fazer**,
  preservando o responsável).
- Permite editar, abrir e cancelar.

## 7. Sprints

- Somente ADMIN cria, edita, encerra e exclui Sprints.
- Podem existir várias Sprints abertas simultaneamente.
- Uma Sprint encerrada é somente leitura e não recebe atendimentos/movimentações.
- **Encerramento**: só é permitido quando todos os atendimentos da Sprint estão
  concluídos. Cancelados também precisam ser retirados da Sprint (para o backlog) antes do
  encerramento. A tela lista as pendências.
- **Exclusão**: só para Sprint sem nenhum atendimento associado.
- Atendimentos concluídos permanecem na Sprint encerrada para consulta.

## 8. Kanban

Cada Sprint aberta tem cinco filas fixas: **A fazer**, **Em desenvolvimento**,
**Impedidos**, **Em homologação**, **Concluídos**.

- Arraste pelo ícone de grip (mouse ou teclado) para mover/reordenar.
- A ordem é persistida no backend; o card só sai da posição após confirmação do servidor.
- **A fazer → Em desenvolvimento** exige responsável. Se não houver, abre o modal de
  atribuição; atribuição e movimento são gravados juntos.
- Concluir registra data e usuário definidos pelo backend e cria um ciclo no histórico.
- Atendimento concluído não volta para outras filas: use **Reabrir**.
- Reabrir permite voltar ao backlog ou para **A fazer** de uma Sprint aberta; o responsável
  e os ciclos anteriores são preservados.
- Cancelados não aparecem no quadro e não podem ser movimentados.
- Sprints encerradas exibem o quadro somente para consulta.

## 9. Comentários

- Qualquer usuário autenticado pode comentar.
- O autor pode editar e excluir o próprio comentário.
- A exclusão é lógica: o comentário sai da conversa, mas o conteúdo permanece na auditoria.
- Ordenação cronológica e paginação; a edição é sinalizada na interface.

## 10. Anexos

- Upload múltiplo por atendimento, com progresso e cancelamento.
- Limite por arquivo configurável (padrão 25 MiB) e máximo de arquivos por envio (padrão 20).
- Extensão, MIME declarado e magic bytes são validados. SVG/HTML são aceitos, mas sempre
  baixados (nunca renderizados na origem da aplicação).
- Visualização de imagens, PDF, vídeo e áudio; demais formatos por download.
- Exclusão lógica pelo usuário; o arquivo físico é removido após a retenção configurada
  (padrão 30 dias) pela rotina `purge-attachments`.
- Todo acesso é autenticado e vinculado ao atendimento correto.

## 11. Relacionamentos

- Um atendimento pode ser vinculado a vários outros, inclusive de clientes diferentes.
- O vínculo é bidirecional e navegável; não é permitido autorrelacionamento nem duplicidade.
- Remover um vínculo não exclui os atendimentos e fica auditado nos dois.

## 12. Notificações

Existem somente dois tipos:

1. **Atribuição**: o novo responsável é notificado (exceto se ele mesmo fez a atribuição).
2. **Novo comentário**: o responsável atual é notificado (exceto se ele for o autor ou não
   houver responsável).

- Notificações são persistidas; ficam disponíveis mesmo se o usuário estiver desconectado.
- O sino mostra o contador de não lidas; é possível marcar uma ou todas como lidas e abrir o
  atendimento.
- A entrega em tempo real usa WebSocket autenticado; após reconexão a interface sincroniza
  pela API. Duplicatas são descartadas.
- Não há notificação para etiqueta, Sprint, fila, conclusão, reabertura ou cancelamento.

## 13. Pesquisa e filtros globais

- Pesquisa: número, razão social, nome fantasia, CNPJ (com/sem máscara), solicitante e texto
  da descrição.
- Filtros: cliente, etiqueta, Sprint, responsável, fila/status, situação, período de criação
  e período de conclusão.
- A busca é executada no backend; a descrição é pesquisada pelo texto real do rich text
  (não pelo JSON serializado).

## 14. Administração

### 14.1. Usuários

- Criar usuário (nome, e-mail, senha, perfil) e editar dados.
- A senha é opcional na edição; se informada, revoga as sessões existentes.
- Ativar/desativar. A desativação revoga refresh tokens e encerra WebSockets.
- O último administrador ativo não pode ser desativado nem rebaixado.
- Não há exclusão física de usuários com histórico.

### 14.2. Limites e armazenamento

Configuráveis por ambiente (ver [`implantacao.md`](implantacao.md)):

- tamanho máximo por arquivo, arquivos por requisição, retenção de anexos;
- extensões extras;
- tamanho máximo total de requisição;
- timeouts do WebSocket;
- tentativas de login.

### 14.3. Logs

- Logs em JSON no stdout dos containers: timestamp, nível, logger, mensagem, request ID,
  método, rota, status, duração e IP.
- Erros de banco não registram SQL nem parâmetros (evita vazar descrições/comentários).
- `docker compose logs -f backend` / `frontend` / `postgres`.

### 14.4. Health checks

- `GET /api/v1/health/live` — processo vivo.
- `GET /api/v1/health/ready` — banco + armazenamento.
- `GET /api/v1/health` — versão + banco + armazenamento.

### 14.5. Manutenção

Em produção, acrescente `-f docker-compose.prod.yml` aos comandos `docker compose` abaixo.

```bash
# Verificações de integridade (executar no container para acessar o volume)
docker compose exec backend python -m app.cli check-integrity

# Limpeza de anexos excluídos após a retenção (simulação e execução)
docker compose exec backend python -m app.cli purge-attachments --dry-run
docker compose exec backend python -m app.cli purge-attachments

# Limpeza de refresh tokens revogados/expirados
docker compose exec backend python -m app.cli purge-refresh-tokens --dry-run
docker compose exec backend python -m app.cli purge-refresh-tokens
```

O `check-integrity` verifica, entre outros: atendimento em desenvolvimento sem responsável,
conclusão/cancelamento incompletos, inconsistência Sprint/backlog, órfãos e arquivos de
anexos ausentes. Retorna código diferente de zero quando encontra falhas.

### 14.6. Pesquisa global (diagnóstico)

- A migration `0007` precisa estar aplicada: `alembic current` deve mostrar `0007_search (head)`.
- Verificação rápida no banco:

```sql
SELECT extname FROM pg_extension WHERE extname = 'unaccent';
SELECT indexname FROM pg_indexes WHERE indexname LIKE '%_search';
```

- O esperado em buscas seletivas é `Bitmap Index Scan` (não `Seq Scan`) nos índices
  `ix_tickets_*_search`. Rode `ANALYZE tickets; ANALYZE clients;` se as estatísticas estiverem
  antigas.
- Benchmark reproduzível (banco isolado `kanzen_perf`):

```bash
.venv/bin/python scripts/search_benchmark.py --rows 20000
```

- Testes E2E (banco isolado `kanzen_e2e`):

```bash
cd frontend
npm run test:e2e
```

Detalhes em [`pesquisa_global.md`](pesquisa_global.md).

## 15. Rotina recomendada

**Diária**

- Verificar health (`ps`/`health/ready`) e logs de erro.
- Conferir notificações e atendimentos sem responsável.

**Semanal**

- Executar `check-integrity`.
- Conferir espaço em disco dos volumes e dos backups.
- Revisar usuários ativos e Sprints abertas.

**Mensal**

- Testar restauração em ambiente isolado (ver `backup_e_restauracao.md`).
- Revisar retenção de backups e anexos.
- Atualizar dependências de forma controlada, com backup e testes.

## 16. O que não existe nesta versão

Dashboard/indicadores, relatórios gerenciais, e-mail/WhatsApp, portal externo, abertura de
chamados por clientes, anexos em comentários, menções, Sprints reabertas, datas planejadas
de Sprint, novas filas/etiquetas/estados e integração S3. Esses itens exigem nova fase e
autorização.
