export type Meeting = {
  id: number;
  title: string;
  participants_json: string[];
  instruction_prompt: string;
  assistant_mode: string;
  started_at: string;
  ended_at: string | null;
  status: string;
};

export type TranscriptSegment = {
  id: number;
  meeting_id: number;
  speaker_label: string;
  text: string;
  start_time_ms: number;
  end_time_ms: number;
  is_final: boolean;
  confidence: number;
  created_at: string;
};

export type AssistantEvent = {
  id: number;
  meeting_id: number;
  event_type: string;
  trigger_type: string;
  input_context_json: Record<string, unknown>;
  output_text: string;
  created_at: string;
};

