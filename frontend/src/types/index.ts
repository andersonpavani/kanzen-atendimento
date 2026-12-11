/** Tipos espelhados dos contratos da API (backend FastAPI). */

export type UserRole = "ADMIN" | "OPERATOR";

export interface User {
  id: string;
  name: string;
  email: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Client {
  id: string;
  legal_name: string;
  trade_name: string | null;
  cnpj: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Page<T> {
  items: T[];
  page: number;
  limit: number;
  total: number;
  pages: number;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface UserInput {
  name: string;
  email: string;
  password?: string;
  role: UserRole;
}

export interface ClientInput {
  legal_name: string;
  trade_name?: string | null;
  cnpj: string;
}

// ---------------------------------------------------------------------------
// Atendimentos (Fase 2)
// ---------------------------------------------------------------------------

export type TicketLabel =
  | "DUVIDA"
  | "CORRECAO"
  | "CORRECAO_URGENTE"
  | "CORRECAO_EMERGENCIAL"
  | "EVOLUCAO"
  | "EVOLUCAO_URGENTE"
  | "EVOLUCAO_EMERGENCIAL";

export type TicketStatus =
  "BACKLOG" | "TODO" | "IN_PROGRESS" | "BLOCKED" | "HOMOLOGATION" | "COMPLETED" | "CANCELLED";

export type TicketLocation = "BACKLOG" | "SPRINT";

export type TicketEventType =
  | "TICKET_CREATED"
  | "TICKET_UPDATED"
  | "TICKET_LABEL_CHANGED"
  | "TICKET_ASSIGNEE_CHANGED"
  | "TICKET_CANCELLED"
  | "TICKET_RELATION_CREATED"
  | "TICKET_RELATION_REMOVED"
  | "TICKET_ADDED_TO_SPRINT"
  | "TICKET_REMOVED_FROM_SPRINT"
  | "TICKET_TRANSFERRED_BETWEEN_SPRINTS"
  | "TICKET_MOVED"
  | "TICKET_COMPLETED"
  | "TICKET_REOPENED"
  | "TICKET_POSITION_CHANGED"
  | "TICKET_COMMENT_CREATED"
  | "TICKET_COMMENT_UPDATED"
  | "TICKET_COMMENT_DELETED"
  | "TICKET_ATTACHMENT_UPLOADED"
  | "TICKET_ATTACHMENT_DELETED";

/** Filas fixas do quadro Kanban (nesta ordem). */
export type BoardStatus = "TODO" | "IN_PROGRESS" | "BLOCKED" | "HOMOLOGATION" | "COMPLETED";

export type SprintStatus = "OPEN" | "CLOSED";

export interface SprintRef {
  id: string;
  name: string;
  status: SprintStatus;
}

export interface Sprint {
  id: string;
  name: string;
  description: string | null;
  status: SprintStatus;
  created_by: UserRef;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
  closed_by: UserRef | null;
  tickets_count: number;
  completed_tickets_count: number;
}

export interface SprintBoardColumn {
  status: BoardStatus;
  name: string;
  tickets: Ticket[];
}

export interface SprintBoard {
  sprint: Sprint;
  columns: SprintBoardColumn[];
  pending_tickets: Ticket[];
}

export interface SprintInput {
  name: string;
  description?: string | null;
}

export interface SprintEvent {
  id: string;
  sprint_id: string | null;
  event_type: "SPRINT_CREATED" | "SPRINT_UPDATED" | "SPRINT_CLOSED" | "SPRINT_DELETED";
  user: UserRef;
  created_at: string;
  old_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
  metadata: Record<string, unknown> | null;
}

/** Nó do documento rich text (estrutura JSON do Tiptap). */
export interface RichTextNode {
  type: string;
  text?: string;
  attrs?: Record<string, unknown>;
  marks?: { type: string; attrs?: Record<string, unknown> }[];
  content?: RichTextNode[];
}

export type RichTextDoc = RichTextNode;

export interface UserRef {
  id: string;
  name: string;
  email: string;
}

export interface ClientRef {
  id: string;
  legal_name: string;
  trade_name: string | null;
  cnpj: string;
}

export interface Ticket {
  id: string;
  number: string;
  sequence_year: number;
  sequence_number: number;
  client: ClientRef;
  requester: string;
  description: RichTextDoc;
  label: TicketLabel;
  assignee: UserRef | null;
  sprint: SprintRef | null;
  location: TicketLocation;
  status: TicketStatus;
  board_position: number | null;
  created_by: UserRef;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  completed_by: UserRef | null;
  cancelled_at: string | null;
  cancelled_by: UserRef | null;
  cancellation_reason: string | null;
}

export interface TicketSummary {
  id: string;
  number: string;
  requester: string;
  label: TicketLabel;
  status: TicketStatus;
  location: TicketLocation;
  client: ClientRef;
  assignee: UserRef | null;
  created_at: string;
  completed_at: string | null;
}

/** Item enxuto da pesquisa rápida global (sem descrição JSONB completa). */
export interface TicketSearchItem {
  id: string;
  number: string;
  client: ClientRef;
  requester: string;
  label: TicketLabel;
  status: TicketStatus;
  location: TicketLocation;
  assignee: UserRef | null;
  sprint: SprintRef | null;
  description_snippet: string;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  cancelled_at: string | null;
}

export interface TicketQuickSearchResponse {
  items: TicketSearchItem[];
  total: number;
}

export interface TicketEvent {
  id: string;
  ticket_id: string;
  event_type: TicketEventType;
  user: UserRef;
  created_at: string;
  source_sprint: SprintRef | null;
  target_sprint: SprintRef | null;
  old_status: TicketStatus | null;
  new_status: TicketStatus | null;
  old_location: TicketLocation | null;
  new_location: TicketLocation | null;
  old_values: Record<string, unknown> | null;
  new_values: Record<string, unknown> | null;
  metadata: Record<string, unknown> | null;
}

/** Movimentação de card no Kanban. */
export interface TicketMoveInput {
  target_status: BoardStatus;
  before_ticket_id?: string | null;
  after_ticket_id?: string | null;
  assignee_id?: string | null;
}

export interface TicketReopenInput {
  target: "BACKLOG" | "SPRINT";
  sprint_id?: string | null;
}

export interface RelatedTicket {
  relation_id: string;
  relation_created_at: string;
  relation_created_by: UserRef;
  ticket: TicketSummary;
}

export interface TicketInput {
  client_id: string;
  requester: string;
  description: RichTextDoc;
  label: TicketLabel;
  assignee_id?: string | null;
}

export interface RequesterSuggestions {
  items: string[];
}

// ---------------------------------------------------------------------------
// Fase 4 — comentários, anexos e notificações
// ---------------------------------------------------------------------------

export interface TicketComment {
  id: string;
  ticket_id: string;
  content: string;
  user: UserRef;
  created_at: string;
  updated_at: string;
  deleted_at: string | null;
  is_edited: boolean;
}

export interface CommentInput {
  content: string;
}

export type AttachmentCategory =
  | "IMAGE"
  | "PDF"
  | "DOCUMENT"
  | "SPREADSHEET"
  | "PRESENTATION"
  | "ARCHIVE"
  | "VIDEO"
  | "AUDIO"
  | "TEXT"
  | "OTHER";

export interface TicketAttachment {
  id: string;
  ticket_id: string;
  original_filename: string;
  mime_type: string;
  file_extension: string;
  file_size: number;
  category: AttachmentCategory;
  inline_viewable: boolean;
  uploaded_by: UserRef;
  created_at: string;
  deleted_at: string | null;
  deleted_by: UserRef | null;
}

export type NotificationType = "TICKET_ASSIGNED" | "TICKET_NEW_COMMENT";

export interface Notification {
  id: string;
  user_id: string;
  ticket_id: string | null;
  type: NotificationType;
  title: string;
  message: string;
  metadata: Record<string, unknown> | null;
  created_at: string;
  read_at: string | null;
  is_read: boolean;
}

export interface UnreadCount {
  count: number;
}

export interface MarkAllReadResult {
  updated: number;
}

/** Mensagens recebidas pelo WebSocket de notificações. */
export type NotificationSocketMessage =
  | { type: "auth_ok"; user_id: string }
  | { type: "pong" }
  | { type: "notification"; notification: Notification };
