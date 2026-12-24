# Gamer-Arcade

Tasks are tracked with [Backlog.md](https://github.com/nyc-design/Gamer-Arcade/tree/backlog/backlog) on the `backlog` branch, checked out at `/workspaces/worktrees/backlog/Gamer-Arcade`. Read the `backlog-md` skill before working on a task. The user leads three chats in one workspace. The board alone records assignments, scope, dependencies, acceptance criteria and current progress. Do not pick the next gap, dispatch other agents or resume old work from a handoff.

## Start or resume one task

1. Fetch `origin` and use the instructions on `origin/main`, not the workspace's copy of `main`. Read the [platform goal](docs/runtime-architecture.md) and [delivery standard](docs/delivery-standard.md). The backend is in `nyc-design/Gamer`.
2. Read the exact task the user named, its dependencies, linked evidence and relevant project memories. Check open PRs and `git worktree list`. The examples below show how to inspect Eden, not permission to claim it. Replace `TASK-1` with the assigned ID. Repeat the prefix in every shell.

   ```sh
   BACKLOG_CWD=/workspaces/worktrees/backlog/Gamer-Arcade backlog task view TASK-1 --plain
   BACKLOG_CWD=/workspaces/worktrees/backlog/Gamer-Arcade backlog task list --status 'In Progress' --plain
   BACKLOG_CWD=/workspaces/worktrees/backlog/Gamer-Arcade backlog instructions task-execution
   ```

3. Confirm dependencies are Done and check for conflicts with other chats. Agree on the affected files, interfaces, host and test window with the user. A ready task does not reserve a machine. If another chat owns the work or a prerequisite is missing, tell the user what is blocked. Do not change another chat's task.
4. For a new assignment, claim only that task as `In Progress` with `-a @<branch-name>` and push the board. Follow `git-worktrees` to create that branch from `origin/main` in its own worktree. On resume, verify the existing owner, branch, HEAD and running processes before using the same worktree. Never edit the main checkout or another chat's worktree.
5. Record the plan on the task before coding. Use the [test matrix](docs/test-matrix.md#start-with-the-assigned-task) to select existing checks. Record modified files, actual results and outstanding questions on the task. Ask the user before expanding scope. Reuse evidence between linked tasks without editing or closing them.

Use the CLI or web board. Never hand-edit tasks or run `backlog init` in a code checkout. If the board is missing or port 6420 stops responding, follow the `backlog-md` skill to restore the existing branch or restart the local server. The board commits automatically. Run `git -C /workspaces/worktrees/backlog/Gamer-Arcade push -q origin backlog` after a claim, handoff, review transition or closure. Keep `backlog/` off code branches. Both branches are public. Use only mock credentials and test keys. Keep private paths, recordings, user files, credentials and session URLs out of the board, Git and PRs.

Windows direct video uses virgl command 65 because Mesa reserves 64 for the GBM modifier query. Keep the duplicated D3D11 texture handle open until the GL view and memory object are deleted. Closing the handle after import crashed the 1080p control.

## Review and handoff

- Verify the change on the task branch. Read `backlog instructions task-finalization` with the same `BACKLOG_CWD` prefix. Check only criteria proved by the result. Record the revision, affected inputs, outcome and remaining checks. The [evidence log](docs/arcade-status.md) holds reusable findings with substantive changes, not a parallel queue.
- Push the code branch. Coordinate the single active PR slot with the user across all three chats. If occupied, keep the branch and task notes current. Never close another chat's PR to make room. Open one PR to `main` when the slot is free. Link the PR with `--add-ref`, write the final summary, move the task to `In Review` and push the board. Never bypass checks or push directly to `main`.
- The user reviews and merges in this mode. Leave the task in `In Review` until the user marks it `Done` or confirms the merge. Verify the merge on `origin/main` before closing it yourself. A closed PR is not proof of completion.
- At handoff, save the branch and commit, evidence, remaining criterion, next decision, running processes and host restrictions. Put private recovery details in project memory. Release reserved resources safely, give the user a short continuation prompt and stop. A new chat does not invalidate a test.

## Platform and component checks

For Steam trials, match DXVK logs to the game executable. A Proton helper such as `xalia.exe` can reject an adapter before the game starts.

Keep one image. Fix shared causes, not individual applications. Launchers derive resources and addresses from the host and explain preflight failures. Use the [session tools](docs/session-tooling.md) and the user's [tailnet](docs/networking.md) without custom routing or a relay. Follow the [matrix safety and host checks](docs/test-matrix.md#host-and-guest-checks) before accessing hardware.

- Run the [Linux Cage trial](docs/test-matrix.md#linux-spot-prerequisites) only inside a fresh isolated image, never on a host desktop. Use `--cage BINARY --prepare` for unpaid payload checks. Add `--client PROBE` for two fresh sessions instead of packet loopback. Check shared reservation memories and `--budget` before paid work. A missing ledger is not a fresh budget.
- Run `python3 procedures/build.py` before an `--endpoint BUILDS` preview. Only the isolated service test exercises the agent. A working foreground Cage session is not a systemd endpoint.
- Keep [Windows probes](docs/networking.md#windows-stream-access) on loopback. Check the actual runner import and boot procedure in private drivers. Never launch a pre-loopback runner or rely on an existing firewall exception to test first use.
- Test [independent sessions](contract/README.md#running-in-the-environment) with a matching agent and signed session IDs on boot and shutdown. The frozen matrix agent only understands a single descriptor.
- Cancel the signed boot through the mock backend on both sides of endpoint publication. A Python exception runs cleanup that a cancelled Windows job skips.
- Hold a save open through the first flush. An empty upload queue does not prove that rclone sent an open file.
- For shared session changes, run `python3 -B -m unittest discover -s testing/storage -b`. Check an Azahar restore with the full save tree. A matching main file alone can still start a new game.
- Reassess the [E10 OpenGL exclusion](docs/arcade-status.md#eden-station-gameplay-2026-12-22) in `testing/matrix/run.py` when updating Eden. The exception covers only gameplay on Mac and Windows.
- Stage both [scanline files](shader-common/presets/) together over WebDAV. Check alternating rows at 1:1 because a preset can load successfully and show only a brightness gradient.
- For [live shader changes](docs/arcade-status.md#live-shader-changes-2026-12-20), request a missing preset and immediately restore a valid one. Check both replies against the pictures because a later status query alone can hide a stale reply.
- Test [output resizing](docs/arcade-status.md#output-resize-placement-2026-12-20) with matching `gamer-screens` and `hyprland.lua`. Reload Hyprland after staging the configuration because only the Lua hook sends `gamer-resize` for a mode change.
- For separate melonDS 1.1 windows, declare `[Instance0]` before `[Instance0.Window0]` and `[Instance0.Window1]`. An implicit parent can abort during TOML serialization before any game window opens.
- Run `python3 -B -m unittest discover -s testing/pad-broker` with `python-evdev` on Linux. The [guest input checks](docs/test-matrix.md#host-and-guest-checks) still need real uinput. Confirm rumble in the receiving client, not just the upload result.
- For [live session actions](docs/arcade-status.md#live-session-actions-and-restart-2026-12-20), answer a quit prompt only with an explicit player shortcut. Decode two uploaded replays through the last frame and check for non-silent game audio. An AAC track alone can contain silence.
- For crash recovery, test a child that aborts under a wrapper that exits zero. The agent runs each signed launch in its own systemd service. Do not attribute unrelated journal reports to the game.
- For Windows renderer `0027`, count `reuse` separately from `convert`. Both paths submit fences and a fresh encoder sample. Use the checker from the tested revision.
- For Windows trials `0029` and `0031`, set `GAMER_EARLY_VIDEO=1` only on the trial process. Count `convert` events with reason `producer release`. To check the [alternate texture](docs/arcade-status.md#windows-alternate-conversion-texture-2026-12-22), compare `producer_qpc` with the previous input's `retired` timestamp, not its coded feedback.
- Compare timed pictures with total pictures before using Windows latency results. A complete renderer trace can accompany sparse probe timings even on an `UNMATCHED` row.
- For the [native Windows reference](docs/arcade-status.md#windows-native-capture-and-encoder-controls-2026-12-22), time the successful capture request. Presentation stamps can be in the future. Keep direct GPU surface tests separate from window capture.
- Check unusually short `queue_us` windows against the renderer's producer-to-VA interval. Direct capture can substitute delivery time without recording the timestamp source. Never subtract timestamps across the two clocks.
- Compare GPU submission time through the following wait. A [faster guest ioctl](docs/arcade-status.md#windows-gpu-queue-notification-comparison-2026-12-21) can move the delay into the next poll without advancing the frame.
- For Windows completion trials, pin the paired QEMU and renderer in the private preflight. Require `renderer completion event registered` in `qemu.log` and check `virgl.log` for timer fallback before measuring.
- After a guest service restart, reading `/proc/<pid>/environ` can fail even after systemd reports the service active. Bound readiness retries and verify both trial settings on the same active PID before measuring.
- Pair `GAMER_DIRECT_VIDEO_TRACE=timing` with `test-direct-video.py --events FILE --timings`. The renderer's `capture` event starts conversion, not the guest's capture-to-send measurement. Check the trial row because an early probe exit can return zero and still invalidate the sample.
- Check the number of matched host timings in each comparison window. A full recording with zero mismatches can still have no late timing samples.
- Keep matrix output separate from VM state. Wrap private trials with [host accounting](docs/test-matrix.md#trial-storage-and-recovery) and local Docker builds with the [build wrapper](image/README.md#building). Never delete a reused disk at shutdown.
- Leave room above the Windows space threshold for the guest to boot. The runner checks free space again before game launch, after the new disk has grown.
- For [storage checks](docs/test-matrix.md#trial-storage-and-recovery), pair `GAMER_TEST_IMAGE_DIR` with `GAMER_TEST_RUNTIME_DIR` when the pinned baseline fails hardware admission. Keep the original disk handle open during NTFS replacement.
- Build arm64 on the Mac and amd64 on Windows with Docker Desktop when authorized. Reserve CI for published images. Create rootfs symlinks in `image/Dockerfile`, not Git. Kernel patches rebuild only `virtio-gpu`. For Mesa patch changes, bump `MESA_BUILD` in the same commit and run `Gamer guest Mesa packages` before the image build. Never overwrite release assets.
- For headless pacing changes, run `sh scripts/research/guest-bench/headless-pace.sh 60` as root in an idle guest. Keep VSync enabled for gameplay because uncapped rendering can hide a slow display clock.
- When refreshing Mesa, check the library versions that the 32-bit and 64-bit Vulkan drivers load. Remove the `build-display-info3` stage only when none still needs `libdisplay-info.so.3`.
- Run the [Metal allocator regression](docs/research/patches/omacvm-runtime/README.md#metal-command-allocator-lifetime) against the packaged driver. Check the sustained guest scene too because OmacVM can survive while Venus loses the application at its host memory limit.
- On the Mac, run the four KosmicKrisp modifier content cases in separate processes with `OMACVM_VK_WINDOWS` unset and set to `iosurface`. The renderer reads the switch only once. A passing Metal heap test does not verify IOSurface sharing.
- For [Mac video regressions](docs/research/patches/omacvm-runtime/README.md#b2-regression-check), compile the decode test from a retained source path. The test finds the VP9 clips relative to `__FILE__`, so a binary copied from the temporary package build loses its fixtures.
- Check Mac capture at a width that forces row padding, such as 2314 pixels. Direct NV12 submissions alone do not rule out a GPU repack before conversion.
- For [stream latency](docs/arcade-status.md#mac-bitrate-encoder-latency-2026-12-19), check host stages, timing sample counts and guest clock drift. The probe's `skew_corrected=true` confirms an initial handshake, not a stable clock throughout play.
- For [bundled graphics checks](docs/arcade-status.md#shared-mesa-selection-on-windows-2026-12-19), verify the application’s mapped drivers and the game picture. Dolphin’s configured movie can override the requested graphics API. Check the movie’s `videoBackend` field.
- For mGBA E02 on [ARM64](docs/arcade-status.md#mgba-gameplay-on-the-m4-2026-12-19) and [Windows x86-64](docs/arcade-status.md#mgba-gameplay-on-windows-2026-12-19), use `--only mgba-dev --lane gamer`. The stable `mgba` reference uses different controller bindings. Stop continuous pad input and release held buttons before testing individual presses.
- Wait for the guest Xwayland socket before the Windows point check. Punktfunk can be active while the boot probe still shows temporary virgl.
- Test [upgrades and rollback](docs/release-manifest.md) with a signed manifest selection. Local `image_dir` and `runtime_dir` overrides bypass release verification for the corresponding component. Never silently downgrade on failure.
- Keep [Windows Vulkan selection](docs/release-manifest.md#windows-first-draw-check) local to QEMU. Verify the loaded module as well as the no-clear draw. The manifest alone previously loaded two AMD drivers.
- For [Cemu E05](docs/arcade-status.md#cemu-registration-and-battle-on-windows-2026-12-19), check the selected CPU mode in `log.txt` and retain stderr privately. The application can report a signal only on stderr and return exit code 1.
- Keep the [agent](agent/README.md) generic and `run` desktop-free. Update the [contract](contract/README.md) with the agent. Session logic belongs in standard-library `uv run --script` procedures. Build with `python3 procedures/build.py`. Sign and test `procedures/dist/`.
- The matrix and storage VM runners use frozen agents. Keep their old enrollment path and `aarch64` spelling in the mock only. Never retry a one-time code against another path.
- In `agent/` run `cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test`. Tests need Python and Docker or `GAMER_TEST_REDIS_URL`. Also run `cargo clippy --all-targets --features tray -- -D warnings && cargo test --features tray --lib` (Linux needs `libgtk-3-dev libayatana-appindicator3-dev`).
- In `shader-common/`, [vulkan-shader/](docs/vulkan-shader.md) and [opengl-shader/](docs/opengl-shader.md) run `cargo fmt --check && cargo clippy --release --all-targets -- -D warnings && cargo test --release`. Vulkan supports Xvfb with lavapipe. Use `testing/opengl-shader/guest-test.sh` in a guest. Judge tint position, not average colour.
