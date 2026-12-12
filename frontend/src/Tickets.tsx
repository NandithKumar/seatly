import { useState, useRef } from "react";
import { Minus, Plus, Check, CalendarPlus, Ticket } from "lucide-react";
import { api, message, useList, type Show, type Booking } from "./api";
import {
  Modal,
  Details,
  Empty,
  Notice,
  money,
  photo,
  started,
  useStartBoundary,
  day,
  formatDate,
} from "./ui";

export function Reserve({ event, close }: { event: Show; close: () => void }) {
  const [count, setCount] = useState("1");
  const [receipt, setReceipt] = useState<Booking>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const retry = useRef({ count: "", key: "" });
  useStartBoundary([event]);
  const n = Number(count);
  const valid =
    Number.isInteger(n) &&
    n >= 1 &&
    n <= event.seats_available &&
    !started(event);
  const total = (Math.round(event.ticket_price * 100) * n) / 100;
  async function confirm() {
    if (!valid || busy) return;
    setBusy(true);
    setError("");
    try {
      if (retry.current.count !== count)
        retry.current = { count, key: crypto.randomUUID() };
      const result = await api<Booking>(
        "/events/" + event.id + "/book",
        "POST",
        { tickets: n, expected_price: event.ticket_price },
        retry.current.key,
      );
      setReceipt(result);
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal
      title={receipt ? "Booking confirmed" : "Book tickets"}
      close={close}
      busy={busy}
    >
      {receipt ? (
        <div className="text-center grid gap-4">
          <div className="success">
            <Check />
          </div>
          <p className="text-lg font-bold">{event.name}</p>
          <p>
            {receipt.tickets} {receipt.tickets === 1 ? "ticket" : "tickets"} ·{" "}
            {money(receipt.total_price)} · #
            {String(receipt.id).padStart(6, "0")}
          </p>
          <button
            className="primary"
            onClick={() => {
              close();
              location.hash = "bookings";
            }}
          >
            View my bookings
          </button>
        </div>
      ) : (
        <form
          className="grid gap-5"
          onSubmit={(e) => {
            e.preventDefault();
            confirm();
          }}
        >
          <div className="summary">
            <img src={photo(event)} alt="" />
            <div>
              <h3>{event.name}</h3>
              <Details event={event} />
            </div>
          </div>
          <div className="flex justify-between items-center gap-2">
            <div>
              <strong>Tickets</strong>
              <p className="muted">{event.seats_available} available</p>
            </div>
            <div className="stepper">
              <button
                type="button"
                disabled={busy || n <= 1}
                aria-label="Decrease tickets"
                onClick={() => setCount(String(n - 1))}
              >
                <Minus />
              </button>
              <input
                type="number"
                aria-label="Number of tickets"
                disabled={busy}
                value={count}
                min={1}
                max={event.seats_available}
                step={1}
                required
                onChange={(e) => setCount(e.target.value)}
              />
              <button
                type="button"
                disabled={busy || n >= event.seats_available}
                aria-label="Increase tickets"
                onClick={() => setCount(String(n + 1))}
              >
                <Plus />
              </button>
            </div>
          </div>
          <div className="bill">
            <div>
              <span>
                {money(event.ticket_price)} × {count || 0}
              </span>
              <strong>Total {valid ? money(total) : "—"}</strong>
            </div>
            <small>
              Cancel any time before the event starts. No payment is collected.
            </small>
          </div>
          {!valid && (
            <Notice
              error={
                started(event)
                  ? "This event has started."
                  : "Enter a whole number between 1 and " +
                    event.seats_available +
                    "."
              }
            />
          )}
          <Notice error={error} />
          <button className="primary" disabled={busy || !valid}>
            <Ticket />
            {busy ? "Booking…" : "Confirm booking"}
          </button>
        </form>
      )}
    </Modal>
  );
}

function calendar(b: Booking) {
  const stamp = (s: string) =>
    new Date(s)
      .toISOString()
      .replace(/[-:]/g, "")
      .replace(/\.\d{3}/, "");
  const protect = (s: string) =>
    s
      .replace(/\\/g, "\\\\")
      .replace(/\r?\n|\r/g, "\\n")
      .replace(/[,;]/g, "\\$&");
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Seatly//Tickets//EN",
    "BEGIN:VEVENT",
    "UID:" + b.event.code + "-" + b.id + "@seatly.local",
    "DTSTAMP:" + stamp(b.booked_at),
    "DTSTART:" + stamp(b.event.starts_at),
    "SUMMARY:" + protect(b.event.name),
    "LOCATION:" + protect(b.event.venue),
    "END:VEVENT",
    "END:VCALENDAR",
    "",
  ];
  const a = document.createElement("a");
  a.download = b.event.code + ".ics";
  a.href = URL.createObjectURL(
    new Blob([lines.join("\r\n")], { type: "text/calendar;charset=utf-8" }),
  );
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}

