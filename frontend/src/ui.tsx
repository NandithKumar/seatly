import { useEffect, useRef, useState, type ReactNode } from "react";
import { X, CalendarDays, MapPin } from "lucide-react";
import type { Show } from "./api";

export const money = (amount: number) =>
  amount === 0
    ? "Free"
    : "₹" +
      amount.toLocaleString("en-IN", {
        maximumFractionDigits: 2,
        minimumFractionDigits: Number.isInteger(amount) ? 0 : 2,
      });
export const formatDate = (s: string, options: Intl.DateTimeFormatOptions) =>
  new Intl.DateTimeFormat("en-IN", options).format(new Date(s));
export const day = (s: string) =>
  formatDate(s, { weekday: "short", month: "short", day: "numeric" });
export const time = (s: string) =>
  formatDate(s, {
    hour: "numeric",
    minute: "2-digit",
    hour12: true,
  }).toUpperCase();
export const started = (show: Show) => Date.parse(show.starts_at) <= Date.now();
// Render at the next start boundary, independently of the network refresh.
export function useStartBoundary(shows: Show[]) {
  const [tick, redraw] = useState(0);
  const now = Date.now();
  let next = Infinity;
  for (const e of shows) {
    const at = Date.parse(e.starts_at);
    if (at > now && at < next) next = at;
  }
  useEffect(() => {
    if (!Number.isFinite(next)) return;
    const delay = Math.min(2_000_000_000, Math.max(0, next - Date.now()));
    const timer = window.setTimeout(() => redraw((n) => n + 1), delay);
    return () => window.clearTimeout(timer);
  }, [next, tick]);
}
export const localDate = (d: Date) =>
  new Date(d.getTime() - d.getTimezoneOffset() * 60000)
    .toISOString()
    .slice(0, 16);
const covers = [
  "echo",
  "derby",
  "after",
  "shift",
  "stage",
  "neon",
  "run",
  "indie",
  "summit",
  "ballet",
  "sat",
  "prism",
];
const fallback: Record<string, string> = {
  concert: "indie",
  sports: "derby",
  comedy: "after",
  conference: "shift",
  theatre: "stage",
};
export function photo(e: Show) {
  const code = e.code.toLowerCase();
  return (
    "/photos/" +
    (covers.includes(code)
      ? code
      : (fallback[e.category.toLowerCase()] ?? "lights")) +
    ".jpg"
  );
}
export function Logo() {
  return (
    <span className="logo">
      <img alt="" width="40" height="40" src="/mark.svg" />
      Seatly
    </span>
  );
}
export function Details({ event }: { event: Show }) {
  return (
    <div className="details">
      <span>
        <CalendarDays />
        {day(event.starts_at)} · {time(event.starts_at)}
      </span>
      <span>
        <MapPin />
        {event.venue}
      </span>
    </div>
  );
}
export function Notice({ error }: { error?: string }) {
  return error ? (
    <div role="alert" className="notice">
      {error}
    </div>
  ) : null;
}
export function Modal({
  title,
  close,
  children,
  busy = false,
}: {
  title: string;
  close: () => void;
  children: ReactNode;
  busy?: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const el = dialog.current!;
    el.showModal();
    return () => el.close();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-labelledby="dialogtitle"
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
      onClick={(e) => {
        if (!busy && e.target === dialog.current) close();
      }}
    >
      <div className="panel">
        <div className="flex justify-between items-center mb-5">
          <h2 id="dialogtitle">{title}</h2>
          <button
            type="button"
            aria-label="Close dialog"
            disabled={busy}
            className="iconbtn"
            onClick={close}
          >
            <X />
          </button>
        </div>
        {children}
      </div>
    </dialog>
  );
}
export function Empty({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <div className="empty">
      <h2>{title}</h2>
      {children}
    </div>
  );
}
