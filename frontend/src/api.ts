import { useEffect, useState } from "react";

export interface Account {
  id: number;
  email: string;
  role: "user" | "admin";
  name: string;
}
export interface Session {
  access_token: string;
  user: Account;
}
export interface Show {
  id: number;
  code: string;
  name: string;
  category: string;
  venue: string;
  starts_at: string;
  ticket_price: number;
  seats_available: number;
  version: number;
}
export interface Booking {
  id: number;
  event: Show;
  tickets: number;
  unit_price: number;
  total_price: number;
  booked_at: string;
  status: "confirmed" | "cancelled";
  cancelled_at: string | null;
}

export const message = (e: unknown) =>
  e instanceof Error ? e.message : "Please try again.";

export async function api<T>(
  path: string,
  method = "GET",
  body?: unknown,
  key?: string,
  signal?: AbortSignal,
): Promise<T> {
  const token = sessionStorage.getItem("token");
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = "Bearer " + token;
  if (body) headers["Content-Type"] = "application/json";
  if (key) headers["Idempotency-Key"] = key;
  let r: Response;
  try {
    r = await fetch("/api" + path, {
      method,
      headers,
      signal,
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Connection lost. Check your network and try again.");
  }
  if (r.status === 401 && token && sessionStorage.getItem("token") === token)
    window.dispatchEvent(new Event("expired"));
  if (r.status === 204) return undefined as T;
  const result = await r.json().catch(() => null);
  if (!r.ok || result === null)
    throw new Error(
      result?.detail ||
        "The server could not finish your request. Please try again.",
    );
  return result;
}

// A stale search response must never replace the results of a newer query.
export function useList<T>(path: string, revision: number, delay = 0) {
  const [data, setData] = useState<T[]>([]);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  useEffect(() => {
    const controller = new AbortController();
    const { signal } = controller;
    setLoading(true);
    setError("");
    async function load() {
      try {
        const rows = await api<T[]>(path, "GET", undefined, undefined, signal);
        if (!signal.aborted) {
          setData(rows);
          setError("");
        }
      } catch (e) {
        if (!signal.aborted) setError(message(e));
      } finally {
        if (!signal.aborted) setLoading(false);
      }
    }
    const start = setTimeout(load, delay);
    const poll = setInterval(load, 30000);
    return () => {
      clearInterval(poll);
      clearTimeout(start);
      controller.abort();
    };
  }, [path, revision, delay]);
  return { data, error, loading };
}
