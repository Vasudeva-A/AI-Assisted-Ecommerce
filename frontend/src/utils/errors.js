export class ApiError extends Error {
  constructor(message, status, fields = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fields = fields;
  }
}

export function parseApiError(payload, status) {
  if (!payload || typeof payload !== "object") {
    return new ApiError("Request failed. Please try again.", status);
  }
  if (typeof payload.detail === "string") {
    return new ApiError(payload.detail, status);
  }
  const fields = {};
  let firstMessage = null;
  for (const [key, value] of Object.entries(payload)) {
    const text = Array.isArray(value) ? value.join(" ") : String(value);
    fields[key] = text;
    if (!firstMessage) {
      firstMessage = text;
    }
  }
  return new ApiError(firstMessage || "Please check your input and try again.", status, fields);
}
