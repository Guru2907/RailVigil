import { useEffect, useRef, useState } from "react";
import { Link, Navigate, useNavigate, useSearchParams } from "react-router-dom";
import { UserPlus } from "lucide-react";
import { signup } from "../../api/auth.js";
import { useAuth } from "../../auth/context.js";
import { checkEmail, checkNewPassword, checkRequired, onLeave, PASSWORD_MIN, safeNext } from "../../auth/validation.js";
import { ErrorSummary, PasswordField, TextField } from "../../components/forms/Field.jsx";
import { btn, ErrorBanner, pageLinkClass } from "../../components/ui/index.jsx";
import { errorMessage, fieldErrors } from "../../utils/apiErrors.js";
import { AuthShell } from "./Login.jsx";

const LABELS = { full_name: "Full name", email: "Email", password: "Password", designation: "Designation", division: "Railway division" };
const REQUIRED = ["full_name", "email", "password"];

export default function Signup() {
  const { status } = useAuth();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [form, setForm] = useState({ full_name: "", email: "", password: "", designation: "", division: "" });
  const [errors, setErrors] = useState({});
  const [summary, setSummary] = useState({});
  const [serverError, setServerError] = useState("");
  const [sending, setSending] = useState(false);
  const summaryRef = useRef(null);
  useEffect(() => {
    if (Object.values(summary).some(Boolean)) summaryRef.current?.focus();
  }, [summary]);

  if (status === "in") return <Navigate to={safeNext(params.get("next"))} replace />;

  const check = {
    full_name: (v) => checkRequired(v, "your full name"),
    email: (v) => checkEmail(v),
    password: (v) => checkNewPassword(v),
    designation: () => "",
    division: () => "",
  };
  const onBlur = (field) => setErrors((e) => ({ ...e, [field]: onLeave(form[field], e[field], () => check[field](form[field])) }));
  const onChange = (field) => (event) => {
    const value = event.target.value;
    setForm((f) => ({ ...f, [field]: value }));
    if (errors[field]) setErrors((e) => ({ ...e, [field]: check[field](value) }));
  };

  async function onSubmit(event) {
    event.preventDefault();
    if (sending) return;
    const found = Object.fromEntries(REQUIRED.map((f) => [f, check[f](form[f])]));
    setErrors(found);
    setServerError("");
    if (Object.values(found).some(Boolean)) {
      setSummary({ ...found });
      return;
    }
    setSummary({});
    setSending(true);
    try {
      await signup({ ...form, email: form.email.trim() });
      // Sign-up never logs in and answers the same for a new or a taken email.
      const next = params.get("next");
      navigate(`/login?reason=signed-up&email=${encodeURIComponent(form.email.trim())}${next ? `&next=${encodeURIComponent(next)}` : ""}`, { replace: true });
    } catch (error) {
      const byField = fieldErrors(error);
      if (Object.keys(byField).length) {
        setErrors((e) => ({ ...e, ...byField }));
        setSummary({ ...byField });
      } else {
        setServerError(errorMessage(error));
      }
    } finally {
      setSending(false);
    }
  }

  const field = (name, props) => ({
    id: `signup-${name}`,
    value: form[name],
    onChange: onChange(name),
    onBlur: () => onBlur(name),
    error: errors[name],
    ...props,
  });

  return (
    <AuthShell
      title="Create an account"
      intro="An account lets you upload photographs and video, review sites and keep a record of what you changed."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className={pageLinkClass}>
            Log in
          </Link>
        </>
      }
    >
      <ErrorSummary ref={summaryRef} errors={summary} labels={LABELS} idPrefix="signup" />
      {serverError && <ErrorBanner>{serverError}</ErrorBanner>}
      <form onSubmit={onSubmit} noValidate className="space-y-5">
        <TextField {...field("full_name", { label: "Full name", autoComplete: "name", autoFocus: true, maxLength: 100 })} />
        <TextField {...field("email", { label: "Email", type: "email", inputMode: "email", autoComplete: "email" })} />
        <PasswordField
          {...field("password", { autoComplete: "new-password", hint: `At least ${PASSWORD_MIN} characters. A short sentence is easy to remember.` })}
        />
        <TextField
          {...field("designation", { label: "Designation", optional: true, autoComplete: "organization-title", placeholder: "e.g. Section Engineer", maxLength: 100 })}
        />
        <TextField
          {...field("division", { label: "Railway division", optional: true, placeholder: "e.g. Bengaluru, South Western Railway", maxLength: 100 })}
        />
        <button type="submit" className={`${btn.primary} w-full`} aria-busy={sending} disabled={sending}>
          <UserPlus className="h-4 w-4" aria-hidden />
          {sending ? "Creating account…" : "Create account"}
        </button>
      </form>
    </AuthShell>
  );
}
