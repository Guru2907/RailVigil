import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, Clock, ImagePlus, KeyRound, LogOut, MapPinned, Save, Video } from "lucide-react";
import { changePassword, getMyActivity, updateMe } from "../../api/auth.js";
import { useAuth } from "../../auth/context.js";
import { checkNewPassword, checkRequired, onLeave, PASSWORD_MIN } from "../../auth/validation.js";
import { ErrorSummary, Notice, PasswordField, TextField } from "../../components/forms/Field.jsx";
import { btn, Card, EmptyState, ErrorBanner, KeyValue, linkClass, PageHeader, Skeleton } from "../../components/ui/index.jsx";
import { errorMessage, fieldErrors } from "../../utils/apiErrors.js";
import { formatDateTime, timeAgo } from "../../utils/formatDate.js";

const KIND_ICON = { photo: ImagePlus, video: Video, status_change: MapPinned };

function initialDetails(user) {
  return { full_name: user?.full_name || "", designation: user?.designation || "", division: user?.division || "" };
}

// Name, designation and division. Saved with a button; unsaved changes are
// shown next to it and the browser asks before the tab is closed.
function DetailsForm({ user, onSaved }) {
  const [form, setForm] = useState(() => initialDetails(user));
  const [error, setError] = useState("");
  const [serverError, setServerError] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedAt, setSavedAt] = useState(null);
  const dirty = useMemo(() => JSON.stringify(form) !== JSON.stringify(initialDetails(user)), [form, user]);

  useEffect(() => {
    if (!dirty) return undefined;
    const warn = (e) => {
      e.preventDefault();
      e.returnValue = "";
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [dirty]);

  const set = (field) => (e) => {
    const value = e.target.value;
    setForm((f) => ({ ...f, [field]: value }));
    setSavedAt(null);
    if (field === "full_name" && error) setError(checkRequired(value, "your full name"));
  };

  async function onSubmit(event) {
    event.preventDefault();
    if (saving) return;
    const nameError = checkRequired(form.full_name, "your full name");
    setError(nameError);
    setServerError("");
    if (nameError) {
      document.getElementById("profile-full_name")?.focus();
      return;
    }
    setSaving(true);
    try {
      const me = await updateMe({ full_name: form.full_name.trim(), designation: form.designation, division: form.division });
      onSaved(me);
      setForm(initialDetails(me));
      setSavedAt(new Date());
    } catch (err) {
      const byField = fieldErrors(err);
      if (byField.full_name) setError(byField.full_name);
      else setServerError(errorMessage(err));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Card title="Details" subtitle="Shown in site histories next to the changes you make.">
      {serverError && <ErrorBanner>{serverError} Your changes are still in the form.</ErrorBanner>}
      <form onSubmit={onSubmit} noValidate className="grid gap-5 sm:grid-cols-2">
        <TextField
          id="profile-full_name"
          label="Full name"
          autoComplete="name"
          maxLength={100}
          value={form.full_name}
          onChange={set("full_name")}
          onBlur={() => setError((shown) => onLeave(form.full_name, shown, () => checkRequired(form.full_name, "your full name")))}
          error={error}
          className="sm:col-span-2"
        />
        <TextField
          id="profile-designation"
          label="Designation"
          optional
          autoComplete="organization-title"
          placeholder="e.g. Section Engineer"
          maxLength={100}
          value={form.designation}
          onChange={set("designation")}
        />
        <TextField
          id="profile-division"
          label="Railway division"
          optional
          placeholder="e.g. Bengaluru, South Western Railway"
          maxLength={100}
          value={form.division}
          onChange={set("division")}
        />
        <TextField
          id="profile-email"
          label="Email"
          type="email"
          value={user.email}
          readOnlyReason="Your email is how you log in, so it cannot be changed here."
          className="sm:col-span-2"
        />
        <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
          <button type="submit" className={btn.primary} aria-busy={saving} disabled={saving}>
            <Save className="h-4 w-4" aria-hidden />
            {saving ? "Saving…" : "Save details"}
          </button>
          {dirty && !saving && (
            <button type="button" className={btn.ghost} onClick={() => setForm(initialDetails(user))}>
              Discard changes
            </button>
          )}
          <span className="text-xs text-muted" role="status" aria-live="polite">
            {dirty ? "Unsaved changes" : savedAt ? `Saved at ${savedAt.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}` : ""}
          </span>
        </div>
      </form>
    </Card>
  );
}

const PW_LABELS = { current: "Current password", next: "New password", confirm: "Repeat new password" };

function PasswordForm() {
  const [form, setForm] = useState({ current: "", next: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [summary, setSummary] = useState({});
  const [serverError, setServerError] = useState("");
  const [done, setDone] = useState(false);
  const [saving, setSaving] = useState(false);
  const summaryRef = useRef(null);
  useEffect(() => {
    if (Object.values(summary).some(Boolean)) summaryRef.current?.focus();
  }, [summary]);

  const check = {
    current: (f) => (f.current ? "" : "Enter your current password."),
    next: (f) => checkNewPassword(f.next) || (f.next && f.next === f.current ? "Choose a password different from the current one." : ""),
    confirm: (f) => (!f.confirm ? "Type the new password again." : f.confirm !== f.next ? "The two new passwords are different. Type it again." : ""),
  };
  const onChange = (field) => (e) => {
    const next = { ...form, [field]: e.target.value };
    setForm(next);
    setDone(false);
    if (errors[field]) setErrors((x) => ({ ...x, [field]: check[field](next) }));
  };
  const onBlur = (field) => () => setErrors((x) => ({ ...x, [field]: onLeave(form[field], x[field], () => check[field](form)) }));

  async function onSubmit(event) {
    event.preventDefault();
    if (saving) return;
    const found = Object.fromEntries(Object.keys(check).map((f) => [f, check[f](form)]));
    setErrors(found);
    setServerError("");
    if (Object.values(found).some(Boolean)) {
      setSummary({ ...found });
      return;
    }
    setSummary({});
    setSaving(true);
    try {
      await changePassword(form.current, form.next);
      setForm({ current: "", next: "", confirm: "" });
      setDone(true);
    } catch (err) {
      const message = errorMessage(err);
      if (/current password/i.test(message)) {
        setErrors((x) => ({ ...x, current: message }));
        document.getElementById("password-current")?.focus();
      } else {
        setServerError(message);
      }
    } finally {
      setSaving(false);
    }
  }

  const field = (name, props) => ({
    id: `password-${name}`,
    label: PW_LABELS[name],
    value: form[name],
    onChange: onChange(name),
    onBlur: onBlur(name),
    error: errors[name],
    ...props,
  });

  return (
    <Card title="Password" subtitle="Changing it logs you out on every other device.">
      {done && <Notice tone="success">Password changed. You stay logged in here; other devices have been logged out.</Notice>}
      <ErrorSummary ref={summaryRef} errors={summary} labels={PW_LABELS} idPrefix="password" />
      {serverError && <ErrorBanner>{serverError}</ErrorBanner>}
      <form onSubmit={onSubmit} noValidate className="grid gap-5 sm:grid-cols-2">
        <PasswordField {...field("current", { autoComplete: "current-password" })} />
        <div className="hidden sm:block" aria-hidden />
        <PasswordField {...field("next", { autoComplete: "new-password", hint: `At least ${PASSWORD_MIN} characters.` })} />
        <PasswordField {...field("confirm", { autoComplete: "new-password" })} />
        <div className="sm:col-span-2">
          <button type="submit" className={btn.secondary} aria-busy={saving} disabled={saving}>
            <KeyRound className="h-4 w-4" aria-hidden />
            {saving ? "Changing…" : "Change password"}
          </button>
        </div>
      </form>
    </Card>
  );
}

function ActivityCard() {
  const [data, setData] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let cancelled = false;
    getMyActivity(10)
      .then((d) => !cancelled && setData(d))
      .catch(() => !cancelled && setFailed(true));
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <Card title="Your activity" subtitle="Uploads and site reviews made under your account." bodyClass="p-0">
      {failed ? (
        <div className="p-6">
          <ErrorBanner>Your activity could not be loaded. Reload the page to try again.</ErrorBanner>
        </div>
      ) : !data ? (
        <div className="space-y-3 p-6" role="status" aria-label="Loading your activity">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-5 w-full" />
          ))}
        </div>
      ) : (
        <>
          <dl className="grid grid-cols-3 divide-x divide-line border-b border-line">
            {[
              ["Photos", data.photos],
              ["Videos", data.videos],
              ["Site reviews", data.status_changes],
            ].map(([label, value]) => (
              <div key={label} className="px-5 py-4">
                <dt className="text-xs text-muted">{label}</dt>
                <dd className="tabular mt-1 text-2xl font-semibold">{value}</dd>
              </div>
            ))}
          </dl>
          {data.recent.length === 0 ? (
            <EmptyState
              icon={Activity}
              title="Nothing yet"
              action={
                <Link to="/encroachment/upload" className={btn.secondary}>
                  <ImagePlus className="h-4 w-4" aria-hidden />
                  Analyse a photo
                </Link>
              }
            >
              Photos and videos you upload, and sites you move along the review workflow, appear here.
            </EmptyState>
          ) : (
            <ol className="divide-y divide-line/70">
              {data.recent.map((item, i) => {
                const Icon = KIND_ICON[item.kind] || Activity;
                return (
                  <li key={`${item.kind}-${item.created_at}-${i}`} className="flex items-start gap-3 px-5 py-3 text-sm">
                    <Icon className="mt-0.5 h-4 w-4 shrink-0 text-muted" aria-hidden />
                    <div className="min-w-0 flex-1">
                      {item.link ? (
                        <Link to={item.link} className={`${linkClass} break-words`}>
                          {item.title}
                        </Link>
                      ) : (
                        <span className="break-words">{item.title}</span>
                      )}
                      {item.detail && <p className="mt-0.5 truncate text-xs text-muted">{item.detail}</p>}
                    </div>
                    <time dateTime={item.created_at} title={formatDateTime(item.created_at)} className="shrink-0 text-xs text-muted">
                      {timeAgo(item.created_at)}
                    </time>
                  </li>
                );
              })}
            </ol>
          )}
        </>
      )}
    </Card>
  );
}

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const [loggingOut, setLoggingOut] = useState(false);

  return (
    <>
      <PageHeader
        crumbs={[["Dashboard", "/dashboard"], ["Profile"]]}
        title="Your profile"
        description="Your details, your password and what you have done in RailVigil."
      />
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_380px]">
        <div className="grid min-w-0 content-start gap-6">
          <DetailsForm key={user.id} user={user} onSaved={setUser} />
          <PasswordForm />
        </div>
        <div className="grid min-w-0 content-start gap-6">
          <Card title="Account">
            <KeyValue
              rows={[
                ["Member since", formatDateTime(user.created_at)],
                ["Last login", user.last_login_at ? formatDateTime(user.last_login_at) : "–"],
              ]}
            />
            <p className="mt-4 flex items-start gap-2 text-xs text-muted">
              <Clock className="mt-px h-3.5 w-3.5 shrink-0" aria-hidden />
              A session ends after 30 minutes without activity, and after 8 hours at most.
            </p>
            <button
              type="button"
              className={`${btn.secondary} mt-5 w-full`}
              disabled={loggingOut}
              aria-busy={loggingOut}
              onClick={() => {
                setLoggingOut(true);
                logout();
              }}
            >
              <LogOut className="h-4 w-4" aria-hidden />
              {loggingOut ? "Logging out…" : "Log out on every device"}
            </button>
          </Card>
          <ActivityCard />
        </div>
      </div>
    </>
  );
}
