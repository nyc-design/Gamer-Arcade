# Cross-host acceptance matrix

## Start with the assigned task

Use the [shared board](https://github.com/nyc-design/Gamer-Arcade/tree/backlog/backlog/tasks) for ownership, acceptance criteria and the latest handoff. Follow [AGENTS.md](../AGENTS.md) before claiming work. This matrix defines how to test and score results. The [evidence log](arcade-status.md) records what happened, not what to run next.

1. Match the task title's original ID to the [workload](#workloads) or component. Keep leading zeroes. For example, G2 is a graphics defect and G02 is a game. Keep the original ID in result rows and cite the Backlog task in the PR. Read the task notes before replaying any trial.
2. Compare the last tested revision and inputs under [reuse verification](#reuse-verification). For a device run, agree on exclusive access with the user and apply the [host checks](#host-and-guest-checks). Use the [harness](#run-the-harness) only for missing or changed coverage. Stop if a required fixture, permission or safety check is missing.
3. For gameplay, select the [host and lane](#coverage) and follow the [protocol](#protocol). Use the [graphics controls](#shared-graphics-controls) to isolate rendering and the [capture checks](#capture-and-encoder-evidence) to verify delivery. Controls do not replace gameplay. A component can merge before full [release scoring](#scoring-and-records), but the image is not accepted until all release criteria pass.
4. Record the task, candidate, runner revision, procedure digest, host, fixture, API, result, exclusions and next unresolved check. Link matching results to related IDs rather than scheduling duplicate runs. Keep raw evidence private. A task's board status is not a matrix score.

The first [diagnostic round](arcade-status.md) is complete. Keep `21-storage2` as a reference and label changed builds separately. Run focused regressions during implementation. Continue independent cases after a failure. Do not change the image, runtime, scripts, test drivers or application packages during a measured round.

`21-upgrades2` combines [verified release installs and rollback](release-manifest.md) with `21-storage4` recovery. Replay `21-upgrades1` at `5fa2e4b`. Run the storage suite against generated procedures for interrupted updates, cache damage and release selection. A matrix trial with both local directories supplied does not exercise downloads.

`21-storage4` adds recovery after SSH pinning and checks for open saves before confirming a flush. Replay `21-sessions1` at `bff25ac`.

`21-sessions1` changes the host lifecycle, package retention and stream results. The pinned single-guest agent can still run the legacy matrix. For independent sessions, use a matching agent build and include the signed session ID on boot and shutdown. Keep the original `21-scanline1` results separate.

`21-scanline1` keeps the `21-draw5` procedures and changes only the scanline test input. Copy both [Gamer scanline files](../shader-common/presets/) into `matrix-tree/presets/` beside the existing tint preset. Keep the old `scanline.slangp` and its shader for replay at `2625a39`. Check that `check` reports `scanline verified` before running a shaded case.

The `21-draw5` procedures combine `21-recovery3` with the Windows hardware first-draw check. The probe waits for Xwayland before loading EGL because the streaming service can start before the compositor. The image and runtime still come from `testing/21-storage2.json`. The launcher leaves older images without a provider unchanged. The Windows check requires hardware Zink over Venus.

Replay `21-draw4` at `1b09fd1`, `21-draw3` at `8ce97c2`, `21-draw2` at `55d5d79` or `21-draw1` at `fa8de71`. Replay `21-recovery3` at `4949e74`, `21-recovery2` at `bae2b78`, `21-recovery1` at `fdc0cfa`, `21-endpoint2` at `b362f6b`, `21-endpoint1` at `f586d78` or `21-mesa1` at `5383de1`. To replay `21-loopback1`, `21-storage3` or `21-storage2`, use separate worktrees at `e80cfa3`, `50a3269` or `6d8b33e` respectively. Each runner verifies its own procedure digest and writes separate results.

## Reuse verification

Before a run, name the decision the result will change. Compare the relevant files and inputs with the last [recorded run](arcade-status.md). For example, `git diff <tested-revision> HEAD -- image procedures testing` shows whether a documentation commit changed those inputs. Check the actual package, runtime, procedure digest, host and fixture identities where relevant. Reuse the matching evidence, including failures. Do not rebuild an unchanged image to reproduce a known failure after compaction.

Use the existing component tests and the smallest applicable [matrix selection](#run-the-harness). Use `--resume` only for matching checkpoints. Run missing, affected or mandatory checks, including the required repetitions for scored results. Rerun contaminated samples rather than counting them. If no existing test answers a blocking question, identify the missing assertion first. Prefer extending a shared test over another private script. Keep one-off diagnostics bounded and stop once they distinguish the causes.

Record what passed, failed or remains untested in the same PR while the evidence is available. Separate the change's merge requirements from [release scoring](#scoring-and-records). For example, a successful 32-bit loader check does not prove a 32-bit draw. Neither check establishes Steam gameplay or 95% streaming throughput.

## Host and guest checks

Use the relevant platform skill and MCP for native commands. Verify the reserved host is free before starting. Do not run benchmarks without explicit idle confirmation. Keep the shared Mac awake with Amphetamine during use and release it promptly afterward. Check other Windows GPU users before and during measurements. Reject contaminated samples. Do not capture a personal desktop, install software or drivers, change firewall rules or spend cloud funds.

The guest matrix requires 32 GiB free on the volume holding the writable VM state. Check before starting services and between samples, even in a private driver. This is a minimum for starting work, not a limit on how much one sample can write. Reuse the matrix state across exports. A new output directory does not need a new disk.

For trials that require fresh state, reclaim only the disk created by that invocation after clean shutdown. Verify exclusive access, the local mock identity, empty sessions, no pending commands or snapshots, and cached inputs against the original files. Save and verify identity and configuration files before removal. If any check fails, retain the disk. Never run automatic cleanup on persistent or reused state.

Preserve `.trial/`, retained disks, source archives and rollback assets including g9 and g10. Keep Docker's 12 GB limit. Prior approval for forced WSL shutdown is spent. Do not disturb existing WSL, Docker, Redis or other agents' processes.

| Scope | Required checks and known pitfalls |
|---|---|
| Matrix runner | Run `python -B -m unittest discover -s testing/matrix` for harness changes. Use a separate host worktree for changed trials. Serve the mock and procedures from the runner's checkout, never `baseline-21/source`. A changed procedure set needs a new `CANDIDATE` and `PROCEDURE_DIGEST` in `testing/matrix/run.py`. Never relabel results or accept two digests for one candidate. |
| Windows | Maintain ordered patches and hashes in `hosts/windows/runtime-build`. Run `python3 hosts/windows/runtime-build/validate-lock.py` after updates. Set `$env:PYTHONUTF8='1'` for the builder and mock. Set `GAMER_TEST_RUNTIME_DIR` to a copy of the pinned runtime. Preflight checks QEMU, not the DLL. Verify the loaded DLL path and hash. A renderer-only artifact is not a distributable runtime. Never test superseded build `05bc5aa`. |
| Apple silicon | Run `hosts/macos/build.sh OUTPUT --check` before `hosts/macos/build.sh OUTPUT` with a fresh output directory. Preserve the [image and video checks](arcade-status.md#mac-package-and-stream-2026-12-18). Match both loaded libraries to the package during a hardware stream. |
| Image | Run `python3 -B -m unittest discover -s testing/image -b`. If the cached module is older than the image kernel, rebuild the stale stage with `docker buildx build --no-cache-filter build-virtio-gpu ...`. Keep the equality check. Load versioned dependencies as `gamer` in the final image. Use `--native` only in isolated Linux with writable `/run/gamer` and one selected render node. VM login uses the default probe. |
| Screens | Run `testing/screens/run.sh` in a fresh guest without clients or another screen watcher. Verify coordinates after disconnect and after shrinking and enlarging the output. Both halves should follow the new size without another placement command. A custom window size should stay unchanged. |
| Input | Run `testing/pad-broker/run.py /usr/lib/gamer/gamer-pad-broker` as root in a fresh guest with the system broker stopped. Add `--client-pad` during the probe's `--pad-soak`. Recheck after connection because a pad can appear after the display. Prove button response in the application separately. |
| Storage | Run `python testing/storage/verify_vm.py` for disk changes. Measure allocated bytes, not virtual size. Compare mount memory at the same actual guest RAM. Set `maximum_memory_mb` and verify the allocation because the launcher can give less. |

### Shared graphics controls

For G2, run `python3 -B testing/image/query_results.py` in a fresh process with no warm-up clear. Run `python3 -B testing/image/texel_views.py` and `python3 -B testing/image/spirv_layer.py` separately. Each prints the renderer. The Layer check needs `glslangValidator` and `spirv-val` on the test path and must read red then green. For B3, compile `cc -std=c11 -Wall -Wextra -Werror testing/image/vulkan_pixels.c -ldl -o vulkan-pixels` in a temporary build directory using the source's absolute path, then run the executable with the target loader and one selected device. The Vulkan test clears and reads back an image. It does not test the lost OpenGL draw.

Use `--device` on the Python probes only in an isolated environment with one EGL device. A software renderer can verify the control but never satisfies hardware acceptance. Reuse matching results in [the log](arcade-status.md#shared-graphics-controls-2026-12-18).

For [VM Vulkan output](arcade-status.md#matched-windows-vulkan-output), record the device the application selected and capture the dedicated guest output, not just an X11 child. Check the journal even if the launcher exited zero. An AppImage can keep the name `AppRun`. Confirm `/proc/<pid>/exe`, its digest and `/proc/<pid>/maps` after startup. A bundled Mesa can bypass the system probe. Never use `/usr` as `SHARUN_MESA_PATH` because that also replaces unrelated libraries.

For separable OpenGL programs compare the requested stage, compile and link results, post-bind stage and active stage at draw entry. A failed bind can leave an older stage active. Resolve sampler units and texture views at draw entry. Compare the output immediately after that draw because the source storage can alternate between frames.

### Capture and encoder evidence

For a suspected missing scene, use an identifiable save or replay. Compare several frames before and after a visible change such as advancing dialogue. Check the scene separately from menus and overlays. Compare the guest output with the decoded stream and a working reference where available. Keep a single dark frame inconclusive. Record whether inputs and frames are synchronized before attributing a change to a button press or measuring latency.

For R2, use a fresh VM with a single stream. After the client disconnects and before shutdown, run [stream_path.py](../testing/matrix/stream_path.py) as the guest test action. The script reads the current boot's Punktfunk user journal. Save the result alongside the private client recording and host GPU logs. Do not export journal text. The script never issues a hardware pass.

Punktfunk 0.49.0 can feed CPU-staged pictures to its VA-API encoder. Check `capture_paths`, every reported CPU route and `cpu_fallbacks_peak` as well as encoder startup. The counter comes from PipeWire, not direct Wayland capture. A null peak means no counter was reported. A nonzero count needs investigation because the same counter includes rejected or dropped frames.

Direct Wayland capture uses DMA-BUF with the CPU path disabled. If an import fails, capture can restart. Keep evidence from the full boot because a later return to direct capture must not erase an earlier fallback. Missing logs, an unknown route or conflicting signals cannot establish GPU-only capture.

Confirm the selected application renderer, the VM's actual encoder input, hardware encode activity and motion in decoded client pictures for that same run. A GPU conversion or GPU copy is not CPU staging. A hardware encoder alone does not rule out an earlier CPU upload. Neither the route nor a whole-connection frame count measures matched throughput.

## Trial storage and recovery

Run `python -B testing/storage/verify_vm.py` on a prepared Mac or Windows host. The default image and runtime come from the baseline. For a verified alternative, set `GAMER_TEST_IMAGE_DIR` and `GAMER_TEST_RUNTIME_DIR` together and record both identities. Do not disable hardware admission. The three boots check a package digest and synthetic pending save after restart. The Windows run also interrupts the second boot and checks enrollment across boots.

The matrix, session and storage runners print JSON measurements to standard error. Keep the log with private results. `free_delta_bytes` is positive when the host gained space. `allocation_delta_bytes` is negative when the guest disk shrank. Other programs can change the volume during a sample, so report both values. A missing final record means the run was interrupted before accounting finished. Investigate Mac free space at or below 100 GB even if the 32 GiB boot minimum passes.

For a private driver use `python3 testing/host_storage.py STATE COMMAND [ARGS...]` with the real VM state directory. For the storage test against an existing guest, pass `--state-dir STATE` to `testing/storage/run.py` to measure the guest disk as well as the temporary mock volume. Use the [Docker build wrapper](../image/README.md#building) for local image and compiler trials.

A failed session or `--keep` retains the disk and mock tree. Stop the trial agent and VM and resolve any remaining descriptor or snapshot through normal shutdown before recovery. Do not start another trial on that state during recovery. With explicit approval, run `python3 testing/storage/recover.py STATE` on one offline test directory. The command accepts the local mock identity and test key in matrix, session or `.trial` state, or a disposable storage fixture. It does not recover installed arcade state.

Recovery needs space for a copy above the 32 GiB reserve. The command skips zero blocks and compares every logical byte before atomic replacement. It leaves pending commands, packages, saves and evidence in place. It will not reclaim nonzero data from a deleted guest file. If the allocation falls but free space does not rise, the command reports that reclamation was not verified. Check for other writers and filesystem snapshots instead of deleting more disks.

NTFS recovery uses the allocation maps of both files. The comparison checks the logical size and reads every range allocated in either file. A hole in both files contains zeros in both. The verified file replaces the original while its handle is still open. A failed host space check after replacement does not mean the original allocation is still present. Inspect the measurements before attempting another recovery.

## Run the harness

Use the same revision of `~/gamer-build/matrix-21` on both prepared machines. Keep image 21, the agents and the Mac runtime under `~/gamer-build/baseline-21`. Unpack the Windows release under `~/gamer-build/runtimes/gamer-runtime-windows-fec7df5`. Keep private inputs under `~/gamer-build/matrix-tree`. Do not use a live arcade or another VM during a run. The test fixture expects Redis on localhost port 6399. Check ownership before using it. Do not start, stop or repurpose a shared service without permission. The runner uses private agent state and loopback mocks on 18780 and 18791. The local probe connects to UDP `127.0.0.1:9777` so QEMU does not need inbound LAN access. For same-host probes pass `local_stream_only: true` to `boot` and use the returned address. Do not open LAN ports. This setup does not replace an installed agent.

```sh
python -B testing/matrix/run.py check --lane gamer
python -B testing/matrix/run.py fast
python -B testing/matrix/run.py fast --resume
python -B testing/matrix/run.py fast --only dolphin --lane both
```

Use Python 3.11 or newer (`python3` on Mac). `check` verifies prerequisites without launching applications or a VM. A ready row is `UNMATCHED`, not a gameplay pass. `fast` defaults to eight streamed guest smoke tests. Other profiles default to both lanes. `--only` takes a fixture ID such as `eden`, `steam` or `repack`. `--resume` needs the same arguments, runner and inventory. Completed controls and unmatched observations are skipped. The retry has a longer startup allowance, not a longer sample.

Each invocation exports private rows under `~/gamer-build/matrix-results/` using the [CSV schema](../testing/results.csv). Starting over archives the previous CSV. A nonzero exit indicates a blocked, invalid, failed or unmatched requirement. Inspect the row rather than assuming an application failed. A control pass covers a window and stream only. Probe frame counts include startup. Keep whole-probe latency in notes only when the probe reports clock correction. Never use those numbers in the steady-state latency columns. Unknown counters remain blank.

Use `full` for the diagnostic round. Each host runs plain guest cases before tint and scanline checks. Dolphin adds uncapped local and 165 Hz streamed diagnostics. For shaded cases, `present_api` requires the expected renderer and preset from a shader socket in the launch's systemd unit. A missing acknowledgement invalidates the observation. A running shader does not prove correct placement or gameplay. `benchmark` and `exhaustive` generate timed combinations but are not ready for acceptance. Only local Dolphin has a native measurement path. Stage native Dolphin 2609b under `~/gamer-build/native/Dolphin-2609b` as `Dolphin.app` or `Dolphin-x64/Dolphin.exe`. `MATRIX_DOLPHIN` overrides the executable path, not the SHA-256 pin. The Linux AppImage has a separate pin. Confirm the actual API, scene, input, native stream and distinct frame counts before scoring.

Local Dolphin waits up to 35 seconds for data in the new profile's render log on both lanes. The frame reader still excludes warm-up and rejects short logs. A tint run reserves eight seconds after the sample for the shader query and screenshot. Action failures name the operation and elapsed time. The probe process state at failure does not establish when the display disconnected.

Use `fast --only retroarch` for Gambatte and `fast --only retroarch32` for SameBoy. The signed reader reports only one unambiguous `SET_PIXEL_FORMAT` value from the launch's private RetroArch log. SameBoy requires XRGB8888. The core's pixel format does not identify the presentation API or prove gameplay.

For the Windows guest, stage the unmodified [Mupen64Plus 2.6.0 Linux64 bundle](https://github.com/mupen64plus/mupen64plus-core/releases/tag/2.6.0) under `Emulators` with the name and hash in `AMD64_FIXTURES`. The cache extracts Mupen64Plus without running its installer. The runner requests the Rice plugin. Only OpenGL has a test recipe. Neither a requested renderer nor a ready preflight proves successful loading. See task C4 on the board.

### PS3 and Vita inputs

Stage the Linux AppImage under `Emulators` using `AMD64_FIXTURES` or `ARM64_FIXTURES` in [the runner](../testing/matrix/run.py). The [RPCS3 x86-64](https://github.com/RPCS3/rpcs3-binaries-linux/releases/tag/build-33afa21ffc9df88724b54fe610661dff569353ef) and [ARM64](https://github.com/RPCS3/rpcs3-binaries-linux-arm64/releases/tag/build-33afa21ffc9df88724b54fe610661dff569353ef) releases use the same tag in separate repositories. The [Vita3K continuous release](https://github.com/Vita3K/Vita3K/releases/tag/continuous) reuses filenames. After checking the digest, stage the download as `Vita3K-7546104e-aarch64.AppImage` or `Vita3K-7546104e-x86_64.AppImage`. Keep older copies untouched.

Use only authorized private files in the matrix tree. Run `python -B testing/matrix/run.py check --only rpcs3 --lane gamer` or substitute `vita3k`. The check reads local package and firmware files without booting a VM. The runner checks the update headers and records digests so the guest can reject changed files. These checks do not establish firmware authenticity.

- RPCS3 needs `Firmware/PS3 Firmware/PS3UPDAT.PUP` and the selected game ISO. The guest installs firmware with `--headless --installfw` and requires `dev_flash/sys/external/liblv2.sprx` before starting the game. Build `33afa21f` can exit 143 during process teardown. Only the exact teardown diagnostic plus a fresh RPCS3 installation success log and the installed library allow setup to continue with a warning. Recheck and remove this exception when updating RPCS3.
- Vita3K needs separate `PSVUPDAT.PUP` and `PSP2UPDAT.PUP` files in `Firmware/PS Vita Firmware/`. Keep `eboot.bin`, `sce_sys/param.sfo` and the rest of the title together. The guest checks system files and installed fonts, then copies the title into the private profile and launches `PCSE00755`. Allow free space for the full title and firmware during play.

The [guest setup script](../testing/matrix/console_setup.py) removes disposable installations after a confirmed stop or failed setup. If the stop is uncertain, inspect the trial before reuse. A successful installation does not prove the game started or used the requested renderer.

### Steam controls

The opt-in `fast --only steamcmd` control lets the Linux console client update itself in a temporary guest home and quit. It requires network access but no login. The runner verifies three archives in `Tools/Steam` against `STEAM_TOOLS`: Valve's `steamcmd_linux.tar.gz` and Arch's x86-64 `lib32-glibc` and `lib32-gcc-libs` packages named `glibc.pkg.tar.zst` and `gcc.pkg.tar.zst`. The control does not install software on the host or change the image. It is blocked on arm64 until CPU translation is available.

`fast --only steam-libs` checks only the 32-bit desktop bootstrap's direct dependencies with the Linux loader in an offline sandbox. Use `bootstraplinux_ubuntu12_32.tar.xz` from `usr/lib/steam` in Valve's `steam-launcher_1.0.0.87_amd64.deb` and the same two library packages. The control records missing standard 32-bit graphics paths separately. It never starts Steam or certifies graphics, Proton or gameplay.

Keep Steam credentials, account files, private download links and download tools containing secrets **outside** `matrix-tree`, Git and exports. `MATRIX_STEAM` selects the local library containing `steamapps`, not the account directory. Put the authorized offline package directly in `~/gamer-build/matrix-quarantine/Repack` for inventory only. The runner refuses guest tests with `matrix-tree/Repack` present because the mock serves the entire tree. Inspect installers in isolation, never on the host desktop. An archive or app manifest alone does not enable a game test.

## Linux Spot prerequisites

**No paid runs are authorized.** Use preview or `--prepare` only. The execution details below are for a separately authorized campaign, not permission to run one.

The [Linux coordinator](../testing/matrix/linux_spot.py) is separate from `check`, `fast`, `full` and the timed profiles. Those profiles never provision a VM. Preview the command with `python3 -B testing/matrix/linux_spot.py --project PROJECT_ID`. The preview does not call Google Cloud.

Before spending money, check the user's current authorization, dates and remaining **shared** budget in project memory. Check [Spot rates](https://cloud.google.com/spot-vms/pricing), disk, IPv4 and transfer costs for the full two-hour limit. Show the scripts and estimate before running. Use only the designated Linux coordinator workspace. Account for other agents and any non-VM costs before recording a reservation in shared memory. If the cost or available balance is uncertain, stop at the preview.

Read the local estimate without calling Google Cloud with `python3 -B testing/matrix/linux_spot.py --project PROJECT_ID --budget`. The local ceiling is 199 cents. For an authorized run, `--execute --remaining-cents N` must also confirm at least 75 cents of unreserved shared funds. The coordinator locks `~/gamer-build/matrix-results/linux-spot/reservations` through cleanup and records a 75-cent hold before requesting a VM. A local balance is not a bill, a cross-workspace cap or permission to launch.

After both inventories confirm deletion, the coordinator appends a settlement using elapsed seconds through cleanup and the VM's non-loopback bytes sent. It budgets 26.25 cents per hour for compute, disk and IP with a one-minute minimum. It allows 30 cents per GiB plus 16 MiB of shutdown traffic. Each component rounds up to a whole cent. Check these allowances before each run. A four-minute run with 5 MiB sent counts as 3 cents, not 75. Reconcile with billing when available.

An unresolved reservation blocks launches even if the local balance looks sufficient. Never reset the ledger or erase an earlier entry. After an interruption or a legacy run, verify creation and deletion, inventories, elapsed time and transfer independently before recording a settlement. If the ledger is missing, recover campaign history first.

One Spot T4 uses `n1-standard-2`, a 20 GB automatically deleted standard disk and no service account. There is no retry or on-demand fallback. The coordinator polls for up to 20 minutes, deletes the instance and checks for remaining instances and disks by name. The cloud deletion limit is two hours if the coordinator dies. Verify both inventories manually after an interruption. Check the named instance's operations if creation timed out.

Run the preview with `--prepare` to cross-compile the [Vulkan readback](../testing/image/vulkan_pixels.c) with `x86_64-linux-gnu-gcc` and Vulkan headers in the coordinator workspace. This checks the metadata size and shell syntax without calling Google Cloud. The [startup script](../testing/matrix/linux-spot.sh) verifies the payload and compares Ubuntu with the SHA-256-verified amd64 image 21 root mounted read-only. Both use the Ubuntu kernel in separate headless namespaces. The [NVIDIA adapter](../hosts/linux/nvidia.py) provides the one GPU's devices, driver manifests and selected matching vendor libraries to the image. The image supplies its own loaders and system libraries. This adapter targets the Ubuntu amd64 server driver packages, not desktop sessions or other vendors.

For the separate desktop trial, use `--cage BINARY --prepare` with the reviewed amd64 Cage build from `cage-kiosk/cage` PR 539 at `bb90d095`. The coordinator verifies the binary digest before reserving funds. Cage 0.3.1 advertises version 5 of `xdg_wm_base`, but Aquamarine requests version 6. Retire the trial binary when a maintained release passes the nested desktop and capture checks. The desktop path skips both device-only lanes. The [trial setup](../testing/matrix/linux-cage.sh) uses the published amd64 VM root from release 27, not a Linux-specific build. Cage and its support libraries are temporary read-only mounts. The [session entry point](../hosts/linux/cage-session.sh) expects a fresh isolated image with one render node, private writable directories and no host desktop. It runs the native sharing check before starting Cage, Hyprland and PipeWire. Neither the normal VM login nor the local agent invokes this experimental path.

Pin `PUNKTFUNK_COMPOSITOR=hyprland` inside Cage. In Punktfunk 0.49.0, automatic display selection then extends the desktop instead of disabling the parent output. Otherwise the virtual capture test can restore the parent by reloading Hyprland while the first frame still uses the old output size. Start the workload after the stream output has focus. Keep `PUNKTFUNK_ZEROCOPY=1` and direct capture enabled. Only the T4 test selects NVENC explicitly. The matching driver must include `libnvcuvid.so.1` because Ubuntu's `libnvidia-encode.so.1` links to it.

Without `--client`, the trial requires a separate Hyprland socket, a mapped workload, direct capture, an NVENC session, a nonempty HEVC file, Punktfunk packet loopback verification and a clean exit. Loopback checks the encoded bytes, not client playback, audio, controls or performance.

Add `--client PROBE` to `--cage BINARY --prepare` to validate the stock amd64 `punktfunk-probe` 0.49.0 build. On an authorized run the coordinator transfers only the pinned probe through numbered metadata chunks. The VM checks its digest before starting the desktop. The [client test](../testing/matrix/linux-client.sh) pairs over private loopback and sends keyboard input to a [moving SDL workload](../testing/matrix/linux-game.py). It checks hardware HEVC decode, the player's changing position and non-silent audio. A second fresh desktop must load the score and advance it again. Only the disposable save directory persists between sessions. Neither mode exposes host input devices or user storage. Never use the session entry point as a sandbox by itself.

For the [isolated endpoint test](../testing/matrix/linux-endpoint.sh), build the signed procedure inputs with `python3 procedures/build.py`. Add `--endpoint BUILDS` alongside `--cage BINARY --client PROBE --prepare`. `BUILDS` contains only `agent` and `integration`, the reviewed x86-64 Linux agent and its `agent` integration test executable. The coordinator checks both digests before reserving funds. Never point the test at a real agent state folder. A changed build needs a new reviewed digest. The trial runs as a disposable registered account and exercises the guest user manager twice, including signed command results, cancellation, agent restart and lost units. Each boot must also pass the OpenGL and Vulkan T4 readbacks inside the endpoint before streaming. Neither the host desktop nor the foreground Cage test establishes agent connectivity.

The private log stores only `GAMER_P01` markers. `UNMATCHED` requires T4 pixels and a successful probe exit, not enumeration. The [OpenGL test](../testing/image/texel_views.py) verifies a shader draw and a storage write across buffer replacement. The Vulkan test verifies a render-pass clear and copy, not shader execution. Missing evidence is `BLOCKED` and returns 1. `vainfo` reports advertised capabilities, not a hardware encode. Keep actual boot, Punktfunk, streaming and gameplay separate. Do not upload private fixtures to this VM.

## Coverage

Each row below has **two separate API cases**, OpenGL and Vulkan, in **both** the native and Gamer lanes on **each** host. Run every offered backend and verify the actual presentation API in the log. Include the default path for games using Direct3D, Metal or another API. Record the game's original API separately from any translation layer. Never force a substitute to fill a missing cell.

| Host | Native control | Gamer lane |
|---|---|---|
| Mac M4, arm64 | Native macOS build and native stream | Image 21 arm64 on the pinned Mac runtime |
| Windows Ryzen 5800H, Radeon | Native Windows build and native stream | Image 21 amd64 on `gamer-runtime-windows-fec7df5` |
| Linux amd64 and arm64 | Direct desktop Linux build and native stream | Same-architecture image userspace with direct GPU access. Record blocked provisioning rather than counting the desktop twice. |

Repeat on the Legion Go, additional Macs and Linux PCs, including Intel and Nvidia GPUs. A single machine cannot certify an OS. Require a second machine and GPU vendor where available. Report single-vendor coverage explicitly; a second Apple chip is not another vendor.

### Workloads

Freeze the exact package, game revision, save, input sequence and settings in a private fixture inventory before timing. Use one repeatable gameplay scene per row, not a menu. A missing build or game stays visible. Different executables are separate results, not automatic substitutes for each other.

DeSmuME is outside the supported matrix as of December 23, 2026. Keep E07 reserved for historical results. Nintendo DS testing continues with melonDS (E06).

| ID | Application | Required scene or check |
|---|---|---|
| E01 | SameBoy | Scroll a Game Boy scene. |
| E02 | mGBA | Use `--only mgba-dev --lane gamer` for the official development build on [ARM64](arcade-status.md#mgba-gameplay-on-the-m4-2026-12-19) and [Windows x86-64](arcade-status.md#mgba-gameplay-on-windows-2026-12-19). The default `mgba` case keeps 0.10.5 as a separate reference. Verify Start, movement, an in-game save and Continue in a fresh guest. A moving intro or open pad handle does not prove controlled play. |
| E03 | Mupen64Plus | Move through a 3D scene. Record the video plugin. |
| E04 | Dolphin | Replay the same Pokémon Colosseum battle. |
| E05 | Cemu | Keep x86-64 `2.6-4` separate from the SHA-256 pinned ARM64 nightly `2a7f632d2`. Verify `CPU-Mode: 1 (gameprofile)` on x86-64 and the multi-core recompiler on ARM64. Use the full identifier from the package’s SDL library in the [player profile](arcade-status.md#cemu-controller-profile-2026-12-18). Restore the same registered save for [Single Battle at Ferrum Stadium](arcade-status.md#cemu-registration-and-battle-on-windows-2026-12-19) on each API. |
| E06 | melonDS | Verify both DS screens together and in separate windows. |
| E08 | Azahar | Check both 3DS screens during movement. |
| E09 | Citra | Use the same 3DS scene. Do not count Azahar as Citra. |
| E10 | Eden | Use the SHA-256 pinned `3726c5790d` standard GCC AppImage for each guest architecture. Play Pokémon Legends Z-A, save and resume in a fresh session. On Mac and Windows, require Vulkan for gameplay. The runner records [OpenGL as blocked](arcade-status.md#eden-station-gameplay-2026-12-22) without launching it or failing the run for that exclusion alone. Keep v0.2.1 measurements separate. Use official releases only. Do not start a cold build, rewrite shaders or bypass hardware admission. See C1 and G2 separately. |
| E11 | Ryubing / Ryujinx | Use the same Switch scene. Track each available build separately. |
| E12 | DuckStation | Play a PS1 scene with visible motion. |
| E13 | PCSX2 / ARMSX2 | Use the same PS2 save. Separate the x86-64 and arm64 implementations. |
| E14 | RPCS3 | Use `33afa21f` for the guest CPU. Enter PS3 gameplay after the [firmware check](#ps3-and-vita-inputs). |
| E15 | PPSSPP | Replay a PSP scene with camera motion. |
| E16 | Vita3K | Use `7546104e` for the guest CPU. Reach gameplay after the [font and firmware checks](#ps3-and-vita-inputs). |
| E17 | Flycast | Check a Dreamcast scene beyond the title screen. |
| E18 | ares | Pin the system and core. Check scaling and borders. |
| E19 | RetroArch | Use Gambatte and SameBoy 1.0.5 with the same Game Boy ROM. The second core requests XRGB8888 (32-bit pixels). Extract `sameboy_libretro.so` from Debian `libretro-sameboy_1.0.5+ds-1` for the guest architecture and stage it as `Cores/sameboy-1.0.5_libretro.so`. Verify the negotiated format during play. |
| G01 | Steam game | Use Digimon Story Cyber Sleuth: Complete Edition (Steam app `1042550`). Check `app_digister/Digimon Story CS.exe` under the manifest's install directory. Pin the build and scene before comparing native Windows with Steam and Proton in the guest. Test gameplay, save and resume. |
| G02 | Repack game | User supplies the authorized package. Test extraction, first launch, replay from a save and a second launch. |
| P01 | Linux graphics | Check `glxgears` and `vkcube` separately, windowed and fullscreen. Record feature lists, buffer sharing and hardware encode. These are diagnostic, not game scores. |
| P02 | SteamCMD | Use `fast --only steamcmd` for isolated startup and exit without credentials. This control needs network access. |
| P03 | Steam desktop | Use `fast --only steam-libs` for offline 32-bit linkage. Check actual desktop startup and hardware output separately. |

## Protocol

1. **Verify the run.** Record candidate hashes, OS, CPU, GPU, driver, RAM, guest allocation, power mode, other GPU users and actual renderer/encoder. Check firmware, fonts, keys, game and architecture before launch. Never inject `APPIMAGE_EXTRACT_AND_RUN` globally. Confirm no previous session, socket or window remains. A setup mistake invalidates the run, not the product.
2. **Check the session.** Use the matching mock and installed agent path where applicable. Check boot, mount, cache, input, audio, save, flush, shutdown and reload. Connect one client before launching. Verify that its output contains the moving game. Separately test launch before connection, reconnect, second display, cancellation and immediate relaunch. A synthetic session save is not a real game save.
3. **Compare like with like.** On the same hardware, run both lanes first locally without a stream, then while streaming. Match scene, settings, API, resolution, speed limit and shader workload. Alternate lane order. Keep client, network, codec, bitrate, HDR and quality identical. Use hardware encode without CPU frame copies. Record native streaming software and version. Match the measurement endpoints and calibrate clocks across devices. Reference playback with a fixed input sequence and count unique received pictures, not client refreshes. If no equivalent native build, API or stream exists, report the closest reference separately as unmatched.
4. **Exercise the modes.** Run plain first, then the built-in shader path with no preset, `testing/opengl-shader/top-half.slangp` for placement and `gamer-scanline.slangp` on each supported emulator API. At 1:1 compare adjacent rows against the disabled picture. On an enlarged image with at least two display rows per source row, check one light and dark pair per source row. Check each screen, rotation, cropping, borders and motion. Measure plain and real preset separately. For games, benchmark the normal graphics path. Never count an unsupported shader control as a matched native comparison.
5. **Measure.** Use normal speed and uncapped where supported. Start with 2400×1504 HEVC at 60 and 165 Hz. Add the highest mutually supported mode if different. Record unsupported modes. When a game cannot be uncapped, record its limit instead of inferring headroom. Use a fixed replay or timed input sequence, 30 seconds warm-up and three 60-second samples per measured configuration. Record cold start separately. Repeat contaminated samples without discarding the original reason.
6. **Log and continue.** Keep individual samples and sanitized evidence. Count distinct pictures over the same interval at application present, capture, encode and client receipt where observable. Report missing counters as unknown. Record median and p95 frame time, dropped or repeated frames, CPU/GPU load and capture-to-receipt latency. Measure input-to-display separately if available. Never compare encoder-only time with stream latency or subtract unrelated percentiles.

## Scoring and records

Use the median of the three runs for each matched pair. Compute `100 × Gamer / native` separately for application fps (local and streamed) and unique frames received per second. Each needs at least **95%**. A capped pass cannot replace an uncapped comparison. Report p50 and p95 latency deltas in milliseconds, jitter, quality and visible or input differences separately. Do not certify parity without comparable latency data and a play check. Never average away a failed case.

Append one row per sample or unavailable case to the private ledger using the [results schema](../testing/results.csv). Use `native` or `gamer` for lane and `local` or `stream` for mode. Leave unobservable fields empty, never zero. For example, `21-win01-E04-vk-plain-stream-165-free` pairs uncapped Dolphin Vulkan samples on one PC. Retain raw timestamps so the two lanes can be compared using the same clock boundaries. Use the same pair ID for matched lanes. Use distinct IDs for different hardware, workloads, builds, APIs, modes and presets. Keep hashes and traces in a private run record referenced by an opaque evidence ID. Never commit user files or credentials.

| Status | Meaning |
|---|---|
| `PASS` / `FAIL` | Evidence satisfies the applicable checks or demonstrates a failure. Attach a gap ID for failures. |
| `BLOCKED` | A prerequisite, build, host or capability is missing. Record why and the gap ID. |
| `INVALID` | The fixture, output or measurement was wrong. Preserve the record and rerun after correcting inputs. |
| `N/A` | The application itself does not offer this API or mode. Cite build evidence. A missing host feature is not N/A. |
| `UNMATCHED` | Useful evidence exists but no comparable control. No parity claim is possible. |

Absent rows mean **not run**. At round end account for every host, workload, API, lane and applicable mode. Log blocked groups explicitly with their affected cases. Record missing hosts, invalid runs and unresolved exclusions in the assigned task's notes. None counts as a pass.
