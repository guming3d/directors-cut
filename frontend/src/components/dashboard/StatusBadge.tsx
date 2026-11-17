import { getStatusToken } from "@/app/dashboard/utils";
import { Language } from "@/types/dashboard";

export const STATUS_DOT: Record<string, string> = {
  completed: "bg-emerald-500",
  running: "bg-sky-500 motion-safe:animate-pulse",
  failed: "bg-rose-500",
  queued: "bg-zinc-300 dark:bg-zinc-600",
};

export function StatusDot({ status, className = "" }: { status: string; className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`h-1.5 w-1.5 flex-none rounded-full ${STATUS_DOT[status] ?? STATUS_DOT.queued} ${className}`}
    />
  );
}

/** A job's status as a coloured dot and a label; the one place a status is spelled out. */
export function StatusBadge({ status, language }: { status: string; language: Language }) {
  const token = getStatusToken(status, language);
  return (
    <span className="inline-flex items-center gap-1.5 rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-medium text-zinc-700 dark:bg-zinc-800 dark:text-zinc-300">
      <StatusDot status={status} />
      {token.label}
    </span>
  );
}
