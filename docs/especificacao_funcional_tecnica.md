# Especificação Funcional e Técnica
# Sistema de Gestão de Atendimentos — Kanzen

**Versão:** 1.0  
**Data:** 09/12/2026  
**Status:** Especificação inicial aprovada para implementação  
**Empresa:** Kanzen Informática Ltda.

---

# 1. Visão geral do projeto

## 1.1. Objetivo

Desenvolver uma aplicação web para gerenciamento do fluxo de atendimentos técnicos e solicitações de clientes da Kanzen Informática.

O sistema deverá permitir cadastrar, organizar, acompanhar e concluir atendimentos por meio de um quadro Kanban, utilizando um conceito simplificado de Scrum, com gerenciamento de Backlog e Sprints.

A aplicação deverá oferecer rastreabilidade completa do ciclo de vida dos atendimentos, permitindo consultar todas as alterações, movimentações, comentários, atribuições e arquivos associados.

## 1.2. Conceito operacional

O sistema será organizado em duas estruturas principais:

- **Backlog geral:** repositório permanente de todos os atendimentos que ainda não foram selecionados para uma sprint.
- **Sprints:** agrupamentos temporários de atendimentos selecionados para execução, organizados em filas fixas.

Cada atendimento será representado por um card, identificado por um número sequencial único e permanente.

Um atendimento poderá:
- Permanecer indefinidamente no backlog.
- Ser selecionado para uma sprint.
- Avançar pelas filas da sprint.
- Retornar ao backlog.
- Ser transferido entre sprints.
- Ser concluído.
- Ser reaberto.
- Ser cancelado mediante justificativa.

## 1.3. Público-alvo

Aplicação de uso interno da Kanzen Informática.

Usuários:
- Administradores.
- Operadores/técnicos.

Todos os usuários poderão visualizar todos os atendimentos e executar as operações permitidas ao seu perfil.

---

# 2. Tecnologias

## 2.1. Backend

- Python 3.
- FastAPI.
- SQLAlchemy 2.x.
- PostgreSQL.
- Alembic para migrations.
- Pydantic para validação de dados.
- JWT para autenticação.
- WebSocket para comunicação em tempo real, quando aplicável.

## 2.2. Frontend

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- Biblioteca de componentes moderna, preferencialmente shadcn/ui.
- TanStack Query para gerenciamento de dados remotos.
- React Router para navegação.
- Biblioteca de drag-and-drop, preferencialmente dnd-kit.
- Tiptap para edição de texto rico.

## 2.3. Infraestrutura

- Docker.
- Docker Compose.
- PostgreSQL.
- Backend e frontend em containers independentes.
- Armazenamento de arquivos separado do banco de dados.

A arquitetura deverá ser monolítica modular, sem microserviços.

O sistema deverá ser preparado para instalação local ou em servidor próprio.

---

# 3. Arquitetura funcional

O sistema deverá possuir os seguintes módulos:

1. Autenticação e usuários.
2. Cadastro de clientes.
3. Gestão de atendimentos.
4. Backlog geral.
5. Gestão de sprints.
6. Quadro Kanban.
7. Comentários.
8. Anexos.
9. Relacionamentos entre atendimentos.
10. Linha do tempo e auditoria.
11. Notificações.
12. Pesquisa e filtros.

Os módulos deverão possuir responsabilidades bem definidas, mantendo baixo acoplamento e permitindo futuras evoluções.

---

# 4. Usuários e permissões

## 4.1. Perfis

O sistema terá inicialmente dois perfis:

**Administrador**
- Todas as permissões dos operadores.
- Criar sprints.
- Editar sprints.
- Encerrar sprints.
- Excluir sprints, respeitando as regras de segurança.

**Operador**
- Consultar todos os atendimentos.
- Criar atendimentos.
- Editar atendimentos.
- Movimentar cards.
- Atribuir e alterar responsáveis.
- Comentar.
- Gerenciar anexos.
- Alterar etiquetas.
- Vincular atendimentos.
- Reabrir atendimentos.
- Cancelar atendimentos.

## 4.2. Regras gerais

- Todos os usuários autenticados poderão visualizar todos os atendimentos.
- Não haverá restrição de movimentação baseada no responsável.
- Cada operação deverá identificar automaticamente o usuário autenticado.
- Usuários inativos não poderão autenticar.
- A exclusão de usuários deverá ser evitada quando houver histórico associado. Preferir desativação.

## 4.3. Usuário responsável

Cada atendimento poderá possuir somente um responsável.

O responsável representa o operador/técnico atualmente encarregado de acompanhar o atendimento.

Regras:

| Situação | Responsável |
|---|---|
| Backlog | Opcional |
| Sprint / A fazer | Opcional |
| Sprint / Em desenvolvimento | Obrigatório |
| Demais filas | Mantido |
| Reabertura | Mantido, salvo alteração explícita |
| Cancelamento | Mantido no histórico |

A atribuição poderá ser alterada a qualquer momento.

Toda alteração deverá ser registrada na auditoria.

---

# 5. Cadastro de clientes

## 5.1. Dados

