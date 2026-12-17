# EmberCare Agent & Voice Layer (`/agent`)

Covers **track:agent-voice** (Issues **#4**, **#7**, and **#11**):
- **Issue #4**: Strands Agents setup with typed WebMCP tools (`apply_winter_meal`, `book_community_check_in`, `check_local_welfare_notice`) aligned with `/contracts/webmcp_schemas.json`.
- **Issue #7**: Amazon S3 audio upload + Amazon Transcribe speech-to-text wired into Strands routing to emit a Yes/Cancel confirmation card payload.
- **Issue #11**: Graceful handling for empty/unclear audio, sensible defaults for missing date/time parameters, clarification prompts for ambiguous requests, and zero DynamoDB writes on cancellation.

## Running Local Tests

```bash
python3 -m unittest discover -s agent/tests -v
```

By default, S3, Amazon Transcribe, Strands Agents, and DynamoDB run against deterministic local mocks so the suite passes without live AWS credentials. Set `EMBERCARE_USE_LIVE_AWS=true`, `EMBERCARE_USE_LIVE_STRANDS=true`, and `EMBERCARE_AUDIO_BUCKET=<bucket>` to use live AWS services.
