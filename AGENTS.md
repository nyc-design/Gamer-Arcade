# Gamer-Arcade

Read the short [platform goal](docs/runtime-architecture.md) and [current candidate](docs/arcade-status.md) first. The backend is in `nyc-design/Gamer`. Load history only for a specific question.

**Implementation:** The December 17 cross-host review cleared shared platform fixes. Keep the original [paired matrix](docs/test-matrix.md) evidence private and separate from new candidates. Update [gaps](docs/gaps.md) and the status page after tests. Do not claim OS coverage without a second machine and GPU vendor.

## Platform rules

- This repo is public. Commit only mock credentials and test keys. Never publish tokens, session URLs or user files.
- Keep one image. Fix shared causes, not individual applications. Launchers derive resources and addresses from the host and explain preflight failures. Keep OS differences small. Deliver applications and tools over session WebDAV.
- Require vendor-neutral hardware encode without CPU copies. No AMF or Punktfunk changes. VMs use Venus for Vulkan. Select Zink or virgl by the boot probe, never by GPU name. `gamer.opengl=virgl` is diagnostic only.
- Read [session tooling](docs/session-tooling.md) before changing tools. Use the user's own [tailnet](docs/networking.md) without a custom relay or routing logic.
- On prepared hosts start with `python -B testing/matrix/run.py check --lane gamer`. Use the runner's checkout for the mock and procedures, not `baseline-21/source`. Check the runner with `python -B -m unittest discover -s testing/matrix`.
- For Dolphin movie comparisons, include the saved configuration and match the JIT to the architecture. Compare `Logs/vblank_times.txt` for emulated progress separately from `Logs/render_times.txt` for application frames.
- Maintain Windows virtualization patches in `hosts/windows/runtime-build`, not the old fork. Run `python3 hosts/windows/runtime-build/validate-lock.py` after updating the ordered hashes. A renderer-only PR artifact is not a distributable runtime.
- For private Windows renderer trials, set `GAMER_TEST_RUNTIME_DIR` to a copy of the pinned runtime. Preflight checks QEMU, not the DLL. Verify the DLL hash and the module path loaded by QEMU.
- The Mac recipe on `build/consolidate-runtimes` needs the [tested overlay](docs/research/patches/omacvm-runtime/virgl-gamer-encode-fence-ring.patch) instead of its old fence patch. Verify the loaded library, upstream threaded decode and encode checks, then a hardware stream with the same renderer.
- If the image and cached `build-virtio-gpu` stages installed different kernel releases, rebuild the stale stage with `docker buildx build --no-cache-filter build-virtio-gpu ...` when the module is older. Keep the kernel equality check.
- Test image driver selection with `python3 -B -m unittest discover -s testing/image -b`. Use `--native` only in an isolated Linux environment with a writable `/run/gamer` and one selected render node. VM login uses the default probe.
- Check shared runtime dependencies by loading the versioned library as `gamer` in the final image. A package name alone does not guarantee the version a session application needs.
- Guest crashes leave journal reports rather than core files. Check the guest journal even when an AppImage launcher exits zero.
- Run `testing/screens/run.sh` in a fresh guest without clients or another screen watcher. Check coordinates after disconnect because a window can be on the right workspace but outside the visible output.
- Run `testing/pad-broker/run.py /usr/lib/gamer/gamer-pad-broker` as root in a fresh guest with the system broker stopped. Add `--client-pad` during the upstream probe's `--pad-soak` to check streamed input.
- Test disk changes with `python testing/storage/verify_vm.py` and measure allocated bytes, not virtual size.
- Use a separate host worktree for revised harness trials. Keep the original exports and identify the exact runner revision. RetroArch core log values do not verify the display API or gameplay.
- Keep uninspected installers in `~/gamer-build/matrix-quarantine/Repack`, outside `matrix-tree`. The mock serves the whole tree, including during unrelated tests.
- Never force `APPIMAGE_EXTRACT_AND_RUN` globally. Set `$env:PYTHONUTF8='1'` in the Windows test shell for the procedure builder and mock.
- Before any paid test, read the shared project budget and reservation memories. Use the [Linux Spot check](docs/test-matrix.md#linux-spot-prerequisites) only from the designated workspace. Never reset its ledger or assume each agent has a separate budget.

## When changing a component after review

- Build arm64 on the Mac and amd64 on Windows with Docker Desktop. Reserve CI for published images. Create rootfs symlinks in `image/Dockerfile`, not Git. Kernel patches rebuild only `virtio-gpu`. For Mesa patch changes, bump `MESA_BUILD` in the same commit and run `Gamer guest Mesa packages` before the image build.
- Keep the [agent](agent/README.md) generic and `run` desktop-free. Update the [contract](contract/README.md) with the agent. Session logic belongs in standard-library `uv run --script` procedures. Build with `python3 procedures/build.py`. Sign and test `procedures/dist/`.
- In `agent/` run `cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test`. Tests need Python and Docker or `GAMER_TEST_REDIS_URL`. Also run `cargo clippy --all-targets --features tray -- -D warnings && cargo test --features tray --lib` (Linux needs `libgtk-3-dev libayatana-appindicator3-dev`).
- In `shader-common/`, [vulkan-shader/](docs/vulkan-shader.md) and [opengl-shader/](docs/opengl-shader.md) run `cargo fmt --check && cargo clippy --release --all-targets -- -D warnings && cargo test --release`. Vulkan supports Xvfb with lavapipe. Use `testing/opengl-shader/guest-test.sh` in a guest. Judge tint position, not average colour.
