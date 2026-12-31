# Continue a project when an AI client stops

To work in ChatGPT, start [ChatGPT Studio](CHATGPT.md). Share one reviewed checkpoint from your local project if needed. Ask the connected client to call origen_resume, describe the next task and wait. The checkpoint is tied to its exact revision, expires within one hour and is never restored automatically. Reconnect without notes to continue. You control what information moves between clients. A provider's private chats, active jobs and quotas do not transfer. If no notes exist, supply the missing context yourself.

## Optional scene planning with a model

Install with the Hub or ChatGPT launcher first. Keep Studio open for local review. Run SESSION.cmd or `node Core/launch61.mjs session` in another terminal. This feature drafts native scene plans. For general MCP requests use a connected client as described in CHATGPT.md.

1. Open a saved project or enter N and a short lowercase project name. Enter your goal and next task. SAVE writes a checkpoint and ends earlier project access.
2. Specify blender, unity or unreal. Use a trusted local model in Ollama on port 11434 or LM Studio on port 1234. Optional hosted inference uses your own provider credentials. Supply ORIGEN_OPENAI_MODEL and ORIGEN_OPENAI_KEY, ORIGEN_ANTHROPIC_MODEL and ORIGEN_ANTHROPIC_KEY, or ORIGEN_GEMINI_MODEL and ORIGEN_GEMINI_KEY through your private environment. Never paste keys into prompts.
3. Specify the model order for this turn. Review the complete context including recent confirmed plans. PLAN authorizes local drafting. SEND EXTERNAL authorizes the listed external providers, which may charge you. Provider fallback is limited to draft generation after specified availability failures. Authentication errors, malformed responses and ambiguous timeouts stop the turn.
4. Review the proposed plan. KEEP saves a draft. Enter exits with the draft preserved. QUEUE sends it for local review. Confirm the plan and apply the approved job in the matching scratch editor. Inspect the real scene before sharing its result.
5. Return to the terminal. S refreshes status. DONE records a verified result and NEXT starts a new turn. Reopen SESSION.cmd to recover a saved turn. Check actual state before RESET. A reset cannot undo changes or repeat an action.

Project notes and restored versions are described in [PROJECTS.md](PROJECTS.md). Keep private notes, exports and backups out of a public repository.
