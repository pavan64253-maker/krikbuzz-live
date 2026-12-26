import { Link } from "react-router-dom";
import { ArrowRight, Bell, BellOff, Radio, WifiOff } from "lucide-react";
import { useMatch } from "../context/MatchContext";

export default function ScoreboardHero({ showActions = false }) {
  const {
    match,
    innings,
    cycleNumber,
    matchLoading,
    isOfflineSnapshot,
    lastEventPulse,
    wicketAlertsEnabled,
    toggleWicketAlerts,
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

  return (
    <section
      key={lastEventPulse?.ts || "initial"}
      className={`hero-card ${pulseClass}`}
      aria-live="polite"
      aria-label="Live cricket scoreboard"
    >
      <div className="hero-orb" aria-hidden="true" />

      <div className="hero-top">
        <div className="live-tag">
          <Radio size={15} aria-hidden="true" />
          <span>
            {isOfflineSnapshot
              ? "Offline Cached Scorecard"
              : match?.status === "completed"
                ? "Innings Complete"
                : "Live Match Centre"}
          </span>
          <span className="cycle-chip">Cycle #{cycleNumber}</span>
        </div>

        <button
          type="button"
          className={`icon-btn ${wicketAlertsEnabled ? "active" : ""}`}
          onClick={toggleWicketAlerts}
          aria-pressed={wicketAlertsEnabled}
          aria-label="Toggle wicket push notifications"
        >
          {wicketAlertsEnabled ? <Bell size={14} /> : <BellOff size={14} />}
          <span>{wicketAlertsEnabled ? "Wicket Alerts On" : "Wicket Alerts"}</span>
        </button>
      </div>

      {isOfflineSnapshot && (
        <div className="alert-banner info" role="status">
          <span>
            <WifiOff size={14} style={{ verticalAlign: "middle", marginRight: 6 }} />
            You appear offline. Displaying last cached scorecard snapshot.
          </span>
        </div>
      )}

      <div className="hero-grid">
        <div>
          <h1 className="hero-teams">
            {matchLoading && !match
              ? "Loading Match..."
              : match
                ? `${match.team_a} vs ${match.team_b}`
                : "Live Cricket Match"}
          </h1>
          <p className="hero-sub">
            {innings
              ? `Batting: ${innings.batting_team} • Live ball-by-ball updates`
              : "Connecting to live match stream..."}
          </p>
        </div>

        <div className="hero-score-wrap">
          {matchLoading && !innings ? (
            <div className="skeleton" style={{ width: 160, height: 52 }} />
          ) : innings ? (
            <>
              <div className="hero-score">
                {innings.runs}/{innings.wickets}
              </div>
              <div className="hero-meta">
                <span>Overs: {innings.overs}</span>
                <span>Run Rate: {innings.run_rate}</span>
              </div>
            </>
          ) : (
            <p className="muted">Waiting for first ball...</p>
          )}
        </div>
      </div>

      {showActions && (
        <div className="hero-actions">
          <Link to="/live" className="btn">
            Open Live Feed <ArrowRight size={16} />
          </Link>
          <Link to="/predict" className="btn btn-secondary">
            Predict Next Over
          </Link>
          <Link to="/ask" className="btn btn-secondary">
            Ask Match AI
          </Link>
        </div>
      )}
    </section>
  );
}
