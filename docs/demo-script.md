# EmberCare Under-3-Minute Demo Script (Target: 2m 45s)

- **[0:00–0:35] Hook & Problem:** Winter isolation makes community services essential, yet older adults face portals full of nested menus and tiny forms.
- **[0:35–1:05] The WebMCP Shift:** Digital access sits at **95.4**, while digital capability lags at **56.2**. With WebMCP mediation, task completion jumps from **20.0%** to **93.3%**.
- **[1:05–2:15] Live Demo:** Open EmberCare on AWS Amplify. Zero menus, zero mode switches—just one high-contrast **Speak Request** button. Speak *"Book me a warm lunch for tomorrow"*. Audio streams to Amazon S3 and Amazon Transcribe; Strands Agents selects `apply_winter_meal` and renders a large-font confirmation card: *"Confirm booking warm lunch for tomorrow at 12:00 PM?"* Tap **Yes**—Lambda verifies confirmation and writes to DynamoDB.
- **[2:15–2:45] Built 100% on AWS:** Summarize Amplify, S3, Transcribe, Strands Agents, API Gateway, Lambda, DynamoDB, Cognito onboarding, and optional EventBridge + SNS check-in alerts.
