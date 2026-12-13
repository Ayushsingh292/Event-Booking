import type { ReactNode } from "react";

import Icon from "./Icon";

/** A form-level error, announced to screen readers when it appears. */
export function FormAlert({ children }: { children: ReactNode }) {
  if (!children) return null;
  return (
    <p
      role="alert"
      className="flex items-start gap-2.5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-700"
    >
      <Icon name="alert" className="mt-0.5 size-4" />
      <span>{children}</span>
    </p>
  );
}

/** A primary submit button that is disabled, with busy text, while submitting. */
export function SubmitButton({
  submitting,
  busyLabel,
  children,
}: {
  submitting: boolean;
  busyLabel: string;
  children: ReactNode;
}) {
  return (
    <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
      {submitting && <Spinner />}
      {submitting ? busyLabel : children}
    </button>
  );
}

export function Spinner({ className = "size-4" }: { className?: string }) {
  return (
    <span
      aria-hidden="true"
      className={`inline-block animate-spin rounded-full border-2 border-current border-r-transparent ${className}`}
    />
  );
}

/** A friendly empty state with an icon, a message and an optional action. */
export function EmptyState({
  title,
  children,
}: {
  title: string;
  children?: ReactNode;
}) {
  return (
    <div className="card flex flex-col items-center px-6 py-14 text-center">
      <span className="grid size-12 place-items-center rounded-2xl bg-indigo-50 text-indigo-600">
        <Icon name="inbox" className="size-6" />
      </span>
      <p className="mt-4 font-semibold text-zinc-900">{title}</p>
      {children && <div className="mt-1 text-sm text-zinc-500">{children}</div>}
    </div>
  );
}
