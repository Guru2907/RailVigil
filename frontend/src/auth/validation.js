// Checks run when a field is left and on submit. Each message says how to fix it.
export const PASSWORD_MIN = 8;

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export function checkEmail(value) {
  const v = (value || "").trim();
  if (!v) return "Enter your email address.";
  if (!EMAIL.test(v)) return "Enter an email address such as name@example.com.";
  return "";
}

export function checkRequired(value, what) {
  return (value || "").trim() ? "" : `Enter ${what}.`;
}

export function checkNewPassword(value) {
  if (!value) return `Choose a password of at least ${PASSWORD_MIN} characters.`;
  if (value.length < PASSWORD_MIN) return `Use at least ${PASSWORD_MIN} characters (${value.length} so far).`;
  if (value.length > 128) return "Use at most 128 characters.";
  return "";
}

// Leaving a field checks what was typed. An empty field is only reported on
// submit (no "required" errors for a field the person has merely passed through),
// unless it already shows an error.
export function onLeave(value, shownError, check) {
  if (!String(value || "").trim() && !shownError) return "";
  return check();
}

// Only the "next" pages inside the app are followed after login (no outside links).
export function safeNext(next) {
  return next && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/login") && !next.startsWith("/signup")
    ? next
    : "/dashboard";
}
