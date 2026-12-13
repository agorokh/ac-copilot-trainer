---
type: handoff
status: active
created: 2026-12-13
updated: 2026-12-13
issue: https://github.com/agorokh/ac-copilot-trainer/issues/988
relates_to:
  - AcCopilotTrainer/00_System/handoffs/2026-11-22-175933Z-post-merge-pr1024-37c7f6.md
  - AcCopilotTrainer/00_System/handoffs/2026-11-22-075400Z-post-merge-pr1022.md
  - AcCopilotTrainer/00_System/handoffs/2026-12-09-075651Z-issue989-replay-b5f931.md
---

# #988 attended bench prepared on December 12 Pacific

The operator requested preparation before arriving at the rig, the exact driving
sequence, and reuse of qualifying laps for #989. The
[issue checklist](https://github.com/agorokh/ac-copilot-trainer/issues/988#issuecomment-7668130968)
covers the operator-facing sequence. No new simulator session, declaration or drive
occurred in this preparation. The live verdict is pending.

## Installed preflight

- The normal Game Point Desktop shortcut still resolves to the deployed executable
  from [PR #1024](https://github.com/agorokh/ac-copilot-trainer/pull/1024). Its live
  SHA-256 is `0540846146be648448fbaa59eaabca3cc0cdfca3dff6c3ab9090b2a00f9c114e`.
  Racing Lab and both combo assets are installed. The Windows checkout was at
  `d3436056bf07553fc4c592cad6bcafcab19b723d`. The authoritative rig lock read was
  idle. User and machine attestation opt-ins were unset.
- The new **AC Copilot #988 Bench** Desktop shortcut was read back on the rig.
  It targets `.scratch/issue988-attended-prep-20261212/Start-988-Bench.cmd` in
  the canonical rig checkout. `bench.py --check` reported inputs ready, console
  session 1, no active rig owner, and a 2,700-second duration. It rejected SSH as
  an interactive console. The staged files match the local source hashes.
- The Windows monitor smoke ran the real capture functions with no sim. Arm A
  recorded seven samples and one vendor read, Arm B recorded eight samples and
  zero vendor reads. Each closed independently with consistent record counts.
  The no-sim harness `auto_drive --preflight-only` for the staged Porsche/Magione
  combination reported installed app provenance match and preflight ok. The user
  CSP override enables Custom AI. No installed configuration was edited.
- Older rig scratch evidence includes two attempted November starts and zero
  completed laps. One initially failed Custom AI preflight. Both reported a
  brake value pinned at 100% while parked. Verify actual steering, throttle and
  brake input, including released zero brake, before the timed driving block.
  Active hardware motion and fresh vendor summaries await the operator.

## Attended sequence and evidence

1. Operator opens **AC Copilot #988 Bench**, types **YES**, and reports ready.
   Select the Porsche 911 GT3 R 2016 at Magione in Racing Lab Practice. Launch
   from Racing Lab with its AI master off. Check cockpit inputs live. Use an
   unscored out-lap and warm-up to verify a native archive, live physics and a
   fresh parseable vendor lap summary with matching combo and timing. Keep the
   same session. The capture needs actual signals, not a vendor file mtime.
2. Use **Game Point → Lap attestation → Declare human control** before the first
   scored lap. Complete seven uninterrupted timed human laps at normal pace.
   Score the first six once prelabelled. The seventh provides another save.
3. Run the four vendor AI negatives in the checklist. Independently label the
   two laps with mid-lap enables, the boundary-to-boundary vendor lap and the
   record-missing lap. Declare again before the record-missing lap if the
   existing declaration risks expiring. Use capture B alone for that lap;
   it lacks vendor reads by design. Close capture A after its last usable
   vendor snapshot and before Racing Lab resets or a new sim session starts.
4. With the operator still seated, run four bounded project-autonomous laps
   through `tools.ac_harness.remote_launcher` and `tools.ac_harness.auto_drive`
   against the starter's recorded `--rig-owner-pid`. Keep the total session
   within the 45-minute cap. Stop and label short coverage honestly if time
   runs out. Confirm clean closure and preserved production ledger.
5. From independently observed arm times, freeze the manifest of exact native
   lap identities, source hashes and capture directories before calling
   `tools.human_control_attestation attest`. Review the read-only results and
   apply the shipped `verdict` before registering passing human evidence to
   the scratch ledger. Verify the payload hash and human-progression path
   against the untouched archive. Keep the vendor and project negatives.
6. After a passing bench, point the #989 offline replay at the private ledger
   and hash-bound human laps with an eligible faster reference from a different
   session. The existing Porsche/Magione reference is 102.183 s. Observe actual
   cue emissions. This contributes at most one Stage 0 session. Keep the
   original three-session minimum and the separate Stage 1 approvals.

## Authority and status

`gh issue view 988 --repo agorokh/ac-copilot-trainer --json state,labels` returned
OPEN with enhancement/python after the operator's release for preparation.
The local MCP Tier-3 query failed to connect. The repository's canonical prefetch
recovered the `ac_copilot` read. The prior 174-lap negative receipt remains the
offline evidence. Live ≥5/6 human certification, zero false certifications,
reasoned abstention and exact hash binding await the attended run. No new
issues or background sessions were created.
