# EmberCare System Architecture

## Monorepo Layout
- `frontend/` — Zero-clutter, high-contrast Elder UI (`>= 18px` body, `>= 24px` buttons) hosted on AWS Amplify.
- `agent/` — Strands Agents WebMCP tool router (`apply_winter_meal`, `book_community_check_in`, `check_local_welfare_notice`) and S3 + Amazon Transcribe voice pipeline.
- `backend/` — AWS SAM CLI infrastructure (`template.yaml`), LocalStack Docker config, API Gateway + Lambda handlers, DynamoDB persistence, CloudWatch JSON logging, and P1 EventBridge + SNS winter reminders.
- `contracts/` — Shared JSON Schemas locking request/response payloads and Yes/Cancel confirmation contracts across all 4 tracks.
- `docs/` — QA checklist, demo storyboard, timed video script, and submission writeup.

## End-to-End Request Flow
1. Older adult taps the single **Speak Request** button in the Amplify Elder UI.
2. Audio uploads to **Amazon S3** and **Amazon Transcribe** produces the transcript.
3. **Strands Agents** maps natural-language intent to one WebMCP tool and returns a plain-language confirmation payload.
4. UI renders a high-contrast **Yes / Cancel** confirmation card (`confirmed: false` initially).
5. Only when the user taps **Yes** (`confirmed: true`) does **API Gateway → AWS Lambda** write to **Amazon DynamoDB**. Tapping **Cancel** aborts cleanly with zero database mutations.
