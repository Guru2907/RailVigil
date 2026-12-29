import { forwardRef, useId, useState } from "react";
import { CircleAlert, Eye, EyeOff } from "lucide-react";
import { inputClass } from "../ui/index.jsx";

// One labelled field: visible label, optional hint, error at the field.
// Hint and error are tied to the input with aria-describedby.
export const TextField = forwardRef(function TextField(
  { id, label, hint, error, optional = false, readOnlyReason, className = "", inputClassName = "", ...input },
  ref
) {
  const auto = useId();
  const fieldId = id || auto;
  const hintId = hint || readOnlyReason ? `${fieldId}-hint` : undefined;
  const errorId = error ? `${fieldId}-error` : undefined;
  const readOnly = Boolean(readOnlyReason);
  return (
    <div className={className}>
      <label htmlFor={fieldId} className="mb-1.5 block text-sm font-semibold text-ink">
        {label}
        {optional && <span className="ml-1 font-normal text-muted">(optional)</span>}
      </label>
      <input
        ref={ref}
        id={fieldId}
        aria-invalid={error ? true : undefined}
        aria-describedby={[hintId, errorId].filter(Boolean).join(" ") || undefined}
        readOnly={readOnly}
        className={`${inputClass} ${error ? "border-danger focus:border-danger" : ""} ${readOnly ? "cursor-default bg-canvas-2 text-muted" : ""} ${inputClassName}`}
        {...input}
      />
      {(hint || readOnlyReason) && (
        <p id={hintId} className="mt-1.5 text-xs text-muted">
          {readOnlyReason || hint}
        </p>
      )}
      {error && (
        <p id={errorId} className="mt-1.5 flex items-start gap-1.5 text-xs font-medium text-sev-critical">
          <CircleAlert className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />
          {error}
        </p>
      )}
    </div>
  );
});

// A password field with a show/hide button inside it.
export const PasswordField = forwardRef(function PasswordField({ label = "Password", ...props }, ref) {
  const [shown, setShown] = useState(false);
  return (
    <div className="relative">
      <TextField ref={ref} label={label} type={shown ? "text" : "password"} inputClassName="pr-20" {...props} />
      <button
        type="button"
        onClick={() => setShown((s) => !s)}
        aria-pressed={shown}
        aria-label={shown ? `Hide ${label.toLowerCase()}` : `Show ${label.toLowerCase()}`}
        className="press absolute right-1 top-[30px] inline-flex h-8 items-center gap-1.5 rounded-sm px-2.5 text-xs font-semibold text-muted hover:bg-canvas-2 hover:text-ink"
      >
        {shown ? <EyeOff className="h-4 w-4" aria-hidden /> : <Eye className="h-4 w-4" aria-hidden />}
        {shown ? "Hide" : "Show"}
      </button>
    </div>
  );
});

// Shown above a form after a submit with problems: one line per field, each a
// link that moves focus into that field. Announced to screen readers.
export const ErrorSummary = forwardRef(function ErrorSummary({ errors, labels, idPrefix }, ref) {
  const entries = Object.entries(errors).filter(([, message]) => message);
  if (!entries.length) return null;
  return (
    <div ref={ref} tabIndex={-1} role="alert" className="mb-6 rounded-sm border border-danger/40 bg-danger-soft px-4 py-3 text-sm text-ink outline-none focus:ring-2 focus:ring-danger/40">
      <p className="font-semibold text-sev-critical">
        {entries.length === 1 ? "One field needs attention" : `${entries.length} fields need attention`}
      </p>
      <ul className="mt-1.5 space-y-1">
        {entries.map(([field, message]) => (
          <li key={field}>
            <a
              href={`#${idPrefix}-${field}`}
              onClick={(e) => {
                e.preventDefault();
                document.getElementById(`${idPrefix}-${field}`)?.focus();
              }}
              className="underline decoration-danger/60 underline-offset-2 hover:text-sev-critical"
            >
              {labels[field] || field}: {message}
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
});

// A message about the session or the account (logged out, signed up), not an error.
export function Notice({ children, tone = "info" }) {
  const tones = {
    info: "border-rule/30 bg-canvas-2 text-ink",
    warning: "border-sev-high/40 bg-warning-soft text-ink",
    success: "border-sev-low/40 bg-success-soft text-ink",
  };
  return (
    <div role="status" className={`mb-6 rounded-sm border px-4 py-3 text-sm ${tones[tone]}`}>
      {children}
    </div>
  );
}