Cada cliente representará uma empresa que utiliza os sistemas da Kanzen.

Campos:

- ID.
- Razão social.
- Nome fantasia.
- CNPJ.
- Situação (ativo/inativo).
- Data de criação.
- Data de atualização.

O CNPJ deverá ser armazenado de maneira normalizada e possuir restrição de unicidade.

Não permitir duplicidade de clientes pelo CNPJ.

## 5.2. Solicitantes

Os solicitantes não terão cadastro próprio.

O nome do solicitante será informado livremente durante o cadastro do atendimento.

Entretanto, o sistema deverá manter um histórico dos nomes utilizados em atendimentos anteriores de cada empresa.

Ao cadastrar um atendimento, o campo solicitante deverá possuir um mecanismo de pesquisa/autocomplete que:

- Pesquise solicitantes utilizados anteriormente pela mesma empresa.
- Apresente sugestões conforme o usuário digita.
- Permita selecionar uma sugestão.
- Permita informar um nome novo.
- Não permita sugerir automaticamente contatos de outras empresas.

O histórico deverá ser obtido a partir dos próprios atendimentos, sem necessidade de uma entidade independente de contatos.

---

# 6. Gestão de atendimentos

## 6.1. Identificação

Todo atendimento deverá possuir um número sequencial único.

Formato sugerido:

`ATD-AAAA-NNNNNN`

Exemplo:

`ATD-2026-000123`

Regras:

- O número será gerado automaticamente pelo backend.
- Não poderá ser informado ou alterado manualmente.
- Deverá possuir restrição de unicidade no banco.
- Não será reutilizado após cancelamento.
- Permanecerá inalterado durante todo o ciclo de vida.
- A geração deverá ser segura para operações concorrentes.

O mecanismo deverá utilizar sequenciamento transacional seguro no PostgreSQL, evitando duplicidade mesmo com múltiplas requisições simultâneas.

## 6.2. Campos do atendimento

| Campo | Obrigatório | Descrição |
|---|---|---|
| ID | Sim | Identificador interno |
| Número | Sim | Número sequencial |
| Cliente | Sim | Empresa solicitante |
| Solicitante | Sim | Nome livre |
| Descrição | Sim | Descrição formatada |
| Etiqueta | Sim | Classificação |
| Responsável | Condicional | Operador encarregado |
| Sprint | Não | Sprint atual |
| Fila | Condicional | Posição no Kanban |
| Situação | Sim | Estado do atendimento |
| Criado por | Sim | Usuário de criação |
| Criado em | Sim | Data/hora |
| Atualizado em | Sim | Data/hora |

## 6.3. Descrição formatada

A descrição principal deverá utilizar editor Rich Text.

Biblioteca sugerida: Tiptap.

Recursos:
- Negrito.
- Itálico.
- Sublinhado.
- Cor do texto.
- Destaque de texto.
- Títulos e subtítulos.
- Listas ordenadas.
- Listas não ordenadas.
- Links.
- Desfazer.
- Refazer.

O conteúdo deverá ser armazenado em JSONB no PostgreSQL, utilizando a estrutura JSON do Tiptap.

O frontend deverá renderizar o conteúdo de maneira segura.

Não aceitar HTML arbitrário sem sanitização.

As alterações da descrição deverão gerar eventos de auditoria.

## 6.4. Edição

Os atendimentos poderão ser editados durante todo o seu ciclo de vida, respeitando as restrições de situação.

Alterações relevantes deverão gerar eventos de auditoria, incluindo:

- Cliente.
- Solicitante.
- Descrição.
- Etiqueta.
- Responsável.
- Sprint.
- Fila.

---

# 7. Etiquetas

Cada atendimento deverá possuir exatamente uma etiqueta.

As etiquetas serão fixas nesta versão.

| Código | Nome | Cor | Ícone Lucide |
|---|---|---|---|
| DUVIDA | Dúvida | Azul | circle-help |
| CORRECAO | Correção | Verde | bug |
| CORRECAO_URGENTE | Correção urgente | Laranja | alert-triangle |
| CORRECAO_EMERGENCIAL | Correção emergencial | Vermelho | siren |
| EVOLUCAO | Evolução | Roxo | lightbulb |
| EVOLUCAO_URGENTE | Evolução urgente | Laranja | zap |
| EVOLUCAO_EMERGENCIAL | Evolução emergencial | Vermelho | flame |

As cores e os ícones deverão ser padronizados na aplicação.

Regras:
- Toda criação de atendimento exige uma etiqueta.
- Cada atendimento possui apenas uma etiqueta.
- A etiqueta poderá ser alterada a qualquer momento.
- A alteração será registrada na auditoria.
- As etiquetas não poderão ser excluídas ou cadastradas pelo usuário.

---

# 8. Backlog geral

O backlog será uma estrutura global e independente das sprints.

Não será uma sprint especial.

## 8.1. Funcionamento

Todo atendimento novo será inicialmente criado no backlog.

O backlog deverá permitir:

- Visualização dos atendimentos pendentes de planejamento.
- Pesquisa.
- Filtros.
- Ordenação.
- Atribuição opcional de responsável.
- Edição dos cards.
- Transferência para uma sprint.
- Cancelamento.

