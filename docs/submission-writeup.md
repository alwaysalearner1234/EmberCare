# EmberCare — Winter Hacks Submission Writeup

## Inspiration
During winter cold waves, homebound older adults depend on warm meals, community check-ins, and timely weather advisories—yet standard web portals create steep accessibility barriers through nested navigation and complex forms.

## What It Does
EmberCare provides a zero-clutter, single-screen voice companion powered by **WebMCP mediation** on **AWS**. Older adults tap one large **Speak Request** button, review a high-contrast **Yes / Cancel** confirmation card in plain language, and confirm before any backend action executes.

## Architecture & AWS Services
- **AWS Amplify**: Hosts the high-contrast (`>= 18px` body, `>= 24px` buttons) React Elder UI.
- **Amazon S3 & Amazon Transcribe**: Stores voice clips and transcribes spoken requests.
- **Strands Agents (Open Source)**: Maps natural language to `apply_winter_meal`, `book_community_check_in`, and `check_local_welfare_notice`.
- **AWS Lambda, API Gateway & DynamoDB**: Enforces explicit confirmation before persisting bookings or serving cold-wave advisories.
- **Amazon Cognito**: Caregiver-assisted lightweight onboarding.
- **Amazon EventBridge & Amazon SNS (P1)**: Scheduled winter check-in alerts without cluttering the Elder UI.
