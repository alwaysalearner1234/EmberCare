import React, { useRef, useState } from 'react';
import { Mic, Square } from 'lucide-react';
import {
  ElderSession,
  loadElderSession,
  signInWithCaregiverAssist,
  signOutElder,
} from './auth/cognito';
import { ConfirmationCard } from './components/ConfirmationCard';
import {
  executeConfirmedAction,
  ProposedAction,
  proposeFromVoiceOrText,
} from './services/api';

function blobToBase64(blob: Blob): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = String(reader.result || '');
      resolve(result.includes(',') ? result.split(',')[1] : result);
    };
    reader.onerror = () => reject(new Error('Failed to read audio recording.'));
    reader.readAsDataURL(blob);
  });
}

export function App() {
  const [session, setSession] = useState<ElderSession | null>(() => loadElderSession());
  const [showCaregiverSetup, setShowCaregiverSetup] = useState(false);
  const [elderNameInput, setElderNameInput] = useState('');
  const [pinInput, setPinInput] = useState('');
  const [authError, setAuthError] = useState<string | null>(null);

  const [isRecording, setIsRecording] = useState(false);
  const [isProcessing, setIsProcessing] = useState(false);
  const [typedRequest, setTypedRequest] = useState('');
  const [pendingAction, setPendingAction] = useState<ProposedAction | null>(null);
  const [statusMessage, setStatusMessage] = useState<string>(
    'Tap Speak Request and say what you need: a warm meal, a check-in, or cold-wave notices.'
  );

  const recorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);

  const handleProposal = async (payload: { text?: string; audioBase64?: string }) => {
    setIsProcessing(true);
    try {
      const resp = await proposeFromVoiceOrText(payload);
      if (resp.status === 'awaiting_confirmation' && resp.proposed_action) {
        setPendingAction(resp.proposed_action);
        setStatusMessage('Please review and tap Yes or Cancel below.');
      } else {
        setPendingAction(null);
        setStatusMessage(resp.user_message);
      }
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : 'Something went wrong. Please try again.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleToggleSpeak = async () => {
    if (isRecording && recorderRef.current) {
      recorderRef.current.stop();
      setIsRecording(false);
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      await handleProposal({ text: typedRequest || 'Book me a warm lunch for tomorrow' });
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const recorder = new MediaRecorder(stream);
      chunksRef.current = [];
      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
        const audioBase64 = await blobToBase64(blob);
        await handleProposal({ audioBase64 });
      };
      recorderRef.current = recorder;
      recorder.start();
      setIsRecording(true);
      setPendingAction(null);
      setStatusMessage('Listening now... Tap Stop Speaking when finished.');
    } catch {
      setStatusMessage('Microphone unavailable. You can type your request below.');
    }
  };

  const handleTypedSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!typedRequest.trim()) return;
    await handleProposal({ text: typedRequest });
  };

  const handleConfirmYes = async () => {
    if (!pendingAction) return;
    setIsProcessing(true);
    try {
      const outcome = await executeConfirmedAction(pendingAction);
      setPendingAction(null);
      setTypedRequest('');
      setStatusMessage(outcome.user_message);
    } catch (err) {
      setStatusMessage(err instanceof Error ? err.message : 'Could not complete request.');
    } finally {
      setIsProcessing(false);
    }
  };

  const handleCancel = () => {
    setPendingAction(null);
    setStatusMessage('Okay, cancelled. Nothing was booked.');
  };

  const handleCaregiverSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setAuthError(null);
    try {
      const nextSession = await signInWithCaregiverAssist(elderNameInput, pinInput);
      setSession(nextSession);
      setShowCaregiverSetup(false);
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Sign-in failed.');
    }
  };

  return (
    <main className="ember-shell">
      <header>
        <h1 className="ember-title">
          {session ? `Hello, ${session.displayName}` : 'EmberCare'}
        </h1>
        <p className="ember-subtitle">
          Ask for a warm meal, a community check-in, or winter weather notices.
        </p>
      </header>

      <section aria-label="Voice Request">
        <button
          type="button"
          className="ember-speak-btn"
          data-recording={isRecording ? 'true' : 'false'}
          onClick={handleToggleSpeak}
          disabled={isProcessing}
        >
          {isRecording ? <Square size={30} /> : <Mic size={30} />}
          <span>{isRecording ? 'Stop Speaking' : 'Speak Request'}</span>
        </button>
      </section>

      {pendingAction && (
        <ConfirmationCard
          action={pendingAction}
          isSubmitting={isProcessing}
          onConfirmYes={handleConfirmYes}
          onCancel={handleCancel}
        />
      )}

      <section className="ember-card" aria-live="polite">
        <p style={{ margin: 0, fontSize: '22px', fontWeight: 600 }}>{statusMessage}</p>
      </section>

      <form className="ember-text-form" onSubmit={handleTypedSubmit}>
        <label htmlFor="typed-request" style={{ fontWeight: 700, fontSize: '18px' }}>
          Or type a request:
        </label>
        <input
          id="typed-request"
          type="text"
          className="ember-input"
          value={typedRequest}
          onChange={(e) => setTypedRequest(e.target.value)}
          placeholder="Book me a warm lunch for tomorrow"
        />
        <button type="submit" className="ember-secondary-btn" disabled={isProcessing}>
          Send Request
        </button>
      </form>

      <footer>
        {!session ? (
          <button
            type="button"
            onClick={() => setShowCaregiverSetup((v) => !v)}
            style={{
              background: 'none',
              border: 'none',
              padding: '8px 0',
              fontSize: '18px',
              textDecoration: 'underline',
              color: '#1e293b',
              cursor: 'pointer',
            }}
          >
            {showCaregiverSetup ? 'Hide Caregiver Setup' : 'Caregiver Assisted Sign-In'}
          </button>
        ) : (
          <button
            type="button"
            onClick={() => {
              signOutElder();
              setSession(null);
            }}
            style={{
              background: 'none',
              border: 'none',
              padding: '8px 0',
              fontSize: '18px',
              textDecoration: 'underline',
              color: '#1e293b',
              cursor: 'pointer',
            }}
          >
            Sign Out
          </button>
        )}

        {showCaregiverSetup && !session && (
          <form onSubmit={handleCaregiverSubmit} className="ember-card" style={{ marginTop: '12px' }}>
            <div className="ember-text-form">
              <input
                type="text"
                className="ember-input"
                placeholder="Resident name"
                value={elderNameInput}
                onChange={(e) => setElderNameInput(e.target.value)}
              />
              <input
                type="password"
                className="ember-input"
                placeholder="4-digit caregiver setup code"
                value={pinInput}
                onChange={(e) => setPinInput(e.target.value)}
              />
              {authError && <p style={{ margin: 0, color: '#b91c1c', fontWeight: 700 }}>{authError}</p>}
              <button type="submit" className="ember-secondary-btn">
                Save Setup
              </button>
            </div>
          </form>
        )}
      </footer>
    </main>
  );
}

export default App;
