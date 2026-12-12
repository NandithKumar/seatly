import { createRoot } from "react-dom/client";
import { useState, useEffect, useRef } from "react";
import {
  Ticket,
  Compass,
  Search,
  Settings2,
  ChevronDown,
  LogOut,
  X,
} from "lucide-react";
import "@fontsource-variable/dm-sans";
import "./styles.css";
import { api, message, type Account, type Session } from "./api";
import { Auth } from "./Auth";
import { Logo } from "./ui";
import { Discover } from "./Discover";
import { Bookings } from "./Tickets";
import { Manager } from "./Manager";

function App() {
  const [account, setAccount] = useState<Account | null>(null);
  const [loading, setLoading] = useState(!!sessionStorage.getItem("token"));
  const [reason, setReason] = useState("");
  function logout(msg = "") {
    sessionStorage.removeItem("token");
    setAccount(null);
    setReason(msg);
    location.hash = "";
  }
  useEffect(() => {
    const expire = () => logout("Session expired. Sign in again.");
    window.addEventListener("expired", expire);
    if (sessionStorage.getItem("token")) {
      api<Account>("/auth/me")
        .then(setAccount)
        .catch((e) => logout(message(e)))
        .finally(() => setLoading(false));
    }
    return () => window.removeEventListener("expired", expire);
  }, []);
  function login(s: Session) {
    sessionStorage.setItem("token", s.access_token);
    setAccount(s.user);
  }
  if (loading) return <div className="empty">Loading Seatly…</div>;
  return account ? (
    <Home account={account} logout={() => logout()} />
  ) : (
    <Auth enter={login} reason={reason} />
  );
}

function Home({ account, logout }: { account: Account; logout: () => void }) {
  const [hash, setHash] = useState(location.hash);
  const [menu, setMenu] = useState(false);
  const [query, setQuery] = useState("");
  const menuBox = useRef<HTMLDivElement>(null);
  const search = useRef<HTMLInputElement>(null);
  const admin = account.role === "admin";
  const page =
    hash === "#bookings"
      ? "bookings"
      : hash === "#manage" && admin
        ? "manage"
        : "discover";
  const initials = account.name
    .split(/\s+/)
    .slice(0, 2)
    .map((p) => p.charAt(0))
    .join("")
    .toUpperCase();
  useEffect(() => {
    const update = () => {
      setHash(location.hash);
      setQuery("");
      setMenu(false);
      window.scrollTo(0, 0);
    };
    const outside = (e: PointerEvent) => {
      if (!menuBox.current?.contains(e.target as Node)) setMenu(false);
    };
    const key = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenu(false);
      if (
        e.key === "/" &&
        !document.querySelector("dialog[open]") &&
        document.activeElement !== search.current &&
        search.current
      ) {
        e.preventDefault();
        search.current.focus();
      }
    };
    window.addEventListener("hashchange", update);
    window.addEventListener("pointerdown", outside);
    window.addEventListener("keydown", key);
    return () => {
      window.removeEventListener("hashchange", update);
      window.removeEventListener("pointerdown", outside);
      window.removeEventListener("keydown", key);
    };
  }, []);
  const nav = [
    { id: "discover", label: "Discover", Icon: Compass },
    { id: "bookings", label: "My bookings", Icon: Ticket },
    ...(admin
      ? [{ id: "manage", label: "Manage events", Icon: Settings2 }]
      : []),
  ];
  return (
    <>
      <header>
        <div className="wrap topbar">
          <a href="#discover" aria-label="Seatly home">
            <Logo />
          </a>
          <nav>
            {nav.map(({ id, label, Icon }) => (
              <a
                key={id}
                href={"#" + id}
                aria-current={page === id ? "page" : undefined}
              >
                <Icon />
                {label}
              </a>
            ))}
          </nav>
          {page !== "bookings" && (
            <div className="search">
              <Search />
              <input
                type="search"
                aria-label="Search events"
                ref={search}
                placeholder="Search events, venues..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              {query ? (
                <button aria-label="Clear search" onClick={() => setQuery("")}>
                  <X />
                </button>
              ) : (
                <kbd>/</kbd>
              )}
            </div>
          )}
          <div className="account" ref={menuBox}>
            <button
              aria-expanded={menu}
              aria-label="Account menu"
              onClick={() => setMenu(!menu)}
            >
              <span>{initials}</span>
              <ChevronDown size={16} />
            </button>
            {menu && (
              <div className="popover">
                <strong>{account.name}</strong>
                <p>{account.email}</p>
                <p className="capitalize">
                  {admin ? "Administrator" : "Attendee"}
                </p>
                <button onClick={logout}>
                  <LogOut />
                  Sign out
                </button>
              </div>
            )}
          </div>
        </div>
      </header>
      <main className="wrap pb-14">
        {page === "discover" ? (
          <Discover
            query={query}
            clearQuery={() => setQuery("")}
            account={account}
          />
        ) : page === "bookings" ? (
          <Bookings />
        ) : (
          <Manager query={query} />
        )}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
