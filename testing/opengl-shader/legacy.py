"""Run with the OpenGL hook preloaded and GAMER_SHADER_PRESET set to top-half.slangp.

Use EGL_PLATFORM=surfaceless in a guest without a desktop. No application or game files are needed.
"""

import ctypes as c
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'image'))
from texel_views import (GL_COLOR_BUFFER_BIT, GL_RENDERER, GL_RGBA, GL_TEXTURE_2D,
                         GL_UNSIGNED_BYTE, open_display)

EGL_DRAW = 0x3059
GL_QUADS, GL_BLEND = 7, 0x0BE2
GL_TEXTURE_MIN_FILTER, GL_TEXTURE_MAG_FILTER, GL_NEAREST = 0x2801, 0x2800, 0x2600
GL_TEXTURE_BINDING_2D = 0x8069

if __name__ == '__main__':
    # Resolve draws through the process so that LD_PRELOAD can intercept both GL and EGL calls.
    egl = c.CDLL('libEGL.so.1', mode=c.RTLD_GLOBAL)
    library = c.CDLL('libGL.so.1', mode=c.RTLD_GLOBAL)
    gl = c.CDLL(None)
    display = open_display(egl, False, 480, 320)
    try:
        egl.eglGetCurrentSurface.restype = c.c_void_p
        surface = c.c_void_p(egl.eglGetCurrentSurface(EGL_DRAW))
        gl.glGetString.restype = c.c_char_p
        print('renderer=' + gl.glGetString(GL_RENDERER).decode())
        gl.glViewport(0, 0, 480, 320)
        gl.glEnable(GL_TEXTURE_2D)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST)
        gl.glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST)
        for frame in range(16):
            gl.glClear(GL_COLOR_BUFFER_BIT)
            # Both draws reuse the unnamed texture. The blended overlay must not inherit the picture's tint.
            for overlay in (False, True):
                if overlay:
                    gl.glEnable(GL_BLEND)
                colour = (20, 220, 40, 255) if overlay else (40 + frame, 180, 180, 255)
                gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, 160, 96, 0, GL_RGBA, GL_UNSIGNED_BYTE, bytes(colour) * (160 * 96))
                gl.glBegin(GL_QUADS)
                for column, row in [(0, 0), (0, 1), (1, 1), (1, 0)]:
                    gl.glTexCoord2i(column, row)
                    left = -0.8
                    width = 0.4 if overlay else 1.6
                    gl.glVertex2f(c.c_float(left + width * column), c.c_float(0.75 - 1.5 * row))
                gl.glEnd()
                binding = c.c_int()
                gl.glGetIntegerv(GL_TEXTURE_BINDING_2D, c.byref(binding))
                if binding.value:
                    raise RuntimeError('The draw did not restore the default texture')
                gl.glDisable(GL_BLEND)
            pixels = []
            for column, row in [(15, 220), (80, 220), (240, 220), (240, 100)]:
                pixel = (c.c_ubyte * 4)()
                gl.glReadPixels(column, row, 1, 1, GL_RGBA, GL_UNSIGNED_BYTE, pixel)
                pixels.append(tuple(pixel[:3]))
            error = gl.glGetError()
            if error or not gl.eglSwapBuffers(display, surface):
                raise RuntimeError(f'OpenGL error {error:#x} or failed swap at frame {frame}')
        expected = [(0, 0, 0), (20, 220, 40), (155, 90, 90), (55, 180, 180)]
        for actual, wanted in zip(pixels, expected):
            if any(abs(value - target) > 1 for value, target in zip(actual, wanted)):
                raise RuntimeError(f'Expected border, overlay, tinted top and plain bottom {expected}, got {pixels}')
        print('Legacy picture and overlay passed')
    finally:
        egl.eglMakeCurrent(display, None, None, None)
        egl.eglTerminate(display)
