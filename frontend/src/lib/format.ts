const dateTimeFormatter = new Intl.DateTimeFormat("zh-CN", {
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

const dateFormatter = new Intl.DateTimeFormat("zh-CN", {
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
  hour12: false,
});

/** SQLite 可能返回不带时区的 UTC 字符串，浏览器会误当成本地时间。 */
function parseApiDate(value: string): Date {
  const hasTimezone = /(?:Z|[+-]\d{2}:\d{2})$/i.test(value);
  return new Date(hasTimezone ? value : `${value}Z`);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = parseApiDate(value);
  return Number.isNaN(date.getTime()) ? "—" : dateTimeFormatter.format(date);
}

export function formatCompactDate(value: string | null | undefined): string {
  if (!value) return "—";
  const date = parseApiDate(value);
  return Number.isNaN(date.getTime()) ? "—" : dateFormatter.format(date);
}

export function initials(name: string): string {
  const trimmed = name.trim();
  if (!trimmed) return "?";
  return [...trimmed].slice(0, 2).join("").toUpperCase();
}

export function classNames(...values: Array<string | false | null | undefined>): string {
  return values.filter(Boolean).join(" ");
}

export function errorMessage(error: unknown): string {
  if (error instanceof Error) return error.message;
  return "操作失败，请稍后重试";
}
