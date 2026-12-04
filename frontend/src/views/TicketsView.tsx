import { useCallback, useEffect, useState, type FormEvent } from "react";

import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { ticketsApi } from "../lib/endpoints";
import { classNames, errorMessage, formatCompactDate } from "../lib/format";
import {
  PRIORITY_LABELS,
  STAFF_ROLES,
  STATUS_LABELS,
  type CreateTicketInput,
  type Page,
  type TicketPriority,
  type TicketStats,
  type TicketStatus,
  type TicketSummary,
} from "../types";
import { Avatar, PriorityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, InlineError, Spinner } from "../components/Feedback";
import {
  ArrowRightIcon,
  InboxIcon,
  PlusIcon,
  RefreshIcon,
  SearchIcon,
  TicketIcon,
} from "../components/Icons";
import { Modal } from "../components/Modal";
import { Pagination } from "../components/Pagination";
import { TicketStatsCards } from "../components/TicketStatsCards";

const PAGE_SIZE = 10;

export function TicketsView({ onOpenTicket }: { onOpenTicket: (ticketId: number) => void }) {
  const { user } = useAuth();
  const [page, setPage] = useState(1);
  const [status, setStatus] = useState<TicketStatus | "">("");
  const [priority, setPriority] = useState<TicketPriority | "">("");
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [data, setData] = useState<Page<TicketSummary> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [createOpen, setCreateOpen] = useState(false);
  const [stats, setStats] = useState<TicketStats | null>(null);
  const [statsLoading, setStatsLoading] = useState(true);
  const [statsError, setStatsError] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedSearch(search.trim());
      setPage(1);
    }, 350);
    return () => window.clearTimeout(timer);
  }, [search]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    ticketsApi
      .list({ status, priority, q: debouncedSearch, sortBy: "updated_at", sortOrder: "desc" }, page, PAGE_SIZE)
      .then((result) => {
        if (active) setData(result);
      })
      .catch((loadError: unknown) => {
        if (active) setError(errorMessage(loadError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [page, status, priority, debouncedSearch, reloadKey]);

  useEffect(() => {
    let active = true;
    setStatsLoading(true);
    setStatsError(null);
    ticketsApi
      .stats()
      .then((result) => {
        if (active) setStats(result);
      })
      .catch((loadError: unknown) => {
        if (active) setStatsError(errorMessage(loadError));
      })
      .finally(() => {
        if (active) setStatsLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadKey]);

  const refresh = useCallback(() => setReloadKey((key) => key + 1), []);

  function changeStatus(next: TicketStatus | "") {
    setStatus(next);
    setPage(1);
  }

  function changePriority(next: TicketPriority | "") {
    setPriority(next);
    setPage(1);
  }

  return (
    <>
      <header className="page-head">
        <div>
          <span className="eyebrow">Service workspace</span>
          <h1>工单工作台</h1>
          <p>
            {user?.role === "requester"
              ? "查看你提交的工单，跟踪处理进度。"
              : "处理、指派并跟进团队的每一张工单。"}
          </p>
        </div>
        <button type="button" className="button button--primary" onClick={() => setCreateOpen(true)}>
          <PlusIcon size={17} />
          新建工单
        </button>
      </header>

      <TicketStatsCards
        stats={stats}
        loading={statsLoading}
        error={statsError}
        isStaff={user ? STAFF_ROLES.includes(user.role) : false}
        onRetry={refresh}
      />

      <section className="panel">
        <div className="toolbar">
          <div className="search-field">
            <SearchIcon size={17} />
            <input
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="搜索标题或描述…"
              aria-label="搜索工单"
            />
            {search ? (
              <button type="button" className="search-field__clear" onClick={() => setSearch("")}>
                清空
              </button>
            ) : null}
          </div>

          <div className="toolbar__filters">
            <select
              className="select"
              value={status}
              onChange={(event) => changeStatus(event.target.value as TicketStatus | "")}
              aria-label="按状态筛选"
            >
              <option value="">全部状态</option>
              {Object.entries(STATUS_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            <select
              className="select"
              value={priority}
              onChange={(event) => changePriority(event.target.value as TicketPriority | "")}
              aria-label="按优先级筛选"
            >
              <option value="">全部优先级</option>
              {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            <button type="button" className="icon-button" onClick={refresh} title="刷新" aria-label="刷新列表">
              <RefreshIcon size={17} />
            </button>
          </div>
        </div>

        <div className="list-meta">
          <span>
            {loading && !data ? "正在加载…" : `共 ${data?.total ?? 0} 张工单`}
          </span>
          {debouncedSearch ? <span className="list-meta__filter">关键词：{debouncedSearch}</span> : null}
        </div>

        {error ? (
          <div className="state-box">
            <InlineError message={error} />
            <button type="button" className="button button--ghost" onClick={refresh}>重新加载</button>
          </div>
        ) : loading && !data ? (
          <div className="state-box"><Spinner label="加载工单…" /></div>
        ) : data && data.items.length === 0 ? (
          <EmptyState
            icon={<InboxIcon size={30} />}
            title={search || status || priority ? "没有匹配的工单" : "暂时还没有工单"}
            description={
              search || status || priority
                ? "调整筛选条件，或者创建一个新工单。"
                : "提交第一张工单，开始你的处理流程。"
            }
            action={
              <button type="button" className="button button--primary" onClick={() => setCreateOpen(true)}>
                <PlusIcon size={16} />
                新建工单
              </button>
            }
          />
        ) : (
          <>
            <div className={classNames("table-wrap", loading && "table-wrap--loading")}>
              <table className="data-table ticket-table">
                <thead>
                  <tr>
                    <th>工单</th>
                    <th>状态</th>
                    <th className="col-priority">优先级</th>
                    <th className="col-assignee">处理人</th>
                    <th className="col-updated">更新时间</th>
                    <th className="col-arrow" aria-label="操作" />
                  </tr>
                </thead>
                <tbody>
                  {data?.items.map((ticket) => (
                    <tr
                      key={ticket.id}
                      tabIndex={0}
                      onClick={() => onOpenTicket(ticket.id)}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault();
                          onOpenTicket(ticket.id);
                        }
                      }}
                    >
                      <td>
                        <div className="ticket-cell">
                          <span className="ticket-cell__id">#{ticket.id}</span>
                          <div>
                            <strong>{ticket.title}</strong>
                            <span>
                              {ticket.requester.full_name} 提交
                            </span>
                          </div>
                        </div>
                      </td>
                      <td><StatusBadge status={ticket.status} /></td>
                      <td className="col-priority"><PriorityBadge priority={ticket.priority} /></td>
                      <td className="col-assignee">
                        {ticket.assignee ? (
                          <span className="person">
                            <Avatar id={ticket.assignee.id} name={ticket.assignee.full_name} size="sm" />
                            {ticket.assignee.full_name}
                          </span>
                        ) : (
                          <span className="muted">未指派</span>
                        )}
                      </td>
                      <td className="muted nowrap col-updated">{formatCompactDate(ticket.updated_at)}</td>
                      <td className="col-arrow">
                        <span className="row-arrow"><ArrowRightIcon size={16} /></span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {data ? (
              <Pagination
                page={data.page}
                pages={data.pages}
                total={data.total}
                pageSize={data.page_size}
                onChange={setPage}
              />
            ) : null}
          </>
        )}
      </section>

      {createOpen ? (
        <CreateTicketModal
          onClose={() => setCreateOpen(false)}
          onCreated={(ticketId) => {
            setCreateOpen(false);
            setPage(1);
            refresh();
            onOpenTicket(ticketId);
          }}
        />
      ) : null}
    </>
  );
}

function CreateTicketModal({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (ticketId: number) => void;
}) {
  const { notify } = useToast();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [priority, setPriority] = useState<TicketPriority>("medium");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSubmitting(true);
    setError(null);
    const payload: CreateTicketInput = {
      title: title.trim(),
      description: description.trim(),
      priority,
    };
    try {
      const ticket = await ticketsApi.create(payload);
      notify(`工单 #${ticket.id} 已创建`);
      onCreated(ticket.id);
    } catch (submitError) {
      setError(errorMessage(submitError));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Modal
      title="新建工单"
      description="描述清楚问题现象和影响范围，能显著缩短处理时间。"
      onClose={onClose}
    >
      <form className="stack-form" onSubmit={handleSubmit}>
        <label className="field">
          <span>标题</span>
          <input
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            placeholder="例如：VPN 无法连接"
            minLength={5}
            maxLength={200}
            required
            autoFocus
          />
          <small>5–200 个字符</small>
        </label>

        <label className="field">
          <span>问题描述</span>
          <textarea
            value={description}
            onChange={(event) => setDescription(event.target.value)}
            placeholder="发生了什么？影响谁？已经尝试过哪些方法？"
            rows={7}
            minLength={10}
            maxLength={10000}
            required
          />
          <small>{description.length} / 10000</small>
        </label>

        <label className="field">
          <span>优先级</span>
          <select
            className="select select--block"
            value={priority}
            onChange={(event) => setPriority(event.target.value as TicketPriority)}
          >
            {Object.entries(PRIORITY_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </label>

        {error ? <InlineError message={error} /> : null}

        <div className="modal-actions">
          <button type="button" className="button button--ghost" onClick={onClose} disabled={submitting}>
            取消
          </button>
          <button type="submit" className="button button--primary" disabled={submitting}>
            {submitting ? <Spinner label="创建中…" /> : <><TicketIcon size={16} />创建工单</>}
          </button>
        </div>
      </form>
    </Modal>
  );
}
