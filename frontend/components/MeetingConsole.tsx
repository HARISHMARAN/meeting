"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { addTranscriptSegment, askAssistant, createMeeting, endMeeting } from "@/lib/api";

type TranscriptRow = {
  speaker: string;
  text: string;
  ts: string;
};

type AssistantRow = {
  type: string;
  text: string;
};

const mockLines = [
  "Welcome everyone, let us align on project scope and budget.",
  "The client is concerned the current price is too high.",
  "Next step is to send an updated rollout plan by Friday.",
  "A blocker is the missing API access from the vendor side.",
];

export default function MeetingConsole() {
  const wsBase = process.env.NEXT_PUBLIC_WS_BASE || "ws://localhost:8000";
  const [title, setTitle] = useState("Client Discovery Call");
  const [participants, setParticipants] = useState("Alice, Bob");
  const [instruction, setInstruction] = useState("Flag objections and draft concise replies.");
  const [assistantMode, setAssistantMode] = useState("proactive");
  const [meetingId, setMeetingId] = useState<number | null>(null);
  const [transcript, setTranscript] = useState<TranscriptRow[]>([]);
  const [assistantEvents, setAssistantEvents] = useState<AssistantRow[]>([]);
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [summary, setSummary] = useState<string>("");
  const [actionItems, setActionItems] = useState<string[]>([]);
  const socketRef = useRef<WebSocket | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const cursorRef = useRef(0);

  const parsedParticipants = useMemo(
    () => participants.split(",").map((item) => item.trim()).filter(Boolean),
    [participants],
  );

  useEffect(() => {
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
      socketRef.current?.close();
    };
  }, []);

  async function startMeeting() {
    const meeting = await createMeeting({
      title,
      participants: parsedParticipants,
      instruction_prompt: instruction,
      assistant_mode: assistantMode,
    });
    setMeetingId(meeting.id);
    setRunning(true);

    const socket = new WebSocket(`${wsBase}/ws/meetings/${meeting.id}`);
    socket.onmessage = (event) => {
      const message = JSON.parse(event.data) as { event: string; payload: { text?: string } };
      if (message.event === "assistant:suggestion") {
        setAssistantEvents((prev) => [...prev, { type: "suggestion", text: message.payload.text || "" }]);
      }
    };
    socketRef.current = socket;

    intervalRef.current = setInterval(async () => {
      const line = mockLines[cursorRef.current % mockLines.length];
      cursorRef.current += 1;
      const now = new Date().toLocaleTimeString();
      setTranscript((prev) => [...prev, { speaker: "Speaker", text: line, ts: now }]);

      if (socket.readyState === WebSocket.OPEN) {
        socket.send(JSON.stringify({ event: "transcript:partial", payload: { speaker: "Speaker", text: line } }));
      }

      const result = await addTranscriptSegment(meeting.id, {
        speaker_label: "Speaker",
        text: line,
        start_time_ms: Date.now(),
        end_time_ms: Date.now() + 1200,
        is_final: true,
        confidence: 95,
      });

      const assistant = result.assistant;
      if (assistant) {
        setAssistantEvents((prev) => [...prev, { type: assistant.type, text: assistant.text }]);
      }
    }, 5000);
  }

  async function sendPrompt() {
    if (!meetingId || !prompt.trim()) return;
    const response = await askAssistant(meetingId, prompt.trim());
    setAssistantEvents((prev) => [...prev, { type: response.type, text: response.text }]);
    setPrompt("");
  }

  async function stopMeeting() {
    if (!meetingId) return;
    if (intervalRef.current) clearInterval(intervalRef.current);
    socketRef.current?.close();
    setRunning(false);
    const result = await endMeeting(meetingId);
    setSummary(result.summary);
    setActionItems(result.action_items);
  }

  return (
    <main style={{ padding: 24 }}>
      <h1 style={{ fontSize: 28, marginBottom: 16 }}>Meeting Copilot</h1>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1.3fr 1fr", gap: 16, alignItems: "start" }}>
        <section style={panelStyle}>
          <h2>Meeting</h2>
          <label>Title</label>
          <input style={inputStyle} value={title} onChange={(e) => setTitle(e.target.value)} />
          <label>Participants</label>
          <input style={inputStyle} value={participants} onChange={(e) => setParticipants(e.target.value)} />
          <label>Mode</label>
          <select style={inputStyle} value={assistantMode} onChange={(e) => setAssistantMode(e.target.value)}>
            <option value="passive">passive</option>
            <option value="on-demand">on-demand</option>
            <option value="proactive">proactive</option>
          </select>
          <label>Instruction</label>
          <textarea style={textareaStyle} value={instruction} onChange={(e) => setInstruction(e.target.value)} />
          <div style={{ display: "flex", gap: 8, marginTop: 12 }}>
            <button style={buttonStyle} onClick={startMeeting} disabled={running}>Start</button>
            <button style={buttonStyle} onClick={stopMeeting} disabled={!running}>Stop</button>
          </div>
          <p>Status: {running ? "running" : "idle"}</p>
          <p>Meeting ID: {meetingId ?? "not started"}</p>
        </section>

        <section style={panelStyle}>
          <h2>Live Transcript</h2>
          <div style={{ display: "grid", gap: 10, maxHeight: 520, overflow: "auto" }}>
            {transcript.map((row, index) => (
              <div key={`${row.ts}-${index}`} style={rowStyle}>
                <strong>{row.speaker}</strong>
                <span style={{ opacity: 0.7 }}>{row.ts}</span>
                <div>{row.text}</div>
              </div>
            ))}
          </div>
          {summary ? (
            <div style={{ marginTop: 16 }}>
              <h3>Final Summary</h3>
              <p>{summary}</p>
              <h4>Action Items</h4>
              <ul>
                {actionItems.map((item, index) => (
                  <li key={`${item}-${index}`}>{item}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </section>

        <section style={panelStyle}>
          <h2>Assistant</h2>
          <textarea
            style={textareaStyle}
            placeholder="Ask for a live reply, summary, or email draft"
            value={prompt}
            onChange={(e) => setPrompt(e.target.value)}
          />
          <button style={buttonStyle} onClick={sendPrompt} disabled={!meetingId}>Send</button>
          <div style={{ display: "grid", gap: 10, marginTop: 16, maxHeight: 520, overflow: "auto" }}>
            {assistantEvents.map((event, index) => (
              <div key={`${event.type}-${index}`} style={rowStyle}>
                <strong>{event.type}</strong>
                <div>{event.text}</div>
              </div>
            ))}
          </div>
        </section>
      </div>
    </main>
  );
}

const panelStyle: React.CSSProperties = {
  border: "1px solid rgba(255,255,255,0.15)",
  borderRadius: 16,
  padding: 16,
  background: "rgba(255,255,255,0.04)",
};

const rowStyle: React.CSSProperties = {
  display: "grid",
  gap: 4,
  padding: 12,
  borderRadius: 12,
  background: "rgba(255,255,255,0.05)",
};

const inputStyle: React.CSSProperties = {
  width: "100%",
  padding: 10,
  marginTop: 6,
  marginBottom: 10,
  borderRadius: 10,
  border: "1px solid rgba(255,255,255,0.15)",
  background: "#11172b",
  color: "white",
};

const textareaStyle: React.CSSProperties = {
  ...inputStyle,
  minHeight: 110,
};

const buttonStyle: React.CSSProperties = {
  padding: "10px 14px",
  borderRadius: 10,
  border: 0,
  cursor: "pointer",
};
