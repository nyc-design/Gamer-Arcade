# Test-only patches

The remaining trace is for testing only. Never include it in the image or a production package.

Apply `virgl-mac-encode-ring-trace.patch` only to a separate copy of the [patched Mac renderer](../omacvm-runtime/README.md). Set `VIRGL_LOG_LEVEL=info` for the session test. Match each `ring-encoded` record to a later `ring-retired` record by context, fence and encoder sequence. Require a nonzero count to rule out a stream that used only the shared queue. Do not use traced runs to measure performance.

The [original feedback retry experiment](../../mac-linux-vm-2026-12.md#32-encode-feedback-read-before-the-host-has-written-it) is historical. Guest Mesa `0005` returns a completion fence instead of polling for missing data. Do not restore the retry.