## 8.2. Entrada em sprint

Ao selecionar um atendimento do backlog para uma sprint:

- O atendimento passará a pertencer à sprint selecionada.
- Sua fila inicial será A fazer.
- O responsável continuará opcional.
- O histórico anterior será preservado.
- A operação será registrada na linha do tempo.

## 8.3. Retorno ao backlog

Um atendimento poderá retornar ao backlog a partir de qualquer fila da sprint, exceto quando estiver concluído ou cancelado.

O retorno deverá:

- Remover o vínculo com a sprint atual.
- Remover a fila atual.
- Preservar o responsável.
- Registrar a movimentação.
- Preservar todos os demais dados e históricos.

Ao retornar para uma sprint futuramente, começará novamente em A fazer.

---

# 9. Gestão de sprints

## 9.1. Conceito

As sprints representarão agrupamentos de atendimentos para organização do trabalho.

Não haverá obrigatoriedade de duração semanal ou mensal.

Não haverá controle de datas de início e término nesta versão.

## 9.2. Campos

- ID.
- Nome.
- Descrição (opcional).
- Estado.
- Criado por.
- Criado em.
- Encerrado por.
- Encerrado em.

Estados:

- Aberta.
- Encerrada.

## 9.3. Regras

- Poderão existir várias sprints abertas simultaneamente.
- Somente administradores poderão criar sprints.
- Somente administradores poderão editar e excluir sprints.
- Uma sprint encerrada não poderá receber novos atendimentos.
- Uma sprint encerrada permanecerá disponível para consulta.
- Sprints encerradas não poderão receber movimentações operacionais.

## 9.4. Encerramento

Para encerrar uma sprint, os atendimentos não concluídos deverão ser transferidos para o backlog ou para outra sprint aberta.

A aplicação deverá apresentar os atendimentos pendentes antes de confirmar o encerramento.

Atendimentos concluídos permanecerão associados à sprint encerrada.

## 9.5. Exclusão

Uma sprint somente poderá ser excluída se não possuir atendimentos associados.

Antes da exclusão, os atendimentos deverão ser transferidos para o backlog ou outra sprint.

A operação deverá ser restrita a administradores.

---

# 10. Quadro Kanban

Cada sprint terá um quadro Kanban com cinco filas fixas.

A ordem será:

1. A fazer.
2. Em desenvolvimento.
3. Impedidos.
4. Em homologação.
5. Concluídos.

## 10.1. A fazer

Atendimentos selecionados para a sprint, mas que ainda não começaram a ser executados.

Responsável opcional.

## 10.2. Em desenvolvimento

Atendimentos em execução pelo operador responsável.

**Regra obrigatória:** para movimentar um card de A fazer para Em desenvolvimento, deverá existir um responsável.

Caso não exista, o sistema deverá abrir uma janela de atribuição antes de confirmar a movimentação.

A movimentação somente será concluída após a escolha do responsável.

## 10.3. Impedidos

Atendimentos cuja execução foi interrompida por algum impedimento.

Exemplos:
- Dependência de terceiros.
- Aguardando informação.
- Problema técnico externo.
- Dependência de outra implementação.

O responsável será mantido.

## 10.4. Em homologação

Atendimentos que aguardam validação ou homologação.

O responsável será mantido.

## 10.5. Concluídos

Atendimentos efetivamente finalizados.

A movimentação para essa fila registrará a data de conclusão.

O atendimento poderá ser reaberto posteriormente.

## 10.6. Movimentações

Os cards poderão ser movimentados por drag-and-drop.

Toda movimentação deverá:

- Validar as regras de negócio no backend.
- Atualizar a fila.
- Atualizar a sprint quando necessário.
- Registrar usuário, data/hora, origem e destino.
- Atualizar a linha do tempo.
- Atualizar as informações visíveis no frontend.

Não permitir movimentações para sprints encerradas.

O backend deverá ser a autoridade final sobre a validade das movimentações.

---

# 11. Ciclo de vida dos atendimentos

## 11.1. Estados

Um atendimento poderá estar em:

- Backlog.
- A fazer.
- Em desenvolvimento.
- Impedido.
- Em homologação.
- Concluído.
- Cancelado.

Os estados deverão refletir sua localização e situação operacional.

## 11.2. Conclusão

Ao movimentar o atendimento para Concluídos:

- Registrar data/hora de conclusão.
- Registrar usuário responsável pela conclusão.
- Preservar sprint.
- Preservar responsável.
- Registrar evento na linha do tempo.

## 11.3. Reabertura

Um atendimento concluído poderá ser reaberto.

A reabertura deverá permitir escolher entre:

- Retornar ao backlog.
- Retornar para A fazer de uma sprint aberta.

A reabertura deverá:

- Registrar usuário e data/hora.
- Preservar a data da conclusão anterior no histórico.
- Registrar o evento de reabertura.
- Limpar a situação atual de conclusão.
- Preservar o responsável, salvo alteração explícita.

O histórico de conclusões e reaberturas deverá ser preservado.

## 11.4. Cancelamento

