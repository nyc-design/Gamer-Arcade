"""Exercise a moving Vulkan window, streamed A presses and checkpoint restoration in a disposable session."""

import ctypes
import os
import time
from pathlib import Path

# Only the checkpoint may survive a session. A reused home would invalidate the reload.
phase = os.environ['GAMER_TRIAL']
marker = Path.home() / '.played'
marker.touch(exist_ok=False)
checkpoint = Path('/var/lib/gamer/checkpoint' if os.environ.get('GAMER_MANAGED_TEST') else '/run/saves/checkpoint')
if phase == 'save':
    if checkpoint.exists():
        raise SystemExit('Unexpected existing save')
    score = 0
else:
    score = int(checkpoint.read_text())
    if not 0 < score <= 8:
        raise SystemExit('Invalid saved progress')
initial = score

# The adapter exposes only the T4 Vulkan driver. Do not let SDL select another renderer.
sdl = ctypes.CDLL('libSDL3.so.0')
sdl.SDL_CreateWindow.restype = sdl.SDL_CreateRenderer.restype = ctypes.c_void_p
sdl.SDL_GetError.restype = sdl.SDL_GetRendererName.restype = ctypes.c_char_p
sdl.SDL_Init.restype = sdl.SDL_PollEvent.restype = ctypes.c_bool
if not sdl.SDL_Init(0x20):
    raise SystemExit('SDL video unavailable')
window = ctypes.c_void_p(sdl.SDL_CreateWindow(b'Checkpoint', 640, 360, ctypes.c_uint64(0x10000000)))
renderer = ctypes.c_void_p(sdl.SDL_CreateRenderer(window, b'vulkan'))
if not renderer or sdl.SDL_GetRendererName(renderer) != b'vulkan':
    error = sdl.SDL_GetError().decode(errors='replace')
    print('trial Vulkan error=' + ''.join(char for char in error if char.isalnum() or char in ' ._-'))
    raise SystemExit('No accelerated renderer')
if 'libGLX_nvidia.so' not in Path('/proc/self/maps').read_text():
    raise SystemExit('Unexpected renderer')
print('trial renderer=vulkan', flush=True)

# SDL3's 128-byte event stores the keyboard symbol after the scancode, at byte 28.
event = ctypes.create_string_buffer(128)
rectangle = ctypes.c_float * 4
start = time.monotonic()
while time.monotonic() - start < 40:
    while sdl.SDL_PollEvent(event):
        if ctypes.c_uint32.from_buffer(event).value == 0x300 and ctypes.c_uint32.from_buffer(event, 28).value == ord('a'):
            score += 1
            checkpoint.write_text(str(score))
    sdl.SDL_SetRenderDrawColor(renderer, 15, 26, 52, 255)
    sdl.SDL_RenderClear(renderer)
    sdl.SDL_SetRenderDrawColor(renderer, 45, 154, 185, 255)
    for platform in range(9):
        sdl.SDL_RenderFillRect(renderer, rectangle(15 + platform * 70, 300 - platform * 24, 50, 12))
    position = score % 9
    bounce = abs(int((time.monotonic() - start) * 100) % 80 - 40)
    sdl.SDL_SetRenderDrawColor(renderer, 255, 194, 70, 255)
    sdl.SDL_RenderFillRect(renderer, rectangle(25 + position * 70, 270 - position * 24 - bounce, 30, 30))
    sdl.SDL_RenderPresent(renderer)
    if score > initial and not marker.stat().st_size:
        marker.write_text(f'{initial} {score}')
        print(f'trial initial={initial} score={score}', flush=True)
    time.sleep(1 / 60)
