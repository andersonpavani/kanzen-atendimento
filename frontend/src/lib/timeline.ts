/**
 * Tradução dos eventos de auditoria em descrições legíveis para a linha do tempo.
 *
 * Cada evento exibe: ícone específico do tipo, frase em português construída a
 * partir de `old_values` / `new_values` / `metadata` e o usuário responsável.
 */
import {
  ArrowLeftRight,
  ArrowRightLeft,
  Ban,
  CheckCircle2,
  CirclePlus,
  FolderInput,
  FolderOutput,
  GripVertical,
  Link2,
  MessageSquare,
  MoveRight,
  Paperclip,
  Pencil,
  RotateCcw,
  Tag,
  Trash2,
  Unlink,
  UserCheck,
  type LucideIcon,
} from "lucide-react";

import { labelName, LOCATION_NAMES, STATUS_NAMES } from "@/lib/labels";
import type { SprintRef, TicketEvent, TicketEventType, TicketLabel, TicketStatus } from "@/types";

export interface TimelineEntry {
  id: string;
  icon: LucideIcon;
  /** Título curto (ex.: "Etiqueta alterada"). */
  title: string;
  /** Frase completa descrevendo o ocorrido. */
  description: string;
  createdAt: string;
  userName: string;
  userEmail: string;
  /** Informações complementares (justificativa, valores antigos, etc.). */
  details: string[];
}

const EVENT_TITLES: Record<TicketEventType, string> = {
  TICKET_CREATED: "Atendimento criado",
  TICKET_UPDATED: "Atendimento atualizado",
  TICKET_LABEL_CHANGED: "Etiqueta alterada",
  TICKET_ASSIGNEE_CHANGED: "Responsável alterado",
  TICKET_CANCELLED: "Atendimento cancelado",
  TICKET_RELATION_CREATED: "Relacionamento incluído",
  TICKET_RELATION_REMOVED: "Relacionamento removido",
  TICKET_ADDED_TO_SPRINT: "Adicionado à Sprint",
  TICKET_REMOVED_FROM_SPRINT: "Removido da Sprint",
  TICKET_TRANSFERRED_BETWEEN_SPRINTS: "Transferido entre Sprints",
  TICKET_MOVED: "Card movimentado",
  TICKET_COMPLETED: "Atendimento concluído",
  TICKET_REOPENED: "Atendimento reaberto",
  TICKET_POSITION_CHANGED: "Posição alterada",
  TICKET_COMMENT_CREATED: "Comentário incluído",
  TICKET_COMMENT_UPDATED: "Comentário editado",
  TICKET_COMMENT_DELETED: "Comentário excluído",
  TICKET_ATTACHMENT_UPLOADED: "Anexo incluído",
  TICKET_ATTACHMENT_DELETED: "Anexo excluído",
};

const EVENT_ICONS: Record<TicketEventType, LucideIcon> = {
  TICKET_CREATED: CirclePlus,
  TICKET_UPDATED: Pencil,
  TICKET_LABEL_CHANGED: Tag,
  TICKET_ASSIGNEE_CHANGED: UserCheck,
  TICKET_CANCELLED: Ban,
  TICKET_RELATION_CREATED: Link2,
  TICKET_RELATION_REMOVED: Unlink,
  TICKET_ADDED_TO_SPRINT: FolderInput,
  TICKET_REMOVED_FROM_SPRINT: FolderOutput,
  TICKET_TRANSFERRED_BETWEEN_SPRINTS: ArrowRightLeft,
  TICKET_MOVED: MoveRight,
  TICKET_COMPLETED: CheckCircle2,
  TICKET_REOPENED: RotateCcw,
  TICKET_POSITION_CHANGED: GripVertical,
  TICKET_COMMENT_CREATED: MessageSquare,
  TICKET_COMMENT_UPDATED: MessageSquare,
  TICKET_COMMENT_DELETED: Trash2,
  TICKET_ATTACHMENT_UPLOADED: Paperclip,
  TICKET_ATTACHMENT_DELETED: Trash2,
};

function str(value: unknown): string {
  if (value === null || value === undefined) return "";
  return String(value);
}

function labelOf(value: unknown): string {
  if (typeof value === "string" && value in EVENT_LABELS) return labelName(value as TicketLabel);
  return str(value);
}

