import { forwardRef, InputHTMLAttributes } from "react";

type CheckboxProps = Omit<InputHTMLAttributes<HTMLInputElement>, "type" | "className">;

/**
 * A small, quiet checkbox: a native input (keyboard, screen readers, and the
 * indeterminate state all work) drawn as a 14px rounded square. The label
 * around it widens the click target without widening the box, and keeps
 * clicks from reaching a clickable row underneath.
 */
export const Checkbox = forwardRef<HTMLInputElement, CheckboxProps>(function Checkbox(props, ref) {
  return (
    <label
      className="relative -m-1.5 inline-flex flex-none cursor-pointer p-1.5"
      onClick={(event) => event.stopPropagation()}
    >
      <input
        ref={ref}
        type="checkbox"
        {...props}
        className="peer h-3.5 w-3.5 cursor-pointer appearance-none rounded-[4px] border border-zinc-300 bg-white transition-colors hover:border-zinc-500 checked:border-zinc-900 checked:bg-zinc-900 indeterminate:border-zinc-900 indeterminate:bg-zinc-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-600 dark:border-zinc-600 dark:bg-zinc-900 dark:hover:border-zinc-400 dark:checked:border-zinc-100 dark:checked:bg-zinc-100 dark:indeterminate:border-zinc-100 dark:indeterminate:bg-zinc-100"
      />
      <svg
        aria-hidden="true"
        viewBox="0 0 14 14"
        className="pointer-events-none absolute left-1.5 top-1.5 hidden h-3.5 w-3.5 text-white peer-checked:block peer-indeterminate:hidden dark:text-zinc-900"
      >
        <path d="M3.5 7.3 5.8 9.5 10.5 4.6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" />
      </svg>
      <svg
        aria-hidden="true"
        viewBox="0 0 14 14"
        className="pointer-events-none absolute left-1.5 top-1.5 hidden h-3.5 w-3.5 text-white peer-indeterminate:block dark:text-zinc-900"
      >
        <path d="M4 7h6" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" />
      </svg>
    </label>
  );
});
