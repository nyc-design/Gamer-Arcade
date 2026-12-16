# Arcade status · 2026-12-16

**Baseline 21 is staged, not accepted.** No guest or native performance cell has been run for this candidate. Do not change code until the [matrix](test-matrix.md) and [cross-host gap review](gaps.md) are complete. Record runs in the matrix ledger, not as new paragraphs here.

At `c07dbe1`, `python testing/matrix/run.py check --lane gamer` exported 44 prerequisite rows per host to `~/gamer-build/matrix-results/`. Mac had 23 ready for an attempt and 21 blocked. Windows had 25 ready and 19 blocked. Both found the versioned Switch inputs. No VM was started. Only preflight is verified. Native collection, continuous measurement, gameplay checks and game provisioning are incomplete.

## One candidate

Use source `c64b8bff4ae483a03eee1d29a6485768eca63aa4` (PR 29), even if documentation moves ahead. The Mac and Windows test machines each have a separate `~/gamer-build/baseline-21/` containing `image/`, `runtime/` and `source/`. The running installations were not replaced. **Verify the active executable and mock before testing.**

| Component | Pinned build and evidence |
|---|---|
| Guest | [gamer-image-21](https://github.com/nyc-design/Gamer-Arcade/releases/tag/gamer-image-21), Mesa `26.3.2-g7`, Punktfunk `0.49.0`, both built-in shader libraries. Image parts, kernel and initramfs verified on both machines. No injected libraries. |
| Mac VM | Frozen snapshot of `rt-fix` (OmacVM 3.7.0 with [local patches](research/patches/omacvm-runtime/README.md)). The 28 regular files matched the original. This is not a reproducible distribution yet. |
| Windows VM | [gamer-runtime-r31-g14](https://github.com/nyc-design/try-omarchy-windows/releases/tag/gamer-runtime-r31-g14) at `b31a716`, including patch 0018. The verified archive extracts directly to `bin/` and siblings. |
| Mac agent | Local locked release build with `tray`. The ad hoc signed app in `source/agent/target/package/dmg/` and disk image in `source/agent/dist/` passed signature and disk verification respectively. Use this build for installed-agent testing, not the older app. |
| Windows and Linux agents | [Agent run 49836985639](https://github.com/nyc-design/Gamer-Arcade/actions/runs/49836985639) produced the three plain binaries below. Windows is staged under `agent/`. Mac uses the local build, independent of CI runner availability. |
| Mock and procedures | Serve from `source/testing/mock_backend/` in this candidate. Run `python -X utf8 procedures/build.py` from `source/` first. All 13 generated scripts matched across Mac, Windows and the workspace after UTF-8 decoding and LF normalization. On Windows set `$env:PYTHONUTF8='1'` in the test shell so the session runner's rebuild and mock inherit it. The default `cp1252` read produced a different `cache.py` text hash. |
| Linux host | Use the matching architecture of image 21. No isolated Linux environment has been staged. The local boot check does not provision one. |

[Boot manifest](../testing/baseline-21.json) pins the VM downloads. Use `--manifest` with `testing/session/run.py` and add `--runtime-dir` on Mac. For already verified local VM files, use `--image-dir` and `--runtime-dir` instead. Do not mix overrides with a manifest unintentionally. See [release mechanics](release-manifest.md). A manifest does not verify an already running environment or a cached `.complete` directory.

<details><summary>SHA-256 fingerprints for preflight</summary>

The Mac runtime digest hashes the sorted `shasum -a 256` lines for relative regular-file paths starting with `./` in C locale. For procedures, hash the sorted `sha256sum *.py` lines from `procedures/dist/` with LF endings and LF-normalized script contents. Agent hashes are for executables, not CI archives.

```text
5c473a964949873138f4cf521a6bea7749b4c2a2a13a3beda368f73d09c48b10  Mac runtime
f346122e892cb338d46db011c91c95433685b07461736625335c255d1a8f7180  arm64 joined rootfs.qcow2
3666da4b132e73e5767e15337f4bc19d210e6e760979f1c8b14e58b8d80c69bd  procedure set
c65614c87be03fa14d11f8e6df4fb4ad9ab93793621d1d4382daf9895441a332  macOS arm64 signed app executable
366e734e29cd220f8277b77db405b89cda14bf75b11b82b118d42b4992574ee4  Windows x86-64
451e4f1e9def4b5e7c1946f184cbb147440dc647406d2f3ae7a287f3b63a0670  Linux x86-64
8d6b8ed4ed2365ae31df9cd4f3fe0cab07305424ab8b9ff4fa28921898057a4e  Linux arm64
```
</details>

## Storage tests, 2026-12-16

[The disposable VM test](../testing/storage/verify_vm.py) used image 21 with **different host procedures** (`ed3ffb4` on Mac, `b83e3bc` on Windows). These are not baseline performance samples. Three boots on each host retained a persistent marker and discarded a root marker. The Mac reclaimed 128 MiB on each clean shutdown. Windows recovered a 20,905,984-byte snapshot on the boot after a forced exit. The Windows mock initially needed manual cleanup after the test. The persistent Windows disk still retains freed blocks. See [storage gaps](gaps.md#host-storage).

## What earlier builds established

Mac and Windows ran mock sessions and streamed gameplay. Image 19 chose Zink on the M4 and virgl on the AMD PC. Disabling the unused Mac display already stopped the scanout errors. The shader tests on image 19 used copied libraries from `ba4ac95`. Their tint placement is evidence for those combinations only, not performance or acceptance of image 21. The new stop timeout and stale socket cleanup still need live tests.

Earlier [measurements and shader table](evidence-through-image-19.md) and [PR 16's test report](https://github.com/nyc-design/Gamer-Arcade/blob/9a10c63057bf776448f13636acc78b7f1b81c09e/docs/research/test-results-2026-12-14.md) are historical. [PR 21](https://github.com/nyc-design/Gamer-Arcade/pull/21) was deferred, not merged. Use the frozen contract's `enrol` spelling with its mock.
