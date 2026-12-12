interface PaginationProps {
  page: number;
  pageSize: number;
  currentCount: number;
  onPageChange: (page: number) => void;
}

export function Pagination({
  page,
  pageSize,
  currentCount,
  onPageChange,
}: PaginationProps) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-zinc-200 bg-zinc-50/50 px-4 py-3 text-xs text-zinc-600">
      <span>
        Page <strong className="text-zinc-900">{page + 1}</strong> &middot; {currentCount}{" "}
        {currentCount === 1 ? "record" : "records"} shown
      </span>
      <div className="flex items-center gap-2">
        <button
          type="button"
          disabled={page === 0}
          onClick={() => onPageChange(Math.max(0, page - 1))}
          className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 font-semibold text-zinc-700 transition hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Previous
        </button>
        <button
          type="button"
          disabled={currentCount < pageSize}
          onClick={() => onPageChange(page + 1)}
          className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 font-semibold text-zinc-700 transition hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-40"
        >
          Next
        </button>
      </div>
    </div>
  );
}
