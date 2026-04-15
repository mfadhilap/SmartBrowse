import { useState, useEffect, useRef } from "react";

const WS_URL = "ws://localhost:8000/ws";

export default function App() {
  const [goal, setGoal] = useState("");
  const [isRunning, setIsRunning] = useState(false);
  const [screenshot, setScreenshot] = useState(null);
  const [steps, setSteps] = useState([]);
  const [result, setResult] = useState(null);
  const wsRef = useRef(null);
  const stepsEndRef = useRef(null);

  useEffect(() => {
    stepsEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [steps]);

  const connect = () => {
    wsRef.current = new WebSocket(WS_URL);

    wsRef.current.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.type === "screenshot") {
        setScreenshot(data.data);
      } else if (data.type === "step") {
        setSteps((prev) => [...prev, { type: "step", message: data.message }]);
      } else if (data.type === "action") {
        setSteps((prev) => [...prev, { type: "action", message: data.message }]);
      } else if (data.type === "error") {
        setSteps((prev) => [...prev, { type: "error", message: data.message }]);
      } else if (data.type === "done") {
        setResult(data.result);
        setSteps((prev) => [...prev, { type: "done", message: `✅ Done: ${data.result}` }]);
        setIsRunning(false);
      } else if (data.type === "start") {
        setSteps((prev) => [...prev, { type: "start", message: data.message }]);
      }
    };

    wsRef.current.onclose = () => {
      setIsRunning(false);
    };
  };

  const runAgent = () => {
    if (!goal.trim()) return;
    setSteps([]);
    setResult(null);
    setScreenshot(null);
    setIsRunning(true);

    if (!wsRef.current || wsRef.current.readyState !== WebSocket.OPEN) {
      connect();
      setTimeout(() => {
        wsRef.current.send(JSON.stringify({ type: "run", goal }));
      }, 500);
    } else {
      wsRef.current.send(JSON.stringify({ type: "run", goal }));
    }
  };

  const stepColor = (type) => {
    if (type === "action") return "#a78bfa";
    if (type === "error") return "#f87171";
    if (type === "done") return "#34d399";
    if (type === "start") return "#60a5fa";
    return "#e2e8f0";
  };

  return (
    <div style={{
      display: "flex", flexDirection: "column", height: "100vh",
      background: "#0f172a", color: "#e2e8f0", fontFamily: "monospace"
    }}>

      {/* Header */}
      <div style={{
        padding: "16px 24px", borderBottom: "1px solid #1e293b",
        display: "flex", alignItems: "center", gap: "12px"
      }}>
        <span style={{ fontSize: "20px", fontWeight: "bold", color: "#a78bfa" }}>
          🤖 Browser Agent
        </span>
        <span style={{ fontSize: "12px", color: "#64748b" }}>
          powered by GPT-4o Vision + LangGraph
        </span>
      </div>

      {/* Goal Input */}
      <div style={{
        padding: "16px 24px", borderBottom: "1px solid #1e293b",
        display: "flex", gap: "12px"
      }}>
        <input
          value={goal}
          onChange={(e) => setGoal(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !isRunning && runAgent()}
          placeholder="Enter a goal... e.g. Go to duckduckgo.com and search for LangGraph"
          style={{
            flex: 1, padding: "10px 16px", borderRadius: "8px",
            background: "#1e293b", border: "1px solid #334155",
            color: "#e2e8f0", fontSize: "14px", outline: "none"
          }}
        />
        <button
          onClick={runAgent}
          disabled={isRunning || !goal.trim()}
          style={{
            padding: "10px 24px", borderRadius: "8px",
            background: isRunning ? "#334155" : "#7c3aed",
            color: "white", border: "none", cursor: isRunning ? "not-allowed" : "pointer",
            fontWeight: "bold", fontSize: "14px"
          }}
        >
          {isRunning ? "Running..." : "▶ Run"}
        </button>
      </div>

      {/* Main Content */}
      <div style={{ display: "flex", flex: 1, overflow: "hidden" }}>

        {/* Left: Steps Log */}
        <div style={{
          width: "380px", borderRight: "1px solid #1e293b",
          overflowY: "auto", padding: "16px", display: "flex", flexDirection: "column", gap: "8px"
        }}>
          <div style={{ fontSize: "11px", color: "#64748b", marginBottom: "8px", letterSpacing: "1px" }}>
            AGENT ACTIONS
          </div>
          {steps.length === 0 && (
            <div style={{ color: "#334155", fontSize: "13px" }}>
              Enter a goal and press Run to start...
            </div>
          )}
          {steps.map((step, i) => (
            <div key={i} style={{
              padding: "8px 12px", borderRadius: "6px",
              background: "#1e293b", borderLeft: `3px solid ${stepColor(step.type)}`,
              fontSize: "12px", color: stepColor(step.type), lineHeight: "1.5"
            }}>
              {step.message}
            </div>
          ))}
          <div ref={stepsEndRef} />
        </div>

        {/* Center: Live Browser Screenshot */}
        <div style={{
          flex: 1, display: "flex", flexDirection: "column",
          alignItems: "center", justifyContent: "center", padding: "24px"
        }}>
          <div style={{ fontSize: "11px", color: "#64748b", marginBottom: "12px", letterSpacing: "1px" }}>
            LIVE BROWSER VIEW
          </div>
          {screenshot ? (
            <img
              src={`data:image/png;base64,${screenshot}`}
              alt="browser"
              style={{
                width: "100%", maxWidth: "900px", borderRadius: "12px",
                border: "1px solid #1e293b", boxShadow: "0 0 40px rgba(124,58,237,0.2)"
              }}
            />
          ) : (
            <div style={{
              width: "100%", maxWidth: "900px", height: "500px",
              background: "#1e293b", borderRadius: "12px",
              display: "flex", alignItems: "center", justifyContent: "center",
              color: "#334155", fontSize: "14px", border: "1px solid #1e293b"
            }}>
              {isRunning ? "⏳ Waiting for screenshot..." : "🖥️ Browser view will appear here"}
            </div>
          )}
        </div>

        {/* Right: Result */}
        <div style={{
          width: "300px", borderLeft: "1px solid #1e293b",
          padding: "16px", overflowY: "auto"
        }}>
          <div style={{ fontSize: "11px", color: "#64748b", marginBottom: "12px", letterSpacing: "1px" }}>
            RESULT
          </div>
          {result ? (
            <div style={{
              padding: "16px", background: "#1e293b", borderRadius: "8px",
              borderLeft: "3px solid #34d399", color: "#34d399",
              fontSize: "13px", lineHeight: "1.6"
            }}>
              {result}
            </div>
          ) : (
            <div style={{ color: "#334155", fontSize: "13px" }}>
              Result will appear here when agent completes...
            </div>
          )}

          {/* Step count */}
          {steps.length > 0 && (
            <div style={{
              marginTop: "16px", padding: "12px", background: "#1e293b",
              borderRadius: "8px", fontSize: "12px", color: "#64748b"
            }}>
              Steps taken: <span style={{ color: "#a78bfa" }}>{steps.length}</span>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}