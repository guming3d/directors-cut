"use client";

import { useEffect } from "react";
import { ArrowTopRightOnSquareIcon, ChevronLeftIcon, ChevronRightIcon } from "@heroicons/react/24/outline";
import Modal from "@/components/Modal";

export type LightboxImage = { src: string; label: string; alt?: string };

type ImageLightboxProps = {
  images: LightboxImage[];
  /** Index of the open image, or null when closed. */
  index: number | null;
  onClose: () => void;
  onIndexChange: (index: number) => void;
  translate: (value: string) => string;
};

/** Shows a reference or frame image full size in a pop-up; arrows step through its group. */
export function ImageLightbox({ images, index, onClose, onIndexChange, translate }: ImageLightboxProps) {
  const current = index === null ? null : images[index] ?? null;
  const count = images.length;
  const step = (delta: number) => {
    if (index === null || count < 2) return;
    onIndexChange((index + delta + count) % count);
  };

  useEffect(() => {
    if (index === null || count < 2) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "ArrowLeft") onIndexChange((index - 1 + count) % count);
      if (event.key === "ArrowRight") onIndexChange((index + 1) % count);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [index, count, onIndexChange]);

  const arrowClass =
    "absolute top-1/2 flex h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-white/90 text-zinc-700 shadow-sm transition hover:bg-white focus-visible:outline-2 focus-visible:outline-sky-600 dark:bg-zinc-800/90 dark:text-zinc-200 dark:hover:bg-zinc-800";

  return (
    <Modal isOpen={current !== null} onClose={onClose} title={current?.label} maxWidth="max-w-5xl">
      {current ? (
        <figure>
          <div className="relative flex items-center justify-center overflow-hidden rounded-lg bg-zinc-100 dark:bg-zinc-950">
            {/* eslint-disable-next-line @next/next/no-img-element -- local static assets with unknown dimensions */}
            <img
              src={current.src}
              alt={current.alt ?? current.label}
              className="max-h-[75vh] w-auto max-w-full object-contain"
            />
            {count > 1 ? (
              <>
                <button
                  type="button"
                  onClick={() => step(-1)}
                  aria-label={translate("Previous image")}
                  className={`${arrowClass} left-3`}
                >
                  <ChevronLeftIcon aria-hidden="true" className="h-5 w-5" />
                </button>
                <button
                  type="button"
                  onClick={() => step(1)}
                  aria-label={translate("Next image")}
                  className={`${arrowClass} right-3`}
                >
                  <ChevronRightIcon aria-hidden="true" className="h-5 w-5" />
                </button>
              </>
            ) : null}
          </div>
          <figcaption className="mt-3 flex items-center justify-between gap-3 text-xs text-zinc-500">
            <span className="tabular-nums">{count > 1 && index !== null ? `${index + 1} / ${count}` : null}</span>
            <a
              href={current.src}
              target="_blank"
              rel="noreferrer"
              className="inline-flex items-center gap-1 font-medium text-zinc-600 hover:text-zinc-900 dark:text-zinc-400 dark:hover:text-zinc-100"
            >
              <ArrowTopRightOnSquareIcon aria-hidden="true" className="h-3.5 w-3.5" />
              {translate("Open original")}
            </a>
          </figcaption>
        </figure>
      ) : null}
    </Modal>
  );
}
