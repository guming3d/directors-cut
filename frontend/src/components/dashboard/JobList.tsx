import { useEffect, useRef } from "react";
import { formatRelativeTime, formatTimeDistance, getStatusToken } from "@/app/dashboard/utils";
import { Language } from "@/types/dashboard";
import { STATUS_DOT } from "./StatusBadge";

/** One labelled fact about a job, e.g. { label: "Model", value: "Kling" }. */
export type JobFact = { label: string; value: string };

export type JobListItem = {
  id: string;
  title: string;
  status: string;
  /** Optional stage shown beside the status while the job runs. */
  detail?: string;
  progress: number;
  startedAt: string | null;
  /** Shown as their own columns in the table, and as one line in compact rows. */
  facts: JobFact[];
};

type JobListProps = {
  items: JobListItem[];
  activeId: string | null;
  selectedIds: Set<string>;
  onSelect: (id: string) => void;
  onOpen: (id: string) => void;
  emptyText: string;
  language: Language;
  translate: (value: string) => string;
  /** Prefix for row test ids: `${testIdPrefix}-row-${id}`. */
  testIdPrefix: string;
  /** "compact" rows beside the detail pane, or a full-width "table" when the pane is closed. */
  layout?: "compact" | "table";
};

// Column widths in `ch`, counting CJK characters as two (they render about twice as wide).
const displayWidth = (text: string) =>
  [...text].reduce((width, char) => width + (/[\u2e80-\u9fff\uac00-\ud7af\uff00-\uffef]/.test(char) ? 2 : 1), 0);

const percentOf = (progress: number) => Math.min(100, Math.max(0, Math.round((progress ?? 0) * 100)));

// A finished job has nothing left to track, so it shows no progress.
const showsProgress = (item: JobListItem) => item.status !== "completed";


function ProgressBar({ percent, className = "" }: { percent: number; className?: string }) {
  return (
    <span className={`block h-1 overflow-hidden rounded-full bg-zinc-100 dark:bg-zinc-800 ${className}`}>
      <span className="block h-full rounded-full bg-zinc-400 dark:bg-zinc-500" style={{ width: `${percent}%` }} />
    </span>
  );
}

function SelectBox({
  item,
  checked,
  onSelect,
  translate,
  className = "",
}: {
  item: JobListItem;
  checked: boolean;
  onSelect: (id: string) => void;
  translate: (value: string) => string;
  className?: string;
}) {
  return (
    <input
      type="checkbox"
      aria-label={`${translate("Select")} ${item.title}`}
      checked={checked}
      onChange={() => onSelect(item.id)}
      onClick={(event) => event.stopPropagation()}
      className={`h-4 w-4 flex-none cursor-pointer rounded accent-zinc-900 dark:accent-zinc-100 ${className}`}
    />
  );
}

/** Header checkbox: ticks every job, or clears them all once every job is ticked. */
function SelectAllBox({
  items,
  selectedIds,
  onSelect,
  translate,
}: {
  items: JobListItem[];
  selectedIds: Set<string>;
  onSelect: (id: string) => void;
  translate: (value: string) => string;
}) {
  const ref = useRef<HTMLInputElement>(null);
  const selectedCount = items.filter((item) => selectedIds.has(item.id)).length;
  const allSelected = selectedCount === items.length;
  useEffect(() => {
    if (ref.current) ref.current.indeterminate = selectedCount > 0 && !allSelected;
  }, [selectedCount, allSelected]);
  return (
    <input
      ref={ref}
      type="checkbox"
      aria-label={translate("Select all")}
      checked={allSelected}
      onChange={() =>
        items.forEach((item) => {
          // onSelect toggles, so flip only the rows that need to change.
          if (allSelected || !selectedIds.has(item.id)) onSelect(item.id);
        })
      }
      className="h-4 w-4 cursor-pointer rounded accent-zinc-900 dark:accent-zinc-100"
    />
  );
}

function StatusCell({ item, language }: { item: JobListItem; language: Language }) {
  const token = getStatusToken(item.status, language);
  const percent = percentOf(item.progress);
  return (
    <span className="flex min-w-0 items-center gap-2 text-[13px] text-zinc-700 dark:text-zinc-300">
      <span aria-hidden="true" className={`h-1.5 w-1.5 flex-none rounded-full ${STATUS_DOT[item.status] ?? STATUS_DOT.queued}`} />
      <span className="truncate">{token.label}</span>
      {showsProgress(item) ? (
        <>
          <ProgressBar percent={percent} className="w-12 flex-none" />
          <span className="flex-none tabular-nums text-xs text-zinc-500">{percent}%</span>
        </>
      ) : null}
    </span>
  );
}

