export type Role = "admin" | "agent" | "requester";
export type TicketStatus = "open" | "in_progress" | "resolved" | "closed" | "cancelled";
export type TicketPriority = "low" | "medium" | "high" | "urgent";

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
  last_login_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface UserBrief {
  id: number;
  full_name: string;
  email: string;
}

export interface TicketSummary {
  id: number;
  title: string;
  status: TicketStatus;
  priority: TicketPriority;
  requester: UserBrief;
  assignee: UserBrief | null;
  version: number;
  created_at: string;
  updated_at: string;
  closed_at: string | null;
}

export interface Ticket extends TicketSummary {
  description: string;
}

export interface Comment {
  id: number;
  ticket_id: number;
  body: string;
  is_internal: boolean;
  author: UserBrief;
  created_at: string;
  updated_at: string;
}

export interface AuditLog {
  id: number;
  actor_id: number | null;
  action: string;
  entity_type: string;
  entity_id: string;
  details: Record<string, unknown> | null;
  request_id: string | null;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  has_next: boolean;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  expires_in: number;
}

export interface ApiErrorPayload {
  code: string;
  message: string;
  details?: unknown;
  request_id?: string | null;
}

export interface CreateTicketInput {
  title: string;
  description: string;
  priority: TicketPriority;
}

export interface UpdateTicketInput {
  title?: string;
  description?: string;
  priority?: TicketPriority;
  status?: TicketStatus;
  assignee_id?: number | null;
  version?: number;
}

export interface TicketStats {
  total: number;
  by_status: Record<TicketStatus, number>;
  by_priority: Record<TicketPriority, number>;
  unassigned: number;
  assigned_to_me: number;
}

export const ROLE_LABELS: Record<Role, string> = {
  admin: "管理员",
  agent: "客服",
  requester: "提单人",
};

export const STATUS_LABELS: Record<TicketStatus, string> = {
  open: "待处理",
  in_progress: "处理中",
  resolved: "已解决",
  closed: "已关闭",
  cancelled: "已取消",
};

export const PRIORITY_LABELS: Record<TicketPriority, string> = {
  low: "低",
  medium: "中",
  high: "高",
  urgent: "紧急",
};

export const ALLOWED_TRANSITIONS: Record<TicketStatus, TicketStatus[]> = {
  open: ["in_progress", "cancelled"],
  in_progress: ["open", "resolved", "cancelled"],
  resolved: ["in_progress", "closed"],
  closed: [],
  cancelled: ["open"],
};

export const STAFF_ROLES: Role[] = ["admin", "agent"];
