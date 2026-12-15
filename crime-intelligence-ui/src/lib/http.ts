export class ApiError extends Error {
  status: number;
  code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
    this.name = "ApiError";
  }
}

export function isStatisticalEndpoint(endpoint: string): boolean {
  return /^\/(map-data|states|state\/|compare\/|api\/(dashboard|charts|state\/|graph\/|report|predict\/|threat-intelligence|executive-briefing|officer))/.test(
    endpoint,
  );
}

export interface SessionAdapter {
  token: () => Promise<string | null>;
  refresh: () => Promise<string | null>;
  expired: () => void;
}

export function createApiClient(
  base: string,
  session: SessionAdapter,
  fetcher: typeof fetch = fetch,
) {
  return async function request<T>(
    endpoint: string,
    options: RequestInit = {},
    protectedRoute = false,
    binary = false,
  ): Promise<T> {
    const perform = async (token: string | null) => {
      const headers = new Headers(options.headers);
      if (!(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
      if (token) headers.set("Authorization", `Bearer ${token}`);
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), 25000);
      try {
        return await fetcher(`${base}${endpoint}`, {
          ...options,
          headers,
          signal: controller.signal,
          credentials: "omit",
        });
      } finally {
        clearTimeout(timer);
      }
    };
    let token: string | null = null;
    try {
      token = protectedRoute ? await session.token() : null;
    } catch {
      session.expired();
      throw new ApiError(401, "AUTHENTICATION_REQUIRED", "Sign in to use this feature.");
    }
    if (protectedRoute && !token) {
      session.expired();
      throw new ApiError(401, "AUTHENTICATION_REQUIRED", "Sign in to use this feature.");
    }
    let response: Response;
    try {
      response = await perform(token);
      if (protectedRoute && response.status === 401) {
        token = await session.refresh();
        if (token) response = await perform(token);
      }
    } catch {
      throw new ApiError(
        503,
        "NETWORK_UNAVAILABLE",
        "Application service unavailable. Please retry.",
      );
    }
    if (!response.ok) {
      const payload = await response.json().catch(() => null);
      if (response.status === 401 && protectedRoute) session.expired();
      throw new ApiError(
        response.status,
        payload?.error?.code ?? "API_ERROR",
        payload?.error?.message ?? payload?.message ?? "Request failed.",
      );
    }
    return (binary ? await response.blob() : await response.json()) as T;
  };
}
