import { useCallback, useEffect, useState } from "react";

import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { usersApi } from "../lib/endpoints";
import { errorMessage, formatDateTime } from "../lib/format";
import { ROLE_LABELS, type Page, type Role, type User } from "../types";
import { Avatar, RoleBadge } from "../components/Badges";
import { EmptyState, InlineError, Spinner } from "../components/Feedback";
import { RefreshIcon, SearchIcon, UsersIcon } from "../components/Icons";
import { Pagination } from "../components/Pagination";

const PAGE_SIZE = 10;

export function UsersView() {
  const { user: currentUser } = useAuth();
  const { notify } = useToast();
  const [page, setPage] = useState(1);
  const [role, setRole] = useState<Role | "">("");
  const [activeFilter, setActiveFilter] = useState<"" | "true" | "false">("");
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [data, setData] = useState<Page<User> | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [savingId, setSavingId] = useState<number | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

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
    usersApi
      .list(
        {
          q: debouncedSearch,
          role,
          isActive: activeFilter === "" ? undefined : activeFilter === "true",
        },
        page,
        PAGE_SIZE,
      )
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
  }, [page, role, activeFilter, debouncedSearch, reloadKey]);

  const refresh = useCallback(() => setReloadKey((key) => key + 1), []);

  async function updateUser(target: User, payload: { role?: Role; is_active?: boolean }) {
    setSavingId(target.id);
    try {
      const updated = await usersApi.update(target.id, payload);
      setData((current) =>
        current
          ? { ...current, items: current.items.map((item) => (item.id === updated.id ? updated : item)) }
          : current,
      );
      notify("用户信息已更新");
    } catch (updateError) {
      notify(errorMessage(updateError), "error");
    } finally {
      setSavingId(null);
    }
  }

  return (
    <>
      <header className="page-head">
        <div>
          <span className="eyebrow">Access control</span>
          <h1>用户与权限</h1>
          <p>注册用户默认是提单人；将成员提升为客服后，即可处理工单。</p>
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
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="搜索姓名或邮箱…"
              aria-label="搜索用户"
            />
          </div>
          <div className="toolbar__filters">
            <select
              className="select"
              value={role}
              onChange={(event) => {
                setRole(event.target.value as Role | "");
                setPage(1);
              }}
              aria-label="按角色筛选"
            >
              <option value="">全部角色</option>
              {Object.entries(ROLE_LABELS).map(([value, label]) => (
                <option key={value} value={value}>{label}</option>
              ))}
            </select>
            <select
              className="select"
              value={activeFilter}
              onChange={(event) => {
                setActiveFilter(event.target.value as "" | "true" | "false");
                setPage(1);
              }}
              aria-label="按状态筛选"
            >
              <option value="">全部状态</option>
              <option value="true">已启用</option>
              <option value="false">已停用</option>
            </select>
          </div>
        </div>

        <div className="list-meta">
          <span>{loading && !data ? "正在加载…" : `共 ${data?.total ?? 0} 位成员`}</span>
          {debouncedSearch ? <span className="list-meta__filter">关键词：{debouncedSearch}</span> : null}
        </div>

        {error ? (
          <div className="state-box">
            <InlineError message={error} />
            <button type="button" className="button button--ghost" onClick={refresh}>重新加载</button>
          </div>
        ) : loading && !data ? (
          <div className="state-box"><Spinner label="加载用户…" /></div>
        ) : data && data.items.length === 0 ? (
          <EmptyState
            icon={<UsersIcon size={30} />}
            title="没有匹配的用户"
            description="调整搜索或筛选条件后再试。"
          />
        ) : (
          <>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>成员</th>
                    <th>角色</th>
                    <th>状态</th>
                    <th className="col-time">最后登录</th>
                    <th className="col-time">注册时间</th>
                    <th aria-label="操作" />
                  </tr>
                </thead>
                <tbody>
                  {data?.items.map((member) => {
                    const isSelf = member.id === currentUser?.id;
                    const saving = savingId === member.id;
                    return (
                      <tr key={member.id} className={saving ? "row--saving" : undefined}>
                        <td>
                          <div className="person person--stack">
                            <Avatar id={member.id} name={member.full_name} />
                            <div>
                              <strong>{member.full_name}{isSelf ? <span className="self-tag">你</span> : null}</strong>
                              <span>{member.email}</span>
                            </div>
                          </div>
                        </td>
                        <td>
                          <div className="role-cell">
                            <RoleBadge role={member.role} />
                            <select
                              className="select select--compact"
                              value={member.role}
                              disabled={isSelf || saving}
                              onChange={(event) => void updateUser(member, { role: event.target.value as Role })}
                              aria-label={`修改 ${member.full_name} 的角色`}
                            >
                              {Object.entries(ROLE_LABELS).map(([value, label]) => (
                                <option key={value} value={value}>{label}</option>
                              ))}
                            </select>
                          </div>
                        </td>
                        <td>
                          <label className="switch">
                            <input
                              type="checkbox"
                              checked={member.is_active}
                              disabled={isSelf || saving}
                              onChange={(event) => void updateUser(member, { is_active: event.target.checked })}
                              aria-label={`${member.is_active ? "停用" : "启用"} ${member.full_name}`}
                            />
                            <span className="switch__track"><span /></span>
                            <span className={member.is_active ? "status-text status-text--on" : "status-text"}>
                              {member.is_active ? "启用" : "停用"}
                            </span>
                          </label>
                        </td>
                        <td className="muted nowrap col-time">{formatDateTime(member.last_login_at)}</td>
                        <td className="muted nowrap col-time">{formatDateTime(member.created_at)}</td>
                        <td>{saving ? <Spinner /> : null}</td>
                      </tr>
                    );
                  })}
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

      <p className="page-note">
        为防止误操作，管理员不能修改自己的角色或停用自己；系统至少保留一名启用状态的管理员。
      </p>
    </>
  );
}
