// Turning API errors into words for the person at the screen.

// A single sentence for a banner. FastAPI sends `detail` as a string for our
// own errors and as a list of field problems for validation errors.
export function errorMessage(error, fallback = "Something went wrong. Try again.") {
  if (!error?.response) return "The server could not be reached. Check that the backend is running, then try again.";
  const detail = error.response.data?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) return "Some fields need attention.";
  return fallback;
}

// { fieldName: "message" } from a 422 validation answer.
export function fieldErrors(error) {
  const detail = error?.response?.data?.detail;
  if (!Array.isArray(detail)) return {};
  const out = {};
  for (const item of detail) {
    const field = Array.isArray(item.loc) ? item.loc[item.loc.length - 1] : null;
    if (field && !out[field]) out[field] = String(item.msg || "").replace(/^Value error, /, "");
  }
  return out;
}
