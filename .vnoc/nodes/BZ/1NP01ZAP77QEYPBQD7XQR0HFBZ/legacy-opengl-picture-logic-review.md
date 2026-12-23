---
node: 1NP01ZAP77QEYPBQD7XQR0HFBZ
hint: testing/opengl-shader/legacy.py
author: Coder
---
# Legacy OpenGL picture logic review

**Purpose:** Apply the player's preset to a changing picture drawn with older OpenGL commands. Keep overlays and borders unchanged. The shared hook must work without knowing the application, console, screen coordinates or package. No image change is proposed.

Checks approve the logic, not the implementation. The independent test is the review entry point because V-NOC does not index the Rust hook.

- [ ] Use [touched_bound] to count uploads to the default 2D texture separately for each compatibility context. Require updates in distinct frames, just as for named textures.
- [ ] Route linked and [dynamically resolved draws] through [glBegin] and [glEnd] together. Leave existing application display lists, blended overlays, offscreen draws and unsupported contexts alone.
- [ ] When [the probe] needs the draw again, record the primitive in a temporary OpenGL display list. A display list lets the driver replay the original vertices without a CPU copy. Otherwise use the last valid measurement without recording the draw.
- [ ] Run [the picture selection] and [the preset] on the source texture before the application draws the picture into the window. Use the existing measurements to split pictures and determine their orientation. If recording, measurement or shading fails, draw the original picture once.
- [ ] After the primitive ends, [restore the texture binding] and release any temporary list before another draw can reuse the texture. Let [the swap] report the preset status through the existing control socket.
- [ ] Require the [independent pixel check] to show a tinted top, an unchanged bottom, a clean border and an untouched overlay. Then verify both moving game screens with tint, off, scanlines and restored tint in one live window.

Without the change, the independent test on Windows at `18c6761` read `(55, 180, 180)` from both halves. The top should have been `(155, 90, 90)`. A live process or a successful socket connection is not a passing result.

[touched_bound]: ../../../../opengl-shader/src/lib.rs#L2347
[dynamically resolved draws]: ../../../../opengl-shader/src/lib.rs#L3003
[glBegin]: ../../../../opengl-shader/src/lib.rs#L2235
[glEnd]: ../../../../opengl-shader/src/lib.rs#L2253
[the probe]: ../../../../opengl-shader/src/lib.rs#L1263
[the picture selection]: ../../../../opengl-shader/src/lib.rs#L1040
[the preset]: ../../../../opengl-shader/src/lib.rs#L1663
[restore the texture binding]: ../../../../opengl-shader/src/lib.rs#L1210
[the swap]: ../../../../opengl-shader/src/lib.rs#L2133
[independent pixel check]: ../../../../testing/opengl-shader/legacy.py#L62
