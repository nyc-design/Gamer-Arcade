---
node: 4F5RWZS8XNBZ001V8XA5X42XX8
hint: testing/matrix/run.py::preflight
author: Coder
---
# Emulator package and firmware logic review

**Purpose:** Start the selected emulator with the correct Linux build, game and authorized firmware. Report missing inputs before play instead of mistaking a failed setup for a graphics failure.

The checks approve the proposed logic, not the implementation.

- [x] During [preflight], [check the package][inputs] against the exact build and digest for the guest CPU. Keep unsupported packages blocked without substituting a different emulator.
- [x] [Check the game and firmware][inputs] under the private WebDAV tree. Require the Vita title metadata and separate font package. Do not export private file identities.
- [x] In [run_case], use the verified cached emulator to [install firmware][setup] in isolated guest storage. Reject changed inputs. Verify the installed system files and fonts before streaming.
- [x] [Launch the game][setup] with the requested renderer. Use the Vita title ID rather than a detached executable. Clean up only disposable setup files when safe.
- [x] Keep [launch results][run_case] separate from gameplay. Require a clean-start Rice comparison and actual play in Mupen64Plus, DeSmuME, Citra, RPCS3 and Vita3K.

[preflight]: ../../../../testing/matrix/run.py#L230
[inputs]: ../../../../testing/matrix/run.py#L179
[setup]: ../../../../testing/matrix/run.py#L678
[run_case]: ../../../../testing/matrix/run.py#L714
