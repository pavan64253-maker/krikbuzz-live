import { NavLink, Route, Routes } from "react-router-dom";
import {
  Activity,
  Home,
  MessageSquare,
  Shield,
  Sparkles,
  Target,
  Zap,
} from "lucide-react";
import { MatchProvider, useMatch } from "./context/MatchContext";
import HomePage from "./pages/HomePage";
import LivePage from "./pages/LivePage";
import PredictionsPage from "./pages/PredictionsPage";
import ChatPage from "./pages/ChatPage";
import AskAIPage from "./pages/AskAIPage";
import AdminAuthPage from "./pages/AdminAuthPage";
import "./App.css";

const NAV_ITEMS = [
  { to: "/", label: "Home", icon: Home, end: true },
  { to: "/live", label: "Live", icon: Activity },
  { to: "/predict", label: "Predict", icon: Target },
  { to: "/chat", label: "Chat", icon: MessageSquare },
  { to: "/ask", label: "Ask AI", icon: Sparkles },
  { to: "/admin", label: "Admin", icon: Shield },
];

function Shell() {
  const { connected, reconnecting, user, globalError, setGlobalError } =
    useMatch();

  const statusClass = connected
    ? "online"
    : reconnecting
      ? "reconnecting"
      : "offline";

  const statusText = connected
    ? "Live"
    : reconnecting
      ? "Reconnecting"
      : "Offline";

  return (
    <div className="app-shell">
      <a href="#main-content" className="skip-link">
        Skip to main content
      </a>

      <header className="navbar">
        <NavLink to="/" className="brand" aria-label="Krikbuzz Live home">
          <span className="brand-mark" aria-hidden="true">
            <Zap size={18} />
          </span>
          <span>Krikbuzz</span>
          <span className="brand-badge">Live AI</span>
        </NavLink>

        <nav className="nav-links" aria-label="Primary navigation">
          {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              className={({ isActive }) =>
                `nav-link ${isActive ? "active" : ""}`
              }
            >
              <Icon size={15} aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        <div className="nav-actions">
          <span
            className={`status-pill ${statusClass}`}
            role="status"
            aria-live="polite"
          >
            <span className="status-dot" aria-hidden="true" />
            {statusText}
          </span>

          {user && (
            <NavLink to="/admin" className="user-pill">
              <span>{user.name}</span>
            </NavLink>
          )}
        </div>
      </header>

      <main id="main-content" className="container">
        {globalError && (
          <div className="alert-banner" role="alert">
            <span>{globalError}</span>
            <button
              type="button"
              className="icon-btn"
              onClick={() => setGlobalError("")}
              aria-label="Dismiss error"
            >
              Dismiss
            </button>
          </div>
        )}

        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/live" element={<LivePage />} />
          <Route path="/predict" element={<PredictionsPage />} />
          <Route path="/chat" element={<ChatPage />} />
          <Route path="/ask" element={<AskAIPage />} />
          <Route path="/admin" element={<AdminAuthPage />} />
          <Route path="*" element={<HomePage />} />
        </Routes>
      </main>

      <footer className="footer">
        Krikbuzz Live © 2026 • Real-Time Cricket Match Centre
      </footer>

      <nav className="mobile-nav" aria-label="Mobile navigation">
        {NAV_ITEMS.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            className={({ isActive }) =>
              `mobile-nav-link ${isActive ? "active" : ""}`
            }
          >
            <Icon size={17} aria-hidden="true" />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
    </div>
  );
}

export default function App() {
  return (
    <MatchProvider>
      <Shell />
    </MatchProvider>
  );
}
