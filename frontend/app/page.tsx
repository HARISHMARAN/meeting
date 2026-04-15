"use client";

import type { ReactNode } from "react";
import { useMeetingSession } from "../hooks/useMeetingSession";

function Panel({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="glass-panel shadow-panel rounded-3xl p-5">
      <h2 className="text-sm font-semibold uppercase tracking-[0.2em] text-slate-500">{title}</h2>
      <div className="mt-4">{children}</div>
    </section>
  );
}

export default function Home() {
  const session = useMeetingSession();
  const assistantCounts = session.assistantEvents.reduce<Record<string, number>>((accumulator, event) => {
    accumulator[event.event_type] = (accumulator[event.event_type] ?? 0) + 1;
    return accumulator;
  }, {});

  return (
    <main className="min-h-screen px-4 py-6 lg:px-8">
      <div className="mx-auto max-w-7xl">
        <div className="mb-6 rounded-[2rem] border border-white/50 bg-white/60 px-6 py-5 shadow-panel backdrop-blur">
          <p className="text-xs font-semibold uppercase tracking-[0.24em] text-ember">Live Meeting Copilot</p>
          <h1 className="mt-2 text-3xl font-semibold text-ink lg:text-5xl">Record, transcribe, assist, and summarize live meetings.</h1>
          <p className="mt-3 max-w-3xl text-sm leading-6 text-slate-600">
            This scaffold streams microphone input, listens for browser speech recognition when available,
            stores transcript segments, and generates assistant responses driven by the meeting instruction.
          </p>
        </div>

        <div className="grid gap-6 lg:grid-cols-[320px_1fr_360px]">
          <Panel title="Meeting Controls">
            <div className="space-y-4">
              <label className="block text-sm">
                <span className="mb-1 block text-slate-600">Title</span>
                <input
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none ring-0 focus:border-ember"
                  value={session.title}
                  onChange={(event) => session.setTitle(event.target.value)}
                />
              </label>
              <label className="block text-sm">
                <span className="mb-1 block text-slate-600">Participants</span>
                <input
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none ring-0 focus:border-ember"
                  value={session.participantsText}
                  onChange={(event) => session.setParticipantsText(event.target.value)}
                />
              </label>
              <label className="block text-sm">
                <span className="mb-1 block text-slate-600">Assistant mode</span>
                <select
                  className="w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none ring-0 focus:border-ember"
                  value={session.assistantMode}
                  onChange={(event) => session.setAssistantMode(event.target.value)}
                >
                  <option value="passive">Passive</option>
                  <option value="on_demand">On-demand</option>
                  <option value="proactive">Proactive</option>
                </select>
              </label>
              <div className="rounded-2xl bg-slate-50 px-4 py-3 text-sm text-slate-600">
                Status: <span className="font-semibold text-ink">{session.status}</span>
                <br />
                Mic: <span className="font-semibold text-ink">{session.micEnabled ? "on" : "off"}</span>
              </div>
              <div className="flex flex-wrap gap-2">
                <span className="rounded-full bg-ink px-3 py-1 text-xs font-semibold uppercase tracking-[0.16em] text-white">
                  Transcript {session.transcript.length}
                </span>
                <span className="rounded-full bg-ember px-3 py-1 text-xs font-semibold uppercase tracking-[0.16em] text-white">
                  Assistant {session.assistantEvents.length}
                </span>
                <span className="rounded-full bg-slate-200 px-3 py-1 text-xs font-semibold uppercase tracking-[0.16em] text-slate-700">
                  Summary {assistantCounts.summary ?? 0}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <button
                  className="rounded-2xl bg-ink px-4 py-3 text-sm font-medium text-white transition hover:opacity-90"
                  onClick={() => session.startSession()}
                >
                  Start
                </button>
                <button
                  className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-ink transition hover:border-ember"
                  onClick={session.endSession}
                >
                  End
                </button>
              </div>
            </div>
          </Panel>

          <Panel title="Live Transcript">
            <div className="space-y-3">
              <div className="rounded-2xl border border-dashed border-slate-200 bg-white p-4 text-sm text-slate-500">
                Transcript updates appear here in real time. The current scaffold uses browser speech recognition when supported, plus backend persistence.
              </div>
              <div className="max-h-[65vh] space-y-3 overflow-auto pr-1">
                {session.transcript.map((segment) => (
                  <article key={segment.id} className="rounded-2xl bg-white p-4 shadow-sm ring-1 ring-slate-100">
                    <div className="flex items-center justify-between text-xs uppercase tracking-[0.18em] text-slate-400">
                      <span>{segment.speaker_label}</span>
                      <span>{segment.is_final ? "final" : "partial"}</span>
                    </div>
                    <p className="mt-3 text-sm leading-6 text-ink">{segment.text}</p>
                  </article>
                ))}
                {session.transcript.length === 0 ? (
                  <div className="rounded-2xl bg-slate-50 px-4 py-6 text-sm text-slate-500">
                    No transcript yet. Start a session and speak into the microphone.
                  </div>
                ) : null}
              </div>
            </div>
          </Panel>

          <Panel title="Assistant">
            <div className="space-y-4">
              <label className="block text-sm">
                <span className="mb-1 block text-slate-600">Instruction prompt</span>
                <textarea
                  className="min-h-[120px] w-full rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none ring-0 focus:border-ember"
                  value={session.instructionPrompt}
                  onChange={(event) => session.setInstructionPrompt(event.target.value)}
                  placeholder="Flag objections and draft short replies."
                />
              </label>
              <label className="block text-sm">
                <span className="mb-1 block text-slate-600">Manual prompt</span>
                <div className="flex gap-2">
                  <input
                    className="flex-1 rounded-2xl border border-slate-200 bg-white px-4 py-3 outline-none ring-0 focus:border-ember"
                    value={session.manualPrompt}
                    onChange={(event) => session.setManualPrompt(event.target.value)}
                    placeholder='Type "draft reply"'
                  />
                  <button
                    className="rounded-2xl bg-ember px-4 py-3 text-sm font-medium text-white transition hover:opacity-90"
                    onClick={session.sendManualPrompt}
                  >
                    Ask
                  </button>
                </div>
              </label>
              <div className="max-h-[48vh] space-y-3 overflow-auto pr-1">
                {session.assistantEvents.map((event) => (
                  <article key={event.id} className="rounded-2xl border border-slate-100 bg-white p-4">
                    <div className="flex items-center justify-between text-xs uppercase tracking-[0.18em] text-slate-400">
                      <span>{event.event_type}</span>
                      <span>{event.trigger_type}</span>
                    </div>
                    <p className="mt-3 text-sm leading-6 text-ink">{event.output_text}</p>
                  </article>
                ))}
                {session.assistantEvents.length === 0 ? (
                  <div className="rounded-2xl bg-slate-50 px-4 py-6 text-sm text-slate-500">
                    Assistant responses will appear here once transcript triggers or manual prompts fire.
                  </div>
                ) : null}
              </div>
            </div>
          </Panel>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-[2rem] border border-white/60 bg-white/70 px-6 py-4 shadow-panel backdrop-blur">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-slate-500">Exports</p>
            <p className="mt-1 text-sm text-slate-600">Download the current meeting as text, DOCX, or PDF.</p>
          </div>
          <div className="flex flex-wrap gap-3">
            <button
              className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-ink transition hover:border-ember"
              onClick={() => session.exportMeeting("txt")}
              disabled={!session.meeting}
            >
              TXT
            </button>
            <button
              className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-ink transition hover:border-ember"
              onClick={() => session.exportMeeting("docx")}
              disabled={!session.meeting}
            >
              DOCX
            </button>
            <button
              className="rounded-2xl border border-slate-200 bg-white px-4 py-3 text-sm font-medium text-ink transition hover:border-ember"
              onClick={() => session.exportMeeting("pdf")}
              disabled={!session.meeting}
            >
              PDF
            </button>
          </div>
        </div>
      </div>
    </main>
  );
}
