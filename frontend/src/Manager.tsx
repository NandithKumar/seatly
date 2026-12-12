import { useState, type FormEvent } from "react";
import {
  Plus,
  Pencil,
  Trash2,
  Armchair,
  CalendarDays,
  Ticket,
  IndianRupee,
} from "lucide-react";
import { api, message, type Show, useList } from "./api";
import { Details, Empty, Modal, Notice, localDate, money, photo } from "./ui";

type Action =
  | { kind: "new" }
  | { kind: "edit" | "seats" | "delete"; event: Show };
const labels = {
  new: "New event",
  edit: "Edit event",
  seats: "Add seats",
  delete: "Delete event",
};
const submitLabels = { ...labels, new: "Create event", edit: "Save changes" };

interface Summary extends Show {
  confirmed_tickets: number;
  booked_paise: number;
}

function Totals({ rows }: { rows: Summary[] }) {
  const seats = rows.reduce((n, r) => n + r.seats_available, 0);
  const booked = rows.reduce((n, r) => n + r.confirmed_tickets, 0);
  const paise = rows.reduce((n, r) => n + r.booked_paise, 0);
  const metrics = [
    { title: "Upcoming events", value: rows.length, Icon: CalendarDays },
    { title: "Tickets confirmed", value: booked, Icon: Ticket },
    { title: "Seats available", value: seats, Icon: Armchair },
    {
      title: "Booking value",
      value: paise ? money(paise / 100) : "₹0",
      Icon: IndianRupee,
    },
  ];
  return (
    <section className="metrics" aria-label="Event totals">
      {metrics.map(({ title, value, Icon }) => (
        <div key={title}>
          <span>
            <Icon />
          </span>
          <div>
            <p>{title}</p>
            <b>{value}</b>
          </div>
        </div>
      ))}
    </section>
  );
}

export function Manager({ query }: { query: string }) {
  const [revision, refresh] = useState(0);
  const [action, setAction] = useState<Action>();
  const { data, error, loading } = useList<Summary>(
    "/admin/events?q=" + encodeURIComponent(query),
    revision,
    150,
  );
  return (
    <>
      <div className="section-title">
        <h1>Manage events</h1>
        <button className="primary" onClick={() => setAction({ kind: "new" })}>
          <Plus />
          New event
        </button>
      </div>
      <Notice error={error} />
      {!error && (!loading || data.length > 0) && <Totals rows={data} />}
      {!data.length &&
        !error &&
        (loading ? (
          <p className="empty">Loading events…</p>
        ) : (
          <Empty title={query ? "No matching events" : "No upcoming events"}>
            <p>
              {query
                ? "Try another search."
                : "Create a new event to start taking bookings."}
            </p>
          </Empty>
        ))}
      <div className="grid gap-3">
        {data.map((e) => (
          <article key={e.id} className="manage-row">
            <img src={photo(e)} alt="" />
            <div className="flex-1 min-w-0">
              <small>
                {e.code} · {e.category}
              </small>
              <h3>{e.name}</h3>
              <Details event={e} />
            </div>
            <div className="inventory">
              <strong>{money(e.ticket_price)}</strong>
              <small>{e.seats_available} available</small>
            </div>
            <div className="row-actions">
              {(["seats", "edit", "delete"] as const).map((kind) => {
                const Icon =
                  kind === "seats"
                    ? Armchair
                    : kind === "edit"
                      ? Pencil
                      : Trash2;
                return (
                  <button
                    key={kind}
                    className={
                      kind === "seats"
                        ? "secondary"
                        : kind === "edit"
                          ? "iconbtn"
                          : "iconbtn danger-text"
                    }
                    title={labels[kind]}
                    aria-label={labels[kind]}
                    onClick={() => setAction({ kind, event: e })}
                  >
                    <Icon />
                    {kind === "seats" && "Add seats"}
                  </button>
                );
              })}
            </div>
          </article>
        ))}
      </div>
      {action && (
        <Editor
          action={action}
          close={() => {
            setAction(undefined);
            refresh((n) => n + 1);
          }}
        />
      )}
    </>
  );
}

function Editor({ action, close }: { action: Action; close: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const kind = action.kind;
  const show = action.kind === "new" ? undefined : action.event;
  async function submit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (busy) return;
    const form = Object.fromEntries(new FormData(e.currentTarget));
    const path = "/events" + (show ? "/" + show.id : "");
    setBusy(true);
    setError("");
    try {
      if (kind === "delete") await api(path, "DELETE");
      else if (kind === "seats")
        await api(path + "/add-seats", "POST", { seats: Number(form.seats) });
      else
        await api(path, show ? "PUT" : "POST", {
          ...form,
          version: show?.version,
          starts_at: new Date(String(form.starts_at)).toISOString(),
          ticket_price: Number(form.ticket_price),
          seats_available: Number(form.seats_available),
        });
      close();
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title={labels[kind]} close={close} busy={busy}>
      <form onSubmit={submit} className="grid gap-4">
        {kind === "delete" ? (
          <p>
            Remove <strong>{show?.name}</strong> from the catalogue? Events with
            confirmed bookings cannot be deleted.
          </p>
        ) : kind === "seats" ? (
          <>
            <p>
              <strong>{show?.name}</strong> · {show?.seats_available} available
            </p>
            <label>
              Seats to add
              <input
                name="seats"
                type="number"
                required
                min={1}
                max={1000000}
                step={1}
              />
            </label>
          </>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3">
              <label>
                Event code
                <input
                  name="code"
                  defaultValue={show?.code}
                  pattern="[0-9A-Za-z_\\-]+"
                  maxLength={40}
                  placeholder="GIG-01"
                  required
                />
              </label>
              <label>
                Category
                <input
                  name="category"
                  defaultValue={show?.category}
                  list="types"
                  maxLength={140}
                  placeholder="Concert"
                  required
                />
              </label>
              <datalist id="types">
                {["Concert", "Sports", "Comedy", "Theatre", "Conference"].map(
                  (x) => (
                    <option key={x}>{x}</option>
                  ),
                )}
              </datalist>
            </div>
            <label>
              Event name
              <input
                required
                name="name"
                maxLength={140}
                defaultValue={show?.name}
              />
            </label>
            <label>
              Venue
              <input
                required
                name="venue"
                maxLength={140}
                defaultValue={show?.venue}
                placeholder="Venue, city"
              />
            </label>
            <label>
              Starts at ({Intl.DateTimeFormat().resolvedOptions().timeZone})
              <input
                required
                name="starts_at"
                type="datetime-local"
                min={localDate(new Date())}
                defaultValue={
                  show ? localDate(new Date(show.starts_at)) : undefined
                }
              />
            </label>
            <div className="grid grid-cols-2 gap-3">
              <label>
                Ticket price (₹)
                <input
                  required
                  name="ticket_price"
                  type="number"
                  step=".01"
                  min="0"
                  max="9999999"
                  defaultValue={show?.ticket_price}
                />
              </label>
              <label>
                Available seats
                <input
                  required
                  name="seats_available"
                  type="number"
                  min={0}
                  max={1000000}
                  defaultValue={show?.seats_available}
                />
              </label>
            </div>
          </>
        )}
        <Notice error={error} />
        <div className="actions">
          <button
            className="secondary"
            type="button"
            disabled={busy}
            onClick={close}
          >
            Cancel
          </button>
          <button
            className={kind === "delete" ? "danger" : "primary"}
            disabled={busy}
          >
            {submitLabels[kind]}
          </button>
        </div>
      </form>
    </Modal>
  );
}
