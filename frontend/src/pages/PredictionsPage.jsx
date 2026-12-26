import { useState } from "react";
import { Link } from "react-router-dom";
import { Lock, RefreshCw, Target, Trophy } from "lucide-react";
import ScoreboardHero from "../components/ScoreboardHero";
import { API, MATCH_ID, useMatch } from "../context/MatchContext";

const BUCKETS = [
  { id: "0-5", label: "0–5 Runs", hint: "Tight over" },
  { id: "6-10", label: "6–10 Runs", hint: "Steady scoring" },
  { id: "11+", label: "11+ Runs", hint: "Big over" },
];

export default function PredictionsPage() {
  const {
    innings,
    cycleNumber,
    currentOver,
    overStarted,
    inningsCompleted,
    leaderboard,
    loadLeaderboard,
    token,
    user,
  } = useMatch();

  const [bucket, setBucket] = useState("6-10");
  const [submitting, setSubmitting] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [isError, setIsError] = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    if (!token || !innings) return;

    setSubmitting(true);
    setFeedback("");
    setIsError(false);

    try {
      const res = await fetch(`${API}/api/matches/${MATCH_ID}/predictions`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          innings: innings.innings,
          over: currentOver,
          bucket,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Prediction failed");

      setFeedback(
        `Locked in! Cycle #${data.cycle_number || cycleNumber}, Over ${data.over}: ${data.bucket}`
      );
      await loadLeaderboard();
    } catch (err) {
      setIsError(true);
      setFeedback(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="page-enter">
      <div className="module-header">
        <div>
          <span className="module-eyebrow">
            <Target size={13} /> Interactive Fan Game
          </span>
          <h1>Predictions & Live Leaderboard</h1>
          <p>
            One prediction per fan per over per cycle. Exact bucket = 10 pts, adjacent = 3 pts.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          onClick={loadLeaderboard}
        >
          <RefreshCw size={15} /> Refresh Board
        </button>
      </div>

      <ScoreboardHero />

      <div className="two-col">
        <section className="panel" aria-label="Submit over prediction">
          <h2>
            <Target size={18} color="#f59e0b" /> Predict Over {currentOver} (Cycle #{cycleNumber})
          </h2>

          {!user ? (
            <div className="info-box neutral">
              <p style={{ marginBottom: 10 }}>
                Sign in to submit predictions and climb the leaderboard.
              </p>
              <Link to="/admin" className="btn">
                Login / Sign Up
              </Link>
            </div>
          ) : inningsCompleted ? (
            <div className="info-box neutral">
              <Lock size={15} style={{ verticalAlign: "middle", marginRight: 6 }} />
              Innings complete. A new cycle will reset predictions shortly.
            </div>
          ) : overStarted ? (
            <div className="info-box neutral">
              <Lock size={15} style={{ verticalAlign: "middle", marginRight: 6 }} />
              Prediction locked — Over {currentOver} has already started. Wait for Over{" "}
              {currentOver + 1}!
            </div>
          ) : (
            <form onSubmit={handleSubmit}>
              <div className="bucket-grid" role="radiogroup" aria-label="Run buckets">
                {BUCKETS.map((b) => (
                  <button
                    key={b.id}
                    type="button"
                    role="radio"
                    aria-checked={bucket === b.id}
                    className={`bucket-btn ${bucket === b.id ? "selected" : ""}`}
                    onClick={() => setBucket(b.id)}
                  >
                    <strong>{b.label}</strong>
                    <span>{b.hint}</span>
                  </button>
                ))}
              </div>
              <button type="submit" className="btn" disabled={submitting}>
                {submitting ? "Submitting..." : `Lock Prediction (${bucket})`}
              </button>
            </form>
          )}

          {feedback && (
            <div
              className={isError ? "alert-banner" : "info-box"}
              role="status"
              style={{ marginTop: 14, marginBottom: 0 }}
            >
              {feedback}
            </div>
          )}

          <p className="small" style={{ marginTop: 14 }}>
            Scoring triggers automatically when the over completes (6 legal balls) or when an innings ends early.
          </p>
        </section>

        <section className="panel" aria-label="Prediction leaderboard">
          <h2>
            <Trophy size={18} color="#f59e0b" /> Cross-Cycle Leaderboard
          </h2>
          {leaderboard.length === 0 ? (
            <p className="muted">No points scored yet. Submit a prediction to get started!</p>
          ) : (
            <div className="leaderboard-list">
              {leaderboard.map((player) => (
                <div
                  key={player.user_id}
                  className={`leaderboard-item ${player.rank === 1 ? "top-1" : ""}`}
                >
                  <span className="rank-badge">#{player.rank}</span>
                  <span className="player-name">{player.name}</span>
                  <span className="points-val">{player.points} pts</span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
