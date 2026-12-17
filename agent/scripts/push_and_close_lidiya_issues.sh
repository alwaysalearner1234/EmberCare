#!/usr/bin/env bash
set -euo pipefail

REPO="alwaysalearner1234/EmberCare"

git add contracts/webmcp_schemas.json agent/
git commit -m "feat(agent): implement Strands WebMCP router, S3/Transcribe pipeline, and graceful error handling (#4, #7, #11)"
git push origin main

gh issue close 4 -R "$REPO" --comment "Implemented Strands Agents WebMCP tool registry and text-to-tool router in \`/agent\` (\`apply_winter_meal\`, \`book_community_check_in\`, \`check_local_welfare_notice\`) aligned with \`/contracts/webmcp_schemas.json\`, with offline local tests passing."

gh issue close 7 -R "$REPO" --comment "Wired Amazon S3 audio upload and Amazon Transcribe speech-to-text into \`EmberCareVoicePipeline\` (\`/agent/voice_pipeline.py\`) with an in-memory mock AWS fallback and structured Yes/Cancel confirmation card payload output."

gh issue close 11 -R "$REPO" --comment "Added graceful handling for empty/inaudible/low-confidence audio, sensible defaults for missing date/time parameters, clarification prompts for ambiguous requests, and zero DynamoDB writes on cancellation. Verified via \`python3 -m unittest discover -s agent/tests -v\`."
