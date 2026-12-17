# EmberCare End-to-End QA Checklist (Issue #5 & #9)

- [x] Zero navigation menus or mode switches in the primary Elder UI (`frontend/src/App.tsx`).
- [x] Body font size `>= 18px` (`20px`) and primary button font size `>= 24px` (`24px–26px`) verified by `frontend/tests/accessibility.test.mjs`.
- [x] High-contrast foreground/background ratios (`>= 4.5:1` / `>= 15:1` for primary ink).
- [x] Spoken or typed request triggers S3 upload -> Amazon Transcribe -> Strands Agent WebMCP routing.
- [x] Large-font **Yes / Cancel** confirmation card displays plain-language summary before any DynamoDB write.
- [x] Tapping **Yes** persists confirmed record to DynamoDB (`apply_winter_meal` / `book_community_check_in`) or returns seeded notices (`check_local_welfare_notice`).
- [x] Tapping **Cancel** or sending unconfirmed payload leaves zero partial records in DynamoDB.
- [x] Empty, noisy, or ambiguous transcripts return a gentle retry/clarification prompt without 5xx errors.
- [ ] Live AWS SAM stack deployed to team AWS account and Amplify URL verified externally.
