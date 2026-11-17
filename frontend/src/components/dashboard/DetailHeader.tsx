import { ReactNode } from "react";
import { Language } from "@/types/dashboard";
import { StatusBadge } from "./StatusBadge";

type DetailHeaderProps = {
  title: string;
  status: string;
  language: Language;
  /** Settings of the job, e.g. model and resolution. */
  facts: string[];
  /** When it ran, e.g. "Started Oct 11, 7:08 PM" and "Took 8 min". */
  timing: string[];
  actions?: ReactNode;
  /** The user's own note on the job, shown under the facts. */
  note?: string | null;
  /** Technical details (e.g. a provider video id), shown on hover over the title. */
  titleHint?: string;
};

/** Top of a job's detail pane: what it is, its status, how it was made, and its main actions. */
export function DetailHeader({ title, status, language, facts, timing, actions, note, titleHint }: DetailHeaderProps) {
  return (
    <header className="flex flex-wrap items-start justify-between gap-x-6 gap-y-3 pr-8">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h2
            title={titleHint ? `${title}\n${titleHint}` : title}
            className="min-w-0 max-w-full truncate text-xl font-semibold text-zinc-900 dark:text-zinc-100"
          >
            {title}
          </h2>
          <StatusBadge status={status} language={language} />
        </div>
        {facts.length ? (
          <ul className="mt-1.5 flex flex-wrap gap-x-4 gap-y-1 text-sm text-zinc-600 dark:text-zinc-400">
            {facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        ) : null}
        {note ? <p className="mt-1.5 max-w-prose text-sm text-zinc-600 dark:text-zinc-400">{note}</p> : null}
        {timing.length ? (
          <ul className="mt-1 flex flex-wrap gap-x-4 gap-y-1 text-xs tabular-nums text-zinc-500">
            {timing.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
        ) : null}
      </div>
      {actions ? <div className="flex flex-wrap items-center gap-2">{actions}</div> : null}
    </header>
  );
}
