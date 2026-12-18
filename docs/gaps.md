# Gamer-Arcade platform tracker

**This is the source of truth for all agents. The image is not accepted.** No host has demonstrated both 95% thresholds and indistinguishable responsiveness. The [evidence log](arcade-status.md) records experiments, the [matrix](test-matrix.md) defines the protocol, and PRs hold changes. None is a separate work queue. Read the version on `origin/main` before resuming.

**Read before work or delegation:** [Use upstream first](delivery-standard.md#use-upstream-first). Check maintained solutions, not just our fork. Require an independent regression, player impact and a removal test for every local patch. Retire duplicate or superseded code. Finish the block without partial reports except for a handoff to prevent automatic summarization.

## Current work

The deadline is December 18, 2026. The evening target is the image and virtualization stack. Reserve the following work period for minor fixes, shaders and final validation only if the core gates actually pass. If they do not, identify the specific missed gate and keep the largest blocker first. The deadline does not change acceptance. Times below are UTC.

| Block | Owner and exclusive resource | Exact decision and impact | Checkpoint |
|---|---|---|---|
| P2, P5 | Lead, stopped | [Windows virtual CPU samples](arcade-status.md#windows-virtual-cpu-sampling-2026-12-18) show sustained CPU thread execution. Four processors increased video thread queueing. No accepted speedup. | Measure hypervisor runtime and exits on the busy core. Matched native and delivery counts remain missing. |
| G2 | Lead, stopped | The [same hardware through a second Vulkan implementation](arcade-status.md#windows-native-driver-comparison-2026-12-18) produced one white center and 24 blue neighbours. The default path kept all 25 blue. | The second implementation lacks required features. Preserve the original test. Compare the full path on a different driver or device before changing defaults. |
| C1, G1, E10 | Lead, blocked | [M4 OpenGL SPIR-V](arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) produced all 32 colored layers and continued drawing in one synchronous run. The station stayed banded. Eden issued invalid range and clear calls. Windows WSL retained 2.2 GiB after the build. | Reuse the extracted Windows candidate after safe recovery and admission at 6,950 MiB. Keep the application unmodified unless separately authorized. Check both loaded stacks, pixels, movement, controls, saves and reloads. Never weaken validation. |
| C3, E02 | Lead, stopped | [The official M4 AppImage](arcade-status.md#mac-mgba-context-selection-2026-12-18) swapped black frames with bundled GLES. It rejected the valid ES 3.2 context with guest libraries. | Keep the official package. Compare bundled GLES dispatch on native ARM64 before changing shared libraries. A playable scene is still missing. |
| A8, S3, S4 | Mac agent, stopped | [Private trial cleanup](arcade-status.md#private-trial-storage-2026-12-18) reclaimed 65.71 GiB across 38 test identities. The installed agent was unaffected. | Two disks were retained for an open handle and a remaining command record. Production cache limits are still unverified. |
| R1, B2 | Lead, host patch reduction | The [upstream ownership review](arcade-status.md#upstream-reuse-and-patch-ownership-2026-12-18) replaces a Mac patch with OmacVM's fix and regression. The Windows source package keeps its verified inputs. | Remove WSL-only Mesa `0002` and `0003` at the next justified guest release. Preserve `g9` and `g10` assets. Test both architectures with the new series before promotion. |
| C2 | Lead, stopped | The [M4 controller profile](arcade-status.md#cemu-controller-profile-2026-12-18) advanced OpenGL through dialogue to trainer registration. Cemu held the broker device in 39 of 39 application samples. | Use GamePad text entry or a verified post-registration save to reach a battle. Vulkan still needs a [legal image and views](arcade-status.md#cemu-image-request-2026-12-18). |
| R2 | Lead, stopped | [Windows game capture](arcade-status.md#windows-game-capture-2026-12-18) and the [M4 package](arcade-status.md#mac-package-and-stream-2026-12-18) showed direct capture and moving hardware HEVC. | Both VMs shut down. Trace intermediate transfers before claiming no CPU uploads. No matched timings. |
| C5, R1 | Lead, stopped | [Windows ELF32 hardware OpenGL and Vulkan output passed](arcade-status.md#matched-windows-vulkan-output). The image includes the matched drivers from #48. | Both Vulkan architectures passed offscreen readback and displayed moving gears. Steam, Proton and ARM execution remain open. |
| R1, G5, B3 | Lead, handoff | [#54](https://github.com/nyc-design/Gamer-Arcade/pull/54) integrated the Windows renderer source, Linux headless checks and shared graphics probes at `ec53aeb`. All seven original branches are preserved. | Worker and build passed. Neither a full Windows package nor Linux GPU isolation is verified. |

The approved B2 content tests distinguish native and emulated behavior by demonstrated capability. Keep legacy and plain-linear refusals, invalid-array rejection and pixel checks. Neither a content pass nor evidence of hardware encoding rules out a performance regression. No Mac benchmarks or additional paid Linux runs are authorized.

### Rules for every block

Every lead and subagent must follow the [delivery standard](delivery-standard.md). Before starting, name the failing user action and the test that will show it works. At each checkpoint compare the outcome with the December 15–16, 2026 baseline and the last report. Reaching a later startup screen does not prove that the game is playable. Record diagnostics with the fix, not in separate evidence-only PRs.

1. The lead personally tackles the largest actionable blocker. Announce the IDs, owner, precise task, impact and stop condition in chat before dispatch or reassignment. Reserve each host, file set and experiment for one owner. Use the platform MCP for known commands. If Mac or Windows calls are slow, local Claude Code **Opus 5.5 Medium** is approved for independent work under `local-delegation`. Verify the actual tests and changes. Count local sessions and default-model Coder agents together, including finished sessions, against the limit of two.
2. Read the row, linked evidence and relevant diff first. Use the [existing suite and matching checkpoints](test-matrix.md#reuse-verification). Do not rebuild or rerun for a new chat, a draft label or an unchanged input. Name the unanswered question before any new diagnostic. Prefer adding a reusable assertion to the suite. Preserve negative results and invalidate only affected comparisons.
3. Keep one active integration PR at most. Verify while implementing. Merge completed work through the normal PR workflow immediately after required checks and reviews. Verify `origin/main`. Close inactive PRs without merging or deleting their branches. Record the unresolved ID, revision and next test here. Do not merge a failed change to empty the queue.
4. The lead updates this page at each checkpoint. Record the actual result, revision, host, exclusions, remaining test and owner. Put long logs and private file locations outside this public repo. Do not send timed or partial reports. Finish the block before reporting unless a manual handoff is necessary to avoid automatic summarization. Stop and wait at the handoff. Report delivered functionality and matched deltas, not effort or an estimated completion percentage.
5. Keep the Mac awake. No Mac timing runs without explicit idle confirmation. Release the Mac to the user immediately after the timing block. Check Windows GPU users before and during measurements. Reject interference. No added cloud spend, desktop capture, host installation, driver changes or upstream submissions without authorization.

**States:** Open means a result is missing or failing. Partial means a named subset passed. Blocked names a prerequisite. Verified means the specific row's criteria passed on the stated scope, not that a host or the release passed. Deferred work does not take priority over a release blocker. Rows outside Current work are unassigned. Closed PRs are not evidence of completion.

### Resume and handoff

On resume, fetch `origin/main`, read Current work and check the current clock, live PRs, worktrees and running agents. Verify any reserved host is free before reassigning it. Never assume a summary, a PR state or an old task list establishes completion. For a closed PR, start with `git diff origin/main...<recorded-sha> -- <affected-paths>` and compare with what has since landed on `origin/main`. Keep the original worktree and any private artifacts intact. Bring only verified changes into a fresh integration branch. Never apply an old tracker or status page over a newer one.

At a checkpoint record the last verified commit, affected IDs, result versus baseline, evidence location, remaining blocker, active processes, host restrictions and the highest-impact next action. Keep private paths and hashes in project memory. Give the user a short continuation prompt and wait for the handoff. If a resource is unavailable, state exactly which criterion it prevents. Do not fill the interval with unrelated tests or reporting work.

## Release requirements

| ID | State and current evidence | Completion criteria |
|---|---|---|
| R1 | **Open.** One image definition builds for arm64 and amd64. Private candidate disks are not a reproducible release. | Build both from the same reviewed source and pinned patches. Boot the packaged runtimes and verify active hashes, graphics, audio, input, session WebDAV, hardware stream and clean shutdown on each host. No machine, game or vendor-specific workaround. |
| R2 | **Open.** Direct Wayland capture and moving hardware HEVC passed on M4 and Windows. Intermediate CPU copies are not excluded. Linux hardware encoding is unverified. | Verify hardware rendering and vendor-neutral hardware encoding with moving content. Confirm GPU-backed transfers, no CPU frame upload or software fallback, no AMF and unmodified Punktfunk. Reject unsupported configurations with a reason. |
| R3 | **Blocked by P1–P6 and B5.** No accepted matched pair across all required metrics. | Follow [protocol and scoring](test-matrix.md#protocol) on the same hardware, replay, API, resolution, client, codec, quality and network. Alternate lanes. After 30 seconds of warm-up take three 60-second samples per configuration. Each median ratio must reach 95% for local rendering, streamed rendering and distinct received pictures separately. Check normal and uncapped modes, 60 and 165 Hz and highest mutual mode. No averaging failures away. |
| R4 | **Open.** Two games have demonstrated fresh-session recovery on both VM hosts with mocks. | For every applicable workload and host, show real play, correct pictures on every display, responsive controls and audio, a game save, flush, shutdown and restoration in a fresh authorized session. Check all supported APIs. Report unsupported, blocked, invalid and unmatched cases separately. |
| R5 | **Open.** Some previews and shader acknowledgements exist. They do not establish placement or performance. | After plain play works, verify disabled, tint and real scanline transitions on both APIs across all game screens and layouts. Check motion, borders, scaling, rotation and cost against matched plain and native runs. See G3, G4, P4, A17 and A19. |

## Cross-host decision, December 17, 2026

The [freeze review at 7d341ac](https://github.com/nyc-design/Gamer-Arcade/blob/7d341ac/docs/gaps.md) authorized shared fixes. It identified GPU synchronization, Linux isolation, graphics compatibility, rendering and delivery, and session integrity. Original IDs are retained below. S5 and S6 were discovered later. A component can be merged before R1–R5 pass, but the release cannot be certified that way.

### What the original campaigns covered

The original 520 host, lane, case and sample combinations included four window and stream controls, not four gameplay passes. Mac native had 4 unmatched and 126 blocked. Mac guest had 2 controls, 62 unmatched, 13 invalid and 53 blocked. Windows native had 4 unmatched and 126 blocked. Windows guest had 2 controls, 64 unmatched, 17 invalid and 47 blocked. No original row measured unique received fps or steady-state capture-to-receipt latency. Neither Linux architecture completed the application matrix. Keep these [historical results](arcade-status.md#full-diagnostic-round-2026-12-17) separate from new candidates.

## Evidence by gap

### Platform and integration

| ID | State and current evidence | Completion criteria |
|---|---|---|
| B1 | Partial. Earlier tests mixed installed and injected files. The runner verifies agent, image, runtime and procedure pins. | Verify the running processes and served scripts against one release. Recover from a stale socket, stop within the configured timeout and relaunch cleanly. |
| B2 | Verified on M4. [The clean package at `ebfee51`](arcade-status.md#mac-package-and-stream-2026-12-18) passed the image, command and video suites. Both packaged libraries matched during a moving HEVC stream. | Resolve the disputed image contract without skipping checks. A clean packaged build must pass the upstream image, command, threaded decode and encode suites. Verify the loaded renderer and hardware stream together. |
| B3 | Blocked. Ubuntu saw the T4 but the image with device nodes alone did not. [#40](arcade-status.md#native-linux-image-preflight-2026-12-17) added Mesa drivers and a preflight. #42 has software controls only. The follow-up GPU allocation failed for lack of capacity. | Provision the [isolated environment](#linux-session-boundary-for-review) on authorized Linux hardware. Demonstrate OpenGL and Vulkan readback, native device access, hardware encode, input, audio, saves, streaming and teardown on both architectures. Do not repeat device-only tests or incur charges. |
| B4 | Open. Frozen agent and mock use `enrol`. The integration contract proposed `enroll` and a state file migration. | Confirm the deployed backend and agent agree. Exercise new enrollment and migration with existing credentials, including restart and rejection of invalid requests. |
| B5 | Blocked. Evidence covers one M4 and one Windows Radeon, not a second machine and vendor. No complete Linux lane. | Verify each supported OS on another machine and GPU vendor where applicable. Include low-memory refusal and the Legion Go. Record any unavailable combination explicitly. |
| B6 | Partial. Explicit UTF-8 matched all 13 procedures. The storage3 digest and both preflights passed. | Verify the actual signed Windows payload and interpreter use identical bytes across generation, transport and execution. Reject a changed digest. |
| B7 | Partial. Correcting DuckStation's profile removed prompts. Both presets were acknowledged on both APIs and hosts. | Start from a fresh profile without prompts and confirm a moving PS1 scene on each output. Resolve G4 independently. |
| B8 | Partial. Four Windows tint cases captured on retry. The runner reports the failing action and probe state. | Reproduce the affected cases with the established timeout. Require complete captures or identify and correct the failed action. Never score a missing image. |

### Compatibility and graphics

| ID | State and current evidence | Completion criteria |
|---|---|---|
| C1 | Partial. [Eden nightly](arcade-status.md#verification-record-2026-12-18) on Vulkan reached the station, moved, saved and restored on both hosts. [OpenGL remained black behind the overlays](arcade-status.md#station-gameplay-comparison-2026-12-18) across multiple gameplay intervals on both hosts. The composite lost the lit scene before encoding on [Windows](arcade-status.md#windows-station-composite-inputs-2026-12-18) and [M4](arcade-status.md#mac-station-composite-inputs-2026-12-18). On M4, [a failed vertex shader link](arcade-status.md#mac-station-shader-installation-2026-12-18) left the previous program active. Windows also confirmed a failed link and stale stage. The [later OpenGL SPIR-V stall](arcade-status.md#station-submission-and-maintenance-decision-2026-12-18) is a separate failure. | Show the same moving 3D station scene on both APIs on both hosts with automatic pad mapping, analog movement and save recovery. Compare with a working OpenGL reference. Do not infer an Eden cause from G2. |
| C2 | Open. The Mac [arm64 nightly requested ten levels](arcade-status.md#cemu-image-request-2026-12-18) before Venus for a 480×288 image that permits nine. The [pinned ARM64 nightly](arcade-status.md#cemu-recompiler-selection-2026-12-18) avoids the old package selection problem. A [configured controller](arcade-status.md#cemu-controller-profile-2026-12-18) advanced the introduction. Recompiler correctness during battle is unverified. Windows Vulkan acknowledged tint. One off-white OpenGL picture cannot establish a gameplay defect. | Confirm the appropriate recompiler, texture dimensions, mip and view limits against native. Play the same Wii U scene with correct moving output on each supported API. |
| C3 | Open. The [official ARM64 mGBA AppImage](arcade-status.md#mac-mgba-context-selection-2026-12-18) exited after presenting black frames with bundled GLES. The system-library diagnostic rejected ES 3.2 and did not confirm a clean application exit. | Verify context creation and sustained GBA gameplay using the pinned AppImage. Confirm clean exit, correct rendering and shader placement. |
| C4 | Partial. [#47](arcade-status.md#shared-application-libraries-2026-12-17) supplied GLU and minizip. Windows Mupen64Plus reached a battle. Rice menu corruption also appeared natively. Citra, PS3 firmware, Vita fonts and ARM fixtures remain incomplete. | Verify architecture-correct packages and authorized firmware. Compare the corrupted scene from a clean start. Require actual play for E03, E07, E09, E14 and E16, not a substituted emulator. |
| C5 | Partial. Both [g9 images](arcade-status.md#multilib-build-and-graphics-checks) built. Windows [ELF32 OpenGL and Vulkan rendered correctly](arcade-status.md#matched-windows-vulkan-output). No ARM x86 execution or installed Digimon fixture. | Exercise Steam desktop, Proton and G01 with hardware rendering, streaming and save restoration. Verify ARM execution separately. G02 requires an authorized isolated fixture. |
| C6 | Open. Ryujinx acknowledged both presets on Mac but not on Windows. | Get past profile selection on Windows. Verify actual Vulkan gameplay and both presets against the same scene on Mac. |
| C7 | Open. Windows DeSmuME streamed plain with a GTK profile, but shaded runs exited before a window appeared. | Verify the renderer and both DS screens in play. Require a live window and correct preset transitions, not exit status alone. |
| G1 | Partial. M4 host queries also lacked five guest features. Direct heap sharing preserved pixels across two Vulkan devices. Dedicated texture export failed. The corrected Venus renderer passed cross-context readback on M4. | Determine which limits originate on the host, including wide lines, non-solid fill and the rejected format. Verify correct external-image usage, cross-context transfers and game pictures without misreporting support. |
| G2 | Open. Windows Zink reached GL 4.6 and passed the texel probe. A [point disappeared even without a query](arcade-status.md#windows-draw-under-vulkan-tracing-2026-12-18). A [second native implementation](arcade-status.md#windows-native-driver-comparison-2026-12-18) passed a reduced feature comparison. [Correcting the queue fence](arcade-status.md#windows-queue-fence-validation-2026-12-18) left all 25 pixels blue and the first 15 passes at zero samples. | Pass the original no-clear draw in a fresh process, preserve untouched pixels, pass all query counts through 513 and reuse, and verify VA-API and presentation on both hosts. Never add a warm-up clear to pass. |
| G3 | Partial. RetroArch negotiated XRGB8888 and RGB565. SameBoy acknowledged both presets on both APIs. | Verify format, placement, scaling and motion on real game pictures for both cores and APIs. Confirm resizing, disabling and restoring a preset. |
| G4 | Open. DuckStation Vulkan on Windows returned a black tint capture despite shader acknowledgement. | Compare multiple moving streamed frames with a plain control. Verify upper-half placement, including through transitions and resizing. |
| G5 | Partial. Windows lost Xwayland during resource imports. Renderer `52fe127` recovered the Vulkan station scene. | Verify resource ownership, malformed requests, concurrent import and cleanup with the packaged runtime. Require both Xwayland and native Wayland presentation without lost resources. |
| G6 | Partial. The private Mesa prefix in #50 loaded image drivers on both hosts. A system-wide prefix broke unrelated libraries. | Confirm the intended Mesa and Venus mappings on two relevant bundled applications and a non-bundled control. Preserve unrelated libraries and native launch behavior. Verify real pictures, not process maps alone. |

### Native streaming feasibility

The pinned Punktfunk release includes both native host paths. Mac capture requires permission. Windows must use hardware Media Foundation rather than AMF. Do not install drivers, capture a personal desktop or treat Sunshine as a matched reference. A whole-probe frame count is not distinct received gameplay frames.

| ID | State and current evidence | Completion criteria |
|---|---|---|
| P1 | Blocked. Only local Dolphin has a native measurement path. No comparable native streaming baseline. | Establish authorized native and guest streams with identical client, scene, input, encoding settings and synchronized endpoints. Collect present, capture, encode and unique receipt counts over the same interval. |
| P2 | Open. Earlier Windows GL/Vulkan observations drew 121/123 fps but delivered 84.5/81.4 fps. These were not matched scores. | Locate losses between presentation and receipt with clean per-process GPU evidence. Restore at least 95% matched delivery without worsening latency, cadence or quality. |
| P3 | Open. Mac showed a roughly 1.4 ms fence wait on a light workload. The Metal heap reader can upload CPU-visible data. | Verify actual copy path and frequency, GPU-only frame transfer and synchronized display state. Pass R2 and R3 during real play on an explicitly idle Mac. |
| P4 | Open. Windows Dolphin GL recorded 59.74 plain and 56.09 with either preset in a diagnostic run. | Compare identical moving scenes with shaders off, disabled and active. Report per-configuration spread and confirm matched throughput and responsiveness for both APIs. |
| P5 | Open. Freeze diagnostics were 77.9% Vulkan and 71.9% GL on Windows, 95.9% and 113.8% on Mac. [Window controls](arcade-status.md#windows-local-vulkan-control-2026-12-17) and later 1×/3× replay tests were unmatched or contaminated. | Match active output and replay position. Compare host virtual CPU running and ready time with the busy guest thread. Resolve the limiting stage. Meet R3 for local and streamed rendering separately. |
| P6 | Blocked by P1. No comparable end-to-end latency or perceptual result. | Compare p50 and p95 latency at matched endpoints, jitter, drops, repeats, audio sync and picture quality. Check input-to-display response in play with the user. Encoder-only time cannot pass this row. |

### Host storage

| ID | State and current evidence | Completion criteria |
|---|---|---|
| S1 | Partial. Mock sessions restored Pokémon Blue and Pokémon Legends Z-A from real saves on both VM hosts. | Verify production launch, actual input and sound, save flush and a fresh authorized restore. Prove account separation, restart, reconnect and simultaneous session isolation. |
| S2 | Partial. Windows recovered an interrupted snapshot in a private state directory after earlier crashes left 12.2 GB. | Cancel before and after environment publication, reboot and reclaim only abandoned snapshots. Never unlink an active disk. |
| S3 | Partial. `21-storage2` reclaimed a 16 MiB range on Windows and about 128 MiB per clean shutdown on both hosts. | Check allocated bytes after repeated boots on additional machines and filesystems. Preserve identity, cached packages and pending writes. |
| S4 | Partial. Two Windows boots reused the emulator and ROM. A 1 GiB budget retained a 2,131 MiB active set. | Verify the backend budget, oversize-game behavior, changed hashes, eviction and repeat launch without mutable user data in shared cache. Restore an Azahar save across authorized sessions. |
| S5 | Partial. [#44](arcade-status.md#guest-crash-recovery-2026-12-17) preserved journal reports and avoided core processing in a Windows comparison. | On built images confirm crash reporting, bounded stop, pending-save recovery and clean relaunch. A launcher returning zero must not hide a crash. |
| S6 | Partial. [#52](arcade-status.md#webdav-read-buffers-2026-12-18) cut peak anonymous rclone memory from 1,958,820 to 60,780 KiB at equal RAM. A small guest recovered. Windows seeks, remounts and two failed uploads before success preserved data. | Check a large game on real remote WebDAV under cold and warm reads. Record stalls, memory, interrupted uploads and restored digest. The delayed local mock does not prove remote throughput. |

## Workload coverage

The following rows track the [matrix scenes](test-matrix.md#workloads). Each game needs R4 and its applicable API and performance checks. A row describes the strongest confirmed evidence, not a claim that every unlisted host passed. Unrecorded combinations are not run. Keep original invalid runs separate from retries.

| ID | State and progress | Specific proof still required |
|---|---|---|
| E01 | Open. Standalone SameBoy had unmatched GL observations. | Show scrolling gameplay, input and restoration in the standalone build. |
| E02 | Open. The ARM64 package pin passed preflight. C3 still blocks gameplay. | Play the GBA scene on the official build on each architecture. |
| E03 | Partial. Windows Mupen64Plus reached a battle. | Compare a clean 3D scene and plugin against native and cover ARM. |
| E04 | Partial. Dolphin has a configured replay but no accepted matched pair. | Align the same Colosseum battle, both APIs and scales. Close P2 and P5. |
| E05 | Open. The [M4 OpenGL trial](arcade-status.md#cemu-controller-profile-2026-12-18) passed the title with a player profile where the [unconfigured trial](arcade-status.md#cemu-streamed-input-2026-12-18) did not. Trainer registration blocked battle verification. | Meet C2 on both architectures. |
| E06 | Open. melonDS has unmatched GL observations. | Verify both DS screens together and in separate windows during play. |
| E07 | Open. DeSmuME plain streamed on Windows. | Meet C7 and verify the ARM fixture. |
| E08 | Open. Azahar observations were unmatched. | Verify both 3DS screens during movement and a fresh save restore. |
| E09 | Blocked. Citra fixture missing. | Stage the pinned build and play the same 3DS scene as E08. |
| E10 | Partial. Eden Vulkan restored the station on both hosts. [OpenGL SPIR-V still showed bands](arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18) on M4 even when drawing continued. | Meet C1 on both APIs without bundled-library workarounds. |
| E11 | Open. Windows Ryujinx lacks verified scene and shader placement. | Meet C6 and record Ryubing separately where available. |
| E12 | Partial. DuckStation profile corrected. One black Windows capture remains. | Meet B7 and G4 with a moving PS1 scene. |
| E13 | Open. PS2 smoke observations and Mac shader acknowledgements exist. | Play the same save in PCSX2 and ARMSX2. Record each implementation separately. |
| E14 | Blocked. RPCS3 lacks validated firmware setup. | Boot authorized firmware and enter PS3 gameplay. |
| E15 | Open. PPSSPP observations were unmatched. | Replay the PSP scene with camera motion. |
| E16 | Blocked. Vita3K setup lacks required fonts. | Verify fonts and firmware and enter Vita gameplay. |
| E17 | Open. Flycast had an invalid Windows row. | Confirm Dreamcast play past the title on each supported API. |
| E18 | Open. ares observations were unmatched. | Fix the system and core for comparison. Verify motion, scaling and borders. |
| E19 | Partial. RetroArch demonstrated Pokémon Blue input and saves. | Verify Gambatte and SameBoy separately on the same ROM. Meet G3. |
| G01 | Blocked. The selected library lacked app 1042550. | Verify Digimon Story Cyber Sleuth installation, Steam and Proton, matched play, save and second launch. |
| G02 | Blocked. No authorized isolated repack test. | Verify authorized extraction, first play, save and relaunch inside isolation. Keep uninspected inputs outside WebDAV. |
| P01 | Partial. GL and Vulkan control streams ran on the VM hosts. | Verify windowed and fullscreen sharing and hardware encoding on every target. Never score controls as games. |
| P02 | Partial. SteamCMD startup worked in an amd64 trial. | Verify an isolated clean startup and exit on the release candidate without credentials. |
| P03 | Partial. The g10 guest linked the 32-bit Steam bootstrap. | Verify desktop startup separately from linkage and real 32-bit hardware output under C5. |

## Session and delivery coverage

The [earlier task notes](research/deferred-tasks.md) supply procedures, not priorities. Related IDs share results. Do not schedule duplicate runs.

| ID | State and progress | Completion criteria |
|---|---|---|
| A1 | Open. Staged agents do not prove installed tray startup. | With permission verify installation, sign-in, restart, enrollment, queued boot and GPU access after display sleep on each OS. |
| A2 | Partial. Dolphin has guest and native packages and a replay. | Start the pinned package through the agent and verify a real save upload and restore with E04. |
| A3 | Blocked. Linux checks an existing session. | Meet B3 with a real local endpoint rather than a host desktop. |
| A4 | Blocked. Additional Windows hardware is outstanding. | Meet B5 including memory admission and another vendor. |
| A5 | Partial. `boot.py` can fetch and hash manifest artifacts. | Publish reproducible runtimes and images, verify upgrade discovery and clean fetch, reject corrupt files and exercise rollback. |
| A6 | Partial. The session suite covers agent restart and launch cancellation. | Verify guest restart reports loss, expired commands are refused, WebDAV outage retries safely and concurrent sessions remain separate. |
| A7 | Partial. Guest captures exist. Complete agent-driven actions are unverified. | Through the agent change mappings and appearance, deliver a shortcut, upload screenshots and replays, and stop a game with a confirmation dialog. |
| A8 | Partial. Windows Docker builds completed, but [WSL retained memory after export](arcade-status.md#local-stream-forwarding-and-eden-opengl-2026-12-18). [M4 test disks](arcade-status.md#private-trial-storage-2026-12-18) accounted for 65.71 GiB of reclaimed space. | Preserve rollback assets. Only tidy confirmed obsolete artifacts with permission. |
| A9 | Partial. Pad checks and short recorder checks passed. | Verify the built images, client rumble and stable recorder and Punktfunk descriptor counts over sustained streams. |
| A10 | Deferred. MangoHud is not in the image. | Only consider it if an overlay is required. Demonstrate Venus compatibility and measured cost on both architectures before inclusion. |
| A11 | Partial. [#46](arcade-status.md#virtual-gamepads-2026-12-17) fixed source ownership. M4 passed 17 checks and Windows passed 20. | Verify automatic assignment, analog movement, remapping, rumble, multiple clients and DualSense. Record gyro and touchpad limitations explicitly. |
| A12 | Open. [Short replay captures](session-tooling.md) worked at stream size. Tail latency remains uncertain. | Alternate three ten-minute runs with and without native-size recording per host. Save once a minute. Compare latency percentiles, distinct frames and variability. |
| A13 | Blocked pending authorized tailnet endpoint. | Verify same-network and remote streams, direct or relayed connection type, latency and rejoin after restart. |
| A14 | Blocked by A13. Browser, Moonlight and emulator endpoints lack a complete check. | Verify pairing, trusted browser transport and intended emulator control reachability on the authorized LAN or tailnet. No public relay. |
| A15 | Open. Separate sessions, runtime delivery, Linux, browser play and advanced input span multiple components. | Verify independent user state, displays, sound, pads and teardown. Reuse A3, A5, A11, A14 and A18. Resolve any additional design decisions before implementation. |
| A16 | Partial. [#45](arcade-status.md#window-geometry-2026-12-17) passed all 15 headless display checks on both hosts. | Use two real devices with multi-window games. Check launch before connect, placement, disconnect, reconnect, sound and clean stop. |
| A17 | Partial. The OpenGL hook worked in selected cases. | Meet R5 on each GL workload with the actual game texture, correct screen placement and measured cost. |
| A18 | Partial. Host-derived memory sizing and balloon support exist. | Verify low-memory refusal, second-environment admission and long-session cache use. Compare balloon cost in matched runs without host-specific tuning. |
| A19 | Partial. Vulkan shader acknowledgements exist, not full picture proof. | Meet R5 on each Vulkan workload and layout. Confirm the shown region rather than just the presentation surface. |

## Preserved work and evidence

The [three reusable graphics controls](test-matrix.md#shared-graphics-controls) were extracted without changing their contents. These are recovery references, not an open PR queue. The original merge bases were `b3e1c7ff5` for #39, #41 and #42, `8dbb4f24e` for #43 and #48, and `6d8b33e67` for #50 and #51. Closing a PR does not discard the branch or authorize its contents for release. Check the diff against `origin/main` before reuse. The [December 18 record](arcade-status.md#verification-record-2026-12-18) separates combined builds from individual PR heads.

| Prior PR | Preserved branch and revision | Reuse and next decision |
|---|---|---|
| #39 | `build/mac-runtime` at `76a75387` | B2/G1. The integrated recipe matches `fix/mac-image-contract` with the heap correction at `0af0dc14`, content checks at `3341ea0` and sampler bounds at `ebfee51`. Reuse the tested package. |
| #41 | `fix/guest-graphics` at `a694b259` | G2. Patch 0009 and the texel test are identical to #51. Integrate only once. |
| #42 | `feat/linux-render` at `10989d4f` | B3. The adapter and [offline controls](arcade-status.md#headless-linux-graphics-checks-2026-12-17) are integrated. Hardware access is unverified. No new paid runs. |
| #43 | `fix/windows-venus` at `f46a3cc2` | G5. Preserve the untracked `.renderer/` source. #54 integrated the runtime build files matching `52fe127`. Verify the full package, not another source comparison. |
| #48 | `build/mesa-multilib` at `4210cf6b` | C5. The g9 image recipe is integrated. Reuse both disks and the verified 32-bit fixtures. Do not reapply the recipe from #51. |
| #50 | `fix/mesa-provider` at `1a97a80c` | G6/C1. Establish a working OpenGL reference. Integrating the provider requires a new procedure digest and matrix candidate. Reuse the station saves and captures. |
| #51 | `fix/zink-query-capacity` at `3fb9f311` | G2/C1. Reuse the single-draw traces, no-query controls and M4 query results. Do not overwrite the earlier evidence. |
| #57 | `fix/windows-queue-fence` at `378167a` | G2. [Windows hardware validation](arcade-status.md#windows-queue-fence-validation-2026-12-18) verified the internal fence correction only. Reuse the failing no-clear result and separate diagnostic controls. |

### Linux session boundary for review

Run one unprivileged environment per session with a read-only image root, private runtime and user services, and separate user, mount, PID and network namespaces. Delegate only the selected GPU, display, input, FUSE and networking resources. Do not share the host desktop, session bus or home. Verify Hyprland, PipeWire, Punktfunk, session storage and teardown, including failures. Preserve only the arcade cache and authorized synchronized state. Verify proprietary driver compatibility and hardware encoding separately.

## Round review

Use the [results schema](../testing/results.csv) privately. For new symptoms add a stable ID, state, evidence, completion criterion and dependency. Update existing rows rather than making parallel lists. Link the confirming run before closing a gap. Keep evidence of regressions, invalid samples and unavailable hosts. Record historical maintenance separately from acceptance: old release removal needs approval, stale instructions defer to this page, dual-encoder synchronization needs evidence if simultaneous streams require it, and upstream submissions remain on hold.
