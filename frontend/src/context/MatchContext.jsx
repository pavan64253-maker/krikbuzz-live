import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
} from "react";

// eslint-disable-next-line react-refresh/only-export-components
export const API = import.meta.env.VITE_API_URL || "http://localhost:8000";
// eslint-disable-next-line react-refresh/only-export-components
export const WS_BASE = API.replace(/^http/, "ws");
export const MATCH_ID = "demo";
const OFFLINE_CACHE_KEY = "krikbuzz_offline_match_v1";

const MatchContext = createContext(null);

function loadCachedMatch() {
  try {
    const raw = localStorage.getItem(OFFLINE_CACHE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch {
    return null;
  }
}

export function MatchProvider({ children }) {
  const [match, setMatch] = useState(() => loadCachedMatch());
  const [matchLoading, setMatchLoading] = useState(!loadCachedMatch());
  const [isOfflineSnapshot, setIsOfflineSnapshot] = useState(false);

  const [balls, setBalls] = useState([]);
  const [startedOvers, setStartedOvers] = useState([]);
  const [commentary, setCommentary] = useState([]);
  const [messages, setMessages] = useState([]);
  const [leaderboard, setLeaderboard] = useState([]);
  const [inningsSummary, setInningsSummary] = useState(null);
  const [lastEventPulse, setLastEventPulse] = useState(null);

  const [token, setToken] = useState(
    () => localStorage.getItem("krikbuzz_token") || ""
  );
  const [user, setUser] = useState(null);
  const [authChecking, setAuthChecking] = useState(
    () => Boolean(localStorage.getItem("krikbuzz_token"))
  );

  const [connected, setConnected] = useState(false);
  const [reconnecting, setReconnecting] = useState(false);
  const [globalError, setGlobalError] = useState("");
  const [wicketAlertsEnabled, setWicketAlertsEnabled] = useState(
    () => localStorage.getItem("krikbuzz_wicket_alerts") === "true"
  );

  const socketRef = useRef(null);
  const lastBallSeqRef = useRef(0);
  const currentCycleRef = useRef(1);
  const reconnectTimerRef = useRef(null);
  const reconnectAttemptsRef = useRef(0);
  const isUnmountedRef = useRef(false);
  const alertsRef = useRef(wicketAlertsEnabled);

  useEffect(() => {
    alertsRef.current = wicketAlertsEnabled;
  }, [wicketAlertsEnabled]);

  // Persist scorecard snapshot for offline PWA support
  useEffect(() => {
    if (match) {
      try {
        localStorage.setItem(OFFLINE_CACHE_KEY, JSON.stringify(match));
      } catch {
        // Ignore storage quota errors
      }
    }
  }, [match]);

  // Restore JWT auth session
  useEffect(() => {
    async function restoreSession() {
      if (!token) {
        setUser(null);
        setAuthChecking(false);
        return;
      }

      setAuthChecking(true);
      try {
        const res = await fetch(`${API}/api/auth/me`, {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!res.ok) throw new Error("Expired");
        const profile = await res.json();
        setUser(profile);
      } catch {
        localStorage.removeItem("krikbuzz_token");
        setToken("");
        setUser(null);
      } finally {
        setAuthChecking(false);
      }
    }
    restoreSession();
  }, [token]);

  const loadLeaderboard = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/matches/${MATCH_ID}/leaderboard`);
      if (!res.ok) return;
      const data = await res.json();
      setLeaderboard(data.leaderboard || []);
    } catch {
      // Preserve last loaded leaderboard
    }
  }, []);

  const loadSummary = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/matches/${MATCH_ID}/summary`);
      if (!res.ok) return;
      const data = await res.json();
      setInningsSummary(data);
    } catch {
      // Ignore transient failure
    }
  }, []);

  const loadMatchSummary = useCallback(async () => {
    try {
      const res = await fetch(`${API}/api/matches`);
      if (!res.ok) return;
      const data = await res.json();
      const found = data.find((m) => m.id === MATCH_ID);
      if (found) {
        setMatch(found);
        currentCycleRef.current = found.cycle_number || 1;
        setIsOfflineSnapshot(false);
      }
    } catch {
      // Ignore transient failure
    }
  }, []);

  // Single WebSocket connection shared across all module pages
  useEffect(() => {
    isUnmountedRef.current = false;

    function fireWicketNotification(ball) {
      if (
        !alertsRef.current ||
        typeof Notification === "undefined" ||
        Notification.permission !== "granted"
      ) {
        return;
      }
      try {
        new Notification("WICKET! Krikbuzz Live", {
          body: `${ball.batsman || "Batsman"} dismissed by ${ball.bowler || "bowler"} on ${Math.max(ball.over_number - 1, 0)}.${ball.ball_number}!`,
          icon: "/favicon.svg",
          tag: `wicket-${ball.seq}`,
        });
      } catch {
        // Notification blocked by browser context
      }
    }

    function connectWebSocket() {
      if (isUnmountedRef.current) return;
      if (reconnectTimerRef.current) {
        clearTimeout(reconnectTimerRef.current);
        reconnectTimerRef.current = null;
      }

      const socket = new WebSocket(
        `${WS_BASE}/ws?matchId=${MATCH_ID}&since=${lastBallSeqRef.current}`
      );
      socketRef.current = socket;

      socket.onopen = () => {
        if (isUnmountedRef.current) {
          socket.close();
          return;
        }
        reconnectAttemptsRef.current = 0;
        setConnected(true);
        setReconnecting(false);
        setIsOfflineSnapshot(false);
        setGlobalError("");
      };

      socket.onclose = () => {
        if (isUnmountedRef.current) return;
        setConnected(false);
        setReconnecting(true);
        const delay = Math.min(1000 * 2 ** reconnectAttemptsRef.current, 10000);
        reconnectAttemptsRef.current += 1;
        reconnectTimerRef.current = setTimeout(connectWebSocket, delay);
      };

      socket.onerror = () => {
        setConnected(false);
      };

      socket.onmessage = (event) => {
        let data;
        try {
          data = JSON.parse(event.data);
        } catch {
          return;
        }

        if (data.type === "cycle_reset") {
          const nextCycle = data.cycle_number || currentCycleRef.current + 1;
          currentCycleRef.current = nextCycle;
          setBalls([]);
          setStartedOvers([]);
          setLastEventPulse({ kind: "cycle", label: `Cycle #${nextCycle}`, ts: Date.now() });
          setMatch((prev) =>
            prev
              ? {
                  ...prev,
                  status: "live",
                  cycle_number: nextCycle,
                  innings: [
                    {
                      innings: data.innings || 1,
                      innings_id: data.innings_id,
                      cycle_number: nextCycle,
                      batting_team: data.batting_team || prev.team_a,
                      runs: 0,
                      wickets: 0,
                      legal_balls: 0,
                      overs: "0.0",
                      run_rate: 0,
                    },
                  ],
                }
              : prev
          );
          loadLeaderboard();
          return;
        }

        if (data.type === "innings_summary") {
          setInningsSummary(data);
          return;
        }

        if (data.type === "ball") {
          if (data.seq <= lastBallSeqRef.current) return;
          lastBallSeqRef.current = data.seq;

          // Visual animation pulse
          const pulseKind = data.is_wicket
            ? "wicket"
            : data.runs === 6
              ? "six"
              : data.runs === 4
                ? "four"
                : data.extras
                  ? "extra"
                  : "normal";
          setLastEventPulse({ kind: pulseKind, seq: data.seq, ts: Date.now() });

          if (data.is_wicket) {
            fireWicketNotification(data);
          }

          if (data.cycle_number && data.cycle_number > currentCycleRef.current) {
            currentCycleRef.current = data.cycle_number;
            setBalls([data]);
            setStartedOvers([data.over_number]);
            loadMatchSummary();
            loadLeaderboard();
            return;
          }

          setBalls((prev) => [...prev, data].slice(-24));
          setStartedOvers((prev) =>
            prev.includes(data.over_number) ? prev : [...prev, data.over_number]
          );

          let refreshLb = Boolean(data.is_wicket);

          setMatch((prev) => {
            if (!prev?.innings?.length) return prev;
            const updated = [...prev.innings];
            const current = { ...updated[0] };

            current.runs += (data.runs || 0) + (data.extras || 0);
            if (data.is_wicket) current.wickets += 1;

            if (data.is_legal) {
              const parts = current.overs.split(".");
              const legalBalls = Number(parts[0]) * 6 + Number(parts[1]) + 1;
              current.legal_balls = legalBalls;
              current.overs = `${Math.floor(legalBalls / 6)}.${legalBalls % 6}`;
              current.run_rate = Number(
                (current.runs / (legalBalls / 6)).toFixed(2)
              );
              if (legalBalls % 6 === 0 || legalBalls >= 120) refreshLb = true;
            }

            updated[0] = current;
            return {
              ...prev,
              status:
                current.wickets >= 10 || (current.legal_balls || 0) >= 120
                  ? "completed"
                  : "live",
              innings: updated,
            };
          });

          if (refreshLb) loadLeaderboard();
          return;
        }

        if (data.type === "commentary") {
          setCommentary((prev) => {
            if (prev.some((c) => c.seq === data.ball_seq)) return prev;
            return [{ seq: data.ball_seq, text: data.commentary }, ...prev].slice(
              0,
              20
            );
          });
          return;
        }

        if (data.type === "chat") {
          setMessages((prev) => {
            if (
              data.chat_id &&
              prev.some((m) => m.chat_id === data.chat_id)
            ) {
              return prev;
            }
            return [...prev, data].slice(-50);
          });
        }
      };
    }

    async function bootstrap() {
      try {
        const res = await fetch(`${API}/api/matches`);
        if (!res.ok) throw new Error("Backend unavailable");
        const list = await res.json();
        const found = list.find((m) => m.id === MATCH_ID);

        let activeCycle = 1;
        if (found) {
          setMatch(found);
          activeCycle = found.cycle_number || 1;
          currentCycleRef.current = activeCycle;
        }
        setIsOfflineSnapshot(false);

        const ballsRes = await fetch(
          `${API}/api/matches/${MATCH_ID}/balls?since=0`
        );
        if (ballsRes.ok) {
          const bData = await ballsRes.json();
          const allBalls = bData.balls || [];
          lastBallSeqRef.current = allBalls.length
            ? allBalls[allBalls.length - 1].seq
            : 0;
          const cycleBalls = allBalls.filter(
            (b) => !b.cycle_number || b.cycle_number === activeCycle
          );
          setBalls(cycleBalls.slice(-24));
          setStartedOvers([...new Set(cycleBalls.map((b) => b.over_number))]);
        }

        const [commRes, chatRes] = await Promise.all([
          fetch(`${API}/api/matches/${MATCH_ID}/commentary`),
          fetch(`${API}/api/matches/${MATCH_ID}/chat`),
        ]);

        if (commRes.ok) {
          const cData = await commRes.json();
          setCommentary(cData.commentary || []);
        }
        if (chatRes.ok) {
          const chData = await chatRes.json();
          setMessages((chData.messages || []).slice(-50));
        }

        await Promise.all([loadLeaderboard(), loadSummary()]);
        connectWebSocket();
      } catch {
        setIsOfflineSnapshot(Boolean(loadCachedMatch()));
        setGlobalError(
          "Cannot connect to backend. Showing cached scorecard if available."
        );
      } finally {
        setMatchLoading(false);
      }
    }

    bootstrap();

    return () => {
      isUnmountedRef.current = true;
      if (reconnectTimerRef.current) clearTimeout(reconnectTimerRef.current);
      if (socketRef.current) socketRef.current.close();
    };
  }, [loadLeaderboard, loadMatchSummary, loadSummary]);

  const toggleWicketAlerts = useCallback(async () => {
    if (wicketAlertsEnabled) {
      setWicketAlertsEnabled(false);
      localStorage.setItem("krikbuzz_wicket_alerts", "false");
      return;
    }

    if (typeof Notification === "undefined") {
      setGlobalError("Browser notifications are not supported on this device.");
      return;
    }

    const permission = await Notification.requestPermission();
    if (permission === "granted") {
      setWicketAlertsEnabled(true);
      localStorage.setItem("krikbuzz_wicket_alerts", "true");
      setGlobalError("");
    } else {
      setGlobalError("Notification permission denied by browser.");
    }
  }, [wicketAlertsEnabled]);

  const setSession = useCallback((newToken, newUser) => {
    localStorage.setItem("krikbuzz_token", newToken);
    setToken(newToken);
    setUser(newUser);
  }, []);

  const logout = useCallback(() => {
    localStorage.removeItem("krikbuzz_token");
    setToken("");
    setUser(null);
  }, []);

  const innings = match?.innings?.[0] || null;
  const cycleNumber = match?.cycle_number || innings?.cycle_number || 1;
  const oversParts = innings?.overs
    ? innings.overs.split(".").map(Number)
    : [0, 0];
  const legalBalls = oversParts[0] * 6 + oversParts[1];
  const currentOver = Math.floor(legalBalls / 6) + 1;
  const overStarted = startedOvers.includes(currentOver);
  const inningsCompleted = (innings?.wickets ?? 0) >= 10 || legalBalls >= 120;

  return (
    <MatchContext.Provider
      value={{
        match,
        innings,
        cycleNumber,
        legalBalls,
        currentOver,
        overStarted,
        inningsCompleted,
        matchLoading,
        isOfflineSnapshot,
        balls,
        startedOvers,
        commentary,
        messages,
        leaderboard,
        inningsSummary,
        lastEventPulse,
        token,
        user,
        authChecking,
        connected,
        reconnecting,
        globalError,
        setGlobalError,
        wicketAlertsEnabled,
        toggleWicketAlerts,
        loadLeaderboard,
        loadSummary,
        loadMatchSummary,
        setSession,
        logout,
      }}
    >
      {children}
    </MatchContext.Provider>
  );
}

// eslint-disable-next-line react-refresh/only-export-components
export function useMatch() {
  const ctx = useContext(MatchContext);
  if (!ctx) throw new Error("useMatch must be used inside MatchProvider");
  return ctx;
}
