export interface ElderSession {
  displayName: string;
  caregiverAssisted: boolean;
  token?: string;
}

const SESSION_KEY = 'embercare_cognito_session';

export function loadElderSession(): ElderSession | null {
  try {
    const raw = window.localStorage.getItem(SESSION_KEY);
    return raw ? (JSON.parse(raw) as ElderSession) : null;
  } catch {
    return null;
  }
}

export async function signInWithCaregiverAssist(
  elderName: string,
  caregiverPin: string
): Promise<ElderSession> {
  const cleanName = elderName.trim() || 'Member';
  if (caregiverPin.trim().length < 4) {
    throw new Error('Please enter the 4-digit caregiver setup code.');
  }
  const session: ElderSession = {
    displayName: cleanName,
    caregiverAssisted: true,
    token: `cognito-session-${Date.now()}`,
  };
  window.localStorage.setItem(SESSION_KEY, JSON.stringify(session));
  return session;
}

export function signOutElder(): void {
  window.localStorage.removeItem(SESSION_KEY);
}