Não haverá exclusão física de atendimentos.

O cancelamento exigirá justificativa obrigatória.

Ao cancelar:

- O atendimento sairá do fluxo ativo.
- Será preservado para consulta.
- A justificativa será armazenada.
- Serão registrados usuário e data/hora.
- A operação será registrada na auditoria.

Atendimentos cancelados não poderão ser movimentados normalmente.

Uma eventual reativação de atendimento cancelado não faz parte do escopo inicial.

---

# 12. Comentários

Cada atendimento poderá possuir vários comentários.

## 12.1. Dados

- ID.
- Atendimento.
- Usuário autor.
- Conteúdo.
- Data/hora de criação.
- Data/hora de atualização.
- Situação (ativo/excluído).

## 12.2. Regras

- Todos os operadores poderão comentar.
- Comentários poderão ser editados.
- Comentários poderão ser excluídos.
- Não haverá respostas encadeadas.
- Não haverá anexos em comentários.
- Comentários deverão identificar autor e data/hora.

A edição e exclusão deverão ser registradas na auditoria.

Para preservar a rastreabilidade, recomenda-se exclusão lógica dos comentários.

As alterações anteriores deverão ser preservadas no histórico de auditoria, mesmo quando o comentário deixar de aparecer na conversa normal.

---

# 13. Anexos

Os atendimentos poderão possuir múltiplos arquivos.

## 13.1. Tipos

- Imagens.
- PDFs.
- Documentos.
- Planilhas.
- Arquivos compactados.
- Vídeos.
- Áudios.
- Outros formatos autorizados.

## 13.2. Dados

- ID.
- Atendimento.
- Nome original do arquivo.
- Nome físico/identificador interno.
- MIME type.
- Extensão.
- Tamanho em bytes.
- Caminho ou chave de armazenamento.
- Usuário que anexou.
- Data/hora.

Não haverá descrição ou legenda para os arquivos.

O nome original será apresentado ao usuário.

## 13.3. Visualização

A aplicação deverá permitir:

**Imagens**
- Visualização em modal/lightbox.
- Zoom quando possível.

**PDF**
- Visualização diretamente na aplicação.

**Vídeos**
- Reprodução dentro da aplicação utilizando o player nativo do navegador.

**Áudios**
- Reprodução dentro da aplicação utilizando o player nativo do navegador.

**Outros arquivos**
- Download.

A compatibilidade dependerá do navegador e dos codecs utilizados.

## 13.4. Armazenamento

Os arquivos não deverão ser armazenados diretamente no PostgreSQL.

Utilizar armazenamento externo ao banco.

A primeira implementação poderá utilizar armazenamento local persistente, em volume Docker dedicado.

A arquitetura deverá permitir futura migração para armazenamento compatível com S3.

## 13.5. Segurança

- Validar extensão e MIME type.
- Validar tamanho máximo.
- Gerar identificadores físicos únicos.
- Não utilizar diretamente o nome original como nome físico.
- Não disponibilizar arquivos por diretórios públicos.
- Exigir autenticação para acessar arquivos.
- Validar permissões.
- Impedir path traversal.
- Registrar inclusão e exclusão de anexos.

O limite máximo por arquivo deverá ser configurável por variável de ambiente.

A exclusão de anexos deverá utilizar exclusão lógica ou mecanismo de retenção compatível com a auditoria.

---

# 14. Relacionamento entre atendimentos

Será possível vincular um atendimento a outro.

Objetivo: permitir identificar solicitações relacionadas, inclusive de clientes diferentes.

Exemplo:

ATD-2026-000123 — Erro na emissão de NFe do Cliente A.

ATD-2026-000124 — Erro semelhante na emissão de NFe do Cliente B.

Os dois atendimentos poderão ser vinculados.

## 14.1. Regras

- Um atendimento poderá possuir vários vínculos.
- Os vínculos deverão ser navegáveis.
- O relacionamento será bidirecional.
- Não permitir vínculo de um atendimento consigo mesmo.
- Não permitir duplicidade de vínculos.
- Não excluir o atendimento relacionado ao remover um vínculo.
- Registrar inclusão e remoção de vínculos na auditoria.

A interface deverá apresentar os atendimentos relacionados, permitindo abrir diretamente seus detalhes.

---

# 15. Linha do tempo e auditoria

Este será um dos recursos centrais do sistema.

Cada atendimento possuirá uma linha do tempo cronológica.

A linha do tempo não será apenas uma lista de comentários: deverá representar o histórico completo de eventos.

## 15.1. Eventos registrados

- Criação do atendimento.
- Alteração de cliente.
- Alteração de solicitante.
- Alteração da descrição.
- Alteração da etiqueta.
- Atribuição de responsável.
- Alteração de responsável.
- Entrada no backlog.
- Entrada em sprint.
- Transferência entre sprints.
- Mudança de fila.
- Conclusão.
- Reabertura.
- Cancelamento.
- Inclusão de anexo.
- Exclusão de anexo.
- Inclusão de comentário.
- Edição de comentário.
- Exclusão de comentário.
- Inclusão de relacionamento.
- Remoção de relacionamento.

