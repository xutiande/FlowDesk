import {
  PRIORITY_LABELS,
  ROLE_LABELS,
  STATUS_LABELS,
  type Role,
  type TicketPriority,
  type TicketStatus,
} from "../types";
import { classNames, initials } from "../lib/format";

export function StatusBadge({ status }: { status: TicketStatus }) {
  return <span className={classNames("badge", `badge--${status}`)}>{STATUS_LABELS[status]}</span>;
}

export function PriorityBadge({ priority }: { priority: TicketPriority }) {
  return (
    <span className={classNames("priority", `priority--${priority}`)}>
      <span className="priority__dot" />
      {PRIORITY_LABELS[priority]}
    </span>
  );
}

export function RoleBadge({ role }: { role: Role }) {
  return <span className={classNames("role-badge", `role-badge--${role}`)}>{ROLE_LABELS[role]}</span>;
}

export function Avatar({ id, name, size = "md" }: { id: number; name: string; size?: "sm" | "md" | "lg" }) {
  return (
    <span className={classNames("avatar", `avatar--${size}`, `avatar--tone-${id % 5}`)} aria-hidden="true">
      {initials(name)}
    </span>
  );
}
