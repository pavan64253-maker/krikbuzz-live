import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { MessageSquare, Send, ShieldCheck } from "lucide-react";
import { API, MATCH_ID, useMatch } from "../context/MatchContext";

export default function ChatPage() {
  const { messages, token, user } = useMatch();
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages.length]);

  async function handleSend(e) {
    e.preventDefault();
    if (!text.trim() || !token) return;

    setSending(true);
    setError("");

    try {
      const res = await fetch(`${API}/api/matches/${MATCH_ID}/chat`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ text: text.trim() }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.detail || "Message could not be sent");
      }
      setText("");
    } catch (err) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="page-enter">
      <div className="module-header">
        <div>
          <span className="module-eyebrow">
            <MessageSquare size={13} /> Realtime Community
          </span>
          <h1>Fan Chat Lounge</h1>
          <p>
            Real-time community chat moderated for safety (up to 5 messages per 10 seconds).
          </p>
        </div>
        <span className="status-pill online">
          <ShieldCheck size={14} /> AI Moderated
        </span>
      </div>

      <section className="panel" aria-label="Live fan chat">
        <div className="chat-box" role="log" aria-live="polite">
          {messages.length === 0 ? (
            <p className="muted">No messages yet. Kick off the match banter!</p>
          ) : (
            messages.map((msg, idx) => (
              <div
                key={msg.chat_id ?? idx}
                className={`chat-bubble ${
                  user && msg.user_id === user.id ? "mine" : ""
                }`}
              >
                <strong>{msg.name}</strong>
                <span>{msg.text}</span>
              </div>
            ))
          )}
          <div ref={endRef} />
        </div>

        {error && (
          <div className="alert-banner" role="alert">
            <span>{error}</span>
          </div>
        )}

        {user ? (
          <form className="form-row" onSubmit={handleSend}>
            <input
              type="text"
              aria-label="Chat message"
              placeholder="Share your reaction (keep it respectful)..."
              value={text}
              maxLength={500}
              onChange={(e) => setText(e.target.value)}
              required
            />
            <button type="submit" className="btn" disabled={sending}>
              <Send size={15} /> {sending ? "Sending..." : "Send"}
            </button>
          </form>
        ) : (
          <div className="info-box neutral">
            <p style={{ marginBottom: 10 }}>Please login to post in Fan Chat.</p>
            <Link to="/admin" className="btn">
              Login / Sign Up
            </Link>
          </div>
        )}
      </section>
    </div>
  );
}
