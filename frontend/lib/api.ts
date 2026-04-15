import type { Meeting, TranscriptSegment } from "./types";

const baseUrl = process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000";

export async function createMeeting(input: {
  title: string;
  participants: string[];
  instruction_prompt: string;
  assistant_mode: string;
}): Promise<Meeting> {
  const response = await fetch(`${baseUrl}/api/meetings`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!response.ok) {
    throw new Error("Failed to create meeting");
  }
  return response.json();
}

export async function fetchTranscript(meetingId: number): Promise<TranscriptSegment[]> {
  const response = await fetch(`${baseUrl}/api/meetings/${meetingId}/transcript`, {
    cache: "no-store",
  });
  if (!response.ok) {
    return [];
  }
  return response.json();
}

export async function addTranscriptSegment(
  meetingId: number,
  input: {
    speaker_label: string;
    text: string;
    start_time_ms: number;
    end_time_ms: number;
    is_final: boolean;
    confidence: number;
  },
): Promise<{ segment: TranscriptSegment; assistant?: { type: string; text: string } | null }> {
  const response = await fetch(`${baseUrl}/api/meetings/${meetingId}/transcript`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(input),
  });
  if (!response.ok) {
    throw new Error("Failed to add transcript segment");
  }
  return response.json();
}

export async function askAssistant(
  meetingId: number,
  prompt: string,
): Promise<{ type: string; text: string }> {
  const response = await fetch(`${baseUrl}/api/meetings/${meetingId}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ prompt }),
  });
  if (!response.ok) {
    throw new Error("Failed to ask assistant");
  }
  return response.json();
}

export async function endMeeting(meetingId: number): Promise<{
  summary: string;
  action_items: string[];
}> {
  const response = await fetch(`${baseUrl}/api/meetings/${meetingId}/end`, {
    method: "POST",
  });
  if (!response.ok) {
    throw new Error("Failed to end meeting");
  }
  return response.json();
}

export function getSocketUrl(meetingId: number): string {
  const url = new URL(baseUrl);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return `${url.protocol}//${url.host}/ws/meetings/${meetingId}`;
}
