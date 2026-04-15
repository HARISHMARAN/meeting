"use client";

import { useEffect, useRef, useState } from "react";
import { createMeeting, fetchTranscript, getSocketUrl } from "../lib/api";
import type { AssistantEvent, Meeting, TranscriptSegment } from "../lib/types";

type Status = "idle" | "connecting" | "live" | "reconnecting" | "ending" | "error";

type SessionOptions = {
  title: string;
  participants: string[];
  instructionPrompt: string;
  assistantMode: string;
};

const enableBrowserSpeechRecognition =
  process.env.NEXT_PUBLIC_ENABLE_BROWSER_SPEECH_RECOGNITION === "true";

function downsampleBuffer(buffer: Float32Array, inputSampleRate: number, outputSampleRate: number) {
  if (outputSampleRate === inputSampleRate) {
    return buffer;
  }

  const sampleRateRatio = inputSampleRate / outputSampleRate;
  const newLength = Math.round(buffer.length / sampleRateRatio);
  const result = new Float32Array(newLength);
  let offsetResult = 0;
  let offsetBuffer = 0;

  while (offsetResult < result.length) {
    const nextOffsetBuffer = Math.round((offsetResult + 1) * sampleRateRatio);
    let accum = 0;
    let count = 0;
    for (let i = offsetBuffer; i < nextOffsetBuffer && i < buffer.length; i += 1) {
      accum += buffer[i] ?? 0;
      count += 1;
    }
    result[offsetResult] = count > 0 ? accum / count : 0;
    offsetResult += 1;
    offsetBuffer = nextOffsetBuffer;
  }

  return result;
}

function floatTo16BitPCM(input: Float32Array) {
  const output = new Int16Array(input.length);
  for (let i = 0; i < input.length; i += 1) {
    const sample = Math.max(-1, Math.min(1, input[i] ?? 0));
    output[i] = sample < 0 ? sample * 0x8000 : sample * 0x7fff;
  }
  return output;
}

function upsertTranscript(
  current: TranscriptSegment[],
  incoming: TranscriptSegment,
): TranscriptSegment[] {
  const index = current.findIndex((item) => item.id === incoming.id);
  if (index === -1) {
    return [...current, incoming];
  }
  const next = [...current];
  next[index] = incoming;
  return next;
}

function upsertAssistantEvent(
  current: AssistantEvent[],
  incoming: AssistantEvent,
): AssistantEvent[] {
  const index = current.findIndex((item) => item.id === incoming.id);
  if (index === -1) {
    return [...current, incoming];
  }
  const next = [...current];
  next[index] = incoming;
  return next;
}

