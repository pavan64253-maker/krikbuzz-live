import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Mic, MicOff, Send, ShieldCheck, Sparkles } from "lucide-react";
import { API, MATCH_ID, useMatch } from "../context/MatchContext";

const QUICK_QUESTIONS = [
  "What is the current score?",
  "Who is the top scorer?",
  "What is the current run rate?",
  "What are the recent deliveries?",
  "What is the latest commentary?",
  "Who is batting?",
];

export default function AskAIPage() {
  const { token, user } = useMatch();
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceNote, setVoiceNote] = useState("");
  const [thread, setThread] = useState([]);
  const recognitionRef = useRef(null);

  async function submitQuestion(qText) {
    const trimmed = qText.trim();
    if (!trimmed || !token) return;

    setLoading(true);
    setVoiceNote("");

    try {
      const res = await fetch(`${API}/api/matches/${MATCH_ID}/ask`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ question: trimmed }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "AI request failed");

      setThread((prev) => [
        { q: trimmed, a: data.answer, ts: Date.now() },
        ...prev,
      ]);
      setQuestion("");
    } catch (err) {
      setThread((prev) => [
        { q: trimmed, a: err.message, ts: Date.now() },
        ...prev,
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleFormSubmit(e) {
    e.preventDefault();
    submitQuestion(question);
  }

  function toggleVoice() {
    const SpeechRec =
      window.SpeechRecognition || window.webkitSpeechRecognition;

    if (!SpeechRec) {
      setVoiceNote(
        "Voice input is not supported in this browser. Try Chrome or Edge."
      );
      return;
    }

    if (listening) {
      recognitionRef.current?.stop();
      setListening(false);
      return;
    }

    const recognition = new SpeechRec();
    recognition.lang = "en-IN";
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    recognition.onstart = () => {
      setListening(true);
      setVoiceNote("Listening... speak your cricket question.");
    };

    recognition.onresult = (event) => {
      const transcript = event.results?.[0]?.[0]?.transcript || "";
      setQuestion(transcript);
      setVoiceNote(`Heard: "${transcript}"`);
      if (token && transcript.trim().length >= 3) {
        submitQuestion(transcript);
      }
    };

    recognition.onerror = () => {
      setVoiceNote("Could not capture audio. Please try again.");
      setListening(false);
    };

    recognition.onend = () => {
      setListening(false);
    };

    recognitionRef.current = recognition;
    recognition.start();
  }

  return (
    <div className="page-enter">
      <div className="module-header">
        <div>
          <span className="module-eyebrow">
            <Sparkles size={13} /> Grounded Q&A + Voice
          </span>
          <h1>Ask the Match AI</h1>
          <p>
            Ask about live match stats by text or voice — grounded strictly in verified match data.
          </p>
        </div>
        <span className="status-pill online">
          <ShieldCheck size={14} /> Verified Match Data
        </span>
      </div>

      <section className="panel" aria-label="Ask Match AI">
        <p className="small" style={{ marginBottom: 10 }}>
          Quick questions:
        </p>
        <div className="chip-row">
          {QUICK_QUESTIONS.map((q) => (
            <button
              key={q}
              type="button"
              className="prompt-chip"
              onClick={() => {
                setQuestion(q);
                if (user) submitQuestion(q);
              }}
            >
              {q}
            </button>
          ))}
        </div>

        {user ? (
          <form className="form-row" onSubmit={handleFormSubmit}>
            <input
              type="text"
              aria-label="Ask a question about the match"
              placeholder="Ask about score, overs, run rate, top scorer, commentary..."
              value={question}
              minLength={3}
              maxLength={300}
              onChange={(e) => setQuestion(e.target.value)}
              required
            />
            <button
              type="button"
              className={`mic-btn ${listening ? "listening" : ""}`}
              onClick={toggleVoice}
              aria-label={listening ? "Stop voice input" : "Start voice input"}
              title="Voice Ask the Match"
            >
              {listening ? <MicOff size={18} /> : <Mic size={18} />}
            </button>
            <button type="submit" className="btn" disabled={loading}>
              <Send size={15} /> {loading ? "Thinking..." : "Ask AI"}
            </button>
          </form>
        ) : (
          <div className="info-box neutral">
            <p style={{ marginBottom: 10 }}>
              Login required to ask questions and use Voice Ask the Match.
            </p>
            <Link to="/admin" className="btn">
              Login / Sign Up
            </Link>
          </div>
        )}

        {voiceNote && (
          <p className="small" style={{ marginTop: 10 }} role="status">
            {voiceNote}
          </p>
        )}

        <div className="qa-thread" aria-live="polite">
          {thread.length === 0 ? (
            <p className="muted" style={{ marginTop: 8 }}>
              Ask a question above or click a quick chip to query live match data.
            </p>
          ) : (
            thread.map((item) => (
              <article className="qa-item" key={item.ts}>
                <div className="qa-q">Q: {item.q}</div>
                <div className="qa-a">{item.a}</div>
              </article>
            ))
          )}
        </div>
      </section>
    </div>
  );
}