const EVENT_LABELS: Record<string, true> = {
  DUVIDA: true,
  CORRECAO: true,
  CORRECAO_URGENTE: true,
  CORRECAO_EMERGENCIAL: true,
  EVOLUCAO: true,
  EVOLUCAO_URGENTE: true,
  EVOLUCAO_EMERGENCIAL: true,
};

const FIELD_LABELS: Record<string, string> = {
  client_id: "cliente",
  client_name: "cliente",
  requester: "solicitante",
  description: "descrição",
  label: "etiqueta",
};

function changesDescription(event: TicketEvent): string {
  const oldValues = event.old_values ?? {};
  const newValues = event.new_values ?? {};
  const fields = new Set([...Object.keys(oldValues), ...Object.keys(newValues)]);

  const parts: string[] = [];
  for (const field of fields) {
    const label = FIELD_LABELS[field] ?? field;
    const oldValue = oldValues[field];
    const newValue = newValues[field];
    if (field === "client_name" || field === "client_id") continue; // par cliente_id/nome
    if (field === "label") {
      parts.push(`etiqueta de ${labelOf(oldValue)} para ${labelOf(newValue)}`);
      continue;
    }
    if (field === "description") {
      parts.push("descrição");
      continue;
    }
    parts.push(`${label} de "${str(oldValue)}" para "${str(newValue)}"`);
  }

  if (parts.length === 0) return "dados do atendimento";
  if (parts.length === 1) return parts[0];
  return `${parts.slice(0, -1).join(", ")} e ${parts[parts.length - 1]}`;
}

function statusName(value: unknown): string {
  if (typeof value === "string" && value in STATUS_NAMES) {
    return STATUS_NAMES[value as TicketStatus];
  }
  return str(value);
}

function locationName(value: unknown): string {
  if (typeof value === "string" && value in LOCATION_NAMES) {
    return LOCATION_NAMES[value as keyof typeof LOCATION_NAMES];
  }
  return str(value);
}

function sprintName(sprint: SprintRef | null, metadataValue?: unknown): string {
  if (sprint) return sprint.name;
  const value = str(metadataValue);
  return value || "Sprint";
}

function hasClientChange(event: TicketEvent): boolean {
  const oldValues = event.old_values ?? {};
  const newValues = event.new_values ?? {};
  return "client_id" in oldValues || "client_id" in newValues;
}

