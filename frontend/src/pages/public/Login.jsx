import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { LogIn } from "lucide-react";
import { useAuth } from "../../auth/context.js";
import { checkEmail, checkRequired, onLeave, safeNext } from "../../auth/validation.js";
import { ErrorSummary, Notice, PasswordField, TextField } from "../../components/forms/Field.jsx";
import { btn, ErrorBanner, pageLinkClass } from "../../components/ui/index.jsx";
import { errorMessage } from "../../utils/apiErrors.js";

const REASONS = {
  expired: ["warning", "Your session ended after 30 minutes without activity. Log in again to carry on where you were."],
  "logged-out": ["info", "You have logged out. Your session has ended on every device."],
  "signed-up": ["success", "If this email could be used, your account is ready. Log in with your email and password."],
};
const LABELS = { email: "Email", password: "Password" };

export function AuthShell({ title, intro, children, footer }) {
  return (
    <div className="mx-auto w-full max-w-[440px] py-4 sm:py-10">
      <h1 className="text-[32px] font-bold leading-none tracking-tight text-canvas-ink">{title}</h1>
      {intro && <p className="mt-2 text-sm text-canvas-muted">{intro}</p>}
      <div className="mt-6 border-2 border-rule bg-surface p-6 text-ink sm:p-8">{children}</div>
      {footer && <p className="mt-5 text-center text-sm text-canvas-muted">{footer}</p>}
    </div>
  );
}

export default function Login() {
  const { status, login } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const reason = REASONS[params.get("reason")];

  const [email, setEmail] = useState(params.get("email") || "");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState({});
  const [summary, setSummary] = useState({});
  const [serverError, setServerError] = useState("");
  const [sending, setSending] = useState(false);
  const summaryRef = useRef(null);
  const passwordRef = useRef(null);

  // Arriving with the email filled in (after sign-up): start at the password.
  useEffect(() => {
    if (params.get("email")) passwordRef.current?.focus();
  }, [params]);
  // After a submit with problems, the summary takes the focus (and is read out).
  useEffect(() => {
    if (Object.values(summary).some(Boolean)) summaryRef.current?.focus();
  }, [summary]);

  if (status === "in") return <Navigate to={next} replace />;

  const check = { email: () => checkEmail(email), password: () => checkRequired(password, "your password") };
  const values = { email, password };
  const onBlur = (field) => setErrors((e) => ({ ...e, [field]: onLeave(values[field], e[field], check[field]) }));
  // While typing, only clear an error already shown.
  const clearIfFixed = (field, value) =>
    errors[field] && setErrors((e) => ({ ...e, [field]: field === "email" ? checkEmail(value) : checkRequired(value, "your password") }));

  async function onSubmit(event) {
    event.preventDefault();
    if (sending) return;
    const found = { email: check.email(), password: check.password() };
    setErrors(found);
    setServerError("");
    if (found.email || found.password) {
      setSummary({ ...found });
      return;
    }
    setSummary({});
    setSending(true);
    try {
      await login(email.trim(), password);
      navigate(next, { replace: true });
    } catch (error) {
      setServerError(errorMessage(error));
      setPassword("");
      passwordRef.current?.focus();
    } finally {
      setSending(false);
    }
  }

  return (
    <AuthShell
      title="Log in"
      intro="Use the account you signed up with to open the dashboard, registers and analysis tools."
      footer={
        <>
          New to RailVigil?{" "}
          <Link to={`/signup${params.get("next") ? `?next=${encodeURIComponent(next)}` : ""}`} className={pageLinkClass}>
            Create an account
          </Link>
        </>
      }
    >
      {reason && <Notice tone={reason[0]}>{reason[1]}</Notice>}
      <ErrorSummary ref={summaryRef} errors={summary} labels={LABELS} idPrefix="login" />
      {serverError && <ErrorBanner>{serverError}</ErrorBanner>}
      <form onSubmit={onSubmit} noValidate className="space-y-5">
        <TextField
          id="login-email"
          label="Email"
          type="email"
          inputMode="email"
          autoComplete="email"
          autoFocus={!params.get("email")}
          value={email}
          onChange={(e) => {
            setEmail(e.target.value);
            clearIfFixed("email", e.target.value);
          }}
          onBlur={() => onBlur("email")}
          error={errors.email}
        />
        <PasswordField
          ref={passwordRef}
          id="login-password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => {
            setPassword(e.target.value);
            clearIfFixed("password", e.target.value);
          }}
          onBlur={() => onBlur("password")}
          error={errors.password}
        />
        <button type="submit" className={`${btn.primary} w-full`} aria-busy={sending} disabled={sending}>
          <LogIn className="h-4 w-4" aria-hidden />
          {sending ? "Logging in…" : "Log in"}
        </button>
      </form>
    </AuthShell>
  );
}
