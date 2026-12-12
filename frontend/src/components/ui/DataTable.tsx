import type { ReactNode } from "react";

export interface DataTableColumn<T> {
  key: string;
  header: string;
  className?: string;
  render: (row: T) => ReactNode;
}

interface DataTableProps<T> {
  rows: T[];
  columns: DataTableColumn<T>[];
  getRowKey: (row: T) => string;
  renderMobileCard?: (row: T) => ReactNode;
  emptyState?: ReactNode;
}

export function DataTable<T>({
  rows,
  columns,
  getRowKey,
  renderMobileCard,
  emptyState,
}: DataTableProps<T>) {
  if (rows.length === 0 && emptyState) {
    return <>{emptyState}</>;
  }

  return (
    <div className="w-full min-w-0">
      {renderMobileCard ? (
        <div className="space-y-3 md:hidden">
          {rows.map((row) => (
            <div
              key={getRowKey(row)}
              className="rounded-2xl border border-zinc-200 bg-white p-4 shadow-card"
            >
              {renderMobileCard(row)}
            </div>
          ))}
        </div>
      ) : null}

      <div
        className={`${
          renderMobileCard ? "hidden md:block" : "block"
        } overflow-hidden rounded-2xl border border-zinc-200 bg-white shadow-card`}
      >
        <div className="w-full overflow-x-auto">
          <table className="min-w-full divide-y divide-zinc-200 text-left text-sm">
            <thead className="bg-zinc-50 text-xs font-semibold uppercase tracking-wide text-zinc-500">
              <tr>
                {columns.map((col) => (
                  <th key={col.key} className={`whitespace-nowrap px-4 py-3.5 ${col.className ?? ""}`}>
                    {col.header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-zinc-100 bg-white">
              {rows.map((row) => (
                <tr key={getRowKey(row)} className="hover:bg-zinc-50/70 transition-colors">
                  {columns.map((col) => (
                    <td key={col.key} className={`px-4 py-3.5 ${col.className ?? ""}`}>
                      {col.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
