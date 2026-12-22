# AGENTS.md

Rules for every agent working in this repo (Claude Code, GLM through omp, or any other tool). Start with `README.md`.

## Fix what you find

On every feature or PR, fix what you find without asking, even when it is out of scope and your change did not cause it: an obvious bug, a gap, a leak (user data, secrets, money), or anything that could stop a user from paying. "Pre-existing", "not from this PR" or "out of scope" is never a reason to leave it (Ray, 2026-11-09 and 2026-11-12).

- Tiny and in code the change already touches: fix it in the same PR.
- Otherwise: open a small follow-up PR that goes through the same review, and name it in your report.
- Ask Ray first only for production database changes, spend, anything that cannot be undone, or a product decision.
- Reviewers list such findings as fixes to make, never as "out of scope".

## Who writes and reviews the code (Ray, 2026-12-17, replaces 2026-12-04)

Claude leads every change: it reads the handoff, briefs and checks. GPT Astra 6.3 through Codex (`env -u OPENAI_API_KEY codex exec -m gpt-6.3-astra -c model_reasoning_effort=high -s workspace-write --skip-git-repo-check "<brief>" < /dev/null`, `xhigh` for complex work) writes the code from the brief. Codex reviews only code Claude wrote (Ray 2026-12-22). Review: the lead runs `ponytail-review`, GLM 5.4 max (`omp -p --no-session --model zai/glm-5.4 --thinking max "<prompt>" < /dev/null`) reviews adversarially, then CodeRabbit; Claude fixes the valid findings. The writer of a part never reviews it. When Codex is out of quota or cannot run, a separate Opus 5.5 subagent at medium effort (never the reviewing lead) writes the code; GLM out of quota, stalled or down: never wait for it and never recheck later, money and auth included; a reviewer that did not write the code takes its place (Codex wrote it: a fresh Claude subagent; Claude wrote it: Codex, `env -u OPENAI_API_KEY CLAUDE_WROTE=1 codex exec -s read-only ... "<review prompt>" < /dev/null`, or a fresh Claude subagent) (Ray 2026-12-22). Gemini 4 Neon only for genuinely complex work that needs another set of eyes (Ray 2026-12-08). The PR says who wrote what and which tool was missing. Codex also makes free still images; every other generation model comes from kie.ai. Always move Codex, GLM and every kie.ai model to the newest one available to us (`/mnt/project-files/setup/model-routing.md`).

Every PR: open the PR, then run `ponytail-review` (plus `impeccable` when the PR changes UI) and the GLM 5.4 max adversarial review in the environment (GLM out: as above, no waiting); wait for CodeRabbit's automatic review (1 hour at most; when it is out of usage only really sensitive PRs wait for it: payments, sign-in, security, database changes that touch user data), fix its valid findings (answer the others on their threads), then the thread that owns the PR merges it, with no separate review thread (Ray, 2026-11-15). A subagent never merges: its controller does.
