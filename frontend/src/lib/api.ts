import type { ApiErrorPayload, TokenPair } from "../types";

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "");

const ACCESS_KEY = "flowdesk.access_token";
const REFRESH_KEY = "flowdesk.refresh_token";
const AUTH_EXPIRED_EVENT = "flowdesk:auth-expired";

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: unknown;
  readonly requestId: string | null;

  constructor(
    status: number,
    message: string,
    code = "http_error",
    details: unknown = null,
    requestId: string | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
    this.requestId = requestId;
  }
}

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_KEY);
}

export function getRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY);
}

export function saveTokens(tokens: TokenPair): void {
  localStorage.setItem(ACCESS_KEY, tokens.access_token);
  localStorage.setItem(REFRESH_KEY, tokens.refresh_token);
}

export function clearTokens(): void {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
}

export function onAuthExpired(listener: () => void): () => void {
  window.addEventListener(AUTH_EXPIRED_EVENT, listener);
  return () => window.removeEventListener(AUTH_EXPIRED_EVENT, listener);
}

function expireSession(): void {
  clearTokens();
  window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
}

function isErrorPayload(value: unknown): value is { error: ApiErrorPayload } {
  return (
    typeof value === "object" &&
    value !== null &&
    "error" in value &&
    typeof (value as { error?: unknown }).error === "object"
  );
}

async function toApiError(response: Response): Promise<ApiError> {
  let payload: unknown = null;
  try {
    payload = await response.json();
  } catch {
    // 非 JSON 错误（网关 HTML、空响应）不把原始内容暴露给 UI
  }
  if (isErrorPayload(payload)) {
    const error = payload.error;
    return new ApiError(
      response.status,
      error.message,
      error.code,
      error.details ?? null,
      error.request_id ?? response.headers.get("X-Request-ID"),
    );
  }
  return new ApiError(
    response.status,
    `请求失败（HTTP ${response.status}）`,
    "http_error",
    null,
    response.headers.get("X-Request-ID"),
  );
}

let refreshPromise: Promise<boolean> | null = null;

async function refreshAccessToken(): Promise<boolean> {
  if (refreshPromise) return refreshPromise;

  refreshPromise = (async () => {
    const refreshToken = getRefreshToken();
    if (!refreshToken) {
      expireSession();
      return false;
    }
    try {
      const response = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ refresh_token: refreshToken }),
      });
      if (!response.ok) {
        expireSession();
        return false;
      }
      const tokens = (await response.json()) as TokenPair;
      saveTokens(tokens);
      return true;
    } catch {
      expireSession();
      return false;
    } finally {
      refreshPromise = null;
    }
  })();

  return refreshPromise;
}

interface ApiOptions extends Omit<RequestInit, "body"> {
  body?: unknown;
  auth?: boolean;
  retryOn401?: boolean;
}

export async function apiRequest<T>(path: string, options: ApiOptions = {}): Promise<T> {
  const { body, auth = true, retryOn401 = true, headers: rawHeaders, ...init } = options;
  const headers = new Headers(rawHeaders);
  headers.set("Accept", "application/json");

  const accessToken = getAccessToken();
  if (auth && accessToken) {
    headers.set("Authorization", `Bearer ${accessToken}`);
  }

  let requestBody: BodyInit | undefined;
  if (body instanceof FormData || body instanceof URLSearchParams) {
    requestBody = body;
  } else if (body !== undefined) {
    headers.set("Content-Type", "application/json");
    requestBody = JSON.stringify(body);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers, body: requestBody });
  } catch {
    throw new ApiError(
      0,
      `无法连接后端（${API_BASE}），请确认 FastAPI 已启动且 CORS 允许当前来源`,
      "network_error",
    );
  }

  if (response.status === 401 && auth && retryOn401) {
    const refreshed = await refreshAccessToken();
    if (refreshed) {
      return apiRequest<T>(path, { ...options, retryOn401: false });
    }
  }

  if (!response.ok) {
    throw await toApiError(response);
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

/** OAuth2 password flow 要求 application/x-www-form-urlencoded。 */
export async function loginRequest(email: string, password: string): Promise<TokenPair> {
  const form = new URLSearchParams({ username: email, password });
  return apiRequest<TokenPair>("/api/v1/auth/token", {
    method: "POST",
    body: form,
    auth: false,
  });
}
