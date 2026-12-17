# EmberCare — Voice-First Winter Digital Companion for Older Adults

**Winter Hacks (December 17–20, 2026 IST)** · WeMakeDevs × AWS Builder Center

EmberCare replaces cluttered multi-menu portals with a **single-screen, high-contrast, voice-first web app** powered by **WebMCP mediation** and built 100% on **AWS**.

## Why WebMCP + Voice?
- **The Accessibility Gap:** Older adults show **95.4** digital access vs. **56.2** digital capability (2025 Digital Divide Survey benchmark).
- **Measurable Impact:** Controlled evaluations show task completion rising from **20.0%** without WebMCP assistance to **93.3%** with WebMCP agent mediation.
- **Human-in-the-Loop Safety:** Every spoken request renders a large-font **Yes / Cancel** confirmation card before any DynamoDB mutation runs.

## P0 WebMCP Tools
| Tool | Purpose | Backing Store |
| :--- | :--- | :--- |
| `apply_winter_meal` | Request a warm lunch, dinner, or soup pack delivery | DynamoDB `MealsTable` |
| `book_community_check_in` | Schedule a neighborhood center visit or phone check-in | DynamoDB `CheckInsTable` |
| `check_local_welfare_notice` | Retrieve local cold-wave and warming-shelter notices | DynamoDB `NoticesTable` |

## AWS Architecture
```text
[Elder UI (AWS Amplify)]
   │  1. One-tap Speak Request (>= 24px buttons, >= 18px body)
   ▼
[API Gateway] ──▶ [VoicePropose Lambda] ──▶ [Amazon S3 + Amazon Transcribe]
                                                   │
                                                   ▼
                                            [Strands Agents]
                                       (Maps intent -> WebMCP tool)
                                                   │
   ┌───────────────────────────────────────────────┘
   ▼  2. Large-font Yes / Cancel Confirmation Card
[Elder UI] ──(Tap "Yes")──▶ [WebMcpExecute Lambda] ──▶ [Amazon DynamoDB]

Auth: [Amazon Cognito]   Local Dev: [AWS SAM CLI + LocalStack]   P1 Alerts: [EventBridge + SNS]
```

## Four-Person Team Topology
| Member | Track | Ownership |
| :--- | :--- | :--- |
| **Adhitya** | `track:frontend` | AWS Amplify, Elder UI, voice capture, Yes/Cancel confirmation card, accessibility audit |
| **Lidiya** | `track:agent-voice` | Amazon S3, Amazon Transcribe, Strands Agents WebMCP routing, error & cancellation handling |
| **Atharv** | `track:backend` | Shared contracts, SAM CLI + LocalStack, Lambda + API Gateway, DynamoDB, CloudWatch logs |
| **Sujal** | `track:auth-qa-demo` | Amazon Cognito onboarding, E2E QA, P1 EventBridge/SNS reminders, README & demo video |

## Local Verification & Testing
```bash
# 1. Run all Python tests (Agent, Backend, and E2E Vertical Slice + Smoke Check)
python3 scripts/smoke_test.py

# 2. Build & test the Elder UI frontend
cd frontend && npm install && npm run build && npm test
```
