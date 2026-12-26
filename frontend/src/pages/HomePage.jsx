import { Link } from "react-router-dom";
import {
  Activity,
  ArrowRight,
  Bell,
  BellOff,
  MessageSquare,
  Radio,
  Shield,
  Sparkles,
  Target,
  Trophy,
  WifiOff,
} from "lucide-react";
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
  const {
    match,
    innings,
    cycleNumber,
    matchLoading,
    isOfflineSnapshot,
    lastEventPulse,
    wicketAlertsEnabled,
    toggleWicketAlerts,
    balls,
    commentary,
    leaderboard,
    inningsSummary,
  } = useMatch();

  const pulseClass = lastEventPulse
    ? lastEventPulse.kind === "wicket"
      ? "pulse-wicket"
      : lastEventPulse.kind === "six"
        ? "pulse-six"
        : lastEventPulse.kind === "four"
          ? "pulse-four"
          : lastEventPulse.kind === "cycle"
            ? "pulse-cycle"
            : ""
    : "";

  const modules = [
    {
      to: "/live",
      title: "Live Feed & Commentary",
      desc: "Ball-by-ball timeline with instant reconnect replay and live AI commentary.",
      icon: Activity,
      color: "green",
      cta: "Open Live",
    },
    {
      to: "/predict",
      title: "Over Predictions",
      desc: "Predict the next over run bucket (0–5, 6–10, 11+) and climb the leaderboard.",
      icon: Target,
      color: "amber",
      cta: "Play Now",
    },
    {
      to: "/chat",
      title: "Fan Chat Lounge",
      desc: "Real-time community chat protected by AI safety moderation.",
      icon: MessageSquare,
      color: "purple",
      cta: "Join Chat",
    },
    {
      to: "/ask",
      title: "Ask Match AI",
      desc: "Query live stats by text or voice with zero fabricated numbers.",
      icon: Sparkles,
      color: "blue",
      cta: "Ask AI",
    },
    {
      to: "/admin",
      title: "Account & Controls",
      desc: "Manage your account or access authorized match controls.",
      icon: Shield,
      color: "red",
      cta: "Open Panel",
    },
  ];

  const recentSix = balls.slice(-6);
  const latestCommentary = commentary[0];

  return (
    <div className="page-enter">
      {/* Flagship Split Hero Section */}
      <section className="landing-hero" aria-label="Krikbuzz Live hero">
        <div className="landing-hero-bg" aria-hidden="true" />

        <div className="landing-hero-copy">
          <div className="hero-eyebrow">
            <span className="status-dot live-inline" aria-hidden="true" />
            <span>
              {isOfflineSnapshot
                ? "Offline Cached Mode"
                : match?.status === "completed"
                  ? "Innings Complete • Cycling Soon"
                  : "Real-Time Match Centre"}
            </span>
          </div>

          <h1 className="landing-title">
            Every Ball.
            <br />
            Every Stat.
            <br />
            <span className="gradient-text">Live With AI.</span>
          </h1>

          <p className="landing-subtitle">
            Follow ball-by-ball updates in milliseconds, predict every over, chat safely with fans, and ask AI live match questions by text or voice.
          </p>

          <div className="landing-cta-row">
            <Link to="/live" className="btn btn-lg">
              Watch Live Feed <ArrowRight size={17} />
            </Link>
            <Link to="/predict" className="btn btn-secondary btn-lg">
              Predict Over
            </Link>
          </div>

          {/* Real live DB stats strip (zero fake numbers) */}
          <div className="hero-kpi-row" aria-label="Live match statistics">
            <div className="hero-kpi">
              <strong>#{cycleNumber}</strong>
              <span>Live Cycle</span>
            </div>
            <div className="hero-kpi">
              <strong>{innings ? innings.overs : "—"}</strong>
              <span>Overs</span>
            </div>
            <div className="hero-kpi">
              <strong>{innings ? innings.run_rate : "—"}</strong>
              <span>Run Rate</span>
            </div>
            <div className="hero-kpi">
              <strong>{leaderboard.length}</strong>
              <span>Predictors</span>
            </div>
          </div>
        </div>

        {/* Live Broadcast Scoreboard Card */}
        <aside
          key={lastEventPulse?.ts || "hero-board"}
          className={`hero-match-card ${pulseClass}`}
          aria-live="polite"
          aria-label="Live scoreboard card"
        >
          <div className="hmc-header">
            <span className="live-tag">
              <Radio size={14} aria-hidden="true" />
              {match?.status === "completed" ? "Complete" : "Live"}
            </span>
            <button
              type="button"
              className={`icon-btn ${wicketAlertsEnabled ? "active" : ""}`}
              onClick={toggleWicketAlerts}
              aria-pressed={wicketAlertsEnabled}
              aria-label="Toggle wicket alerts"
            >
              {wicketAlertsEnabled ? <Bell size={14} /> : <BellOff size={14} />}
              <span>{wicketAlertsEnabled ? "Alerts On" : "Alerts"}</span>
            </button>
          </div>

          {isOfflineSnapshot && (
            <div className="hmc-offline" role="status">
              <WifiOff size={13} /> Showing cached scorecard
            </div>
          )}

          <div className="hmc-teams">
            {matchLoading && !match
              ? "Loading Match..."
              : match
                ? `${match.team_a} vs ${match.team_b}`
                : "Live Cricket Match"}
          </div>
          <p className="hmc-batting">
            {innings ? `Batting: ${innings.batting_team}` : "Syncing live stream..."}
          </p>

          <div className="hmc-score-block">
            {matchLoading && !innings ? (
              <div className="skeleton" style={{ width: 150, height: 54 }} />
            ) : innings ? (
              <>
                <div className="hmc-score">
                  {innings.runs}
                  <span className="hmc-slash">/</span>
                  {innings.wickets}
                </div>
                <div className="hmc-submeta">
                  <span>{innings.overs} overs</span>
                  <span>RR {innings.run_rate}</span>
                </div>
              </>
            ) : (
              <p className="muted">Waiting for first delivery...</p>
            )}
          </div>

          <div className="hmc-divider" />

          <div className="hmc-recent">
            <span className="hmc-recent-label">Last deliveries</span>
            <div className="hmc-ball-row">
              {recentSix.length === 0 ? (
                <span className="small">Next ball arriving...</span>
              ) : (
                recentSix.map((b) => (
                  <span
                    key={b.seq}
                    className={`mini-ball ${ballKind(b)}`}
                    title={`${b.batsman || "Batsman"} vs ${b.bowler || "Bowler"}`}
                  >
                    {ballLabel(b)}
                  </span>
                ))
              )}
            </div>
          </div>

          <Link to="/ask" className="hmc-ask-link">
            <Sparkles size={14} /> Ask AI about this match <ArrowRight size={14} />
          </Link>
        </aside>
      </section>

      {/* Live Commentary Ticker Strip */}
      {latestCommentary && (
        <section className="ticker-bar" aria-live="polite" aria-label="Latest AI commentary">
          <span className="ticker-badge">
            <Sparkles size={13} /> Ball #{latestCommentary.seq}
          </span>
          <p className="ticker-text">{latestCommentary.text}</p>
          <Link to="/live" className="ticker-link">
            Full feed <ArrowRight size={13} />
          </Link>
        </section>
      )}

      {/* Module Showcase Grid */}
      <section className="section-block" aria-label="Explore modules">
        <div className="section-head">
          <h2>Explore Match Centre</h2>
          <p>Everything you need on one fast, mobile-ready live platform.</p>
        </div>
        <div className="module-grid">
          {modules.map((mod, idx) => {
            const Icon = mod.icon;
            return (
              <Link
                to={mod.to}
                key={mod.to}
                className="module-card"
                style={{ animationDelay: `${idx * 50}ms` }}
              >
                <div className={`module-icon ${mod.color}`}>
                  <Icon size={21} aria-hidden="true" />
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

      {/* Live Insights Split Row */}
      <section className="two-col" aria-label="Live highlights and leaderboard">
        <div className="panel">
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
          ) : (
            <p className="muted">Highlights will appear as match data streams in.</p>
          )}
        </div>

        <div className="panel">
          <h2>
            <Trophy size={18} color="#f59e0b" /> Top Predictors
          </h2>
          {leaderboard.length === 0 ? (
            <p className="muted">No points scored yet. Make your first prediction!</p>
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
        </div>
      </section>
    </div>
  );
}
