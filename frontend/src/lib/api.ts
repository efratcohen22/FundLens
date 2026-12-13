import { useQuery } from "@tanstack/react-query";

const BASE = "/api/v1";
// Optional. A token in a browser bundle is readable by everyone who can open the page,
// so this only suits a private deployment. See docs/SECURITY.md.
const TOKEN: string | undefined = import.meta.env.VITE_API_TOKEN;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (TOKEN) headers.set("Authorization", `Bearer ${TOKEN}`);
  let response: Response;
  try {
    response = await fetch(BASE + path, { ...init, headers });
  } catch {
    throw new ApiError("The FundLens API is not answering. Check that the backend is running.", 0);
  }
  if (!response.ok) {
    const body: unknown = await response.json().catch(() => null);
    const detail = body && typeof body === "object" && "detail" in body ? body.detail : null;
    // Behind the dev proxy a stopped backend arrives as an empty 500.
    const fallback = "The FundLens API is not answering. Check that the backend is running.";
    throw new ApiError(typeof detail === "string" ? detail : fallback, response.status);
  }
  return (await response.json()) as T;
}

/** Every page reads through this hook, so caching and retries behave the same everywhere. */
export function useApi<T>(path: string, search = "") {
  return useQuery<T, ApiError>({
    queryKey: [path, search],
    queryFn: ({ signal }) => request<T>(search ? `${path}?${search}` : path, { signal }),
  });
}

export const post = <T>(path: string, body: unknown) =>
  request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
