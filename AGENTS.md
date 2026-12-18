# Gamer-Arcade

Read the [platform goal](docs/runtime-architecture.md), then the [central tracker](docs/gaps.md) on `origin/main`. It is the only source of task status, ownership, completion criteria and next work. The backend is in `nyc-design/Gamer`.

**Implementation:** The December 17 cross-host review cleared shared platform fixes. Keep the original [paired matrix](docs/test-matrix.md) evidence private and separate from new candidates. Update [gaps](docs/gaps.md) and the status page after tests. Do not claim OS coverage without a second machine and GPU vendor.

## Use upstream before writing or keeping a patch

- Treat Gamer as a platform integration project. Read the [upstream rules](docs/delivery-standard.md#use-upstream-first) on every resume and include them in every brief. Check the pinned source, newer maintained releases, existing tests and supported options before writing code.
- For each local change, document the missing upstream behavior, independent regression, player benefit and removal condition. Remove redundant copies and superseded fixes after checking every consumer. A stalled emulator does not by itself justify a driver fork.
- Prefer OmacVM, the locked TryOmarchy/WINQ series, Mesa and unmodified Punktfunk. Compare alternatives before adding a subsystem. Never replace one maintained source with two independently edited copies. See the [ownership review](docs/arcade-status.md#upstream-reuse-and-patch-ownership-2026-12-18).

## Deliver working games, not investigations

Every lead and subagent must read and follow the [delivery standard](docs/delivery-standard.md) before starting or resuming work. The lead must include the standard in every assignment because subagents do not inherit project memory.

- The lead personally tackles the largest actionable blocker. Give each parallel assignment a user-visible outcome and a test that proves the fix.
- Run a diagnostic only to decide what to implement. Do not switch blockers just because a diagnostic ended. Include evidence with the substantive change instead of opening evidence-only PRs.
- Compare against the December 15–16, 2026 baseline and the last report. Say what newly works, what changed in production and what remains broken. If nothing newly works, say so first.

## Finish work before starting more

- Start from `origin/main`, not local `main`. Follow the [block and handoff rules](docs/gaps.md#rules-for-every-block). Before any agent starts, tell the user the exact IDs, owner, scope, impact and stop condition.
- Take the largest actionable blocker or two to three related smaller gaps. The lead owns the tracker. Announce assignments in chat before dispatch or reassignment, not in a tool call. Keep hosts, worktrees and tasks disjoint.
- For known Mac and Windows commands use the platform MCP. If repeated calls are slow, local Claude Code **Opus 5.5 Medium** is approved on either host for independent native work. Follow `local-delegation`. Verify evidence. Count local sessions and Coder agents together, including finished ones, against the two-agent limit.
- Finish the block before reporting. Do not send timed or partial updates. Only interrupt for a handoff to avoid automatic summarization. Save evidence and wait at the handoff before assigning another block.
- Use the [existing suite](docs/test-matrix.md#reuse-verification) by default. Reuse valid results and built artifacts. A new chat, compaction, draft label or documentation edit does not invalidate a test.
- Verify each change while working on it. Record the tested revision, affected inputs, results and remaining checks in the PR and status page. Keep private evidence off the public repo.
- Merge each completed PR into `main` through GitHub as soon as its checks and reviews pass. Verify the merge on `origin/main`. Never wait for unrelated release criteria, bypass checks or push directly to `main`.
- Keep at most one active PR across agents. Before closing an inactive PR, preserve the branch, record the tested SHA and remaining work, and integrate verified independent changes. Never discard unmerged work.

## Platform rules

- This repo is public. Commit only mock credentials and test keys. Never publish tokens, session URLs or user files.
- Keep one image. Fix shared causes, not individual applications. Launchers derive resources and addresses from the host and explain preflight failures. Keep OS differences small. Deliver applications and tools over session WebDAV.
- Require vendor-neutral hardware encode without CPU copies. No AMF or Punktfunk changes. VMs use Venus for Vulkan. Select Zink or virgl by the boot probe, never by GPU name. `gamer.opengl=virgl` is diagnostic only.
- Read [session tooling](docs/session-tooling.md) before changing tools. Use the user's own [tailnet](docs/networking.md) without a custom relay or routing logic.
- On prepared hosts start with `python -B testing/matrix/run.py check --lane gamer`. Use the runner's checkout for the mock and procedures, not `baseline-21/source`. Check the runner with `python -B -m unittest discover -s testing/matrix`.
- For same-host probes, pass `local_stream_only: true` to `boot` and use the returned address. Do not open LAN ports or change the Windows firewall for these tests.
- Maintain Windows virtualization patches in `hosts/windows/runtime-build`. Run `python3 hosts/windows/runtime-build/validate-lock.py` after updating the ordered hashes. A renderer-only PR artifact is not a distributable runtime.
- For Windows trials, set `GAMER_TEST_RUNTIME_DIR` to a copy of the pinned runtime. Preflight checks QEMU, not the DLL. Verify the DLL hash and the module path loaded by QEMU.
- On Apple silicon, run `hosts/macos/build.sh OUTPUT --check` for prerequisites, then `hosts/macos/build.sh OUTPUT` with a fresh output directory. Preserve the [image and video checks](docs/arcade-status.md#mac-package-and-stream-2026-12-18). Verify both loaded libraries against the package during a hardware stream.
- If the image and cached `build-virtio-gpu` stages installed different kernel releases, rebuild the stale stage with `docker buildx build --no-cache-filter build-virtio-gpu ...` when the module is older. Keep the kernel equality check.
- Test image driver selection with `python3 -B -m unittest discover -s testing/image -b`. Use `--native` only in an isolated Linux environment with a writable `/run/gamer` and one selected render node. VM login uses the default probe.
- Check shared runtime dependencies by loading the versioned library as `gamer` in the final image. A package name alone does not guarantee the version a session application needs.
- For [VM Vulkan checks](docs/arcade-status.md#matched-windows-vulkan-output), capture the dedicated guest output, not just an X11 child. Venus can expose several devices. Record the one the application selected.
- Guest crashes leave journal reports rather than core files. Check the guest journal even when an AppImage launcher exits zero.
- An AppImage can keep `AppRun` as its process name. Check `/proc/<pid>/exe` and the executable digest before attributing a trace.
- For separable OpenGL programs, compare the requested stage, compile and link results, post-bind stage and active stage at draw entry. A failed bind can leave an older program active.
- For OpenGL scene loss, resolve active sampler units and texture views at draw entry. Compare the output immediately after the same draw because the source storage can alternate between frames.
- Check the application's `/proc/<pid>/maps` after graphics startup. A sharun AppImage can load its own Mesa even when the system Zink probe passes. Never use `/usr` as `SHARUN_MESA_PATH` because it also overrides unrelated libraries.
- Run `testing/screens/run.sh` in a fresh guest without clients or another screen watcher. Check coordinates after disconnect because a window can be on the right workspace but outside the visible output.
- Run `testing/pad-broker/run.py /usr/lib/gamer/gamer-pad-broker` as root in a fresh guest with the system broker stopped. Add `--client-pad` during the upstream probe's `--pad-soak` to check streamed input.
- Recheck gamepad devices after stream connection. A display can be ready before the broker gamepad appears. Verify application input separately from broker events.
- For [E05](docs/arcade-status.md#cemu-controller-profile-2026-12-18), use the full identifier from bundled SDL3 in the player profile. Do not apply another emulator’s identifier normalization.
- Test disk changes with `python testing/storage/verify_vm.py` and measure allocated bytes, not virtual size.
- A changed procedure set needs a new `CANDIDATE` and `PROCEDURE_DIGEST` in `testing/matrix/run.py`. Never relabel an earlier result or accept two digests under one ID.
- Compare mount memory at the same guest RAM size. Set `maximum_memory_mb` for the trial and check the actual allocation because the launcher can give less.
- Use a separate host worktree for revised harness trials. Keep the original exports and identify the exact runner revision. RetroArch core log values do not verify the display API or gameplay.
- Keep trial output separate from persistent agent state. A new state directory creates another data disk. Never delete a disk without checking for identity and pending saves.
- Check a suspected black scene across [multiple gameplay frames](docs/test-matrix.md#capture-and-encoder-evidence). A single intro or transition frame does not establish a rendering failure.
- Keep uninspected installers in `~/gamer-build/matrix-quarantine/Repack`, outside `matrix-tree`. The mock serves the whole tree, including during unrelated tests.
- For E05, an AArch64 ELF header and the Cemu recompiler initialization message do not identify the code generator. Keep the ARM64 package pin and verify the selected CPU mode.
- Never force `APPIMAGE_EXTRACT_AND_RUN` globally. Set `$env:PYTHONUTF8='1'` in the Windows test shell for the procedure builder and mock.
- Use `--prepare` on the Linux Spot coordinator to validate the exact test payload without launching a VM. The headless NVIDIA adapter is not a desktop launcher.
- Before any paid test, read the shared project budget and reservation memories. Use the [Linux Spot check](docs/test-matrix.md#linux-spot-prerequisites) only from the designated workspace. Never reset its ledger or assume each agent has a separate budget.

## When changing a component after review

- Build arm64 on the Mac and amd64 on Windows with Docker Desktop. Reserve CI for published images. Create rootfs symlinks in `image/Dockerfile`, not Git. Kernel patches rebuild only `virtio-gpu`. For Mesa patch changes, bump `MESA_BUILD` in the same commit and run `Gamer guest Mesa packages` before the image build.
- Keep the [agent](agent/README.md) generic and `run` desktop-free. Update the [contract](contract/README.md) with the agent. Session logic belongs in standard-library `uv run --script` procedures. Build with `python3 procedures/build.py`. Sign and test `procedures/dist/`.
- In `agent/` run `cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test`. Tests need Python and Docker or `GAMER_TEST_REDIS_URL`. Also run `cargo clippy --all-targets --features tray -- -D warnings && cargo test --features tray --lib` (Linux needs `libgtk-3-dev libayatana-appindicator3-dev`).
- In `shader-common/`, [vulkan-shader/](docs/vulkan-shader.md) and [opengl-shader/](docs/opengl-shader.md) run `cargo fmt --check && cargo clippy --release --all-targets -- -D warnings && cargo test --release`. Vulkan supports Xvfb with lavapipe. Use `testing/opengl-shader/guest-test.sh` in a guest. Judge tint position, not average colour.
