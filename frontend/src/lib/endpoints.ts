import type {
  AuditLog,
  Comment,
  CreateTicketInput,
  Page,
  Role,
  Ticket,
  TicketPriority,
  TicketStats,
  TicketStatus,
  TicketSummary,
  UpdateTicketInput,
  User,
  UserBrief,
} from "../types";
import { apiRequest } from "./api";

type QueryValue = string | number | boolean | undefined | null;

function queryString(params: Record<string, QueryValue>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const result = search.toString();
  return result ? `?${result}` : "";
}

export const authApi = {
  me: () => apiRequest<User>("/api/v1/auth/me"),
  register: (input: { email: string; full_name: string; password: string }) =>
    apiRequest<User>("/api/v1/auth/register", {
      method: "POST",
      body: input,
      auth: false,
    }),
  changePassword: (currentPassword: string, newPassword: string) =>
    apiRequest<{ message: string }>("/api/v1/auth/change-password", {
      method: "POST",
      body: { current_password: currentPassword, new_password: newPassword },
    }),
};

export interface TicketFilters {
  status?: TicketStatus | "";
  priority?: TicketPriority | "";
  q?: string;
  assigneeId?: number;
  sortBy?: "created_at" | "updated_at";
  sortOrder?: "asc" | "desc";
}

export const ticketsApi = {
  list: (filters: TicketFilters, page: number, pageSize: number) =>
    apiRequest<Page<TicketSummary>>(
      `/api/v1/tickets${queryString({
        page,
        page_size: pageSize,
        status: filters.status,
        priority: filters.priority,
        q: filters.q,
        assignee_id: filters.assigneeId,
        sort_by: filters.sortBy,
        sort_order: filters.sortOrder,
      })}`,
    ),
  stats: () => apiRequest<TicketStats>("/api/v1/tickets/stats"),
  get: (id: number) => apiRequest<Ticket>(`/api/v1/tickets/${id}`),
  create: (input: CreateTicketInput) =>
    apiRequest<Ticket>("/api/v1/tickets", { method: "POST", body: input }),
  update: (id: number, input: UpdateTicketInput) =>
    apiRequest<Ticket>(`/api/v1/tickets/${id}`, { method: "PATCH", body: input }),
  comments: (id: number, page = 1, pageSize = 100) =>
    apiRequest<Page<Comment>>(
      `/api/v1/tickets/${id}/comments${queryString({ page, page_size: pageSize })}`,
    ),
  addComment: (id: number, body: string, isInternal: boolean) =>
    apiRequest<Comment>(`/api/v1/tickets/${id}/comments`, {
      method: "POST",
      body: { body, is_internal: isInternal },
    }),
};

export interface UserFilters {
  q?: string;
  role?: Role | "";
  isActive?: boolean;
}

export const usersApi = {
  list: (filters: UserFilters, page: number, pageSize: number) =>
    apiRequest<Page<User>>(
      `/api/v1/users${queryString({
        page,
        page_size: pageSize,
        q: filters.q,
        role: filters.role,
        is_active: filters.isActive,
      })}`,
    ),
  staff: () => apiRequest<UserBrief[]>("/api/v1/users/staff"),
  update: (id: number, input: { role?: Role; is_active?: boolean }) =>
    apiRequest<User>(`/api/v1/users/${id}`, { method: "PATCH", body: input }),
};

export interface AuditFilters {
  action?: string;
  entityType?: string;
  entityId?: string;
  actorId?: number;
}

export const auditApi = {
  list: (filters: AuditFilters, page: number, pageSize: number) =>
    apiRequest<Page<AuditLog>>(
      `/api/v1/audit-logs${queryString({
        page,
        page_size: pageSize,
        action: filters.action,
        entity_type: filters.entityType,
        entity_id: filters.entityId,
        actor_id: filters.actorId,
      })}`,
    ),
};
