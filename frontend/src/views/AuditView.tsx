import { useCallback, useEffect, useState } from "react";

import { useToast } from "../context/ToastContext";
import { auditApi } from "../lib/endpoints";
import { errorMessage, formatDateTime } from "../lib/format";
import type { AuditLog, Page } from "../types";
import { EmptyState, InlineError, Spinner } from "../components/Feedback";
import { AuditIcon, RefreshIcon, SearchIcon } from "../components/Icons";
import { Pagination } from "../components/Pagination";

const PAGE_SIZE = 15;

const ACTION_LABELS: Record<string, string> = {
  "user.registered": "用户注册",
  "user.updated": "用户变更",
  "auth.login": "登录",
  "auth.token_refreshed": "刷新令牌",
  "auth.password_changed": "修改密码",
  "ticket.created": "创建工单",
  "ticket.updated": "更新工单",
  "comment.created": "新增评论",
};

export function AuditView() {
  const { notify } = useToast();
  const [page, setPage] = useState(1);
  const [action, setAction] = useState("");
  const [entityType, setEntityType] = useState("");
  const [debouncedAction, setDebouncedAction] = useState("");
  const [data, setData] = useState<Page<AuditLog> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedAction(action.trim());
      setPage(1);
    }, 350);
    return () => window.clearTimeout(timer);
  }, [action]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    auditApi
      .list({ action: debouncedAction, entityType }, page, PAGE_SIZE)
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
  }, [page, debouncedAction, entityType, reloadKey]);

  const refresh = useCallback(() => setReloadKey((key) => key + 1), []);

  async function copyRequestId(requestId: string) {
    try {
      await navigator.clipboard.writeText(requestId);
      notify("Request ID 已复制");
    } catch {
      notify("复制失败，请手动选择文本", "error");
    }
  }

  return (
    <>
      <header className="page-head">
        <div>
          <span className="eyebrow">Traceability</span>
          <h1>审计日志</h1>
          <p>谁在什么时候、通过哪个请求，对哪条数据做了什么。</p>
        </div>
        <button type="button" className="button button--ghost" onClick={refresh}>
          <RefreshIcon size={16} />
          刷新
        </button>
      </header>

      <section className="panel">
        <div className="toolbar">
          <div className="search-field">
            <SearchIcon size={17} />
            <input
              value={action}
              onChange={(event) => setAction(event.target.value)}
              placeholder="按 action 精确筛选，如 ticket.created"
              aria-label="按操作筛选审计日志"
            />
          </div>
          <div className="toolbar__filters">
            <select
              className="select"
              value={entityType}
              onChange={(event) => {
                setEntityType(event.target.value);
                setPage(1);
              }}
              aria-label="按实体类型筛选"
            >
              <option value="">全部实体</option>
              <option value="ticket">工单</option>
              <option value="comment">评论</option>
              <option value="user">用户</option>
            </select>
          </div>
        </div>

        <div className="list-meta">
          <span>{loading && !data ? "正在加载…" : `共 ${data?.total ?? 0} 条记录`}</span>
          <span className="list-meta__filter">审计日志只读，不可修改或删除</span>
        </div>

        {error ? (
          <div className="state-box">
            <InlineError message={error} />
            <button type="button" className="button button--ghost" onClick={refresh}>重新加载</button>
          </div>
        ) : loading && !data ? (
          <div className="state-box"><Spinner label="加载审计日志…" /></div>
        ) : data && data.items.length === 0 ? (
          <EmptyState
            icon={<AuditIcon size={30} />}
            title="没有匹配的记录"
            description="换一个 action 或实体类型再试。"
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table audit-table">
                <thead>
                  <tr>
                    <th>时间</th>
                    <th>操作</th>
                    <th>对象</th>
                    <th className="col-actor">操作者</th>
                    <th className="col-request">Request ID</th>
                    <th>详情</th>
                  </tr>
                </thead>
                <tbody>
                  {data?.items.map((entry) => (
                    <tr key={entry.id}>
                      <td className="muted nowrap">{formatDateTime(entry.created_at)}</td>
                      <td>
                        <div className="action-cell">
                          <strong>{ACTION_LABELS[entry.action] ?? entry.action}</strong>
                          <code>{entry.action}</code>
                        </div>
                      </td>
                      <td>
                        <span className="entity-cell">
                          {entry.entity_type} <strong>#{entry.entity_id}</strong>
                        </span>
                      </td>
                      <td className="muted col-actor">{entry.actor_id ? `用户 #${entry.actor_id}` : "系统"}</td>
                      <td className="col-request">
                        {entry.request_id ? (
                          <button
                            type="button"
                            className="request-id"
                            title={`${entry.request_id}（点击复制）`}
                            onClick={() => void copyRequestId(entry.request_id ?? "")}
                          >
                            {entry.request_id.slice(0, 10)}…
                          </button>
                        ) : (
                          <span className="muted">—</span>
                        )}
                      </td>
                      <td>
                        {entry.details ? (
                          <details className="audit-details">
                            <summary>查看</summary>
                            <pre>{JSON.stringify(entry.details, null, 2)}</pre>
                          </details>
                        ) : (
                          <span className="muted">—</span>
                        )}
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
    </>
  );
}
