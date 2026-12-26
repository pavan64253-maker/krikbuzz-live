import { Activity, Bot, RefreshCw, Sparkles } from "lucide-react";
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

export default function LivePage() {
  const { balls, commentary, inningsSummary, cycleNumber, loadSummary } =
    useMatch();

  return (
    <div className="page-enter">
      <div className="module-header">
        <div>
          <span className="module-eyebrow">
            <Activity size={13} /> Real-Time Match Stream
          </span>
          <h1>Live Feed & AI Commentary</h1>
          <p>
            Sub-second WebSocket fan-out with automatic reconnect replay and non-blocking AI commentary.
          </p>
        </div>
        <button type="button" className="btn btn-secondary" onClick={loadSummary}>
          <RefreshCw size={15} /> Refresh Summary
        </button>
      </div>

      <ScoreboardHero />

      <div className="two-col wide-left">
        <div className="form-stack">
          <section className="panel" aria-label="Ball-by-ball deliveries">
            <h2>
              <Activity size={18} color="#34d399" /> Ball-by-Ball Feed (Cycle #{cycleNumber})
            </h2>
            {balls.length === 0 ? (
              <p className="muted">
                No deliveries recorded yet in Cycle #{cycleNumber}. Next delivery arriving in ~3 seconds...
              </p>
            ) : (
              <div className="ball-strip">
                {balls
                  .slice()
                  .reverse()
                  .map((b) => (
                    <div
                      className={`ball-chip ${ballKind(b)}`}
                      key={b.seq}
                      title={`${b.batsman || "Batsman"} vs ${b.bowler || "Bowler"}`}
                    >
                      <span>
                        {Math.max(b.over_number - 1, 0)}.{b.ball_number}
                      </span>
                      <strong>{ballLabel(b)}</strong>
                    </div>
                  ))}
              </div>
            )}
          </section>

          <section className="panel" aria-label="AI Innings Summary">
            <h2>
              <Sparkles size={18} color="#38bdf8" /> AI Innings Summary (3 Highlights)
            </h2>
            {inningsSummary?.highlights?.length ? (
              <>
                <p className="small" style={{ marginBottom: 12 }}>
                  Cycle #{inningsSummary.cycle_number} • {inningsSummary.batting_team}{" "}
                  {inningsSummary.score} ({inningsSummary.overs} ov)
                </p>
                <ul className="highlights-list">
                  {inningsSummary.highlights.map((h, i) => (
                    <li key={i}>
                      <span className="hl-num">{i + 1}</span>
                      <span>{h}</span>
                    </li>
                  ))}
                </ul>
              </>
            ) : (
              <p className="muted">
                Summary generates automatically from verified match statistics.
              </p>
            )}
          </section>
        </div>

        <section className="panel" aria-live="polite" aria-label="AI Commentary">
          <h2>
            <Bot size={18} color="#34d399" /> AI Commentary Stream
          </h2>
          {commentary.length === 0 ? (
            <p className="muted">Waiting for commentary...</p>
          ) : (
            <div className="commentary-list">
              {commentary.map((item) => (
                <article className="commentary-item" key={item.seq}>
                  <small>Ball #{item.seq}</small>
                  <p>{item.text}</p>
                </article>
              ))}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
