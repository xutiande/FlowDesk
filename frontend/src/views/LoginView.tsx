import { useState, type FormEvent } from "react";

import { useAuth } from "../context/AuthContext";
import { errorMessage } from "../lib/format";
import { ArrowRightIcon, BrandMark, CheckIcon, ShieldIcon, TicketIcon } from "../components/Icons";
import { Spinner } from "../components/Feedback";

type Mode = "login" | "register";

const API_DOCS_URL = `${(import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "")}/docs`;

export function LoginView() {
  const { login, register } = useAuth();
  const [mode, setMode] = useState<Mode>("login");
  const [email, setEmail] = useState("admin@flowdesk.io");
  const [password, setPassword] = useState("Admin12345!");
  const [fullName, setFullName] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function switchMode(next: Mode) {
    setMode(next);
    setError(null);
    setPassword("");
    setConfirmPassword("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (mode === "register") {
      if (fullName.trim().length < 2) {
        setError("请输入至少 2 个字符的姓名");
        return;
      }
      if (password !== confirmPassword) {
        setError("两次输入的密码不一致");
        return;
      }
    }

    setSubmitting(true);
    try {
      if (mode === "login") {
        await login(email, password);
      } else {
        await register({ email, fullName, password });
      }
    } catch (submitError) {
      setError(errorMessage(submitError));
    } finally {
      setSubmitting(false);
    }
  }

  function fillDemoAccount() {
    setMode("login");
    setEmail("admin@flowdesk.io");
    setPassword("Admin12345!");
    setError(null);
  }

  return (
    <div className="auth-page">
      <section className="auth-showcase">
        <div className="auth-showcase__glow auth-showcase__glow--one" />
        <div className="auth-showcase__glow auth-showcase__glow--two" />

        <div className="auth-brand">
          <BrandMark size={38} />
          <span>FlowDesk</span>
        </div>

        <div className="auth-showcase__content">
          <span className="eyebrow">FastAPI · React · TypeScript</span>
          <h1>
            让每一张工单，
            <br />
            都有清晰的下一步。
          </h1>
          <p>
            从提单、指派到解决与审计，一个项目走通企业协作中最重要的那条链路。
          </p>
          <ul className="auth-features">
            <li>
              <span><TicketIcon size={16} /></span>
              工单状态机与乐观锁，拒绝静默覆盖
            </li>
            <li>
              <span><ShieldIcon size={16} /></span>
              角色 + 对象级权限，数据只给该看的人
            </li>
            <li>
              <span><CheckIcon size={16} /></span>
              审计与业务同事务，每次操作都有迹可循
            </li>
          </ul>
        </div>

        <div className="auth-ticket-preview" aria-hidden="true">
          <div className="auth-ticket-preview__top">
            <span className="badge badge--in_progress">处理中</span>
            <span className="priority priority--high"><span className="priority__dot" />高</span>
          </div>
          <strong>VPN 无法连接</strong>
          <p>办公网络切换后客户端持续超时，需要协助排查。</p>
          <div className="auth-ticket-preview__foot">
            <span className="avatar avatar--sm avatar--tone-2">李</span>
            <span>客服 · 李敏</span>
            <span className="auth-ticket-preview__time">10 分钟前</span>
          </div>
        </div>

        <p className="auth-showcase__foot">一个用于学习企业开发的最小完整闭环。</p>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="auth-tabs" role="tablist" aria-label="登录或注册">
            <button
              type="button"
              role="tab"
              aria-selected={mode === "login"}
              className={mode === "login" ? "auth-tabs__item auth-tabs__item--active" : "auth-tabs__item"}
              onClick={() => switchMode("login")}
            >
              登录
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === "register"}
              className={mode === "register" ? "auth-tabs__item auth-tabs__item--active" : "auth-tabs__item"}
              onClick={() => switchMode("register")}
            >
              注册
            </button>
          </div>

          <header className="auth-card__header">
            <h2>{mode === "login" ? "欢迎回来" : "创建账号"}</h2>
            <p>
              {mode === "login"
                ? "使用企业账号登录工单工作台。"
                : "新账号默认为提单人，管理员可在后台调整角色。"}
            </p>
          </header>

          <form className="auth-form" onSubmit={handleSubmit}>
            {mode === "register" ? (
              <label className="field">
                <span>姓名</span>
                <input
                  value={fullName}
                  onChange={(event) => setFullName(event.target.value)}
                  placeholder="例如：张明"
                  autoComplete="name"
                  minLength={2}
                  maxLength={100}
                  required
                />
              </label>
            ) : null}

            <label className="field">
              <span>邮箱</span>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="name@company.com"
                autoComplete="email"
                required
              />
            </label>

            <label className="field">
              <span>密码</span>
              <div className="password-field">
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder={mode === "register" ? "至少 10 位，含大小写与数字" : "输入密码"}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  minLength={mode === "register" ? 10 : 1}
                  maxLength={128}
                  required
                />
                <button
                  type="button"
                  className="password-field__toggle"
                  onClick={() => setShowPassword((current) => !current)}
                >
                  {showPassword ? "隐藏" : "显示"}
                </button>
              </div>
            </label>

            {mode === "register" ? (
              <label className="field">
                <span>确认密码</span>
                <input
                  type={showPassword ? "text" : "password"}
                  value={confirmPassword}
                  onChange={(event) => setConfirmPassword(event.target.value)}
                  placeholder="再次输入密码"
                  autoComplete="new-password"
                  minLength={10}
                  maxLength={128}
                  required
                />
              </label>
            ) : null}

            {error ? <div className="form-error" role="alert">{error}</div> : null}

            <button type="submit" className="button button--primary button--block" disabled={submitting}>
              {submitting ? (
                <Spinner label={mode === "login" ? "登录中…" : "创建中…"} />
              ) : (
                <>
                  {mode === "login" ? "进入工作台" : "注册并登录"}
                  <ArrowRightIcon size={17} />
                </>
              )}
            </button>
          </form>

          {mode === "login" ? (
            <button type="button" className="demo-account" onClick={fillDemoAccount}>
              <span>演示账号</span>
              <code>admin@flowdesk.io / Admin12345!</code>
            </button>
          ) : null}

          <footer className="auth-card__footer">
            后端 API 文档
            <a href={API_DOCS_URL} target="_blank" rel="noreferrer">
              /docs
            </a>
          </footer>
        </div>
      </section>
    </div>
  );
}
