/**
 * Catálogo central de etiquetas e situações dos atendimentos.
 *
 * Cores e ícones são padronizados aqui (fonte única) e usados em toda a
 * aplicação — cards, filtros, formulário e linha do tempo.
 */
import {
  AlertTriangle,
  Bug,
  CircleHelp,
  Flame,
  Lightbulb,
  Siren,
  Zap,
  type LucideIcon,
} from "lucide-react";

import type { BoardStatus, SprintStatus, TicketLabel, TicketLocation, TicketStatus } from "@/types";

export interface LabelInfo {
  code: TicketLabel;
  /** Nome exibido ao usuário. */
  name: string;
  /** Classes Tailwind do chip (fundo, texto e borda). */
  chip: string;
  icon: LucideIcon;
}

export const LABELS: Record<TicketLabel, LabelInfo> = {
  DUVIDA: {
    code: "DUVIDA",
    name: "Dúvida",
    chip: "border-blue-200 bg-blue-100 text-blue-700",
    icon: CircleHelp,
  },
  CORRECAO: {
    code: "CORRECAO",
    name: "Correção",
    chip: "border-emerald-200 bg-emerald-100 text-emerald-700",
    icon: Bug,
  },
  CORRECAO_URGENTE: {
    code: "CORRECAO_URGENTE",
    name: "Correção urgente",
    chip: "border-orange-200 bg-orange-100 text-orange-700",
    icon: AlertTriangle,
  },
  CORRECAO_EMERGENCIAL: {
    code: "CORRECAO_EMERGENCIAL",
    name: "Correção emergencial",
    chip: "border-red-200 bg-red-100 text-red-700",
    icon: Siren,
  },
  EVOLUCAO: {
    code: "EVOLUCAO",
    name: "Evolução",
    chip: "border-purple-200 bg-purple-100 text-purple-700",
    icon: Lightbulb,
  },
  EVOLUCAO_URGENTE: {
    code: "EVOLUCAO_URGENTE",
    name: "Evolução urgente",
    chip: "border-orange-200 bg-orange-100 text-orange-700",
    icon: Zap,
  },
  EVOLUCAO_EMERGENCIAL: {
    code: "EVOLUCAO_EMERGENCIAL",
    name: "Evolução emergencial",
    chip: "border-red-200 bg-red-100 text-red-700",
    icon: Flame,
  },
};

/** Ordenação fixa usada nos seletores e filtros. */
export const LABEL_ORDER: TicketLabel[] = [
  "DUVIDA",
  "CORRECAO",
  "CORRECAO_URGENTE",
  "CORRECAO_EMERGENCIAL",
  "EVOLUCAO",
  "EVOLUCAO_URGENTE",
  "EVOLUCAO_EMERGENCIAL",
];

export const LABEL_VALUES = LABEL_ORDER;

export function labelInfo(label: TicketLabel): LabelInfo {
  return LABELS[label] ?? LABELS.DUVIDA;
}

export function labelName(label: TicketLabel): string {
  return labelInfo(label).name;
}

export const STATUS_NAMES: Record<TicketStatus, string> = {
  BACKLOG: "Backlog",
  TODO: "A fazer",
  IN_PROGRESS: "Em desenvolvimento",
  BLOCKED: "Impedido",
  HOMOLOGATION: "Em homologação",
  COMPLETED: "Concluído",
  CANCELLED: "Cancelado",
};

export const LOCATION_NAMES: Record<TicketLocation, string> = {
  BACKLOG: "Backlog",
  SPRINT: "Sprint",
};

/** Filas fixas do Kanban na ordem apresentada. */
export const BOARD_STATUSES: BoardStatus[] = [
  "TODO",
  "IN_PROGRESS",
  "BLOCKED",
  "HOMOLOGATION",
  "COMPLETED",
];

/** Nomes das colunas (plural, conforme especificação). */
export const BOARD_COLUMN_NAMES: Record<BoardStatus, string> = {
  TODO: "A fazer",
  IN_PROGRESS: "Em desenvolvimento",
  BLOCKED: "Impedidos",
  HOMOLOGATION: "Em homologação",
  COMPLETED: "Concluídos",
};

export const SPRINT_STATUS_NAMES: Record<SprintStatus, string> = {
  OPEN: "Aberta",
  CLOSED: "Encerrada",
};

export const SPRINT_STATUS_CHIP: Record<SprintStatus, string> = {
  OPEN: "border-emerald-200 bg-emerald-100 text-emerald-700",
  CLOSED: "border-border bg-muted text-muted-foreground",
};

/** Classes do chip de situação (usado em cards e detalhes). */
export const STATUS_CHIP: Record<TicketStatus, string> = {
  BACKLOG: "border-border bg-muted text-muted-foreground",
  TODO: "border-sky-200 bg-sky-100 text-sky-700",
  IN_PROGRESS: "border-blue-200 bg-blue-100 text-blue-700",
  BLOCKED: "border-amber-200 bg-amber-100 text-amber-700",
  HOMOLOGATION: "border-violet-200 bg-violet-100 text-violet-700",
  COMPLETED: "border-emerald-200 bg-emerald-100 text-emerald-700",
  CANCELLED: "border-red-200 bg-red-100 text-red-700",
};