/** Job list: compact rows beside the open job's details, or a table across the page. */
export function JobList({
  items,
  activeId,
  selectedIds,
  onSelect,
  onOpen,
  emptyText,
  language,
  translate,
  testIdPrefix,
  layout = "compact",
}: JobListProps) {
  if (!items.length) {
    return <p className="px-4 py-10 text-center text-sm text-zinc-500">{emptyText}</p>;
  }

  if (layout === "table") {
    // Every item on a tab has the same facts; size each column to its longest value.
    const factLabels = items[0].facts.map((fact) => fact.label);
    const factWidths = factLabels.map((label, index) => {
      const longest = Math.max(displayWidth(label), ...items.map((item) => displayWidth(item.facts[index]?.value ?? "")));
      return `${Math.min(30, longest + 4)}ch`;
    });
    return (
      <table className="w-full table-fixed border-collapse text-sm">
        <colgroup>
          <col className="w-12" />
          {/* A share rather than "the rest", so spare width spreads across every column on wide screens. */}
          <col className="w-[38%]" />
          {factWidths.map((width, index) => (
            <col key={factLabels[index]} style={{ width }} />
          ))}
          <col className="w-48" />
          <col className="w-36" />
        </colgroup>
        <thead>
          <tr className="border-b border-zinc-200 text-left text-xs font-medium text-zinc-500 dark:border-zinc-800 dark:text-zinc-400">
            <th scope="col" className="h-10 px-4">
              <SelectAllBox items={items} selectedIds={selectedIds} onSelect={onSelect} translate={translate} />
            </th>
            <th scope="col" className="px-3 font-medium">{translate("Title")}</th>
            {factLabels.map((label) => (
              <th key={label} scope="col" className="px-3 font-medium">
                {label}
              </th>
            ))}
            <th scope="col" className="px-3 font-medium">{translate("Status")}</th>
            <th scope="col" className="px-3 pr-5 text-right font-medium">{translate("Started")}</th>
          </tr>
        </thead>
        <tbody>
          {items.map((item) => {
            const isSelected = selectedIds.has(item.id);
            return (
              <tr
                key={item.id}
                data-testid={`${testIdPrefix}-row-${item.id}`}
                onClick={() => onOpen(item.id)}
                className={`h-12 cursor-pointer border-b border-zinc-100 transition-colors last:border-0 dark:border-zinc-800/70 ${
                  isSelected ? "bg-zinc-50 dark:bg-zinc-800/60" : "hover:bg-zinc-50/80 dark:hover:bg-zinc-800/40"
                }`}
              >
                <td className="px-4">
                  <SelectBox
                    item={item}
                    checked={isSelected}
                    onSelect={onSelect}
                    translate={translate}
                  />
                </td>
                <td className="px-3">
                  <button
                    type="button"
                    onClick={(event) => {
                      event.stopPropagation();
                      onOpen(item.id);
                    }}
                    title={item.title}
                    className="block max-w-full truncate rounded-sm text-left font-medium text-zinc-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600 dark:text-zinc-100"
                  >
                    {item.title}
                  </button>
                </td>
                {factLabels.map((label, index) => (
                  <td key={label} className="truncate px-3 tabular-nums text-[13px] text-zinc-600 dark:text-zinc-400">
                    {item.facts[index]?.value || "—"}
                  </td>
                ))}
                <td className="px-3">
                  <StatusCell item={item} language={language} />
                </td>
                <td
                  className="whitespace-nowrap px-3 pr-5 text-right tabular-nums text-[13px] text-zinc-500"
                  title={formatTimeDistance(item.startedAt)}
                >
                  {formatRelativeTime(item.startedAt, language)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    );
  }

  return (
    <ul className="divide-y divide-zinc-100 dark:divide-zinc-800">
      {items.map((item) => {
        const token = getStatusToken(item.status, language);
        const percent = percentOf(item.progress);
        const isActive = item.id === activeId;
        return (
          <li
            key={item.id}
            data-testid={`${testIdPrefix}-row-${item.id}`}
            className={`flex items-start gap-2.5 border-l-2 px-3 py-2 transition-colors ${
              isActive
                ? "border-zinc-900 bg-zinc-100 dark:border-zinc-100 dark:bg-zinc-800"
                : "border-transparent hover:bg-zinc-50 dark:hover:bg-zinc-800/50"
            }`}
          >
            <span className="mt-0.5">
              <SelectBox item={item} checked={selectedIds.has(item.id)} onSelect={onSelect} translate={translate} />
            </span>
            <button
              type="button"
              onClick={() => onOpen(item.id)}
              aria-current={isActive ? "true" : undefined}
              title={item.detail ? `${item.title} — ${item.detail}` : item.title}
              className="min-w-0 flex-1 rounded-sm text-left focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600"
            >
              <span className="flex items-center justify-between gap-2">
                <span className="min-w-0 truncate text-sm font-medium text-zinc-900 dark:text-zinc-100">
                  {item.title}
                </span>
                <span className="flex flex-none items-center gap-1.5 text-[11px] text-zinc-600 dark:text-zinc-400">
                  <span
                    aria-hidden="true"
                    className={`h-1.5 w-1.5 rounded-full ${STATUS_DOT[item.status] ?? STATUS_DOT.queued}`}
                  />
                  {token.label}
                  {showsProgress(item) ? <span className="tabular-nums text-zinc-500">{percent}%</span> : null}
                </span>
              </span>
              <span className="mt-0.5 block truncate text-[11px] text-zinc-500">
                {[...item.facts.map((fact) => fact.value), formatRelativeTime(item.startedAt, language)]
                  .filter(Boolean)
                  .join("  ·  ")}
              </span>
              {showsProgress(item) ? (
                <span className="mt-1 block">
                  <ProgressBar percent={percent} />
                </span>
              ) : null}
            </button>
          </li>
        );
      })}
    </ul>
  );
}
