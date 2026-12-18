"""Check one OpenGL occlusion query across many render passes and across reuse."""

import ctypes as c
import sys

from texel_views import GL_POINTS, GL_RENDERER, open_display

GL_SAMPLES_PASSED, GL_QUERY_RESULT = 0x8914, 0x8866
GL_TIMESTAMP = 0x8E28

if __name__ == '__main__':
    egl = c.CDLL('libEGL.so.1')
    gl = c.CDLL('libGL.so.1')
    display = open_display(egl, '--device' in sys.argv)
    try:
        gl.glGetString.restype = c.c_char_p
        print('renderer=' + gl.glGetString(GL_RENDERER).decode(), flush=True)
        occlusion, timestamp = c.c_uint(), c.c_uint()
        gl.glGenQueries(1, c.byref(occlusion))
        gl.glGenQueries(1, c.byref(timestamp))
        result = c.c_uint64()
        previous = 0
        for passes in (15, 16, 17, 31, 32, 33, 513, 1):
            gl.glBeginQuery(GL_SAMPLES_PASSED, occlusion)
            for _ in range(passes):
                # Each flush ends a render pass while the same query remains active.
                gl.glBegin(GL_POINTS)
                gl.glVertex2i(0, 0)
                gl.glEnd()
                gl.glFlush()
            gl.glEndQuery(GL_SAMPLES_PASSED)
            gl.glGetQueryObjectui64v(occlusion, GL_QUERY_RESULT, c.byref(result))
            if result.value != passes:
                raise RuntimeError(f'{passes} passes returned {result.value} samples')
            gl.glQueryCounter(timestamp, GL_TIMESTAMP)
            gl.glGetQueryObjectui64v(timestamp, GL_QUERY_RESULT, c.byref(result))
            error = gl.glGetError()
            if error or result.value < previous:
                raise RuntimeError(f'OpenGL error {error:#x}, timestamps {previous}, {result.value}')
            previous = result.value
            print(f'{passes} samples passed', flush=True)
        gl.glDeleteQueries(1, c.byref(timestamp))
        gl.glDeleteQueries(1, c.byref(occlusion))
    finally:
        egl.eglMakeCurrent(display, None, None, None)
        egl.eglTerminate(display)
