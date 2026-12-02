import type { ComponentProps, ReactNode } from "react";

// Shared look for the dashboard and the auth screens. Colors come from the graphite
// ramp in globals.css; the accent is reserved for focus, selection and the read dot.

const focusRing =
  "outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

const buttonBase = `inline-flex items-center justify-center gap-2 rounded-lg text-sm font-medium whitespace-nowrap transition-[background-color,border-color,color,opacity,transform] duration-150 ease-out active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50 ${focusRing}`;

/** Filled, for the one main action on a screen. 36px tall. */
export const buttonPrimary = `${buttonBase} h-9 px-4 bg-fg text-canvas hover:bg-fg/85`;

/** Raised surface with a hairline, for secondary actions. 36px tall. */
export const buttonSecondary = `${buttonBase} h-9 px-4 border border-line-strong bg-surface text-fg hover:bg-raised`;

/** Compact row action, like Ubah. 32px tall. */
export const buttonRow = `${buttonBase} h-8 px-3 border border-line-strong bg-surface text-fg-2 hover:bg-raised hover:text-fg`;

/** Compact destructive row action, like Hapus. 32px tall. */
export const buttonRowDanger = `${buttonBase} h-8 px-3 border border-line-strong bg-surface text-fg-2 hover:border-negative/30 hover:bg-negative-soft hover:text-negative`;

export const inputClass = `block w-full rounded-lg border border-line-strong bg-surface px-3 py-2 text-sm text-fg placeholder:text-fg-3 transition-[border-color,box-shadow] duration-150 ease-out outline-none focus:border-fg-3 focus:ring-4 focus:ring-fg/5`;

export const fileInputClass =
  "block w-full text-sm text-fg-2 file:mr-3 file:h-9 file:cursor-pointer file:rounded-lg file:border file:border-line-strong file:bg-surface file:px-4 file:text-sm file:font-medium file:text-fg file:transition-colors hover:file:bg-raised";

export const labelClass = "block text-sm font-medium text-fg";

export const linkClass = `rounded-sm text-fg underline decoration-line-strong underline-offset-4 transition-colors hover:decoration-fg ${focusRing}`;

export function PageHeader({
  title,
  description,
  back,
  action,
}: {
  title: string;
  description?: ReactNode;
  back?: ReactNode;
  action?: ReactNode;
}) {
  return (
    <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {back && <div className="mb-3">{back}</div>}
        <h1 className="text-2xl leading-tight font-medium text-fg">{title}</h1>
        {description && <p className="mt-2 max-w-xl text-sm leading-5 text-fg-2">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </header>
  );
}

export function Card({ className = "", ...props }: ComponentProps<"div">) {
  return <div {...props} className={`rounded-xl border border-line bg-surface ${className}`} />;
}

/**
 * The signature detail: a dot that says whether the chatbot can read this.
 * Filled accent when it can, an empty ring when it is hidden from the chatbot.
 */
export function ReadDot({ read, label }: { read: boolean; label?: string }) {
  return (
    <span className="inline-flex items-center gap-2 text-sm text-fg-2">
      <span
        aria-hidden
        className={
          read
            ? "size-2 shrink-0 rounded-full bg-accent"
            : "size-2 shrink-0 rounded-full border border-fg-3"
        }
      />
      {label}
    </span>
  );
}

export function EmptyState({ children }: { children: ReactNode }) {
  return (
    <p className="rounded-xl border border-dashed border-fg/20 px-6 py-12 text-center text-sm text-fg-2">
      {children}
    </p>
  );
}

export function AuthCard({
  title,
  subtitle,
  children,
  footer,
}: {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}) {
  return (
    <main className="flex flex-1 items-center justify-center bg-canvas px-4 py-12 text-fg">
      <div className="w-full max-w-sm">
        <p className="text-sm font-medium text-fg-2">Chatbot RAG UMKM</p>
        <h1 className="mt-6 text-2xl leading-tight font-medium">{title}</h1>
        <p className="mt-2 text-sm text-fg-2">{subtitle}</p>
        <div className="mt-8">{children}</div>
        <p className="mt-6 text-center text-sm text-fg-2">{footer}</p>
      </div>
    </main>
  );
}

export function TextField({
  label,
  id,
  ...props
}: { label: string; id: string } & ComponentProps<"input">) {
  return (
    <div>
      <label htmlFor={id} className={labelClass}>
        {label}
      </label>
      <input id={id} name={id} {...props} className={`mt-2 ${inputClass}`} />
    </div>
  );
}

export function SubmitButton({
  pending,
  children,
  fullWidth = true,
}: {
  pending: boolean;
  children: ReactNode;
  fullWidth?: boolean;
}) {
  return (
    <button type="submit" disabled={pending} className={`${buttonPrimary} ${fullWidth ? "w-full" : ""}`}>
      {pending ? "Memproses…" : children}
    </button>
  );
}

export function FormError({ message }: { message?: string }) {
  return (
    <p
      role="alert"
      aria-live="polite"
      className={message ? "rounded-lg bg-negative-soft px-3 py-2 text-sm text-negative" : "hidden"}
    >
      {message}
    </p>
  );
}

export function FormSuccess({ message }: { message?: string }) {
  return (
    <p
      role="status"
      aria-live="polite"
      className={message ? "rounded-lg bg-positive-soft px-3 py-2 text-sm text-positive" : "hidden"}
    >
      {message}
    </p>
  );
}
