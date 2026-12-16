# Platform gaps

**Round 21: collecting evidence. No code changes.** These are starting observations from [previous runs](evidence-through-image-19.md) and candidate preparation, not results on image 21. `Open` means a symptom was observed, `blocked` means evidence needs a prerequisite and `verify` means an earlier change needs confirmation. A hypothesis is not a diagnosis.

| ID | Scope and state | Evidence | Suspected cause or next discriminating check |
|---|---|---|---|
| B1 | All · verify | Image 19 tests mixed installed files and injected shaders. Current agents are staged separately from existing installations. | Verify the running agent hash, served procedure set, active runtime and image before each round. Confirm stop within the configured timeout and relaunch after a stale socket. |
| B2 | Mac · open | Runtime is a fingerprinted snapshot, not a reproducible release. | Manual patching and library copies remain. Compare a future clean build with the snapshot and rerun the host video tests. |
| B3 | Linux · blocked | Local boot checks an existing Punktfunk service. It does not start an isolated image. | Inventory real amd64 and arm64 hosts, GPU access, input, FUSE and user services. Record which provisioning checks fail. |
| B4 | Integration · verify | Frozen agent and mock use `enrol`. [PR 21](https://github.com/nyc-design/Gamer-Arcade/pull/21) proposed `enroll` and a new state filename. | Check the backend contract and migration of existing credentials together before changing either side. |
| B5 | Coverage · blocked | No second vendor or complete Linux run. Older runs had wrong packages, keys, overrides and displays. | Verify the fixture inventory, comparable native builds and client output. Include the Legion Go and record exact unavailable combinations. |
| B6 | Windows · verify | The default text encoding changed the decoded `cache.py` digest. Explicit UTF-8 matched all 13 procedures. | Check the actual signed payload and interpreter encoding, not only the checkout. No runtime failure has been attributed to this. |
| C1 | Mac · open | Eden failed early with `0xE401` under native code execution, reportedly also with Null graphics. Windows ran 252 s on g14 before a later invalid key setup. | Compare native execution and Dynarmic on the same build with Null first, then Vulkan. Record the first divergent system call and guest page size. Do not assume GPU or VM fault. |
| C2 | Mac and Windows · open | Wrong Mac Cemu recompiler caused SIGILL. An ARM nightly hit an image-level rejection. Windows showed a later dialog despite an earlier success. | Verify builds. Capture all texture dimensions, mip count and view ranges against a native control. Record the actual Windows dialog. |
| C3 | Mac · open | Official mGBA AppImage shows no picture. ARMSX2 OpenGL had an inconclusive black frame. | Check bundled GLES/dispatch resolution versus native Linux. Capture sustained gameplay, not a single frame at exit. No package swaps. |
| C4 | Fixtures · blocked | RPCS3 lacked a game. Vita3K lacked fonts or firmware. Some Citra, Mupen64Plus and DeSmuME packages were unavailable. | Confirm game and firmware inventory and both architecture builds. Retest Mac DuckStation shaders without the extraction override. Plain startup already worked. |
| C5 | All · blocked | Steam and repack fixtures await the user. The arm64 image has no demonstrated x86 game path. | Separate CPU execution, Steam/runtime startup, graphics translation and hardware encode. Record the first unsupported stage per title. |
| G1 | Mac · open | Vulkan reports missing features including wide lines and non-solid fill. The effect varies by workload. | Compare guest and host feature and limit reports, then exercise the missing functions. Distinguish Venus exposure from Metal driver support. |
| G2 | Windows · open | The 5800H driver lacks `maintenance5`. The image falls back to virgl OpenGL 4.3, insufficient for some applications. | Compare host and guest capabilities with a second Windows GPU. Check Zink and VA-API together. Do not force a driver. |
| G3 | Both VMs · verify | Image 19 tint tests did not establish real preset cost or the RetroArch 32-bit pixel path. | Check built-in libraries on both APIs, real scanlines, both core formats, multiple screens and resize. Measure cost against plain. |
| P1 | All · blocked | There is no matched native game and streaming baseline. The Windows 165 fps at 8.2 ms figure was encoder-only. | Collect paired application and stream measurements with identical endpoints before attributing any overhead. |
| P2 | Windows · open | Dolphin drew 121/123 fps but delivered 84.5/81.4 fps on GL/Vulkan. | Check GPU contention and window placement. Compare unique frame counts before and after composition, capture and encode. Distinguish queue time from encoder service time. |
| P3 | Mac · open | A light Zink workload waited about 1.4 ms on a fence. Disabling `Virtual-1` already stopped scanout errors. | Compare game frame times and synchronization waits with native. Confirm the display remains off. Do not optimize a synthetic score alone. |
| S1 | All · verify | Earlier mock sessions passed. Real saves, unexpected disconnects, cancellation, reconnect placement and simultaneous sessions lack full coverage. | Verify save round-trip, recovery from lost storage and guest restart, input/audio, display ownership and shutdown. Include browser and tailnet reachability and replay overhead. |

### Storage

- **S2, Windows:** Cleanup found 31 `vl.*` files totaling 12.2 GB. `boot.py` uses `snapshot=on` and `shutdown.py` can force termination. Compare clean and interrupted exits in isolation. Evaluate an owned overlay after review. Never delete arbitrary temp files.
- **S3, both VMs:** `data.img` has no explicit discard forwarding. Measure host allocated bytes and guest free space across eviction, not file length. Check guest trim and device support. Preserve the intentional cache, identity and saves.

## Round review

Append observations to the [ledger](../testing/results.csv). Reuse an ID for a shared symptom. Add a row for a distinct gap with scope, evidence, hypothesis and next check. Link the result IDs here when a finding changes. Close a gap only with a new candidate's confirming run and cross-host regression results.

Before lifting the freeze, reconcile [matrix](test-matrix.md) coverage for every host and both lanes. List missing evidence and blockers explicitly. Review the complete set with the user, group likely shared causes and agree on platform changes and regression cases. If a host or fixture prevents a full round, leave the freeze in place until the user decides how to proceed. Older [deferred tasks](research/deferred-tasks.md) are background, not a competing queue.
