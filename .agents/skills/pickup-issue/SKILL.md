---
name: pickup-issue
description: Pick up a GitHub issue, ask for decisions and a low/medium-tier delegation plan before Go, then orchestrate subagents autonomously through implementation, review, testing, merge, and closure.
---

# Pick up a GitHub issue

## Before Go

Read the repo's agent instructions, the issue and its comments, linked decisions, and open
blockers. State the issue title and what counts as done.

Ask only for decisions or actions that need me. Give a recommended default where possible. Use
clickable choices when supported. Ask one question at a time when the answer changes what you ask
next.

Draft the **delegation plan** (see [Orchestration](#orchestration)): the tasks the issue breaks
into, each with its tier and whether it runs in parallel. Show it with your questions, as a short
table.

Keep this phase read-only. If there are no questions, say so, show the plan and wait for **Go**. A
lone **Go** accepts the defaults and the delegation plan you stated. An explicit instruction to
start counts as Go.

## After Go

When you start work, mark the issue **In progress** using the repo's existing label or project
status so others can see it's been picked up. If the repo has no such label or status, report that
and continue the work.

Own the issue through implementation, testing, merge, and closure, subject to any limits I set.
Follow the repo's workflow.

### Autonomy

After Go, work autonomously to the end. Settle each later choice yourself with the recommended
default and record it in the PR.

Wherever a skill or doc asks the parent or lead developer to approve something (clips, a card
picture, a game fingerprint, starter sign-off), dispatch an independent fresh-context review agent
with the evidence instead. Its APPROVE, with no blocking findings, is the approval: record it where
the workflow records approvals and name the agent review as the approver. A REJECT is a finding to
fix and review again.

Before any Gemini call, follow `$gemini-calls`. For a `$create-game` run, Go authorizes Gemini
calls within that skill's spending cap. For other issues, ask me in chat with the model, call
count and estimated cost and wait for my yes. Keep going on independent work while you wait.

### Orchestration

You are the **orchestrator**: you plan, delegate, integrate and own the result. Subagents do the
work, on the cheapest tier that can do each task well. Pass the model and reasoning effort
explicitly on each subagent call.

| Tier             | Models                                                      | Give it                                                               | Examples                                                                                                                                                                                 |
| ---------------- | ----------------------------------------------------------- | --------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Low**          | Claude Haiku on high effort, or Gemini Helium on low effort | Mechanical, read-only or fully specified work with a checkable result | Find files and call sites, read logs or CI output, run the deterministic checks and report failures, apply a rename or a written-out edit, set labels, check that an issue closed        |
| **Medium**       | Claude Sonnet or Gemini Helium, on medium effort            | Bounded work that needs judgment within a clear brief                 | Implement a slice with its tests, write a failing test, fix a diagnosed bug, the `$code-review` Spec and Standards reviewers, approval reviews, emulator runs, language reviews, PR body |
| **Orchestrator** | You: generally Claude Opus or Gemini Neon                   | Work whose cost of error is high or that needs the whole picture      | Design choices, unclear diagnosis, splitting the work, merging results, final verification, the merge                                                                                    |

Use the models of the agent you run in: Claude models under Claude Code, Gemini models under
Gemini.

When unsure between two tiers, pick the cheaper one and escalate on failure.

**Delegate.** Give each subagent a self-contained brief: the goal, the files it may touch, what
done looks like, and what to report back. Run independent tasks in parallel. Two writers never
touch the same files at once; tasks that share files run one after the other.

**Escalate.** When a subagent's result is wrong, incomplete or unsure, retry once on the next tier
up (low → medium → orchestrator) with what went wrong. Record escalations in the PR.

**Assimilate.** Read every result and diff yourself before building on it. Combine the pieces into
one coherent change, resolve conflicts between them, and run the checks on the whole. The result is
one finished piece of work, as if one developer wrote it.

Update the delegation plan when the work turns out different, and note the change in the PR.

### Required skills

- **`$code-review`** for every change. Run the Spec and Standards reviews with fresh-context
  reviewers. Address verified blockers and recheck affected paths.
- **`$pr`** when preparing or updating the pull request description.
- **`$tdd`** when building behavior test-first or reproducing a regression.
- **`$diagnosing-bugs`** when the cause of a bug or regression is unclear.
- **`$create-game`** to create, improve, port or move games. Use the target app's language review.
- **`$improve-codebase-architecture`** when I ask for an architecture review. Apply the agreed
  changes within the approved scope.
- **`$handoff`** if another session needs to take over.

Use the repo's other applicable skills as well. If a named skill is unavailable, follow the
equivalent repo workflow and report what you could verify.

## Finish

Test the change with `$testing`: the deterministic checks, the emulator, the family tablet only
when that skill calls for it, then CI. Exercise the changed behavior through its normal entry
point.

When opening a PR, apply the matching release-notes category label per `docs/release-policy.md`
and `.github/release.yml`. Never push `v*` release tags or cut a versioned release unless
explicitly asked by the user.

Track CI on the merge candidate. Diagnose failures, retry transient failures, and rerun checks
affected by fixes. Record which acceptance items passed, which still need evidence, and which I
explicitly waived.

### Log the cost

Before the issue closes, whether by a merge with `Closes #n` or by hand, comment on it with the
session's usage: read the plan limits with the app's usage tool (under Claude Code,
`mcp__ccd_session_mgmt__get_usage`) and post the 5-hour limit's percent used (the usage card's
current session), with the weekly limit and this session's context window beside it. Where the
tool reports no plan limits, post what it does report and why.

### Merge and close

Honor any merge hold. Otherwise, when the required reviews, checks, and acceptance items are
satisfied or explicitly waived, merge the PR if one is needed. Verify the issue is closed. If the
merge didn't close it automatically, close it. If something only I can do blocks the issue, such as
typing the signing password, ask for that specific action and keep going on independent work.

### Clean up

Once the PR has merged, follow **Cleaning up** in `AGENTS.md`: your worktree and branch, other
finished worktrees, and caches when the disk is low. Stop the background tasks and servers this
session started, and delete its temporary files. Leave the shared emulator running and muted. Done
when `git worktree list` shows no worktree of this session, and every worktree you kept has a reason.

Report the PR, merge result, the agent approvals you recorded, which tier and model did which task,
what you cleaned up or kept, and any outstanding work.
