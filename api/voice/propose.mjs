const UNCLEAR = new Set(['[inaudible]', '[noise]', '...', 'um', 'uh']);

function parseBody(req) {
  if (!req.body) return {};
  if (typeof req.body === 'string') {
    try { return JSON.parse(req.body); } catch { return null; }
  }
  return req.body;
}

export default function handler(req, res) {
  if (req.method !== 'POST') {
    return res.status(405).json({ error: 'Method not allowed' });
  }
  const body = parseBody(req);
  if (body === null) {
    return res.status(400).json({ error: 'Invalid JSON request body.' });
  }

  const rawText = String(body.mock_transcript_hint || body.text || '').trim();
  const lower = rawText.toLowerCase();

  if (!lower || UNCLEAR.has(lower) || lower.length < 3) {
    return res.status(200).json({
      status: 'retry_audio',
      user_message: 'I could not hear that clearly. Please tap Speak Request and try again.',
      error_code: 'UNCLEAR_AUDIO',
    });
  }

  const tomorrow = new Date(Date.now() + 86400000).toISOString().slice(0, 10);

  if (lower.includes('notice') || lower.includes('cold') || lower.includes('weather') || lower.includes('shelter')) {
    const prompt = 'Confirm checking active cold-wave notices for your local area?';
    return res.status(200).json({
      status: 'awaiting_confirmation',
      user_message: prompt,
      proposed_action: {
        action_id: `act_${Date.now()}`,
        tool_name: 'check_local_welfare_notice',
        parameters: { district: 'local', notice_category: 'cold_wave' },
        summary_prompt: prompt,
        requires_confirmation: true,
        confirmed: false,
      },
    });
  }

  if (lower.includes('meal') || lower.includes('lunch') || lower.includes('dinner') || lower.includes('soup') || lower.includes('food')) {
    const mealType = lower.includes('dinner') ? 'warm_dinner' : lower.includes('soup') ? 'soup_pack' : 'warm_lunch';
    const time = mealType === 'warm_dinner' ? '6:00 PM' : '12:00 PM';
    const label = mealType.replace('_', ' ');
    const prompt = `Confirm booking ${label} for tomorrow at ${time}?`;
    return res.status(200).json({
      status: 'awaiting_confirmation',
      user_message: prompt,
      proposed_action: {
        action_id: `act_${Date.now()}`,
        tool_name: 'apply_winter_meal',
        parameters: { meal_type: mealType, delivery_date: tomorrow, delivery_time: time },
        summary_prompt: prompt,
        requires_confirmation: true,
        confirmed: false,
      },
    });
  }

  if (lower.includes('check') || lower.includes('visit') || lower.includes('community') || lower.includes('center')) {
    const checkInType = lower.includes('phone') || lower.includes('call') ? 'phone_check_in' : 'center_visit';
    const prompt = `Confirm scheduling a community check-in tomorrow at 10:00 AM?`;
    return res.status(200).json({
      status: 'awaiting_confirmation',
      user_message: prompt,
      proposed_action: {
        action_id: `act_${Date.now()}`,
        tool_name: 'book_community_check_in',
        parameters: { check_in_type: checkInType, visit_date: tomorrow, visit_time: '10:00 AM' },
        summary_prompt: prompt,
        requires_confirmation: true,
        confirmed: false,
      },
    });
  }

  return res.status(200).json({
    status: 'clarification_needed',
    user_message: 'Would you like a warm meal, a community check-in, or cold-wave notices?',
    error_code: 'AMBIGUOUS_INTENT',
  });
}
