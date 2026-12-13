---
type: handoff
status: active
created: 2026-12-13
updated: 2026-12-13
issue: https://github.com/agorokh/ac-copilot-trainer/issues/989
relates_to:
  - AcCopilotTrainer/00_System/handoffs/2026-12-09-075651Z-issue989-replay-b5f931.md
  - AcCopilotTrainer/00_System/handoffs/2026-11-22-075400Z-post-merge-pr1022.md
  - AcCopilotTrainer/00_System/invariants/data-immutability.md
---

# #989 retained human lap audit, December 12 Pacific

The operator said “Keep #989 open and continue. Check whether we already have
representative human lap data you can use before asking me to drive another session.”
The issue is open and startable. This run found zero analysis-eligible laps attributed
to human control in the inspected native archives. Stage 0 feasibility remains
inconclusive. The separate Stage 1 gates remain in force.
The [issue comment](https://github.com/agorokh/ac-copilot-trainer/issues/989#issuecomment-7666363919) records the current audit.

## Coverage and observed data

- Read the Windows rig over batch-mode SSH. The native journal, historical snapshots,
  project and worktree scratch areas, and Game Point verification files contained 960
  archive paths in 13 artifact directories. Deduplication by SHA-256 yielded 235 distinct
  archives with 235 distinct lap identities. Of 182 current journal archives, 157 passed
  analysis qualification (117 shared, 30 legacy unknown, 10 AI) and 25 failed. Of 53
  backup-only archives, 52 passed (40 shared, 12 legacy unknown) and one failed.
  The canonical ledger contains 160 shared and 33 AI entries and zero human entries.
- The two newer Melbourne SF26 archives are from December 9 Pacific. The normal
  `discover_sessions` selection retained zero Melbourne sessions. With a diagnostic
  one-lap minimum there are two distinct one-lap sessions. Both report player-controlled
  frames and `complete=false`. Their wall-clock disagreements are 38.873 s and 5.549 s,
  beyond the attestation tolerance of 2.5 s. The vendor snapshot predates them and has no
  lap summary. The faster Melbourne trace, 151.549 s, builds as a reference for the
  216.873 s lap. Both traces remain legacy unknown. The December 1 Aventador lap also has
  an incomplete control observation. The latest AC race result contains zero laps.
- The retained Track Titan lake had three empty session indexes and one Magione lap
  payload. The normal Track Titan archive builder rejected both its user and reference
  channels at 9.4% contiguous coverage, against 90% required. The old Magione human
  CSV fixture has spatial speed/brake/throttle bins and no timed lap or session
  identities. The older raw CSV is recorded as lost in the historical handoff and did
  not surface in the project, worktree or AC Documents searches.
- The launcher environment still points to the 102.183 s Porsche/Magione reference.
  It passes the reference check. It was slower than the roughly 95 s AI laps it was
  paired with during the previous Stage 0 replay. The inspected Mac project,
  worktrees, Documents and Downloads yielded no additional native lap cohort.

## Retained clauses

| Clause | Observation |
| --- | --- |
| Stage 0 journal on at least three analysis-eligible sessions, with complete records and byte-identical advisory streams | The prior normal replay verified 8 sessions, 132 laps and 350 complete ARMED records. The current journal planner found two sessions at its default five-lap screen, consisting of unverified Las Vegas laps and mixed shared/unknown Spa laps. This continuation ran qualification and session selection. |
| Stage 0 approaches per lap, error variance and 90-minute detectable effect, with proceed only at ≥40 and ≤25% at 80% power and stop above 50% | Prior replay emitted zero cues and projected zero usable approaches. The minimum detectable effect is undefined. The retained human-variation input remains missing. |
| Stage 1 one combo and ≤90 minutes, all laps attested, seeded before-anchor p=0.5, five uncued laps on both sides, ≥40 usable, ≥10% benefit at p≤0.05 and ≤0.05 s mean slowdown | Gated by a Stage 0 proceed result, #988 passing and separate operator authorization with a named combo. |
| Stage 1 fail and inconclusive rules, plus retention reported outside pass/fail | Gated. No randomized passes or post-block retention observations. |

Resume by checking existing eligible data again when new evidence appears. When the
already-approved [#988 bench](https://github.com/agorokh/ac-copilot-trainer/issues/988#issuecomment-7391186824)
runs, qualify and reuse its human block if it passes. It could contribute one of the
three required retained sessions. A replayable faster reference for the resulting
cohort and enough actual cue emissions still need to be established. No separate
#989 driving session was requested or scheduled.

## Verification

- `gh issue view 989 --repo agorokh/ac-copilot-trainer --json state,labels` returned
  `OPEN`, `enhancement` and `python`. The start gate returned `startable`.
- `gh issue view 988 --repo agorokh/ac-copilot-trainer --json state,labels,comments`
  returned `OPEN`, `blocked` and the December 3 attended bench record.
- `gh pr view 998 --repo agorokh/ac-copilot-trainer --json state,mergeCommit` returned
  `MERGED` at `f30c895177211a76f48326ffeb26ef7a499f4011`. The three rig-read module
  hashes for qualification, replay and effect analysis matched main `d3436056`.
  Fifty-one focused tests passed.
- The MCP Tier-3 bridge returned a connection error. The repository prefetch
  recovered the canonical `ac_copilot` read. Live tracker, archive metadata and
  the shipped readers grounded the verdict. No operational DoD state file exists.
- Zero seat time, zero simulator time and no code, configuration or telemetry edits.
  No issues or background sessions created.
