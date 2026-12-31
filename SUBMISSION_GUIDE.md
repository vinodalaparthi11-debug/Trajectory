# Submission checklist

## 1. Live link
Deploy as instructed in README.md. Copy the actual GitHub Pages URL after the workflow succeeds. Test it in a private/incognito browser window with no GitHub login, including the evidence drawer on a narrow screen.

## 2. Code repository
Use a public repository. Push the entire project source and the original supplied fictional data. Confirm .github/workflows/pages.yml is present. Do not commit .venv, node_modules, credentials or secret API tokens. The included .gitignore handles build and dependency directories.

## 3. Full AI chats (mandatory, not included in this ZIP)
Export each conversation actually used for this task **unaltered** after the final AI-assisted work is complete. This folder contains only an empty Git placeholder, not an AI-written transcript. Do not submit a generated rewrite.
- Open each AI conversation in the browser where you used it.
- Use a trusted chat-export browser extension supporting Markdown, as required by the assignment. Verify its permissions and install only from the official browser extension store.
- Export the complete chat as .md. Do not trim prompts, responses or tool-visible content.
- Open each exported Markdown file locally and check the first and last messages, all your own prompts, and the entire conversation are present.
- Save files inside ai-chats/ (e.g., chatgpt-trajectory.md; additional exports individually named).
- Use ChatGPT's Share control to generate the genuine conversation link, and do the same for other services used if applicable. Verify the shared view opens and review what is publicly shared. Share only conversations relevant to this task.
- If another AI was used in an editor, export its real chat history into the same folder. Do not ask an AI to reconstruct a transcript.
- Commit/push the exported files after checking them. Confirm that the Markdown files are visible in the public repo.

## 4. Demonstration video (~5 minutes, maximum 10)
Record yourself demonstrating and explaining the actual project; follow any additional recording instructions in the assignment. A suggested structure:
- 0:00–0:25: State the task and show the published site.
- 0:25–1:10: Company overview and revenue/profit trajectory. Explain the difference between financial year and filing date.
- 1:10–2:50: Show the missing FY21, duplicate S1081, revised FY22 (S1166/S1171), suspicious FY24 and loan chronology conflict; click multiple evidence drawers and explain the handling.
- 2:50–3:25: Show company milestones and filtering, mobile layout and unknown-ID error.
- 3:25–4:30: Open VS Code: raw JSON, ingestion adapter, SQLite schema, FastAPI Swagger, React and GitHub Actions. Explain that chart values come from SQLite and the public export is deterministic.
- 4:30–5:00: Show the public repository and conclude with limitations: missing real CIN/status, no assumption about flagged units, no actual MCA verification, no fabricated failed products. No AI agent is implemented; the system uses deterministic processing.

You can use OBS Studio, as you may already have it installed. Record your own voice and desktop; check audio and readability. Hide personal accounts, notifications and credentials. Upload according to the assignment's submission instructions, ensuring the reviewer can access the video.

## Copy into the actual submission after completing the above
- Live website: [paste actual URL]
- Public GitHub repository: [paste actual URL]
- AI shared chat link(s): [paste genuine links]
- Markdown exports: [paste repository ai-chats folder URL]
- Demo video: [paste accessible video URL or attach as instructed]

Do not submit the placeholder links.
