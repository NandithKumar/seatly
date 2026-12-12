import { useState, useEffect } from "react";
import { ArrowRight, UserRound, ShieldCheck, Eye, EyeOff } from "lucide-react";
import { api, message, type Session } from "./api";
import { Logo, Notice } from "./ui";

export function Auth({
  enter,
  reason,
}: {
  enter: (s: Session) => void;
  reason: string;
}) {
  const [signup, setSignup] = useState(false);
  const [error, setError] = useState(reason);
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState(false);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    api<{ demo: boolean }>("/config")
      .then((x) => setDemo(x.demo))
      .catch((e) => setError(message(e)));
  }, []);
  async function submit(data: object, create = false) {
    setBusy(true);
    setError("");
    try {
      enter(
        await api<Session>(
          create ? "/auth/register" : "/auth/login",
          "POST",
          data,
        ),
      );
    } catch (e) {
      setError(message(e));
    } finally {
      setBusy(false);
    }
  }
  const quick = (who: string) =>
    submit({ email: who + "@example.com", password: "Seatly-demo1" });
  return (
    <main className="gateway">
      <section className="welcome">
        <div className="authbox">
          <Logo />
          <h1>{signup ? "Create your account" : "Welcome back"}</h1>
          <p className="muted mb-7">
            {signup
              ? "Discover events and keep your tickets together."
              : "Sign in to discover events and manage your tickets."}
          </p>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              submit(Object.fromEntries(new FormData(e.currentTarget)), signup);
            }}
            className="grid gap-4"
          >
            {signup && (
              <label>
                Full name
                <input
                  name="name"
                  autoComplete="name"
                  required
                  maxLength={80}
                  placeholder="Your name"
                />
              </label>
            )}
            <label>
              Email address
              <input
                name="email"
                type="email"
                autoComplete="email"
                required
                placeholder="you@example.com"
              />
            </label>
            <div className="relative">
              <label>
                Password
                <input
                  name="password"
                  className="pr-12"
                  type={visible ? "text" : "password"}
                  autoComplete={signup ? "new-password" : "current-password"}
                  required
                  minLength={8}
                  maxLength={128}
                  placeholder={
                    signup ? "At least 8 characters" : "Enter your password"
                  }
                />
              </label>
              <button
                className="iconbtn absolute right-1 bottom-1"
                type="button"
                aria-label={visible ? "Hide password" : "Show password"}
                onClick={() => setVisible(!visible)}
              >
                {visible ? <EyeOff /> : <Eye />}
              </button>
            </div>
            <Notice error={error} />
            <button disabled={busy} className="primary mt-1">
              {busy ? "Please wait…" : signup ? "Create account" : "Sign in"}
              <ArrowRight />
            </button>
          </form>
          <div className="mt-5 text-center muted">
            {signup ? "Already have an account?" : "New to Seatly?"}{" "}
            <button
              className="textbtn"
              onClick={() => {
                setSignup(!signup);
                setError("");
              }}
            >
              {signup ? "Sign in" : "Create account"}
            </button>
          </div>
          {demo && (
            <>
              <div className="divider">Try the local demo</div>
              <div className="grid grid-cols-2 gap-3">
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => quick("guest")}
                >
                  <UserRound />
                  Demo attendee
                </button>
                <button
                  className="secondary"
                  disabled={busy}
                  onClick={() => quick("host")}
                >
                  <ShieldCheck />
                  Demo admin
                </button>
              </div>
            </>
          )}
        </div>
      </section>
      <section className="poster" aria-label="Seatly live events">
        <div>
          <p>THE BEST OF LIVE EVENTS</p>
          <h2>
            Be there
            <br />
            when it happens.
          </h2>
        </div>
      </section>
    </main>
  );
}
