import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  MessageSquare,
  Shield,
  Sparkles,
  Target,
  Trophy,
} from "lucide-react";
import ScoreboardHero from "../components/ScoreboardHero";
import { useMatch } from "../context/MatchContext";

function ballKind(ball) {
  if (ball.is_wicket) return "wicket";
  if (ball.runs === 6) return "six";
  if (ball.runs === 4) return "four";
  if (ball.extras) return "extra";
  return "";
}

function ballLabel(ball) {
  if (ball.is_wicket) return "W";
  if (ball.extras) {
    return `${ball.extras} ${ball.extra_type === "no_ball" ? "NB" : "WD"}`;
  }
  return ball.runs;
}

export default function HomePage() {
  const { balls, commentary, leaderboard, inningsSummary, cycleNumber } =
    useMatch();

  const modules = [
    {
      to: "/live",
      title: "Live Feed & Commentary",
      desc: "Ball-by-ball timeline with instant reconnect replay and live AI commentary for every delivery.",
      icon: Activity,
      color: "green",
      cta: "Watch Live",
    },
    {
      to: "/predict",
      title: "Over Predictions & Leaderboard",
      desc: "Pick the next over run bucket (0–5, 6–10, 11+) before it locks. Score 10 pts exact, 3 pts adjacent.",
      icon: Target,
      color: "amber",
      cta: "Make Prediction",
    },
    {
      to: "/chat",
      title: "Fan Chat Lounge",
      desc: "Real-time match chat with automated safety moderation and smart spam protection.",
      icon: MessageSquare,
      color: "purple",
      cta: "Join Chat",
    },
    {
      to: "/ask",
      title: "Ask the Match AI",
      desc: "Ask by text or voice. Answers come strictly from verified live match statistics.",
      icon: Sparkles,
      color: "blue",
      cta: "Ask AI Now",
    },
    {
      to: "/admin",
      title: "Account & Match Controls",
      desc: "Sign up as a fan, manage your account, or access authorized admin match controls.",
      icon: Shield,
      color: "red",
      cta: "Open Console",
    },
  ];

  return (
    <div className="page-enter">
      <ScoreboardHero showActions />

      {/* Quick Ball Strip */}
      <section className="panel" style={{ marginBottom: 22 }} aria-label="Recent deliveries preview">
        <h2>
          <Activity size={18} color="#34d399" /> Recent Deliveries (Cycle #{cycleNumber})
        </h2>
        <div className="ball-strip">
          {balls.length === 0 ? (
            <p className="muted">Waiting for the next delivery...</p>
          ) : (
            balls.slice(-10).map((b) => (
              <div className={`ball-chip ${ballKind(b)}`} key={b.seq}>
                <span>
                  {Math.max(b.over_number - 1, 0)}.{b.ball_number}
                </span>
                <strong>{ballLabel(b)}</strong>
              </div>
            ))
          )}
        </div>
      </section>

      {/* Module Landing Cards */}
      <section aria-label="Application modules">
        <div className="module-grid">
          {modules.map((mod, idx) => {
            const Icon = mod.icon;
            return (
              <Link
                to={mod.to}
                key={mod.to}
                className="module-card"
                style={{ animationDelay: `${idx * 55}ms` }}
              >
                <div className={`module-icon ${mod.color}`}>
                  <Icon size={22} aria-hidden="true" />
                </div>
                <h3>{mod.title}</h3>
                <p>{mod.desc}</p>
                <span className="module-cta">
                  {mod.cta} <ArrowRight size={14} />
                </span>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Lower Snapshot Row */}
      <div className="two-col">
        <section className="panel">
          <h2>
            <Sparkles size={18} color="#38bdf8" /> AI Innings Highlights
          </h2>
          {inningsSummary?.highlights?.length ? (
            <ul className="highlights-list">
              {inningsSummary.highlights.map((text, idx) => (
                <li key={idx}>
                  <span className="hl-num">{idx + 1}</span>
                  <span>{text}</span>
                </li>
              ))}
            </ul>
          ) : commentary.length ? (
            <div className="commentary-item">
              <small>Ball #{commentary[0].seq}</small>
              <p>{commentary[0].text}</p>
            </div>
          ) : (
            <p className="muted">Highlights will appear as match data streams in.</p>
          )}
        </section>

        <section className="panel">
          <h2>
            <Trophy size={18} color="#f59e0b" /> Top Predictors
          </h2>
          {leaderboard.length === 0 ? (
            <p className="muted">No points scored yet. Be the first on the board!</p>
          ) : (
            <div className="leaderboard-list">
              {leaderboard.slice(0, 3).map((p) => (
                <div
                  key={p.user_id}
                  className={`leaderboard-item ${p.rank === 1 ? "top-1" : ""}`}
                >
                  <span className="rank-badge">#{p.rank}</span>
                  <span className="player-name">{p.name}</span>
                  <span className="points-val">{p.points} pts</span>
                </div>
              ))}
            </div>
          )}
          <Link to="/predict" className="btn btn-secondary">
            View Full Leaderboard
          </Link>
        </section>
      </div>
    </div>
  );
}