## 15.2. Dados dos eventos

Cada evento deverá armazenar:

- ID.
- Atendimento.
- Tipo do evento.
- Usuário responsável pela operação.
- Data/hora.
- Dados anteriores, quando aplicável.
- Dados novos, quando aplicável.
- Informações complementares.

Os dados de auditoria deverão ser armazenados preferencialmente em JSONB.

## 15.3. Integridade

- Os eventos não poderão ser editados ou excluídos pela interface.
- A auditoria deverá ser gravada na mesma transação da operação correspondente.
- Caso a operação principal falhe, o evento correspondente não deverá ser registrado isoladamente.
- A data/hora deverá ser armazenada em UTC.
- A interface deverá apresentar as datas no horário local.

A linha do tempo deverá apresentar ícones diferentes conforme o tipo de evento.

---

# 16. Notificações

O sistema terá notificações exclusivamente internas.

Não haverá envio de e-mails nesta versão.

## 16.1. Tipos

**Atribuição de atendimento**

Quando um atendimento for atribuído a um operador, ele deverá receber uma notificação.

**Novo comentário**

Quando um comentário for adicionado a um atendimento que possua responsável, o responsável deverá receber uma notificação, exceto quando ele próprio tiver realizado o comentário.

## 16.2. Dados

- ID.
- Usuário destinatário.
- Atendimento relacionado.
- Tipo.
- Mensagem.
- Data/hora.
- Data/hora de leitura.
- Situação (lida/não lida).

## 16.3. Interface

A aplicação deverá possuir:

- Ícone de notificações no cabeçalho.
- Indicador de notificações não lidas.
- Lista de notificações.
- Marcação individual como lida.
- Marcação de todas como lidas.
- Navegação para o atendimento relacionado.

A entrega em tempo real deverá utilizar WebSocket ou mecanismo equivalente.

As notificações não poderão ser perdidas em caso de desconexão temporária. O frontend deverá consultar notificações pendentes ao reconectar.

Não serão criadas notificações específicas para etiquetas urgentes ou emergenciais.

---

# 17. Pesquisa e filtros

## 17.1. Pesquisa global

O sistema deverá disponibilizar pesquisa global por:

- Número do atendimento.
- Razão social.
- Nome fantasia.
- CNPJ.
- Solicitante.
- Descrição do atendimento.

A pesquisa deverá ser realizada no backend.

A busca na descrição deverá considerar o conteúdo textual armazenado no JSONB.

Recomenda-se utilizar índices apropriados no PostgreSQL, incluindo full-text search ou trigramas conforme a necessidade.

## 17.2. Filtros

Disponibilizar filtros por:

- Cliente.
- Etiqueta.
- Sprint.
- Responsável.
- Fila/status.
- Situação.
- Período de criação.
- Período de conclusão.

Os filtros poderão ser combinados.

## 17.3. Histórico do cliente

Na tela de detalhes do cliente deverá existir uma área para consultar todos os atendimentos associados à empresa.

Permitir:
- Pesquisa.
- Filtros.
- Ordenação.
- Acesso ao atendimento.
- Consulta de situação atual.

---

# 18. Tempo de atendimento

O sistema deverá armazenar informações suficientes para medir o tempo entre abertura e conclusão.

Não será necessário apresentar indicadores ou gráficos de produtividade nesta versão.

A informação poderá ser consultada futuramente.

Regras:

- Registrar data/hora de criação.
- Registrar cada conclusão.
- Preservar o histórico de reaberturas.
- Permitir calcular o tempo entre abertura e conclusão.
- Não sobrescrever os registros de conclusões anteriores.

---

# 19. Modelo de dados PostgreSQL

A seguir está a proposta inicial das entidades.

## 19.1. users

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| name | VARCHAR(150) | Nome |
| email | VARCHAR(255) | Único |
| password_hash | VARCHAR | Hash |
| role | VARCHAR(30) | ADMIN / OPERATOR |
| is_active | BOOLEAN | Ativo |
| created_at | TIMESTAMPTZ | Criação |
| updated_at | TIMESTAMPTZ | Atualização |

## 19.2. clients

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| legal_name | VARCHAR(255) | Razão social |
| trade_name | VARCHAR(255) | Nome fantasia |
| cnpj | VARCHAR(14) | Único e normalizado |
| is_active | BOOLEAN | Ativo |
| created_at | TIMESTAMPTZ | Criação |
| updated_at | TIMESTAMPTZ | Atualização |

## 19.3. sprints

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| name | VARCHAR(150) | Nome |
| description | TEXT | Opcional |
| status | VARCHAR(20) | OPEN / CLOSED |
| created_by | UUID | FK users |
| created_at | TIMESTAMPTZ | Criação |
| closed_by | UUID | FK users |
| closed_at | TIMESTAMPTZ | Encerramento |