/** Converte um evento armazenado na entrada exibida na linha do tempo. */
export function toTimelineEntry(event: TicketEvent): TimelineEntry {
  const userName = event.user?.name ?? "Usuário";
  const details: string[] = [];
  let description: string;

  switch (event.event_type) {
    case "TICKET_CREATED": {
      const values = event.new_values ?? {};
      description = `criou o atendimento ${str(values.number)}`;
      if (values.client_name) details.push(`Cliente: ${str(values.client_name)}`);
      if (values.requester) details.push(`Solicitante: ${str(values.requester)}`);
      if (values.label) details.push(`Etiqueta: ${labelOf(values.label)}`);
      break;
    }
    case "TICKET_UPDATED": {
      if (hasClientChange(event)) {
        const oldValues = event.old_values ?? {};
        const newValues = event.new_values ?? {};
        description = `alterou o cliente de "${str(oldValues.client_name)}" para "${str(newValues.client_name)}"`;
        const others = { ...newValues };
        delete others.client_id;
        delete others.client_name;
        const oldOthers = { ...oldValues };
        delete oldOthers.client_id;
        delete oldOthers.client_name;
        if (Object.keys(others).length || Object.keys(oldOthers).length) {
          const event2: TicketEvent = {
            ...event,
            old_values: oldOthers,
            new_values: others,
          };
          details.push(changesDescription(event2));
        }
      } else {
        description = `atualizou ${changesDescription(event)}`;
      }
      break;
    }
    case "TICKET_LABEL_CHANGED":
      description = `alterou a etiqueta de ${labelOf(event.old_values?.label)} para ${labelOf(event.new_values?.label)}`;
      break;
    case "TICKET_ASSIGNEE_CHANGED": {
      const oldName = (event.old_values?.assignee as { name?: string } | null)?.name;
      const newName = (event.new_values?.assignee as { name?: string } | null)?.name;
      if (newName && oldName) description = `alterou o responsável de ${oldName} para ${newName}`;
      else if (newName) description = `atribuiu o atendimento a ${newName}`;
      else description = `removeu o responsável${oldName ? ` ${oldName}` : ""}`;
      break;
    }
    case "TICKET_CANCELLED": {
      const reason = str(event.metadata?.reason);
      description = "cancelou o atendimento";
      if (reason) details.push(`Motivo: ${reason}`);
      const previousStatus = str(event.metadata?.previous_status);
      if (previousStatus) {
        const statusName =
          STATUS_NAMES[previousStatus as keyof typeof STATUS_NAMES] ?? previousStatus;
        details.push(`Situação anterior: ${statusName}`);
      }
      break;
    }
    case "TICKET_RELATION_CREATED":
      description = `vinculou o atendimento ${str(event.metadata?.related_ticket_number)}`;
      break;
    case "TICKET_RELATION_REMOVED":
      description = `removeu o vínculo com ${str(event.metadata?.related_ticket_number)}`;
      break;
    case "TICKET_ADDED_TO_SPRINT":
      description = `adicionou o atendimento à Sprint ${sprintName(
        event.target_sprint,
        event.metadata?.sprint_name,
      )}`;
      details.push(`Fila: ${statusName(event.new_status)}`);
      details.push(`Localização: ${locationName(event.new_location)}`);
      break;
    case "TICKET_REMOVED_FROM_SPRINT":
      description = `removeu o atendimento da Sprint ${sprintName(
        event.source_sprint,
        event.metadata?.sprint_name,
      )}`;
      details.push(`Nova localização: ${locationName(event.new_location)}`);
      if (event.metadata?.preserved_cancelled) {
        details.push("Situação cancelada preservada.");
      }
      break;
    case "TICKET_TRANSFERRED_BETWEEN_SPRINTS":
      description = `transferiu o atendimento de ${sprintName(
        event.source_sprint,
        event.metadata?.source_sprint_name,
      )} para ${sprintName(event.target_sprint, event.metadata?.target_sprint_name)}`;
      details.push(`Fila de destino: ${statusName(event.new_status)}`);
      break;
    case "TICKET_MOVED":
      description = `moveu o card de ${statusName(event.old_status)} para ${statusName(
        event.new_status,
      )}`;
      if (event.source_sprint) details.push(`Sprint: ${event.source_sprint.name}`);
      break;
    case "TICKET_COMPLETED":
      description = "concluiu o atendimento";
      details.push(`Sprint: ${sprintName(event.target_sprint, event.metadata?.sprint_name)}`);
      details.push(`Fila: ${statusName(event.new_status)}`);
      break;
    case "TICKET_REOPENED":
      description = `reabriu o atendimento para ${locationName(event.new_location)}`;
      if (event.metadata?.target_sprint_name) {
        details.push(`Sprint: ${str(event.metadata.target_sprint_name)}`);
      }
      details.push(`Fila: ${statusName(event.new_status)}`);
      break;
    case "TICKET_POSITION_CHANGED":
      description = `reordenou o card em ${statusName(event.new_status)}`;
      if (event.target_sprint) details.push(`Sprint: ${event.target_sprint.name}`);
      break;
    case "TICKET_COMMENT_CREATED":
      description = "comentou no atendimento";
      break;
    case "TICKET_COMMENT_UPDATED":
      description = "editou um comentário";
      break;
    case "TICKET_COMMENT_DELETED":
      // Não reapresenta o conteúdo removido.
      description = "excluiu um comentário";
      break;
    case "TICKET_ATTACHMENT_UPLOADED":
      description = `anexou o arquivo "${str(event.metadata?.original_filename)}"`;
      break;
    case "TICKET_ATTACHMENT_DELETED":
      description = `removeu o anexo "${str(event.metadata?.original_filename)}"`;
      break;
    default:
      description = "registrou uma operação";
  }

  return {
    id: event.id,
    icon: EVENT_ICONS[event.event_type] ?? ArrowLeftRight,
    title: EVENT_TITLES[event.event_type] ?? "Evento",
    description,
    createdAt: event.created_at,
    userName,
    userEmail: event.user?.email ?? "",
    details,
  };
}
