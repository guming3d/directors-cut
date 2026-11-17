import { ExclamationTriangleIcon } from "@heroicons/react/24/outline";

type JobProgressProps = {
  status: string;
  percent: number;
  error: string | null;
  translate: (value: string) => string;
};

/**
 * Progress for a job that is still queued or running, and its error once it fails.
 * A completed job shows nothing: the header's status already says so.
 */
export function JobProgress({ status, percent, error, translate }: JobProgressProps) {
  const running = status === "queued" || status === "running";
  if (!running && !error) return null;
  return (
    <div className="space-y-3">
      {running ? (
        <div className="flex items-center gap-3">
          <div
            role="progressbar"
            aria-valuenow={percent}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={translate("Progress")}
            className="h-1.5 flex-1 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800"
          >
            <div
              className="h-full rounded-full bg-sky-500 transition-[width] duration-500 ease-out"
              style={{ width: `${percent}%` }}
            />
          </div>
          <span className="w-10 text-right text-xs tabular-nums text-zinc-500">{percent}%</span>
        </div>
      ) : null}
      {error ? (
        <div className="flex items-start gap-2.5 rounded-lg bg-rose-50 px-3.5 py-3 text-sm text-rose-700 dark:bg-rose-500/10 dark:text-rose-300">
          <ExclamationTriangleIcon aria-hidden="true" className="mt-0.5 h-4 w-4 flex-none" />
          <span className="min-w-0 break-words">{error}</span>
        </div>
      ) : null}
    </div>
  );
}
