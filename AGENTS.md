# Gamer-Arcade: notes for agents

This repository is the arcade side of Gamer: the Gamer image (`image/`), the Arcade Agent, and the per-OS host pieces. The application and backend are in `nyc-design/Gamer`. Read [docs/runtime-architecture.md](docs/runtime-architecture.md) before answering a question about the arcade side.

- **This repository is public.** Commit only test keys and mock credentials. Never commit a real token, a session URL, or a user's files.
- **One image on every host OS.** The same `image/` build runs on Linux, Mac and Windows arcades. Keep per-OS differences in the host launcher, and keep them small.
- **Nothing is tuned to one machine.** A launcher derives memory, CPU count and addresses from the host, checks the host before starting, and refuses with a reason when the host cannot run the guest.
- **The host and the agent stay light.** Emulators and tools are not installed on the host or baked into the image; they come from the session WebDAV.
- **Hardware encode only**, and only vendor-neutral paths (no AMF). Punktfunk is used unmodified.
- **OpenGL driver:** the guest picks Zink or virgl at each boot by testing Zink (`image/rootfs/usr/lib/gamer/gamer-opengl-driver`); never select a driver by host OS or GPU name. The Windows launcher's `gamer.opengl=virgl` is a temporary hold; [docs/arcade-status.md](docs/arcade-status.md) says when it goes. Vulkan always uses Venus.
- **Mesa patches:** adding or removing a patch under `docs/research/patches/mesa/` requires raising `MESA_BUILD` in `image/Dockerfile` in the same commit, then running the `Gamer guest Mesa packages` workflow before an image build.
- **Kernel patches:** a patch under `docs/research/patches/linux/` is applied to the `virtio-gpu` module by the stage `build-virtio-gpu` in `image/Dockerfile`; nothing else of the kernel is rebuilt.
- **No symbolic links under `image/rootfs/`.** Git for Windows checks one out as a text file, which broke Punktfunk in images built on Windows. Create the link in `image/Dockerfile` instead.
- **Testing an emulator's AppImage:** do not set `APPIMAGE_EXTRACT_AND_RUN=1` for every emulator. DuckStation refuses to start with it.
- **Builds during development** run on the user's machines (arm64 on the Mac, x86-64 on the Windows PC with Docker Desktop). CI builds are for published images.
- **Say what is untested.** A host OS is not done until a second machine and a second GPU vendor have run the result.
- **Where things stand:** [docs/arcade-status.md](docs/arcade-status.md) lists what exists, what was tested on which host, and the test commands. Update it after every test run.
- **The contract** between the agent and the backend is [contract/README.md](contract/README.md). The agent stays generic: it must not learn what a mount, a session or an emulator is; that belongs in `procedures/`.
- **Procedures** are single Python files run with `uv run --script`, standard library only. `procedures/build.py` inlines `gamer_lib.py` into `procedures/dist/`, which is what gets signed and tested.
- **Rust checks:** `cd agent && cargo fmt --check && cargo clippy --all-targets -- -D warnings && cargo test` (the tests need Docker for Redis).
- **Session tooling** (pad mapping, hotkeys, screenshots, replay buffer): [docs/session-tooling.md](docs/session-tooling.md) records which tools were tried on Punktfunk's virtual pad and headless output and why each was kept or dropped. Read it before proposing a different tool.
- **Networking:** [docs/networking.md](docs/networking.md). Tailscale in the image, on the user's own tailnet. No Gamer-run relay and no path logic of ours; the user ruled both out.
- `docs/research/deferred-tasks.md` lists tidy-up work that is deliberately left for later.
- **Arcade Agent** (`agent/`, Rust): `contract/README.md` is its specification; do not change one without the other. Checks are `cargo fmt --check`, `cargo clippy --all-targets -- -D warnings` and `cargo test` in `agent/`; the tests need `python3` and Docker (or `GAMER_TEST_REDIS_URL`). See [agent/README.md](agent/README.md). The tray and the installers are behind the cargo feature `tray` (needs `libgtk-3-dev libayatana-appindicator3-dev` on Linux); lint and test it too: `cargo clippy --all-targets --features tray -- -D warnings && cargo test --features tray --lib`. Keep `run` free of anything that needs a desktop.
- **Vulkan shader layer** (`vulkan-shader/`, Rust, built into the image): see [docs/vulkan-shader.md](docs/vulkan-shader.md). It and the OpenGL hook share `shader-common/`; keep both free of anything that names one emulator. Same three cargo checks as the OpenGL hook, in `vulkan-shader/` and `shader-common/`. It can be tested without a GPU under Xvfb with Mesa lavapipe.
- **OpenGL shader hook** (`opengl-shader/`, Rust, built into the image): see [docs/opengl-shader.md](docs/opengl-shader.md). Checks are `cargo fmt --check && cargo clippy --release --all-targets -- -D warnings && cargo test --release` in `opengl-shader/`; what it does to a picture can only be tested in a guest, with `testing/opengl-shader/guest-test.sh`. Judge a shader test by where pixels changed (row profile, `top-half.slangp`), never by average colour.