export function Bookings() {
  const [revision, refresh] = useState(0);
  const { data, loading, error } = useList<Booking>("/bookings/me", revision);
  const [target, setTarget] = useState<Booking>();
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState("");
  useStartBoundary(data.map((b) => b.event));
  async function cancel() {
    if (!target || busy) return;
    setBusy(true);
    try {
      await api("/bookings/" + target.id + "/cancel", "POST");
      setTarget(undefined);
      refresh((n) => n + 1);
    } catch (e) {
      setFailure(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="section-title">
        <h1>My bookings</h1>
        <a href="#discover" className="textbtn">
          Explore events
        </a>
      </div>
      <Notice error={error} />
      {!data.length &&
        !error &&
        (loading ? (
          <p className="empty">Loading tickets…</p>
        ) : (
          <Empty title="No tickets yet">
            <p>Book your first event to see it here.</p>
            <a className="primary" href="#discover">
              Discover events
            </a>
          </Empty>
        ))}
      <div className="grid gap-5">
        {data.map((b) => {
          const cancelled = b.status === "cancelled",
            past = started(b.event);
          return (
            <article className="receipt" key={b.id}>
              <img src={photo(b.event)} alt="" />
              <div className="receipt-main">
                <div className="flex gap-3 flex-wrap items-center mb-3">
                  <span
                    className={
                      "status " + (cancelled || past ? "inactive" : "")
                    }
                  >
                    {cancelled
                      ? "Cancelled"
                      : past
                        ? "Past event"
                        : "Confirmed"}
                  </span>
                  <small>
                    #{String(b.id).padStart(6, "0")} · Booked{" "}
                    {formatDate(b.booked_at, {
                      day: "numeric",
                      month: "short",
                      year: "numeric",
                    })}
                  </small>
                </div>
                <h2>{b.event.name}</h2>
                <Details event={b.event} />
              </div>
              <div className="receipt-side">
                <div className="flex justify-between items-center gap-3">
                  <span>
                    {b.tickets} × {money(b.unit_price)}
                  </span>
                  <b>{money(b.total_price)}</b>
                </div>
                {!cancelled && !past && (
                  <>
                    <button className="secondary" onClick={() => calendar(b)}>
                      <CalendarPlus />
                      Add to calendar
                    </button>
                    <button
                      className="danger-text"
                      onClick={() => {
                        setFailure("");
                        setTarget(b);
                      }}
                    >
                      Cancel booking
                    </button>
                  </>
                )}
                {cancelled && b.cancelled_at && (
                  <small>Cancelled {day(b.cancelled_at)}</small>
                )}
              </div>
            </article>
          );
        })}
      </div>
      {target && (
        <Modal
          title="Cancel booking?"
          busy={busy}
          close={() => setTarget(undefined)}
        >
          <p>
            This will release {target.tickets}{" "}
            {target.tickets === 1 ? "seat" : "seats"} for{" "}
            <b>{target.event.name}</b>. This cannot be undone.
          </p>
          <Notice
            error={started(target.event) ? "This event has started." : failure}
          />
          <div className="actions">
            <button
              className="secondary"
              disabled={busy}
              onClick={() => setTarget(undefined)}
            >
              Keep tickets
            </button>
            <button
              className="danger"
              disabled={busy || started(target.event)}
              onClick={cancel}
            >
              Yes, cancel
            </button>
          </div>
        </Modal>
      )}
    </>
  );
}
