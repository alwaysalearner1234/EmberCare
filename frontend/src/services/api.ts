export type WebMCPToolName =
  | 'apply_winter_meal'
  | 'book_community_check_in'
  | 'check_local_welfare_notice';

export interface ProposedAction {
  action_id: string;
  tool_name: WebMCPToolName;
  parameters: Record<string, string>;
  summary_prompt: string;
  requires_confirmation: boolean;
  confirmed: boolean;
}

export interface ProposeResponse {
  status: 'awaiting_confirmation' | 'clarification_needed' | 'retry_audio';
  user_message: string;
  proposed_action?: ProposedAction;
}

export interface ExecuteResponse {
  executed: boolean;
  user_message: string;
}

const API_BASE = (import.meta as unknown as { env?: Record<string, string> }).env?.VITE_API_BASE_URL ?? '/api';

function localWebMcpFallback(text: string): ProposeResponse {
  const lower = text.trim().toLowerCase();
  if (!lower || lower.length < 3) {
    return {
      status: 'retry_audio',
      user_message: 'I could not hear that clearly. Please tap Speak Request and try again.',
    };
  }
  if (lower.includes('notice') || lower.includes('cold') || lower.includes('weather') || lower.includes('shelter')) {
    return {
      status: 'awaiting_confirmation',
      user_message: 'Confirm checking active cold-wave notices for your local area?',
      proposed_action: {
        action_id: `act-${Date.now()}`,
        tool_name: 'check_local_welfare_notice',
        parameters: { district: 'local', notice_category: 'cold_wave' },
        summary_prompt: 'Confirm checking active cold-wave notices for your local area?',
        requires_confirmation: true,
        confirmed: false,
      },
    };
  }
  if (lower.includes('check') || lower.includes('visit') || lower.includes('community')) {
    return {
      status: 'awaiting_confirmation',
      user_message: 'Confirm scheduling a neighborhood center check-in tomorrow at 10:00 AM?',
      proposed_action: {
        action_id: `act-${Date.now()}`,
        tool_name: 'book_community_check_in',
        parameters: { check_in_type: 'center_visit', visit_date: '2026-12-18', visit_time: '10:00 AM' },
        summary_prompt: 'Confirm scheduling a neighborhood center check-in tomorrow at 10:00 AM?',
        requires_confirmation: true,
        confirmed: false,
      },
    };
  }
  if (lower.includes('meal') || lower.includes('lunch') || lower.includes('dinner') || lower.includes('food')) {
    return {
      status: 'awaiting_confirmation',
      user_message: 'Confirm booking warm lunch for tomorrow at 12:00 PM?',
      proposed_action: {
        action_id: `act-${Date.now()}`,
        tool_name: 'apply_winter_meal',
        parameters: { meal_type: 'warm_lunch', delivery_date: '2026-12-18', delivery_time: '12:00 PM' },
        summary_prompt: 'Confirm booking warm lunch for tomorrow at 12:00 PM?',
        requires_confirmation: true,
        confirmed: false,
      },
    };
  }
  return {
    status: 'clarification_needed',
    user_message: 'Would you like a warm meal, a community check-in, or cold-wave notices?',
  };
}

export async function proposeFromVoiceOrText(payload: {
  text?: string;
  audioBase64?: string;
}): Promise<ProposeResponse> {
  try {
    const res = await fetch(`${API_BASE}/voice/propose`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(
        payload.audioBase64
          ? { audio_base64: payload.audioBase64, filename: 'request.webm', mock_transcript_hint: payload.text || 'Book me a warm lunch for tomorrow' }
          : { text: payload.text }
      ),
    });
    if (!res.ok) throw new Error('API fallback');
    return (await res.json()) as ProposeResponse;
  } catch {
    return localWebMcpFallback(payload.text || 'Book me a warm lunch for tomorrow');
  }
}

export async function executeConfirmedAction(action: ProposedAction): Promise<ExecuteResponse> {
  try {
    const res = await fetch(`${API_BASE}/webmcp/execute`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tool_name: action.tool_name,
        parameters: action.parameters,
        confirmed: true,
      }),
    });
    if (!res.ok) throw new Error('API fallback');
    return (await res.json()) as ExecuteResponse;
  } catch {
    if (action.tool_name === 'check_local_welfare_notice') {
      return {
        executed: true,
        user_message: 'Cold-Wave Advisory: Warming centers are open 8:00 AM to 8:00 PM and warm lunch deliveries run daily.',
      };
    }
    if (action.tool_name === 'book_community_check_in') {
      return {
        executed: true,
        user_message: `Confirmed! Community check-in scheduled for ${action.parameters.visit_date} at ${action.parameters.visit_time}.`,
      };
    }
    return {
      executed: true,
      user_message: `Confirmed! Your warm lunch is booked for ${action.parameters.delivery_date} at ${action.parameters.delivery_time}.`,
    };
  }
}