export function useMeetingSession() {
  const [meeting, setMeeting] = useState<Meeting | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  const [transcript, setTranscript] = useState<TranscriptSegment[]>([]);
  const [assistantEvents, setAssistantEvents] = useState<AssistantEvent[]>([]);
  const [instructionPrompt, setInstructionPrompt] = useState("");
  const [assistantMode, setAssistantMode] = useState("proactive");
  const [title, setTitle] = useState("Client Discovery Call");
  const [participantsText, setParticipantsText] = useState("Alice, Bob");
  const [manualPrompt, setManualPrompt] = useState("");
  const [micEnabled, setMicEnabled] = useState(false);
  const wsRef = useRef<WebSocket | null>(null);
  const mediaStreamRef = useRef<MediaStream | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const sourceRef = useRef<MediaStreamAudioSourceNode | null>(null);
  const processorRef = useRef<ScriptProcessorNode | null>(null);
  const silentGainRef = useRef<GainNode | null>(null);
  const reconnectTimerRef = useRef<number | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const shouldReconnectRef = useRef(false);
  const currentMeetingIdRef = useRef<number | null>(null);

  useEffect(() => {
    return () => {
      stopSession();
    };
  }, []);

  const sendJson = (payload: unknown) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(payload));
    }
  };

  const startAudioCapture = async () => {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    mediaStreamRef.current = stream;

    const AudioContextCtor = window.AudioContext || (window as any).webkitAudioContext;
    const audioContext = new AudioContextCtor();
    audioContextRef.current = audioContext;

    const source = audioContext.createMediaStreamSource(stream);
    sourceRef.current = source;

    const processor = audioContext.createScriptProcessor(4096, 1, 1);
    processorRef.current = processor;

    const silentGain = audioContext.createGain();
    silentGain.gain.value = 0;
    silentGainRef.current = silentGain;

    processor.onaudioprocess = (event) => {
      if (wsRef.current?.readyState !== WebSocket.OPEN) {
        return;
      }
      const input = event.inputBuffer.getChannelData(0);
      const downsampled = downsampleBuffer(input, audioContext.sampleRate, 24000);
      const pcm16 = floatTo16BitPCM(downsampled);
      wsRef.current.send(pcm16.buffer);
    };

    source.connect(processor);
    processor.connect(silentGain);
    silentGain.connect(audioContext.destination);
    setMicEnabled(true);
  };

  const stopAudioCapture = () => {
    processorRef.current?.disconnect();
    processorRef.current = null;
    sourceRef.current?.disconnect();
    sourceRef.current = null;
    silentGainRef.current?.disconnect();
    silentGainRef.current = null;
    audioContextRef.current?.close();
    audioContextRef.current = null;
    mediaStreamRef.current?.getTracks().forEach((track) => track.stop());
    mediaStreamRef.current = null;
    setMicEnabled(false);
  };

  const scheduleReconnect = () => {
    if (!shouldReconnectRef.current || !currentMeetingIdRef.current) {
      return;
    }
    const delay = Math.min(1000 * 2 ** reconnectAttemptsRef.current, 8000);
    reconnectAttemptsRef.current += 1;
    setStatus("reconnecting");
    reconnectTimerRef.current = window.setTimeout(() => {
      void connectSocket(currentMeetingIdRef.current as number, false);
    }, delay);
  };

  const attachSocketHandlers = (ws: WebSocket, created: Meeting, startCapture: boolean) => {
    ws.onopen = async () => {
      reconnectAttemptsRef.current = 0;
      setStatus("live");
      sendJson({
        type: "session:start",
        meeting_id: created.id,
        title: created.title,
        instruction_prompt: created.instruction_prompt,
        assistant_mode: created.assistant_mode,
      });
      if (startCapture || !mediaStreamRef.current) {
        await startAudioCapture();
      }
      if (enableBrowserSpeechRecognition) {
        const SpeechApi = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
        if (SpeechApi) {
          const recognition = new SpeechApi();
          recognition.continuous = true;
          recognition.interimResults = true;
          recognition.lang = "en-US";
          recognition.onresult = (event: any) => {
            for (let i = event.resultIndex; i < event.results.length; i += 1) {
              const result = event.results[i];
              const text = result[0]?.transcript?.trim() ?? "";
              if (!text) continue;
              const type = result.isFinal ? "transcript:final" : "transcript:partial";
              sendJson({
                type,
                meeting_id: created.id,
                speaker_label: "unknown",
                text,
                trigger_type: result.isFinal ? "speech_final" : "speech_partial",
              });
            }
          };
          recognition.start();
        }
      }
    };

    ws.onmessage = (event) => {
      const payload = JSON.parse(event.data as string) as
        | { type: string; segment?: TranscriptSegment; event?: AssistantEvent; summary?: string; message?: string }
        | undefined;
      if (!payload) return;

      if (payload.type === "transcript:partial" || payload.type === "transcript:final") {
        if (payload.segment) {
          setTranscript((current) => {
            return upsertTranscript(current, payload.segment as TranscriptSegment);
          });
        }
      }

      if (payload.type.startsWith("assistant:")) {
        if (payload.event) {
          setAssistantEvents((current) => {
            return upsertAssistantEvent(current, payload.event as AssistantEvent);
          });
        }
        if (payload.summary) {
          setAssistantEvents((current) => [
            ...current,
            {
              id: Date.now(),
              meeting_id: created.id,
              event_type: "summary",
              trigger_type: "meeting_end",
              input_context_json: {},
              output_text: payload.summary ?? "",
              created_at: new Date().toISOString(),
            },
          ]);
        }
      }
    };

    ws.onerror = () => {
      setStatus("error");
    };

    ws.onclose = () => {
      wsRef.current = null;
      if (shouldReconnectRef.current) {
        scheduleReconnect();
      } else {
        setMicEnabled(false);
      }
    };
  };

  const connectSocket = async (meetingId: number, startCapture = false) => {
    currentMeetingIdRef.current = meetingId;
    const meetingResponse = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/meetings/${meetingId}`);
    if (!meetingResponse.ok) {
      setStatus("error");
      return;
    }
    const meetingData = (await meetingResponse.json()) as Meeting;
    const ws = new WebSocket(getSocketUrl(meetingId));
    wsRef.current = ws;
    attachSocketHandlers(ws, meetingData, startCapture);
  };

  const stopSession = () => {
    shouldReconnectRef.current = false;
    if (reconnectTimerRef.current) {
      window.clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    stopAudioCapture();
    wsRef.current?.close();
    wsRef.current = null;
  };

  const startSession = async (options?: Partial<SessionOptions>) => {
    setStatus("connecting");
    setTranscript([]);
    setAssistantEvents([]);
    shouldReconnectRef.current = true;
    const session = {
      title: options?.title ?? title,
      participants: options?.participants ?? participantsText.split(",").map((value) => value.trim()).filter(Boolean),
      instruction_prompt: options?.instructionPrompt ?? instructionPrompt,
      assistant_mode: options?.assistantMode ?? assistantMode,
    };

    try {
      const created = await createMeeting(session);
      setMeeting(created);
      const existingTranscript = await fetchTranscript(created.id);
      setTranscript(existingTranscript);
      await connectSocket(created.id, true);
    } catch {
      setStatus("error");
    }
  };

  const updateInstruction = (value: string) => {
    setInstructionPrompt(value);
    sendJson({
      type: "instruction:update",
      meeting_id: meeting?.id,
      instruction_prompt: value,
    });
  };

  const sendManualPrompt = () => {
    if (!manualPrompt.trim()) return;
    sendJson({
      type: "assistant:prompt",
      meeting_id: meeting?.id,
      prompt: manualPrompt,
    });
    setManualPrompt("");
  };

  const endSession = async () => {
    if (!meeting) return;
    setStatus("ending");
    sendJson({ type: "session:end", meeting_id: meeting.id });
    await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/meetings/${meeting.id}/end`, {
      method: "POST",
    });
    stopSession();
    setStatus("idle");
  };

  const exportMeeting = async (format: "txt" | "docx" | "pdf") => {
    if (!meeting) return;
    const response = await fetch(
      `${process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"}/api/meetings/${meeting.id}/export/${format}`,
    );
    if (!response.ok) {
      throw new Error(`Failed to export ${format}`);
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${meeting.title.replaceAll(" ", "_").toLowerCase()}.${format}`;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
  };

  return {
    meeting,
    status,
    transcript,
    assistantEvents,
    title,
    setTitle,
    participantsText,
    setParticipantsText,
    instructionPrompt,
    setInstructionPrompt: updateInstruction,
    assistantMode,
    setAssistantMode,
    manualPrompt,
    setManualPrompt,
    micEnabled,
    startSession,
    endSession,
    sendManualPrompt,
    stopSession,
    exportMeeting,
  };
}
