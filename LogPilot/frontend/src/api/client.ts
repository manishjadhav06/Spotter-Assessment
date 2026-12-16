import { useAuthStore } from "../stores/authStore";
import type { PaginatedResponse } from "../types/api";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ??
  (import.meta.env.PROD ? "/api/v1" : "http://localhost:8000/api/v1")
).replace(/\/+$/, "");

export class ApiError extends Error {
  readonly status: number;
  readonly data: unknown;

  constructor(message: string, status: number, data: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.data = data;
  }
}

let refreshTask: Promise<string> | null = null;

function messageFromPayload(payload: unknown, fallback: string): string {
  if (typeof payload === "object" && payload !== null && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
  }
  if (typeof payload === "string" && payload.length > 0) return payload;
  if (typeof payload === "object" && payload !== null) {
    const fields = Object.entries(payload).flatMap(([field, value]) => {
      const messages = Array.isArray(value) ? value : [value];
      return messages
        .filter((message): message is string => typeof message === "string")
        .map((message) => `${field}: ${message}`);
    });
    if (fields.length > 0) return fields.join(" ");
  }
  return fallback;
}

async function readError(response: Response): Promise<ApiError> {
  const rawBody = await response.text();
  let payload: unknown = rawBody;
  if (rawBody) {
    try {
      payload = JSON.parse(rawBody) as unknown;
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
  }
  return new ApiError(
    messageFromPayload(payload, `Request failed (${response.status}).`),
    response.status,
    payload,
  );
}

async function refreshAccessToken(): Promise<string> {
  if (refreshTask) return refreshTask;

  refreshTask = (async () => {
    const refresh = useAuthStore.getState().refreshToken;
    if (!refresh) throw new Error("No refresh token is available.");

    const response = await fetch(`${API_BASE_URL}/auth/refresh/`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh }),
    });
    if (!response.ok) throw await readError(response);

    const tokens = (await response.json()) as {
      access: string;
      refresh?: string;
    };
    useAuthStore
      .getState()
      .setTokens(tokens.access, tokens.refresh ?? refresh);
    return tokens.access;
  })();

  try {
    return await refreshTask;
  } finally {
    refreshTask = null;
  }
}

async function authorizedFetch(
  path: string,
  init: RequestInit = {},
  retryAfterRefresh = true,
): Promise<Response> {
  const headers = new Headers(init.headers);
  const accessToken = useAuthStore.getState().accessToken;
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers,
  });

  const isAuthPath = path.startsWith("/auth/login/") ||
    path.startsWith("/auth/register/") ||
    path.startsWith("/auth/refresh/");
  if (response.status === 401 && retryAfterRefresh && !isAuthPath) {
    try {
      await refreshAccessToken();
    } catch {
      useAuthStore.getState().clear();
      throw new ApiError(
        "Your session has expired. Sign in again to continue.",
        401,
        null,
      );
    }
    return authorizedFetch(path, init, false);
  }

  if (!response.ok) throw await readError(response);
  return response;
}

export async function apiJson<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const response = await authorizedFetch(path, init);
  if (response.status === 204) return undefined as T;
  const body = await response.text();
  if (!body) return undefined as T;
  try {
    return JSON.parse(body) as T;
  } catch (error) {
    if (!(error instanceof SyntaxError)) throw error;
    throw new ApiError("The server returned an invalid response.", 502, body);
  }
}

export function apiGet<T>(path: string): Promise<T> {
  return apiJson<T>(path);
}

export function apiPost<T>(path: string, body: unknown): Promise<T> {
  return apiJson<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function apiPut<T>(path: string, body: unknown): Promise<T> {
  return apiJson<T>(path, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function apiPatch<T>(path: string, body: unknown): Promise<T> {
  return apiJson<T>(path, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export function apiDelete(path: string): Promise<void> {
  return apiJson<void>(path, { method: "DELETE" });
}

export async function apiBlob(path: string): Promise<Blob> {
  const response = await authorizedFetch(path);
  return response.blob();
}

export async function apiList<T>(path: string): Promise<T[]> {
  const baseUrl = new URL(API_BASE_URL, window.location.origin);
  const basePath = baseUrl.pathname.replace(/\/+$/, "");
  const results: T[] = [];
  let pagePath = path;

  for (let page = 0; page < 100; page += 1) {
    const data = await apiGet<PaginatedResponse<T> | T[]>(pagePath);
    if (Array.isArray(data)) return [...results, ...data];
    results.push(...data.results);
    if (!data.next) return results;

    const nextUrl = new URL(data.next, baseUrl);
    if (
      nextUrl.origin !== baseUrl.origin ||
      !nextUrl.pathname.startsWith(`${basePath}/`)
    ) {
      throw new ApiError("The API returned an invalid pagination link.", 502, data.next);
    }
    pagePath = `${nextUrl.pathname.slice(basePath.length)}${nextUrl.search}`;
  }

  throw new ApiError(
    "This list is larger than the frontend pagination limit.",
    413,
    null,
  );
}