## 19.4. tickets

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| number | VARCHAR(30) | Único |
| sequence_year | INTEGER | Ano do número |
| sequence_number | BIGINT | Sequencial |
| client_id | UUID | FK clients |
| requester_name | VARCHAR(200) | Solicitante |
| description | JSONB | Conteúdo Tiptap |
| label | VARCHAR(40) | Etiqueta fixa |
| assignee_id | UUID | FK users, nullable |
| sprint_id | UUID | FK sprints, nullable |
| column | VARCHAR(40) | Fila atual |
| status | VARCHAR(20) | ACTIVE / COMPLETED / CANCELED |
| created_by | UUID | FK users |
| created_at | TIMESTAMPTZ | Criação |
| updated_at | TIMESTAMPTZ | Atualização |
| completed_at | TIMESTAMPTZ | Conclusão atual |
| canceled_at | TIMESTAMPTZ | Cancelamento |

O estado Backlog será representado por `sprint_id = NULL` e `column = NULL`.

A aplicação deverá garantir que os campos de sprint e fila sejam consistentes com a situação do atendimento.

O número deverá ser gerado com segurança concorrente. Recomenda-se utilizar uma tabela de sequências por ano ou mecanismo equivalente no PostgreSQL.

## 19.5. ticket_comments

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| ticket_id | UUID | FK tickets |
| user_id | UUID | FK users |
| content | TEXT | Conteúdo |
| created_at | TIMESTAMPTZ | Criação |
| updated_at | TIMESTAMPTZ | Atualização |
| deleted_at | TIMESTAMPTZ | Exclusão lógica |

## 19.6. ticket_attachments

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| ticket_id | UUID | FK tickets |
| original_filename | VARCHAR | Nome original |
| storage_key | VARCHAR | Identificador físico |
| mime_type | VARCHAR | MIME |
| extension | VARCHAR | Extensão |
| size_bytes | BIGINT | Tamanho |
| uploaded_by | UUID | FK users |
| uploaded_at | TIMESTAMPTZ | Inclusão |
| deleted_at | TIMESTAMPTZ | Exclusão lógica |

## 19.7. ticket_relations

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| ticket_id | UUID | FK tickets |
| related_ticket_id | UUID | FK tickets |
| created_by | UUID | FK users |
| created_at | TIMESTAMPTZ | Criação |

Criar restrição para impedir autorrelacionamento e duplicidade, considerando os dois sentidos do vínculo.

## 19.8. ticket_events

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| ticket_id | UUID | FK tickets |
| event_type | VARCHAR(50) | Tipo |
| user_id | UUID | FK users |
| old_data | JSONB | Estado anterior |
| new_data | JSONB | Estado novo |
| metadata | JSONB | Informações adicionais |
| created_at | TIMESTAMPTZ | Data/hora |

Esta tabela deverá ser tratada como histórico imutável pela aplicação.

## 19.9. notifications

| Campo | Tipo | Observação |
|---|---|---|
| id | UUID | PK |
| user_id | UUID | FK users |
| ticket_id | UUID | FK tickets |
| type | VARCHAR(50) | Tipo |
| message | TEXT | Mensagem |
| created_at | TIMESTAMPTZ | Criação |
| read_at | TIMESTAMPTZ | Leitura |

## 19.10. Tabelas complementares

Poderão ser utilizadas tabelas auxiliares para:

- Controle de sequências anuais.
- Histórico de conclusões.
- Histórico de transferências de sprint.
- Sessões ou refresh tokens, caso adotados.
- Configurações da aplicação.

Essas tabelas deverão ser introduzidas quando necessárias para garantir consistência e rastreabilidade.

---

# 20. API REST — FastAPI

A API deverá seguir padrões REST, utilizando JSON para comunicação.

Prefixo:

`/api/v1`

## 20.1. Autenticação

- POST `/auth/login`
- POST `/auth/refresh`
- POST `/auth/logout`
- GET `/auth/me`

## 20.2. Usuários

- GET `/users`
- GET `/users/{id}`
- POST `/users`
- PUT `/users/{id}`
- PATCH `/users/{id}/status`

Criação e gerenciamento de usuários deverão respeitar as permissões administrativas.

## 20.3. Clientes

- GET `/clients`
- GET `/clients/{id}`
- POST `/clients`
- PUT `/clients/{id}`
- PATCH `/clients/{id}/status`
- GET `/clients/{id}/tickets`

## 20.4. Atendimentos

- GET `/tickets`
- GET `/tickets/{id}`
- POST `/tickets`
- PUT `/tickets/{id}`
- PATCH `/tickets/{id}/label`
- PATCH `/tickets/{id}/assignee`
- POST `/tickets/{id}/move`
- POST `/tickets/{id}/cancel`
- POST `/tickets/{id}/reopen`
- GET `/tickets/search`

## 20.5. Backlog

- GET `/backlog`
- POST `/backlog/{ticket_id}/assign-sprint`
- POST `/tickets/{ticket_id}/return-to-backlog`

## 20.6. Sprints

- GET `/sprints`
- GET `/sprints/{id}`
- POST `/sprints`
- PUT `/sprints/{id}`
- POST `/sprints/{id}/close`
- DELETE `/sprints/{id}`

As operações administrativas deverão validar a função do usuário no backend.

## 20.7. Comentários

- GET `/tickets/{id}/comments`
- POST `/tickets/{id}/comments`
- PUT `/comments/{id}`
- DELETE `/comments/{id}`

