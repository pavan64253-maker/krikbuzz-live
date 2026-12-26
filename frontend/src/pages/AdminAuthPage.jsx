import { useState } from "react";
import { Lock, LogOut, Pause, Play, Shield, UserCheck } from "lucide-react";
import { API, MATCH_ID, useMatch } from "../context/MatchContext";

export default function AdminAuthPage() {
  const { token, user, authChecking, setSession, logout } = useMatch();

  const [mode, setMode] = useState("login");
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [authMsg, setAuthMsg] = useState("");
  const [authErr, setAuthErr] = useState("");

  const [simMsg, setSimMsg] = useState("");
  const [simErr, setSimErr] = useState("");
  const [simBusy, setSimBusy] = useState(false);

  async function handleAuth(e) {
    e.preventDefault();
    setBusy(true);
    setAuthErr("");
    setAuthMsg("");

    const endpoint = mode === "signup" ? "/api/auth/signup" : "/api/auth/login";
    const payload =
      mode === "signup" ? { name, email, password } : { email, password };

    try {
      const res = await fetch(`${API}${endpoint}`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Authentication failed");

      setSession(data.token, data.user);
      setPassword("");
      setName("");
      setAuthMsg(`Welcome, ${data.user.name}! Signed in as ${data.user.role}.`);
    } catch (err) {
      setAuthErr(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function callSimulator(action) {
    setSimBusy(true);
    setSimMsg("");
    setSimErr("");
    try {
      const res = await fetch(`${API}/api/matches/${MATCH_ID}/${action}`, {
        method: "POST",
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `Failed to ${action}`);
      setSimMsg(data.message);
    } catch (err) {
      setSimErr(err.message);
    } finally {
      setSimBusy(false);
    }
  }

  return (
    <div className="page-enter">
      <div className="module-header">
        <div>
          <span className="module-eyebrow">
            <Shield size={13} /> Security & Operations
          </span>
          <h1>Account & Admin Simulator Console</h1>
          <p>
            JWT authentication with server-enforced fan/admin roles. Public signup always assigns the fan role.
          </p>
        </div>
      </div>

      <div className="two-col">
        {/* Auth Card */}
        <section className="panel" aria-label="Authentication">
          {authChecking ? (
            <div className="skeleton" style={{ height: 120 }} />
          ) : user ? (
            <div className="form-stack">
              <h2>
                <UserCheck size={18} color="#34d399" /> Active Session
              </h2>
              <div className="info-box">
                <p>
                  <strong>{user.name}</strong>
                </p>
                <p className="small">{user.email}</p>
                <p className="small" style={{ marginTop: 6 }}>
                  Role: <strong style={{ color: "#34d399" }}>{user.role.toUpperCase()}</strong>
                </p>
              </div>
              <button type="button" className="btn btn-danger" onClick={logout}>
                <LogOut size={15} /> Logout
              </button>
            </div>
          ) : (
            <>
              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  marginBottom: 16,
                  flexWrap: "wrap",
                  gap: 8,
                }}
              >
                <h2 style={{ marginBottom: 0 }}>
                  {mode === "signup" ? "Create Fan Account" : "Fan / Admin Login"}
                </h2>
                <button
                  type="button"
                  className="icon-btn"
                  onClick={() => {
                    setMode(mode === "login" ? "signup" : "login");
                    setAuthErr("");
                  }}
                >
                  {mode === "login" ? "Need an account? Sign up" : "Have an account? Login"}
                </button>
              </div>

              <form className="form-stack" onSubmit={handleAuth}>
                {mode === "signup" && (
                  <input
                    type="text"
                    placeholder="Full name"
                    aria-label="Full name"
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    required
                  />
                )}
                <input
                  type="email"
                  placeholder="Email address"
                  aria-label="Email address"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  required
                />
                <input
                  type="password"
                  placeholder={
                    mode === "signup" ? "Password (min 8 characters)" : "Password"
                  }
                  aria-label="Password"
                  minLength={mode === "signup" ? 8 : undefined}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                <button type="submit" className="btn" disabled={busy}>
                  {busy
                    ? "Please wait..."
                    : mode === "signup"
                      ? "Create Account"
                      : "Sign In"}
                </button>
              </form>
            </>
          )}

          {authErr && (
            <div className="alert-banner" role="alert" style={{ marginTop: 14, marginBottom: 0 }}>
              {authErr}
            </div>
          )}
          {authMsg && (
            <div className="info-box" role="status">
              {authMsg}
            </div>
          )}
        </section>

        {/* Admin Simulator Control Card */}
        <section className="panel" aria-label="Admin simulator controls">
          <h2>
            <Shield size={18} color="#f87171" /> Live Simulator Controls
          </h2>

          {user?.role === "admin" ? (
            <div className="form-stack">
              <p className="muted">
                Manage the live match simulator (delivery generated every 3 seconds).
              </p>
              <div className="form-row">
                <button
                  type="button"
                  className="btn"
                  disabled={simBusy}
                  onClick={() => callSimulator("simulate")}
                >
                  <Play size={15} /> Ensure Running
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={simBusy}
                  onClick={() => callSimulator("pause")}
                >
                  <Pause size={15} /> Pause
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  disabled={simBusy}
                  onClick={() => callSimulator("resume")}
                >
                  <Play size={15} /> Resume
                </button>
              </div>
              {simMsg && (
                <div className="info-box" role="status">
                  {simMsg}
                </div>
              )}
              {simErr && (
                <div className="alert-banner" role="alert" style={{ marginBottom: 0 }}>
                  {simErr}
                </div>
              )}
            </div>
          ) : (
            <div className="info-box neutral">
              <Lock size={15} style={{ verticalAlign: "middle", marginRight: 6 }} />
              Administrator access is required to manage the live match simulator.
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
