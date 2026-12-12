import { useState, useEffect } from "react";
import {
  ArrowUpRight,
  ChevronLeft,
  ChevronRight,
  Heart,
  SlidersHorizontal,
  ArrowUpDown,
  Sparkles,
  MapPin,
  Music2,
  Trophy,
  Mic,
  Videotape,
  Theater,
  LayoutGrid,
  Tag,
} from "lucide-react";
import { type Account, type Show, useList } from "./api";
import {
  Details,
  Empty,
  Modal,
  Notice,
  formatDate,
  money,
  photo,
  started,
  useStartBoundary,
  time,
} from "./ui";
import { Reserve } from "./Tickets";

const icons: Record<string, typeof Music2> = {
  "All events": LayoutGrid,
  Concert: Music2,
  Sports: Trophy,
  Comedy: Mic,
  Conference: Videotape,
  Theatre: Theater,
};
const base = {
  venue: "",
  date_from: "",
  date_to: "",
  min_price: "",
  max_price: "",
  saved: false,
  available: false,
};
type Filters = typeof base;

function filterPath(query: string, category: string, filters: Filters) {
  const { venue, date_from, date_to, min_price, max_price } = filters;
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries({
    q: query.trim(),
    category,
    venue,
    min_price,
    max_price,
  }))
    if (value) params.set(key, value);
  if (date_from)
    params.set("date_from", new Date(date_from + "T00:00:00").toISOString());
  if (date_to)
    params.set("date_to", new Date(date_to + "T23:59:59.999").toISOString());
  return params.size ? "/events/search?" + params : "/events";
}

export function Discover({
  query,
  clearQuery,
  account,
}: {
  query: string;
  clearQuery: () => void;
  account: Account;
}) {
  const [category, setCategory] = useState("");
  const [filters, setFilters] = useState(base);
  const [sort, setSort] = useState("Soonest");
  const [filterOpen, setFilterOpen] = useState(false);
  const [selected, setSelected] = useState<Show>();
  const [revision, refresh] = useState(0);
  const key = "seatly-saved-" + account.id + "-" + account.email;
  const [saved, setSaved] = useState<number[]>(() =>
    JSON.parse(localStorage.getItem(key) || "[]"),
  );
  const [categories, setCategories] = useState<string[]>([]);
  const path = filterPath(query, category, filters);
  const { data, error, loading } = useList<Show>(
    path,
    revision,
    query ? 180 : 0,
  );
  useStartBoundary(data);
  const count = Object.values(filters).filter(Boolean).length;
  const filtered = !!(query || category || count);
  useEffect(() => {
    if (!loading && !error && path === "/events")
      setCategories([...new Set(data.map((x) => x.category))]);
  }, [path, loading, error, data]);
  const shows = data.filter(
    (s) =>
      (!filters.available || s.seats_available > 0) &&
      (!filters.saved || saved.includes(s.id)),
  );
  if (sort !== "Soonest")
    shows.sort(
      (a, b) =>
        (a.ticket_price - b.ticket_price) *
        (sort === "Price: low to high" ? 1 : -1),
    );
  function toggle(id: number) {
    const next = saved.includes(id)
      ? saved.filter((i) => i !== id)
      : [...saved, id];
    setSaved(next);
    localStorage.setItem(key, JSON.stringify(next));
  }
  function clear() {
    setFilters(base);
    setCategory("");
    clearQuery();
  }
  return (
    <>
      {!filtered && data.length > 0 && (
        <Feature events={data} book={setSelected} />
      )}
      <div className="section-title">
        <h1>Explore events</h1>
        <div className="tools">
          <button
            className={"secondary " + (count ? "picked" : "")}
            onClick={() => setFilterOpen(true)}
          >
            <SlidersHorizontal />
            Filters{count ? " (" + count + ")" : ""}
          </button>
          <div className="sort">
            <ArrowUpDown />
            <select
              aria-label="Sort events"
              value={sort}
              onChange={(e) => setSort(e.target.value)}
            >
              <option>Soonest</option>
              <option>Price: low to high</option>
              <option>Price: high to low</option>
            </select>
          </div>
        </div>
      </div>
      <div className="chips">
        {["", ...categories].map((c) => {
          const label = c || "All events",
            Icon = Object.hasOwn(icons, label) ? icons[label] : Tag;
          return (
            <button
              key={c}
              aria-pressed={category === c}
              onClick={() => setCategory(c)}
            >
              <Icon />
              {label}
            </button>
          );
        })}
      </div>
      {filtered && (
        <div className="flex justify-between items-center mb-4">
          <p className="muted" role="status">
            {loading
              ? "Searching…"
              : shows.length +
                " matching " +
                (shows.length === 1 ? "event" : "events")}
          </p>
          <button className="textbtn" onClick={clear}>
            Clear filters
          </button>
        </div>
      )}
      <Notice error={error} />
      {error ? (
        <button className="textbtn" onClick={() => refresh((n) => n + 1)}>
          Try again
        </button>
      ) : loading && data.length === 0 ? (
        <p className="empty">Loading events…</p>
      ) : !shows.length ? (
        <Empty title={filtered ? "No matching events" : "No upcoming events"}>
          <p>
            {filtered
              ? "Try another search or clear the filters."
              : "New events will appear here once published."}
          </p>
        </Empty>
      ) : (
        <div className="cards grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-5">
          {shows.map((s) => (
            <EventCard
              key={s.id}
              event={s}
              saved={saved.includes(s.id)}
              toggle={() => toggle(s.id)}
              book={() => setSelected(s)}
            />
          ))}
        </div>
      )}
      {filterOpen && (
        <FilterSheet
          value={filters}
          close={() => setFilterOpen(false)}
          apply={setFilters}
        />
      )}
      {selected && (
        <Reserve
          event={selected}
          close={() => {
            setSelected(undefined);
            refresh((n) => n + 1);
          }}
        />
      )}
    </>
  );
}