## 20.8. Anexos

- GET `/tickets/{id}/attachments`
- POST `/tickets/{id}/attachments`
- GET `/attachments/{id}/download`
- GET `/attachments/{id}/preview`
- DELETE `/attachments/{id}`

## 20.9. Relacionamentos

- GET `/tickets/{id}/relations`
- POST `/tickets/{id}/relations`
- DELETE `/tickets/{id}/relations/{related_id}`

## 20.10. Linha do tempo

- GET `/tickets/{id}/timeline`

## 20.11. Notificações

- GET `/notifications`
- GET `/notifications/unread-count`
- PATCH `/notifications/{id}/read`
- POST `/notifications/read-all`

## 20.12. Requisitos da API

- Paginação.
- Ordenação.
- Filtros.
- Validação com Pydantic.
- Tratamento padronizado de erros.
- Documentação OpenAPI.
- Controle de autorização.
- Transações consistentes.
- Logs estruturados.

---

# 21. Frontend React

## 21.1. Layout principal

A aplicação deverá possuir:

- Menu lateral.
- Cabeçalho superior.
- Área principal de conteúdo.
- Indicador de notificações.
- Identificação do usuário autenticado.

## 21.2. Navegação

Menu sugerido:

- Visão geral de atendimentos.
- Backlog.
- Sprints.
- Clientes.
- Pesquisa global.
- Usuários (administradores).
- Meu perfil.

Não desenvolver dashboard gerencial nesta versão.

## 21.3. Backlog

Quadro ou listagem de atendimentos pendentes.

Exibir nos cards:

- Número.
- Cliente.
- Solicitante.
- Etiqueta com cor e ícone.
- Responsável, quando existente.
- Data de criação.

Permitir pesquisa, filtros, ordenação e seleção para sprint.

## 21.4. Sprint

Cada sprint aberta deverá possuir seu quadro Kanban.

Os cards deverão ser movimentados por drag-and-drop.

A interface deverá atualizar o estado após confirmação do backend.

## 21.5. Card

O card deverá apresentar de maneira compacta:

- Número.
- Etiqueta.
- Cliente.
- Descrição resumida.
- Responsável.
- Indicador de anexos.
- Indicador de comentários.
- Indicador de relacionamentos.

## 21.6. Detalhes do atendimento

Ao abrir um card, apresentar uma tela ou modal amplo contendo:

**Área principal**
- Número.
- Cliente.
- Solicitante.
- Descrição formatada e editável.
- Etiqueta.
- Responsável.
- Sprint.
- Fila.

**Abas ou seções complementares**
- Comentários.
- Anexos.
- Relacionamentos.
- Linha do tempo.

A navegação entre cards relacionados deverá ser direta.

## 21.7. Editor

Utilizar Tiptap.

O editor deverá suportar os recursos definidos na seção 6.3.

## 21.8. Responsividade

A aplicação deverá funcionar em desktop, tablet e dispositivos móveis.

A prioridade de experiência será desktop, considerando o uso operacional pelos técnicos.

No mobile, o Kanban poderá utilizar rolagem horizontal ou visualização alternativa em lista.

---

# 22. Segurança

Requisitos mínimos:

- Senhas armazenadas com hash seguro, preferencialmente Argon2id.
- Autenticação JWT.
- Expiração configurável dos tokens.
- Refresh token com rotação e revogação, caso adotado.
- Controle de permissões no backend.
- Validação de entradas.
- Proteção contra SQL Injection.
- Proteção contra XSS.
- Sanitização de conteúdo Rich Text.
- Proteção de uploads.
- CORS configurado explicitamente.
- Segredos em variáveis de ambiente.
- HTTPS em ambientes de produção.
- Auditoria das operações relevantes.

Nenhuma permissão deverá depender exclusivamente da interface React.

---

# 23. Docker e implantação

O projeto deverá ser executado utilizando Docker Compose.

Serviços previstos:

- frontend.
- backend.
- postgres.

O armazenamento de arquivos deverá utilizar volume persistente dedicado.

Requisitos:

- Persistência do PostgreSQL.
- Persistência dos anexos.
- Migrations executadas de maneira controlada.
- Health checks.
- Variáveis de ambiente.
- Logs.
- Backup do banco.
- Backup dos arquivos.

A aplicação deverá ser reconstruível sem perda de dados.

O backup deverá contemplar conjuntamente banco de dados e arquivos, garantindo consistência entre os registros e os objetos armazenados.

---

# 24. Requisitos não funcionais

- Interface intuitiva.
- Baixo tempo de resposta.
- Código organizado.
- Facilidade de manutenção.
- Integridade referencial.
- Rastreabilidade completa.
- Segurança dos arquivos.
- Compatibilidade com navegadores modernos.
- Facilidade de instalação.
- Preparação para crescimento futuro.

O sistema não deverá adotar microserviços.

---

# 25. Estratégia de testes

## 25.1. Backend

Testes automatizados para:

