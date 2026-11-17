import { STATUS_TOKENS, terminalStatuses } from "./constants";
import { translateValue } from "./translations";
import { Language } from "@/types/dashboard";

export const stageLabel = (stage: string | null, language: Language) => {
  if (!stage) return translateValue(language, "Waiting to start");
  const normalized = stage.toLowerCase();
  switch (normalized) {
    case "planning":
      return translateValue(language, "Planning scenes");
    case "rendering":
      return translateValue(language, "Rendering video clips");
    case "composing":
      return translateValue(language, "Composing final video");
    case "initializing":
      return translateValue(language, "Preparing workflow");
    case "running":
      return translateValue(language, "Generating video");
    case "completed":
      return translateValue(language, "Workflow complete");
    case "failed":
      return translateValue(language, "Workflow failed");
    case "queued":
      return translateValue(language, "Queued");
    default:
      return translateValue(
        language,
        normalized.charAt(0).toUpperCase() + normalized.slice(1),
      );
  }
};

export const formatTimestamp = (value: string) => {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return `${date.toLocaleDateString()} ${date.toLocaleTimeString()}`;
};

export const formatTimeDistance = (value: string | null) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "—";
  }
  return date.toLocaleString();
};

export const formatSeconds = (value: number | null | undefined) => {
  if (value == null || Number.isNaN(value)) return "—";
  const total = Math.max(0, Number(value));
  const minutes = Math.floor(total / 60);
  const seconds = total % 60;
  if (minutes > 0) {
    return `${minutes}m ${seconds.toFixed(1)}s`;
  }
  return `${seconds.toFixed(1)}s`;
};

export const formatSegmentTimestampDisplay = (seconds?: number | null, fallback?: string | null) => {
  if (typeof seconds === "number" && Number.isFinite(seconds)) {
    const totalMilliseconds = Math.round(seconds * 1000);
    const hours = Math.floor(totalMilliseconds / 3_600_000);
    const minutes = Math.floor((totalMilliseconds % 3_600_000) / 60_000);
    const secondsWhole = Math.floor((totalMilliseconds % 60_000) / 1000);
    const milliseconds = totalMilliseconds % 1000;
    let secondsText = secondsWhole.toString().padStart(2, "0");
    if (milliseconds) {
      const fractional = milliseconds.toString().padStart(3, "0").replace(/0+$/, "");
      if (fractional) {
        secondsText = `${secondsText}.${fractional}`;
      }
    }
    const minuteText = minutes.toString().padStart(2, "0");
    if (hours > 0) {
      const hourText = hours.toString().padStart(2, "0");
      return `${hourText}:${minuteText}:${secondsText}`;
    }
    return `${minuteText}:${secondsText}`;
  }
  return fallback ?? "—";
};

export const buildAssetUrl = (base: string, path: string | null | undefined) => {
  if (!path) return null;
  return `${base}${path}`;
};

export const getStatusToken = (status: string | undefined, language: Language) => {
  if (!status) {
    return {
      label: translateValue(language, "Idle"),
      className: "border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-500",
    };
  }
  const token = STATUS_TOKENS[status];
  if (token) {
    return { ...token, label: translateValue(language, token.label) };
  }
  return {
    label: translateValue(language, status.charAt(0).toUpperCase() + status.slice(1)),
    className: "border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-500",
  };
};

const SCENE_HEADER = /^\*\*\s*Scene\s+\d+\s*\(([^)]+)\)\s*\*\*/i;

/** List title for a workflow: its first scene's title, else the script's first line. */
export const workflowTitle = (script: string | null | undefined, jobId: string, fallbackLabel: string) => {
  const firstLine = (script ?? "")
    .split("\n")
    .map((line) => line.trim())
    .find(Boolean);
  if (!firstLine) return `${fallbackLabel} ${jobId.slice(0, 8)}`;
  const header = firstLine.match(SCENE_HEADER);
  return (header ? header[1] : firstLine.replace(/[*#]/g, "")).trim() || `${fallbackLabel} ${jobId.slice(0, 8)}`;
};

/** Stage shown beside a job's status; omitted once the job has finished, where it only repeats the status. */
export const activeStageLabel = (status: string, stage: string | null, language: Language) =>
  terminalStatuses.has(status) ? undefined : stageLabel(stage, language);

const RELATIVE_UNITS: [Intl.RelativeTimeFormatUnit, number][] = [
  ["day", 24 * 3600],
  ["hour", 3600],
  ["minute", 60],
];

const WEEK_SECONDS = 7 * 24 * 3600;

/**
 * "5 days ago" / "5天前" within a week, then a short date ("Oct 12", "10月12日";
 * with the year when it differs). The full timestamp belongs in a tooltip.
 */
export const formatRelativeTime = (value: string | null, language: Language, now: number = Date.now()) => {
  if (!value) return "—";
  const time = new Date(value).getTime();
  if (Number.isNaN(time)) return "—";
  const locale = language === "zh" ? "zh-CN" : "en";
  const seconds = Math.round((time - now) / 1000);
  if (Math.abs(seconds) >= WEEK_SECONDS) {
    const sameYear = new Date(time).getFullYear() === new Date(now).getFullYear();
    return new Intl.DateTimeFormat(locale, {
      month: "short",
      day: "numeric",
      ...(sameYear ? {} : { year: "numeric" }),
    }).format(time);
  }
  const formatter = new Intl.RelativeTimeFormat(locale, { numeric: "auto" });
  for (const [unit, size] of RELATIVE_UNITS) {
    if (Math.abs(seconds) >= size) return formatter.format(Math.round(seconds / size), unit);
  }
  return formatter.format(0, "second");
};

/** "Oct 11, 7:08 PM" / "10月11日 19:08" (year added when it is not the current year). */
export const formatShortDateTime = (value: string | null, language: Language, now: number = Date.now()) => {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  const sameYear = date.getFullYear() === new Date(now).getFullYear();
  return new Intl.DateTimeFormat(language === "zh" ? "zh-CN" : "en", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    ...(sameYear ? {} : { year: "numeric" }),
  }).format(date);
};

/** How long a job took: "45 s", "8 min", "1 h 5 min" (Chinese: "45 秒", "8 分钟", "1 小时 5 分钟"). */
export const formatElapsed = (start: string | null, end: string | null, language: Language) => {
  if (!start || !end) return null;
  const seconds = Math.round((new Date(end).getTime() - new Date(start).getTime()) / 1000);
  if (!Number.isFinite(seconds) || seconds < 0) return null;
  const zh = language === "zh";
  if (seconds < 60) return zh ? `${seconds} 秒` : `${seconds} s`;
  const minutes = Math.round(seconds / 60);
  if (minutes < 60) return zh ? `${minutes} 分钟` : `${minutes} min`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (zh) return rest ? `${hours} 小时 ${rest} 分钟` : `${hours} 小时`;
  return rest ? `${hours} h ${rest} min` : `${hours} h`;
};
