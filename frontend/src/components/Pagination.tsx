import { ChevronLeftIcon, ChevronRightIcon } from "./Icons";

export function Pagination({
  page,
  pages,
  total,
  pageSize,
  onChange,
}: {
  page: number;
  pages: number;
  total: number;
  pageSize: number;
  onChange: (page: number) => void;
}) {
  if (total === 0) return null;
  const from = (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, total);

  return (
    <div className="pagination">
      <span className="pagination__summary">
        第 {from}–{to} 条，共 {total} 条
      </span>
      <div className="pagination__controls">
        <button
          type="button"
          className="icon-button"
          onClick={() => onChange(page - 1)}
          disabled={page <= 1}
          aria-label="上一页"
        >
          <ChevronLeftIcon size={17} />
        </button>
        <span className="pagination__page">
          {page} / {Math.max(pages, 1)}
        </span>
        <button
          type="button"
          className="icon-button"
          onClick={() => onChange(page + 1)}
          disabled={page >= pages}
          aria-label="下一页"
        >
          <ChevronRightIcon size={17} />
        </button>
      </div>
    </div>
  );
}