- Autenticação.
- Permissões.
- Cadastro de clientes.
- Criação de atendimentos.
- Geração concorrente de números.
- Movimentações.
- Atribuição obrigatória ao iniciar desenvolvimento.
- Transferência de sprint.
- Encerramento de sprint.
- Reabertura.
- Cancelamento.
- Comentários.
- Anexos.
- Relacionamentos.
- Auditoria.
- Notificações.

## 25.2. Frontend

Testes para:

- Formulários.
- Editor Rich Text.
- Quadro Kanban.
- Drag-and-drop.
- Filtros.
- Pesquisa.
- Visualização de anexos.
- Linha do tempo.
- Notificações.
- Controle de permissões.

## 25.3. Testes de integração

Validar fluxos completos, incluindo:

1. Criar cliente.
2. Criar atendimento.
3. Anexar arquivos.
4. Selecionar atendimento para sprint.
5. Atribuir responsável.
6. Iniciar desenvolvimento.
7. Adicionar comentários.
8. Movimentar para homologação.
9. Concluir.
10. Reabrir.
11. Cancelar outro atendimento.
12. Consultar toda a auditoria.

---

# 26. Fora do escopo da primeira versão

Não implementar inicialmente:

- Portal externo para clientes.
- Abertura de chamados pelos clientes.
- Aplicativo nativo Android/iOS.
- Notificações por e-mail.
- Dashboard gerencial.
- Indicadores de produtividade.
- Gestão de horas trabalhadas.
- Estimativas de esforço.
- Pontuação de cards.
- Datas de início e término das sprints.
- Filas personalizáveis.
- Etiquetas personalizáveis.
- Prioridade independente da etiqueta.
- Comentários com anexos.
- Conversas encadeadas.
- Microserviços.

A arquitetura poderá ser preparada para futuras implementações, mas não deverá haver desenvolvimento antecipado dessas funcionalidades.

---

# 27. Critérios de aceite

A primeira versão será considerada funcionalmente concluída quando:

1. For possível autenticar usuários.
2. For possível cadastrar e gerenciar clientes.
3. For possível criar atendimentos com numeração automática.
4. For possível formatar a descrição dos atendimentos.
5. For possível adicionar anexos de diferentes tipos.
6. For possível visualizar imagens, PDFs, vídeos e reproduzir áudios.
7. For possível organizar atendimentos no backlog.
8. For possível criar e gerenciar sprints.
9. For possível movimentar cards entre as cinco filas.
10. For exigido responsável ao iniciar desenvolvimento.
11. For possível transferir atendimentos entre sprints.
12. For possível retornar atendimentos ao backlog.
13. For possível adicionar, editar e excluir comentários.
14. For possível vincular atendimentos.
15. For possível navegar entre cards relacionados.
16. A linha do tempo registrar automaticamente todas as operações relevantes.
17. As notificações internas funcionarem.
18. A pesquisa global funcionar.
19. Os filtros funcionarem.
20. For possível consultar o histórico de atendimentos por cliente.
21. For possível concluir, reabrir e cancelar atendimentos.
22. O sistema preservar a auditoria.
23. A aplicação funcionar integralmente via Docker Compose.

---

# 28. Orientações para implementação

A implementação deverá ser realizada por etapas.

Sugestão:

**Fase 1 — Fundação**
- Estrutura do projeto.
- Docker.
- PostgreSQL.
- Autenticação.
- Usuários.
- Clientes.

**Fase 2 — Atendimentos**
- CRUD.
- Numeração.
- Editor Rich Text.
- Etiquetas.
- Responsáveis.

**Fase 3 — Backlog e Sprints**
- Backlog.
- CRUD de sprints.
- Quadro Kanban.
- Movimentações.
- Transferências.
- Encerramento.

**Fase 4 — Recursos complementares**
- Comentários.
- Anexos.
- Visualizadores de mídia.
- Relacionamentos.

**Fase 5 — Auditoria e notificações**
- Linha do tempo.
- Histórico completo.
- Notificações em tempo real.

**Fase 6 — Pesquisa e finalização**
- Pesquisa global.
- Filtros.
- Histórico por cliente.
- Testes.
- Segurança.
- Implantação.

Cada fase deverá possuir migrations, testes automatizados e documentação atualizada.

O OpenCode deverá primeiro analisar a estrutura existente do projeto, caso exista, antes de implementar ou modificar arquivos.

Não deverá assumir decisões de negócio não documentadas. Quando encontrar ambiguidades, deverá registrá-las e solicitar esclarecimento antes de implementar comportamentos que possam comprometer a integridade dos dados.

---

# 29. Considerações finais

O sistema deverá ser desenvolvido como uma ferramenta interna de gestão de atendimentos da Kanzen, priorizando simplicidade operacional, organização e rastreabilidade.

O Backlog será o repositório permanente de solicitações. As Sprints organizarão o trabalho em execução. Os atendimentos serão os elementos centrais do sistema.

A auditoria será parte integrante da arquitetura, e não uma funcionalidade adicionada posteriormente.

O projeto deverá priorizar uma base sólida, modular e de fácil manutenção, evitando complexidade arquitetural desnecessária.

**Documento de referência para implementação — Kanzen Informática Ltda.**