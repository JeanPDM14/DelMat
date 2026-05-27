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

// ---------------------------------------------------------------------------
// Refresh transparente
// ---------------------------------------------------------------------------
//
// El backend setea un cookie httpOnly `delmat_refresh` con path=/api/auth en
// el login. Cuando el access token expira (401), apiFetch llama una sola vez
// a POST /api/auth/refresh, guarda el nuevo access y reintenta la request.
// El lock module-level evita que multiples calls concurrentes lancen N
// refreshes (todos esperan al mismo promise).

const ACCESS_TOKEN_KEY = "delmatAccessToken";
let _refreshInFlight: Promise<boolean> | null = null;

export function getAccessToken(): string | null {
  return localStorage.getItem(ACCESS_TOKEN_KEY);
}
export function setAccessToken(token: string) {
  localStorage.setItem(ACCESS_TOKEN_KEY, token);
}
export function clearAccessToken() {
  localStorage.removeItem(ACCESS_TOKEN_KEY);
}

async function _tryRefresh(baseUrl: string): Promise<boolean> {
  if (_refreshInFlight) return _refreshInFlight;
  _refreshInFlight = (async () => {
    try {
      const response = await fetch(`${baseUrl}/api/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
      });
      if (!response.ok) return false;
      const body = await response.json().catch(() => null);
      if (body && typeof body.access_token === "string") {
        setAccessToken(body.access_token);
        return true;
      }
      return false;
    } catch {
      return false;
    } finally {
      _refreshInFlight = null;
    }
  })();
  return _refreshInFlight;
}

function _dispatchLogout() {
  if (typeof window !== "undefined" && typeof window.dispatchEvent === "function") {
    window.dispatchEvent(new CustomEvent("delmat:logout"));
  }
}

export async function apiFetch(path: string, options: ApiFetchOptions = {}, apiBaseUrl = resolveApiBaseUrl()) {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  const isFormData = typeof FormData !== "undefined" && options.body instanceof FormData;
  const { strictBase, ...fetchOptions } = options;
  const headers: Record<string, string> = {
    ...(isFormData ? {} : { "Content-Type": "application/json" }),
    ...((fetchOptions.headers as Record<string, string> | undefined) ?? {}),
  };
  const token = getAccessToken();
  if (token && !headers.Authorization) headers.Authorization = `Bearer ${token}`;

  // credentials:"include" para que la cookie de refresh viaje a /api/auth/*
  // (path estricto). Para otros paths no causa filtrado de cookies del backend
  // porque el backend solo setea cookie con path=/api/auth.
  const fetchInit: RequestInit = { ...fetchOptions, headers, credentials: "include" };

  const candidates = getApiBaseCandidates(apiBaseUrl, Boolean(strictBase));
  let lastError: unknown;
  for (const candidate of candidates) {
    try {
      let response = await fetch(`${candidate}${normalizedPath}`, fetchInit);

      // Si el access token expiro, intentamos refresh transparente UNA vez.
      if (response.status === 401 && token && !normalizedPath.startsWith("/api/auth/")) {
        const refreshed = await _tryRefresh(candidate);
        if (refreshed) {
          const newToken = getAccessToken();
          if (newToken) headers.Authorization = `Bearer ${newToken}`;
          response = await fetch(`${candidate}${normalizedPath}`, { ...fetchInit, headers });
        } else {
          clearAccessToken();
          _dispatchLogout();
        }
      }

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

// ---------------------------------------------------------------------------
// Helpers de auth para que App.tsx no maneje fetch crudo
// ---------------------------------------------------------------------------

export async function loginRequest(email: string, password: string) {
  const base = normalizeBaseUrl(resolveApiBaseUrl());
  const response = await fetch(`${base}/api/auth/login`, {
    method: "POST",
    credentials: "include",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  if (!response.ok) {
    let detail = response.statusText || "Error al iniciar sesion.";
    try {
      const body = await response.json();
      if (typeof body?.detail === "string") detail = body.detail;
    } catch {
      // ignore
    }
    throw new Error(detail);
  }
  const body = await response.json();
  if (typeof body?.access_token === "string") setAccessToken(body.access_token);
  return body;
}

export async function logoutRequest() {
  const base = normalizeBaseUrl(resolveApiBaseUrl());
  try {
    await fetch(`${base}/api/auth/logout`, {
      method: "POST",
      credentials: "include",
    });
  } catch {
    // El logout local debe completar aunque el server no responda.
  } finally {
    clearAccessToken();
  }
}

export function onForcedLogout(handler: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  const listener = () => handler();
  window.addEventListener("delmat:logout", listener);
  return () => window.removeEventListener("delmat:logout", listener);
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
