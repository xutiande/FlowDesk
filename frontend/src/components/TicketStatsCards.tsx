import type { TicketStats } from "../types";
import { InfoIcon, InboxIcon, RefreshIcon, TicketIcon, UserIcon } from "./Icons";

interface TicketStatsCardsProps {
  stats: TicketStats | null;
  loading: boolean;
  error: string | null;
  isStaff: boolean;
  onRetry: () => void;
}

export function TicketStatsCards({
  stats,
  loading,
  error,
  isStaff,
  onRetry,
}: TicketStatsCardsProps) {
  if (error && !stats) {
    return (
      <div className="stats-unavailable" role="status">
        <span className="stats-unavailable__icon">
          <InfoIcon size={18} />
        </span>
        <div>
          <strong>统计暂时不可用</strong>
          <span>工单列表不受影响，后端实现统计接口后会自动展示。</span>
        </div>
        <button type="button" className="button button--ghost" onClick={onRetry}>
          重新加载
        </button>
      </div>
    );
  }

  const total = stats?.total ?? 0;
  const open = stats?.by_status?.open ?? 0;
  const inProgress = stats?.by_status?.in_progress ?? 0;
  const unassigned = stats?.unassigned ?? 0;
  const urgent = stats?.by_priority?.urgent ?? 0;
  const assignedToMe = stats?.assigned_to_me ?? 0;
  const openPercent = total > 0 ? Math.round((open / total) * 100) : 0;

  return (
    <section className="stats-grid" aria-label="工单统计">
      <article className="stat-card stat-card--blue">
        <div className="stat-card__top">
          <span>{isStaff ? "全部工单" : "我的工单"}</span>
          <span className="stat-card__icon"><TicketIcon size={18} /></span>
        </div>
        {loading && !stats ? (
          <span className="stat-card__skeleton" />
        ) : (
          <strong className="stat-card__value">{total}</strong>
        )}
        <p className="stat-card__hint">紧急 <b>{urgent}</b> 张</p>
      </article>

      <article className="stat-card stat-card--amber">
        <div className="stat-card__top">
          <span>待处理</span>
          <span className="stat-card__icon"><InboxIcon size={18} /></span>
        </div>
        {loading && !stats ? (
          <span className="stat-card__skeleton" />
        ) : (
          <strong className="stat-card__value">{open}</strong>
        )}
        <p className="stat-card__hint">占当前范围 <b>{openPercent}%</b></p>
      </article>

      <article className="stat-card stat-card--green">
        <div className="stat-card__top">
          <span>处理中</span>
          <span className="stat-card__icon"><RefreshIcon size={18} /></span>
        </div>
        {loading && !stats ? (
          <span className="stat-card__skeleton" />
        ) : (
          <strong className="stat-card__value">{inProgress}</strong>
        )}
        <p className="stat-card__hint">指派给我 <b>{assignedToMe}</b> 张</p>
      </article>

      <article className="stat-card stat-card--slate">
        <div className="stat-card__top">
          <span>未指派</span>
          <span className="stat-card__icon"><UserIcon size={18} /></span>
        </div>
        {loading && !stats ? (
          <span className="stat-card__skeleton" />
        ) : (
          <strong className="stat-card__value">{unassigned}</strong>
        )}
        <p className="stat-card__hint">待处理 / 处理中</p>
      </article>
    </section>
  );
}
