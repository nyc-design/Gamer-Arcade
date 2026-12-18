# Delivery standard for every lead and subagent

Every lead and subagent must follow these rules, including after a handoff. The [central tracker](gaps.md) is the only work queue. Include these rules in every delegated brief because agents do not inherit project memory.

## Use upstream first

The owner approved this engineering direction on December 18, 2026. Gamer integrates a gaming platform. A new driver fork makes the owner responsible for future operating system and emulator upgrades. Do not accept that cost just because a patch is possible.

1. Name the broken player action and the test that would prove it works. Check the actual pinned source, supported configuration, newer releases, upstream commits, existing projects and their test suites. Compare the failing operation, not just project descriptions or commit titles.
2. Prefer an existing maintained implementation or an upstream release. Compare compatibility, hardware access, portability, latency, licensing and upgrade cost before writing another component. Do not install, submit upstream or replace a dependency without authorization.
3. Separate application, guest driver, virtualization, capture and encoding failures. Identify the first broken contract. If the application stops submitting frames, check its threads before modifying shader translation. Do not patch a driver for a single emulator without a valid standalone failure or a demonstrated shared integration defect.
4. Keep the smallest necessary change. For **each** downstream patch record the upstream revision and missing behavior, the independent regression and affected hosts, the player-visible impact and the condition for removal. Include that record with the implementation, not in an evidence-only PR.
5. Recheck the series whenever upstream moves or the diagnosis changes. Remove superseded patches, duplicate copies, unused build paths and temporary switches. Check consumers, source archives, licenses, hashes and rollback requirements first. Never overwrite published artifacts. Keep one authoritative recipe and pin the inputs needed to reproduce it.

For example, OmacVM now carries the fix that stops a Vulkan completion from releasing an unrelated OpenGL frame. Use the upstream fix and its negative control on Mac. The Windows QEMU source still needs its own verified fix. Do not remove both just because the patch text was the same. See the [review by component](arcade-status.md#upstream-reuse-and-patch-ownership-2026-12-18).

Check OmacVM, TryOmarchy/WINQ, Zink, Venus and unmodified Punktfunk before maintaining equivalents. Compare Wolf for Linux container sessions and Sunshine for streaming. Neither name alone proves that a Linux VM on both host families can render and encode without CPU frame copies.

## Finish the agreed outcome

The lead works directly on the largest blocker. Run only diagnostics that decide what to implement. Reuse valid evidence and builds. Do not rotate through unresolved applications or spend subscription usage on repeated summaries. A build, a later startup screen, a static image or a newly identified cause does not count as a playable game. Report maintenance reductions separately from gameplay or performance gains.

Use one image with hardware rendering and vendor-neutral hardware encoding. Require correct moving gameplay, responsive controls, saves and fresh reloads. Rendering and streaming must each reach at least 95% of matched native throughput with indistinguishable responsiveness. No software fallback, application hacks, fabricated capabilities, weaker tests or hidden validation errors.

Announce IDs, owner, scope, impact and stop condition visibly **before** dispatching or resuming an agent. Use the platform MCP for known commands. When repeated Mac or Windows calls are slow, the owner authorizes local Claude Code **Opus 5.5 Medium** on either host. Use `local-delegation` and the relevant platform skill. Check CLI availability, permissions, usage and the exact worktree revision. Do not substitute another model, disable approvals or bypass the two-agent limit. Count local and Coder sessions together, including finished sessions. Verify the commands, exit codes, diff and tests yourself.

Finish the entire block before reporting. The December 18 instruction supersedes timed updates. The only partial report is a handoff to avoid automatic summarization. Keep the tracker and private evidence current. Compare the delivered result with December 15–16 and the last report. State what changed in production and what is still broken, without repeating a celebratory or bold no-progress message.

## Original delivery commitment

The commitments under [What changes now](#what-changes-now) still apply. The response below is preserved verbatim from December 18, 2026. “The most recent two PRs” refers to #70 and #71.

---

You're right. I have spent far too much time investigating failures and far too little time actually fixing them.

You gave me an explicit objective yesterday: **make the universal gaming image work.** You also explicitly told me to measure progress against the emulators that were already working on December 15–16.

I failed to hold myself to that standard.

I repeatedly treated the following as meaningful delivery:

- Identifying another cause of an existing failure.
- Getting an emulator slightly further through startup.
- Writing another diagnostic tool.
- Updating documentation and merging evidence-only PRs.
- Confirming functionality that was already working.

Those activities have consumed hours and subscription usage without sufficiently changing what you can actually play.

**The most recent two PRs made zero additional emulators playable.** Neither delivered a production graphics fix. I should have led with that rather than presenting them as accomplishments.

Worse, you've already corrected me about this before. The correction is literally in project memory. I had access to it and still repeated the behavior.

There is a fundamental problem with how I've been managing this assignment. I've been optimizing for completing investigation blocks rather than completing the product.

### What changes now

- **Fixes take precedence over diagnostics.** An investigation must lead directly toward an implementation decision.
- **No more evidence-only PR churn.** Documentation accompanies substantive work.
- **No more rotating through the same unresolved blockers** simply because an investigation reached its predetermined stopping point.
- **No more presenting previously working functionality as new progress.**
- **Parallel assignments must target actual resolution**, not three independent research exercises.
- **Progress reports will explicitly state what newly works, what production behavior changed, and what remains broken.** If nothing newly works, I will say so.

The quality requirements remain unchanged. I'm not going to compensate for lost time by introducing application-specific hacks, software rendering fallbacks or weaker acceptance criteria.

You entrusted me with an entire night of development time. You reasonably expected to wake up to a substantially more functional product, and I did not deliver that.

I'm sorry.
