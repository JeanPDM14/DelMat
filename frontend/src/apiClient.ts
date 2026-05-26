export const DEFAULT_API_BASE_URL = "https://attempt-vii-perception-forward.trycloudflare.com";
export const LOCAL_API_BASE_URL = "http://127.0.0.1:8000";

export type ApiHealthResult = {
  ok: boolean;
  baseUrl: string;
  message: string;
};

type ApiFetchOptions = RequestInit & {
  strictBase?: boolean;
};

function browserIsLocal() {
  return typeof window !== "undefined" && ["localhost", "127.0.0.1", "::1"].includes(window.location.hostname);
}

function normalizeBaseUrl(baseUrl: string) {
  return baseUrl.trim().replace(/\/$/, "");
}

export function getStoredApiBaseUrl() {
  return localStorage.getItem("delmatApiBaseUrl") ?? "";
}

export function setStoredApiBaseUrl(baseUrl: string) {
  localStorage.setItem("delmatApiBaseUrl", normalizeBaseUrl(baseUrl));
}

export function clearStoredApiBaseUrl() {
  localStorage.removeItem("delmatApiBaseUrl");
}

export function resolveApiBaseUrl() {
  const stored = getStoredApiBaseUrl();
  if (stored) return stored;
  if (import.meta.env.VITE_API_URL) return String(import.meta.env.VITE_API_URL);
  if (browserIsLocal()) return "";
  return DEFAULT_API_BASE_URL;
}

function uniqueCandidates(values: Array<string | null | undefined>) {
  const normalized = values.map((value) => value === undefined || value === null ? null : normalizeBaseUrl(value));
  return normalized.filter((value, index, items): value is string => value !== null && items.indexOf(value) === index);
}

export function getApiBaseCandidates(preferredBaseUrl = resolveApiBaseUrl(), strictBase = false) {
  if (strictBase) return uniqueCandidates([preferredBaseUrl]);
  const stored = getStoredApiBaseUrl();
  return uniqueCandidates([
    preferredBaseUrl,
    stored || null,
    import.meta.env.VITE_API_URL ? String(import.meta.env.VITE_API_URL) : null,
    browserIsLocal() ? "" : null,
    LOCAL_API_BASE_URL,
    "http://localhost:8000",
    DEFAULT_API_BASE_URL,
  ]);
}

export async function apiFetch(path: string, options: ApiFetchOptions = {}, apiBaseUrl = resolveApiBaseUrl()) {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  const { strictBase, ...fetchOptions } = options;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...((fetchOptions.headers as Record<string, string> | undefined) ?? {}),
  };
  const token = localStorage.getItem("delmatAccessToken");
  if (token && !headers.Authorization) headers.Authorization = `Bearer ${token}`;

  const candidates = getApiBaseCandidates(apiBaseUrl, Boolean(strictBase));
  let lastError: unknown;
  for (const candidate of candidates) {
    try {
      const response = await fetch(`${candidate}${normalizedPath}`, { ...fetchOptions, headers });
      if (!response.ok && [404, 502, 503, 504].includes(response.status) && candidate !== candidates[candidates.length - 1]) {
        lastError = new Error(`${response.status} ${response.statusText}`);
        continue;
      }
      return response;
    } catch (error) {
      lastError = error;
    }
  }
  throw lastError instanceof Error ? lastError : new Error("No se pudo conectar con el API DelMat.");
}

export function apiAssetUrl(url?: string | null) {
  if (!url) return "";
  if (/^https?:\/\//i.test(url)) return url;
  const base = normalizeBaseUrl(resolveApiBaseUrl());
  return `${base}${url.startsWith("/") ? url : `/${url}`}`;
}

export async function requireOk(response: Response, fallback: string) {
  if (response.ok) return;
  let detail = fallback;
  try {
    const payload = await response.json();
    detail = typeof payload.detail === "string" ? payload.detail : JSON.stringify(payload.detail ?? payload);
  } catch {
    detail = response.statusText || fallback;
  }
  throw new Error(detail);
}

export async function checkApiHealth(baseUrl = resolveApiBaseUrl()): Promise<ApiHealthResult> {
  const normalizedBase = normalizeBaseUrl(baseUrl);
  try {
    const response = await apiFetch("/health", { strictBase: true }, normalizedBase);
    if (!response.ok) return { ok: false, baseUrl: normalizedBase, message: `HTTP ${response.status}` };
    const payload = await response.json().catch(() => ({}));
    return { ok: payload.status === "ok" || response.ok, baseUrl: normalizedBase, message: payload.status === "ok" ? "API saludable" : "API responde" };
  } catch (error) {
    return { ok: false, baseUrl: normalizedBase, message: error instanceof Error ? error.message : "API no alcanzable" };
  }
}

export async function validateAndStoreApiBaseUrl(baseUrl: string): Promise<ApiHealthResult> {
  const result = await checkApiHealth(baseUrl);
  if (result.ok) setStoredApiBaseUrl(result.baseUrl);
  return result;
}
