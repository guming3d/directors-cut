import { useRef } from "react";
import { ArrowPathIcon, FilmIcon, PlusIcon, XMarkIcon } from "@heroicons/react/24/outline";
import { VideoStill } from "@/components/SceneMedia";

export type ReferenceVideo = { id: string; filename: string; duration_seconds: number; url: string | null };

type ReferenceVideoPickerProps = {
  videos: ReferenceVideo[];
  /** Number of uploads still in flight. */
  uploading: number;
  error: string | null;
  maxCount: number;
  maxTotalSeconds: number;
  onAdd: (files: File[]) => void;
  onRemove: (id: string) => void;
  /** Turns a relative /static path into a playable URL. */
  resolveUrl: (url: string | null) => string | null;
  translate: (value: string) => string;
};

export const totalSeconds = (videos: ReferenceVideo[]) =>
  videos.reduce((sum, video) => sum + video.duration_seconds, 0);

/** Reference videos for MiniMax H3 Max: each clip, its length, and the running totals. */
export function ReferenceVideoPicker({
  videos,
  uploading,
  error,
  maxCount,
  maxTotalSeconds,
  onAdd,
  onRemove,
  resolveUrl,
  translate,
}: ReferenceVideoPickerProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const total = totalSeconds(videos);
  const overTotal = total > maxTotalSeconds + 0.05;
  const full = videos.length + uploading >= maxCount;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <span className="text-[13px] font-medium text-zinc-700 dark:text-zinc-300">
          {translate("Reference videos (optional)")}
        </span>
        <span className={`text-xs tabular-nums ${overTotal ? "font-medium text-rose-600 dark:text-rose-400" : "text-zinc-500"}`}>
          {translate("{count} / {max} clips")
            .replace("{count}", String(videos.length))
            .replace("{max}", String(maxCount))}
          {"  ·  "}
          {total.toFixed(1)} / {maxTotalSeconds} s
        </span>
      </div>
      <p className="text-xs text-zinc-500">
        {translate("They guide the clip's motion and style. Each must be 2–15 s; together at most 15 s.")}
      </p>

      {videos.length ? (
        <ul className="space-y-2">
          {videos.map((video) => {
            const src = resolveUrl(video.url);
            return (
              <li
                key={video.id}
                className="flex items-center gap-3 rounded-lg border border-zinc-200 p-2 dark:border-zinc-800"
              >
                {src ? (
                  <VideoStill src={src} initialRatio={16 / 9} fit="height" sizeClass="h-10" />
                ) : (
                  <span className="flex h-10 w-16 items-center justify-center rounded bg-zinc-100 dark:bg-zinc-800">
                    <FilmIcon aria-hidden="true" className="h-4 w-4 text-zinc-400" />
                  </span>
                )}
                <span className="min-w-0 flex-1">
                  <span className="block truncate text-[13px] text-zinc-800 dark:text-zinc-200">{video.filename}</span>
                  <span className="text-xs tabular-nums text-zinc-500">{video.duration_seconds.toFixed(1)} s</span>
                </span>
                <button
                  type="button"
                  onClick={() => onRemove(video.id)}
                  aria-label={`${translate("Remove")} ${video.filename}`}
                  className="rounded-md p-1 text-zinc-400 transition hover:bg-zinc-100 hover:text-zinc-700 dark:hover:bg-zinc-800 dark:hover:text-zinc-200"
                >
                  <XMarkIcon aria-hidden="true" className="h-4 w-4" />
                </button>
              </li>
            );
          })}
        </ul>
      ) : null}

      <div className="flex flex-wrap items-center gap-3">
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          disabled={full}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-dashed border-zinc-300 px-3 text-xs font-medium text-zinc-700 transition hover:border-zinc-400 hover:bg-zinc-50 disabled:cursor-not-allowed disabled:opacity-50 dark:border-zinc-700 dark:text-zinc-300 dark:hover:bg-zinc-800"
        >
          <PlusIcon aria-hidden="true" className="h-4 w-4" />
          {translate("Add reference videos")}
        </button>
        {uploading ? (
          <span className="inline-flex items-center gap-1.5 text-xs text-zinc-500">
            <ArrowPathIcon aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
            {translate("Uploading and checking…")}
          </span>
        ) : null}
        <input
          ref={inputRef}
          type="file"
          accept="video/mp4,video/quicktime,video/webm"
          multiple
          className="sr-only"
          aria-label={translate("Add reference videos")}
          onChange={(event) => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = "";
            if (files.length) onAdd(files);
          }}
        />
      </div>

      {error ? (
        <p role="alert" className="text-xs text-rose-600 dark:text-rose-400">
          {error}
        </p>
      ) : overTotal ? (
        <p role="alert" className="text-xs text-rose-600 dark:text-rose-400">
          {translate("Together the reference videos run over 15 s; remove one to continue.")}
        </p>
      ) : null}
    </div>
  );
}