function Feature({
  events,
  book,
}: {
  events: Show[];
  book: (e: Show) => void;
}) {
  const [slide, setSlide] = useState(0);
  const featured = ["NEON", "DERBY", "SHIFT"]
    .map((code) => events.find((e) => e.code === code))
    .filter((e): e is Show => !!e);
  const deck = [...new Set([...featured, ...events])].slice(0, 3);
  const index = slide % deck.length;
  const event = deck[index];
  return (
    <section className="hero" aria-label="Featured events">
      <img className="backdrop" key={event.id} src={photo(event)} alt="" />
      <div className="hero-text">
        <span className="eyebrow">
          <Sparkles size={15} fill="currentColor" /> Featured event
        </span>
        <h2>{event.name}</h2>
        <Details event={event} />
        <div className="cta">
          <button
            disabled={!event.seats_available || started(event)}
            onClick={() => book(event)}
          >
            {started(event)
              ? "Started"
              : event.seats_available
                ? "Book tickets"
                : "Sold out"}{" "}
            <ArrowUpRight />
          </button>
          <span>
            {event.ticket_price ? "From " : ""}
            <strong>{money(event.ticket_price)}</strong>
          </span>
        </div>
      </div>
      {deck.length > 1 && (
        <div className="carousel">
          <div>
            {deck.map((s, i) => (
              <i className={index === i ? "on" : ""} key={s.id} />
            ))}
          </div>
          <button
            aria-label="Previous event"
            onClick={() => setSlide((index + deck.length - 1) % deck.length)}
          >
            <ChevronLeft />
          </button>
          <button
            aria-label="Next event"
            onClick={() => setSlide((index + 1) % deck.length)}
          >
            <ChevronRight />
          </button>
        </div>
      )}
    </section>
  );
}

function EventCard({
  event: e,
  saved,
  toggle,
  book,
}: {
  event: Show;
  saved: boolean;
  toggle: () => void;
  book: () => void;
}) {
  const seats = e.seats_available;
  return (
    <article className="event-card">
      <div className="cover">
        <img src={photo(e)} loading="lazy" alt="" />
        <time dateTime={e.starts_at}>
          <small>
            {formatDate(e.starts_at, { month: "short" }).slice(0, 3)}
          </small>
          {formatDate(e.starts_at, { day: "2-digit" })}
        </time>
        <button
          aria-label={(saved ? "Unsave " : "Save ") + e.name}
          aria-pressed={saved}
          onClick={toggle}
        >
          <Heart fill={saved ? "currentColor" : "none"} />
        </button>
      </div>
      <div className="info">
        <p className="kicker">
          <strong>{e.category}</strong>
          <span>·</span>
          {time(e.starts_at)}
        </p>
        <h2>{e.name}</h2>
        <p className="place">
          <MapPin />
          {e.venue}
        </p>
        <div className="price">
          <div>
            <b>{money(e.ticket_price)}</b>
            <small className={seats <= 20 ? "low" : ""}>
              {seats
                ? seats + (seats === 1 ? " seat" : " seats") + " left"
                : "No seats left"}
            </small>
          </div>
          <button
            className="primary"
            disabled={started(e) || seats === 0}
            onClick={book}
          >
            {started(e) ? "Started" : seats === 0 ? "Sold out" : "Book"}
          </button>
        </div>
      </div>
    </article>
  );
}

function FilterSheet({
  value,
  close,
  apply,
}: {
  value: Filters;
  close: () => void;
  apply: (f: Filters) => void;
}) {
  const [f, set] = useState(value);
  const [error, setError] = useState("");
  const fields = [
    ["date_from", "From", "date"],
    ["date_to", "Until", "date"],
    ["min_price", "Min price (₹)", "number"],
    ["max_price", "Max price (₹)", "number"],
  ] as const;
  return (
    <Modal title="Filters" close={close}>
      <form
        className="grid grid-cols-2 gap-4"
        onSubmit={(e) => {
          e.preventDefault();
          if (f.date_from && f.date_to && f.date_to < f.date_from)
            return setError("Choose an end date on or after the start date.");
          if (f.max_price && Number(f.min_price) > Number(f.max_price))
            return setError("Maximum price must be at least the minimum.");
          apply(f);
          close();
        }}
      >
        <label className="col-span-2">
          Venue
          <input
            value={f.venue}
            placeholder="Venue or city"
            onChange={(e) => set({ ...f, venue: e.target.value })}
          />
        </label>
        {fields.map(([k, label, type]) => (
          <label key={k}>
            {label}
            <input
              type={type}
              value={f[k]}
              onChange={(e) => set({ ...f, [k]: e.target.value })}
              min={type === "number" ? 0 : undefined}
              step={type === "number" ? ".01" : undefined}
            />
          </label>
        ))}
        {(["saved", "available"] as const).map((k) => (
          <label key={k} className="check col-span-2">
            <input
              type="checkbox"
              checked={f[k]}
              onChange={(e) => set({ ...f, [k]: e.target.checked })}
            />
            {k === "saved" ? "Saved only" : "Hide sold-out events"}
          </label>
        ))}
        <div className="col-span-2">
          <Notice error={error} />
        </div>
        <button
          type="button"
          className="secondary"
          onClick={() => {
            set(base);
            setError("");
          }}
        >
          Reset
        </button>
        <button className="primary">Apply filters</button>
      </form>
    </Modal>
  );
}
