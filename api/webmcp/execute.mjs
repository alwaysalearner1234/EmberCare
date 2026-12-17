const SEEDED_NOTICES = [
  {
    notice_id: 'notice-cold-wave-01',
    title: 'Cold-Wave Advisory: Overnight Drop Below 2°C',
    message: 'Warming centers open 8:00 AM–8:00 PM; warm lunch deliveries run daily.',
  },
];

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
  if (body.confirmed !== true) {
    return res.status(400).json({ error: 'Confirmation required before execution.', confirmed: false });
  }

  const tool = body.tool_name;
  const params = body.parameters || {};

  if (tool === 'apply_winter_meal') {
    const label = String(params.meal_type || 'warm_lunch').replace('_', ' ');
    return res.status(200).json({
      executed: true,
      tool_name: tool,
      user_message: `Confirmed! Your ${label} is booked for ${params.delivery_date} at ${params.delivery_time}.`,
      record: { record_id: `meal-${Date.now()}`, ...params, status: 'CONFIRMED' },
    });
  }

  if (tool === 'book_community_check_in') {
    return res.status(200).json({
      executed: true,
      tool_name: tool,
      user_message: `Confirmed! Community check-in scheduled for ${params.visit_date} at ${params.visit_time}.`,
      record: { record_id: `checkin-${Date.now()}`, ...params, status: 'CONFIRMED' },
    });
  }

  if (tool === 'check_local_welfare_notice') {
    const summary = SEEDED_NOTICES.map((n) => `${n.title}: ${n.message}`).join('; ');
    return res.status(200).json({
      executed: true,
      tool_name: tool,
      user_message: summary,
      notices: SEEDED_NOTICES,
    });
  }

  return res.status(400).json({ error: `Unsupported WebMCP tool: ${tool}` });
}
