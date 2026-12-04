import { useCallback, useEffect, useState, type FormEvent } from "react";

import { ApiError } from "../lib/api";
import { ticketsApi, usersApi } from "../lib/endpoints";
import { errorMessage, formatDateTime } from "../lib/format";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import {
  ALLOWED_TRANSITIONS,
  PRIORITY_LABELS,
  STAFF_ROLES,
  STATUS_LABELS,
  type Comment,
  type Page,
  type Ticket,
  type TicketStatus,
  type UserBrief,
} from "../types";
import { Avatar, PriorityBadge, StatusBadge } from "../components/Badges";
import { EmptyState, InlineError, LoadingBlock, Spinner } from "../components/Feedback";
import {
  ArrowLeftIcon,
  CalendarIcon,
  CheckIcon,
  LockIcon,
  MessageIcon,
  SendIcon,
  TagIcon,
  UserIcon,
} from "../components/Icons";

export function TicketDetailView({ ticketId, onBack }: { ticketId: number; onBack: () => void }) {
  const { user } = useAuth();
  const { notify } = useToast();
  const [ticket, setTicket] = useState<Ticket | null>(null);
  const [comments, setComments] = useState<Page<Comment> | null>(null);
  const [staff, setStaff] = useState<UserBrief[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  const [nextStatus, setNextStatus] = useState<TicketStatus>("open");
  const [nextAssignee, setNextAssignee] = useState("");
  const [actionLoading, setActionLoading] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);

  const [commentText, setCommentText] = useState("");
  const [internal, setInternal] = useState(false);
  const [commentLoading, setCommentLoading] = useState(false);
  const [commentError, setCommentError] = useState<string | null>(null);

  const isStaff = user ? STAFF_ROLES.includes(user.role) : false;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    const staffRequest = isStaff ? usersApi.staff().catch(() => [] as UserBrief[]) : Promise.resolve([] as UserBrief[]);
    Promise.all([ticketsApi.get(ticketId), ticketsApi.comments(ticketId, 1, 100), staffRequest])
      .then(([ticketData, commentData, staffData]) => {
        if (!active) return;
        setTicket(ticketData);
        setComments(commentData);
        setStaff(staffData);
        setNextStatus(ticketData.status);
        setNextAssignee(ticketData.assignee ? String(ticketData.assignee.id) : "");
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
  }, [ticketId, isStaff, reloadKey]);

  const reload = useCallback(() => setReloadKey((key) => key + 1), []);

  async function runAction(
    payload: Parameters<typeof ticketsApi.update>[1],
    successMessage: string,
  ) {
    if (!ticket) return;
    setActionLoading(true);
    setActionError(null);
    try {
      const updated = await ticketsApi.update(ticket.id, { ...payload, version: ticket.version });
      setTicket(updated);
      setNextStatus(updated.status);
      setNextAssignee(updated.assignee ? String(updated.assignee.id) : "");
      notify(successMessage);
    } catch (updateError) {
      setActionError(errorMessage(updateError));
      if (updateError instanceof ApiError && updateError.status === 409) {
        reload();
      }
    } finally {
      setActionLoading(false);
    }
  }

  async function handleStatusUpdate() {
    if (!ticket || nextStatus === ticket.status) return;
    await runAction({ status: nextStatus }, `状态已更新为「${STATUS_LABELS[nextStatus]}」`);
  }

  async function handleAssign(assigneeId: number | null) {
    if (!ticket) return;
    if ((ticket.assignee?.id ?? null) === assigneeId) return;
    await runAction({ assignee_id: assigneeId }, assigneeId ? "工单已指派" : "已取消指派");
  }

  async function handleCancel() {
    if (!ticket) return;
    await runAction({ status: "cancelled" }, "工单已取消");
  }

  async function handleAddComment(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const body = commentText.trim();
    if (!body || !ticket) return;
    setCommentLoading(true);
    setCommentError(null);
    try {
      const created = await ticketsApi.addComment(ticket.id, body, internal && isStaff);
      setComments((current) =>
        current
          ? { ...current, items: [...current.items, created], total: current.total + 1 }
          : current,
      );
      setCommentText("");
      setInternal(false);
      notify(created.is_internal ? "内部备注已添加" : "评论已发布");
    } catch (submitError) {
      setCommentError(errorMessage(submitError));
    } finally {
      setCommentLoading(false);
    }
  }

  if (loading) {
    return <LoadingBlock label="加载工单详情…" />;
  }

  if (error || !ticket) {
    return (
      <div className="state-box">
        <InlineError message={error ?? "工单不存在"} />
        <button type="button" className="button button--ghost" onClick={onBack}>返回工单列表</button>
      </div>
    );
  }

  const transitions = ALLOWED_TRANSITIONS[ticket.status];
  const canRequesterCancel = !isStaff && ticket.requester.id === user?.id && ticket.status === "open";
  const statusOptions = [ticket.status, ...transitions.filter((status) => status !== ticket.status)];

  return (
    <div className="detail-page">
      <button type="button" className="back-link" onClick={onBack}>
        <ArrowLeftIcon size={16} />
        返回工单列表
      </button>

      <header className="detail-head">
        <div>
          <div className="detail-head__meta">
            <span className="ticket-number">#{ticket.id}</span>
            <StatusBadge status={ticket.status} />
            <PriorityBadge priority={ticket.priority} />
          </div>
          <h1>{ticket.title}</h1>
          <p>
            {ticket.requester.full_name} 提交于 {formatDateTime(ticket.created_at)}
          </p>
        </div>
      </header>

      <div className="detail-grid">
        <div className="detail-main">
          <section className="panel panel--padded">
            <div className="section-heading">
              <h2>问题描述</h2>
              <span className={ticket.status === "closed" ? "lock-note" : "muted"}>
                {ticket.status === "closed" ? <><LockIcon size={14} />已关闭，只读</> : "工单内容"}
              </span>
            </div>
            <p className="description-text">{ticket.description}</p>
          </section>

          <section className="panel panel--padded">
            <div className="section-heading">
              <h2>
                讨论
                <span className="count-pill">{comments?.total ?? 0}</span>
              </h2>
              {isStaff ? <span className="muted">包含内部备注</span> : null}
            </div>

            {comments && comments.items.length > 0 ? (
              <div className="comment-list">
                {comments.items.map((comment) => (
                  <article
                    key={comment.id}
                    className={comment.is_internal ? "comment comment--internal" : "comment"}
                  >
                    <Avatar id={comment.author.id} name={comment.author.full_name} size="sm" />
                    <div className="comment__body">
                      <div className="comment__head">
                        <strong>{comment.author.full_name}</strong>
                        {comment.is_internal ? (
                          <span className="internal-badge"><LockIcon size={12} />内部备注</span>
                        ) : null}
                        <time>{formatDateTime(comment.created_at)}</time>
                      </div>
                      <p>{comment.body}</p>
                    </div>
                  </article>
                ))}
              </div>
            ) : (
              <EmptyState
                icon={<MessageIcon size={26} />}
                title="还没有讨论"
                description="补充排查信息，或给提单人一个明确的进展。"
              />
            )}

            {ticket.status === "closed" ? (
              <div className="closed-note">工单已关闭，不能再添加评论。</div>
            ) : (
              <form className="comment-form" onSubmit={handleAddComment}>
                <textarea
                  value={commentText}
                  onChange={(event) => setCommentText(event.target.value)}
                  placeholder={isStaff ? "回复提单人，或记录一条内部排查备注…" : "补充信息或回复处理人…"}
                  rows={4}
                  maxLength={5000}
                  required
                />
                <div className="comment-form__actions">
                  {isStaff ? (
                    <label className="switch">
                      <input
                        type="checkbox"
                        checked={internal}
                        onChange={(event) => setInternal(event.target.checked)}
                      />
                      <span className="switch__track"><span /></span>
                      内部备注
                    </label>
                  ) : <span />}
                  <button type="submit" className="button button--primary" disabled={commentLoading || !commentText.trim()}>
                    {commentLoading ? <Spinner label="发送中…" /> : <><SendIcon size={16} />发送</>}
                  </button>
                </div>
                {commentError ? <InlineError message={commentError} /> : null}
              </form>
            )}
          </section>
        </div>

        <aside className="detail-side">
          <section className="panel panel--padded">
            <h2 className="side-title">工单信息</h2>
            <dl className="meta-list">
              <div>
                <dt><UserIcon size={15} />提单人</dt>
                <dd className="person">
                  <Avatar id={ticket.requester.id} name={ticket.requester.full_name} size="sm" />
                  {ticket.requester.full_name}
                </dd>
              </div>
              <div>
                <dt><UserIcon size={15} />处理人</dt>
                <dd>
                  {ticket.assignee ? (
                    <span className="person">
                      <Avatar id={ticket.assignee.id} name={ticket.assignee.full_name} size="sm" />
                      {ticket.assignee.full_name}
                    </span>
                  ) : (
                    <span className="muted">未指派</span>
                  )}
                </dd>
              </div>
              <div>
                <dt><TagIcon size={15} />优先级</dt>
                <dd>{PRIORITY_LABELS[ticket.priority]}</dd>
              </div>
              <div>
                <dt><CalendarIcon size={15} />创建时间</dt>
                <dd>{formatDateTime(ticket.created_at)}</dd>
              </div>
              <div>
                <dt><CalendarIcon size={15} />更新时间</dt>
                <dd>{formatDateTime(ticket.updated_at)}</dd>
              </div>
              {ticket.closed_at ? (
                <div>
                  <dt><CheckIcon size={15} />关闭时间</dt>
                  <dd>{formatDateTime(ticket.closed_at)}</dd>
                </div>
              ) : null}
              <div>
                <dt><LockIcon size={15} />版本</dt>
                <dd>v{ticket.version}</dd>
              </div>
            </dl>
          </section>

          {isStaff ? (
            <section className="panel panel--padded action-panel">
              <h2 className="side-title">处理动作</h2>

              <label className="field">
                <span>状态流转</span>
                <select
                  className="select select--block"
                  value={nextStatus}
                  onChange={(event) => setNextStatus(event.target.value as TicketStatus)}
                  disabled={transitions.length === 0 || actionLoading}
                >
                  {statusOptions.map((status) => (
                    <option key={status} value={status}>{STATUS_LABELS[status]}</option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                className="button button--primary button--block"
                onClick={handleStatusUpdate}
                disabled={actionLoading || nextStatus === ticket.status}
              >
                {actionLoading ? <Spinner label="提交中…" /> : "更新状态"}
              </button>

              <div className="action-divider" />

              <label className="field">
                <span>指派处理人</span>
                <select
                  className="select select--block"
                  value={nextAssignee}
                  onChange={(event) => setNextAssignee(event.target.value)}
                  disabled={actionLoading}
                >
                  <option value="">未指派</option>
                  {staff.map((member) => (
                    <option key={member.id} value={member.id}>{member.full_name}</option>
                  ))}
                </select>
              </label>
              <div className="button-row">
                <button
                  type="button"
                  className="button button--ghost"
                  disabled={
                    actionLoading ||
                    nextAssignee === (ticket.assignee ? String(ticket.assignee.id) : "")
                  }
                  onClick={() => handleAssign(nextAssignee ? Number(nextAssignee) : null)}
                >
                  保存指派
                </button>
                <button
                  type="button"
                  className="button button--ghost"
                  disabled={actionLoading || ticket.assignee?.id === user?.id}
                  onClick={() => user && handleAssign(user.id)}
                >
                  指派给我
                </button>
              </div>

              {actionError ? <InlineError message={actionError} /> : null}
              <p className="form-hint">所有修改都会携带版本号，冲突时自动提示刷新。</p>
            </section>
          ) : canRequesterCancel ? (
            <section className="panel panel--padded action-panel">
              <h2 className="side-title">你的操作</h2>
              <p className="muted">工单尚未开始处理，你可以取消它。</p>
              <button
                type="button"
                className="button button--danger button--block"
                onClick={handleCancel}
                disabled={actionLoading}
              >
                {actionLoading ? <Spinner label="提交中…" /> : "取消工单"}
              </button>
              {actionError ? <InlineError message={actionError} /> : null}
            </section>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
