import React from 'react';
import { ProposedAction } from '../services/api';

interface ConfirmationCardProps {
  action: ProposedAction;
  isSubmitting: boolean;
  onConfirmYes: () => void;
  onCancel: () => void;
}

export const ConfirmationCard: React.FC<ConfirmationCardProps> = ({
  action,
  isSubmitting,
  onConfirmYes,
  onCancel,
}) => {
  return (
    <section
      className="ember-card"
      role="region"
      aria-label="Confirm your request"
      aria-live="polite"
    >
      <p className="ember-card-prompt">{action.summary_prompt}</p>
      <div className="ember-actions">
        <button
          type="button"
          className="ember-yes-btn"
          disabled={isSubmitting}
          onClick={onConfirmYes}
        >
          {isSubmitting ? 'Saving...' : 'Yes'}
        </button>
        <button
          type="button"
          className="ember-cancel-btn"
          disabled={isSubmitting}
          onClick={onCancel}
        >
          Cancel
        </button>
      </div>
    </section>
  );
};
