interface LoadingSkeletonProps {
  rows?: number;
  variant?: "cards" | "lines";
  className?: string;
}

export function LoadingSkeleton({
  rows = 3,
  variant = "lines",
  className = "",
}: LoadingSkeletonProps) {
  if (variant === "cards") {
    return (
      <div className={`grid gap-4 sm:grid-cols-2 lg:grid-cols-3 ${className}`}>
        {Array.from({ length: rows }).map((_, idx) => (
          <div
            key={idx}
            className="h-44 animate-pulse rounded-2xl border border-zinc-200 bg-white p-5"
          >
            <div className="h-4 w-1/3 rounded bg-zinc-200" />
            <div className="mt-4 h-6 w-2/3 rounded bg-zinc-200" />
            <div className="mt-3 h-3 w-full rounded bg-zinc-100" />
            <div className="mt-2 h-3 w-5/6 rounded bg-zinc-100" />
          </div>
        ))}
      </div>
    );
  }

  return (
    <div className={`space-y-3 ${className}`}>
      {Array.from({ length: rows }).map((_, idx) => (
        <div
          key={idx}
          className="h-12 animate-pulse rounded-xl border border-zinc-200 bg-white px-4 py-3"
        >
          <div className="h-4 w-2/3 rounded bg-zinc-200" />
        </div>
      ))}
    </div>
  );
}
