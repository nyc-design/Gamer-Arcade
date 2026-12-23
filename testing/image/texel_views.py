"""Draw a fixed-size point using two formats of a reallocated OpenGL buffer."""

import ctypes as c
import sys

EGL_NONE, EGL_OPENGL_API, EGL_PLATFORM_DEVICE_EXT = 0x3038, 0x30A2, 0x313F
EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT = 0x3033, 1, 0x3040, 8
EGL_RED_SIZE, EGL_GREEN_SIZE, EGL_BLUE_SIZE, EGL_ALPHA_SIZE = 0x3024, 0x3023, 0x3022, 0x3021
EGL_WIDTH, EGL_HEIGHT = 0x3057, 0x3056
EGL_MAJOR, EGL_MINOR, EGL_PROFILE, EGL_COMPATIBILITY = 0x3098, 0x30FB, 0x30FD, 2
GL_RENDERER, GL_VERSION = 0x1F01, 0x1F02
GL_VERTEX_SHADER, GL_FRAGMENT_SHADER, GL_LINK_STATUS = 0x8B31, 0x8B30, 0x8B82
GL_TEXTURE_BUFFER, GL_TEXTURE_2D, GL_TEXTURE0 = 0x8C2A, 0x0DE1, 0x84C0
GL_ALPHA8, GL_ALPHA, GL_RGBA, GL_UNSIGNED_BYTE = 0x803C, 0x1906, 0x1908, 0x1401
GL_RGB32UI, GL_R32UI, GL_WRITE_ONLY = 0x8D71, 0x8236, 0x88B9
GL_BUFFER_UPDATE_BARRIER_BIT, GL_DYNAMIC_DRAW = 0x200, 0x88E8
GL_POINTS, GL_COLOR_BUFFER_BIT = 0, 0x4000


# IMPLEMENTED: open_display
def open_display(egl, device, width=5, height=5):
    """Return a current OpenGL display from egl with a pbuffer of width by height pixels.

    Use device for a headless EGL device instead of the session display.
    """
    # Use the default display for a desktop session or require one EGL device on an isolated host.
    pointer = c.c_void_p
    egl.eglGetDisplay.restype = egl.eglGetProcAddress.restype = pointer
    egl.eglGetPlatformDisplay.restype = pointer
    egl.eglGetPlatformDisplay.argtypes = [c.c_uint, pointer, pointer]
    if device:
        query = egl.eglGetProcAddress(b'eglQueryDevicesEXT')
        devices, count = (pointer * 2)(), c.c_int()
        if not query or not c.CFUNCTYPE(c.c_uint, c.c_int, pointer, pointer)(query)(2, devices, c.byref(count)) or count.value != 1:
            raise RuntimeError('Expected one isolated EGL device')
        display = pointer(egl.eglGetPlatformDisplay(EGL_PLATFORM_DEVICE_EXT, devices[0], None))
    else:
        display = pointer(egl.eglGetDisplay(None))
    if not display or not egl.eglInitialize(display, None, None) or not egl.eglBindAPI(EGL_OPENGL_API):
        raise RuntimeError('Cannot initialize OpenGL through EGL')

    # Request an RGBA pbuffer and an OpenGL compatibility context for fixed point size and alpha textures.
    attributes = (c.c_int * 13)(EGL_SURFACE_TYPE, EGL_PBUFFER_BIT, EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT,
                                EGL_RED_SIZE, 8, EGL_GREEN_SIZE, 8, EGL_BLUE_SIZE, 8, EGL_ALPHA_SIZE, 8, EGL_NONE)
    config, count = pointer(), c.c_int()
    if not egl.eglChooseConfig(display, attributes, c.byref(config), 1, c.byref(count)) or not count.value:
        raise RuntimeError('No RGBA pbuffer configuration')
    egl.eglCreateContext.restype = egl.eglCreatePbufferSurface.restype = pointer
    size = (c.c_int * 5)(EGL_WIDTH, width, EGL_HEIGHT, height, EGL_NONE)
    surface = pointer(egl.eglCreatePbufferSurface(display, config, size))
    profile = (c.c_int * 7)(EGL_MAJOR, 4, EGL_MINOR, 3, EGL_PROFILE, EGL_COMPATIBILITY, EGL_NONE)
    context = pointer(egl.eglCreateContext(display, config, None, profile))
    if not surface or not context or not egl.eglMakeCurrent(display, surface, surface, context):
        raise RuntimeError('No current OpenGL 4.3 compatibility context')
    return display


# IMPLEMENTED: draw
def draw(gl):
    """Verify pixels and storage writes using the current context from gl."""
    # Draw one point without a shader point size and use the alpha texture to control the output alpha.
    program = gl.glCreateProgram()
    for stage, source in [(GL_VERTEX_SHADER, b'''#version 430 compatibility
        void main() { gl_Position = vec4(0, 0, 0, 1); }'''), (GL_FRAGMENT_SHADER, b'''#version 430 compatibility
        layout(binding=0) uniform usamplerBuffer colors;
        layout(binding=1) uniform sampler2D opacity;
        layout(binding=0, r32ui) writeonly uniform uimageBuffer result;
        out vec4 color;
        void main() {
            uvec3 rgb = texelFetch(colors, 0).rgb;
            color = vec4(vec3(rgb) / 255.0, texelFetch(opacity, ivec2(0), 0).a);
            if (ivec2(gl_FragCoord.xy) == ivec2(2)) imageStore(result, 3, uvec4(rgb.r + rgb.g));
        }''')]:
        shader = gl.glCreateShader(stage)
        gl.glShaderSource(shader, 1, c.byref(c.c_char_p(source)), None)
        gl.glCompileShader(shader)
        gl.glAttachShader(program, shader)
        gl.glDeleteShader(shader)
    gl.glLinkProgram(program)
    linked = c.c_int()
    gl.glGetProgramiv(program, GL_LINK_STATUS, c.byref(linked))
    if not linked.value:
        log = c.create_string_buffer(1024)
        gl.glGetProgramInfoLog(program, len(log), None, log)
        raise RuntimeError(log.value.decode())
    gl.glUseProgram(program)
    gl.glPointSize(c.c_float(3))
    gl.glViewport(0, 0, 5, 5)
    textures = (c.c_uint * 3)()
    gl.glGenTextures(3, textures)
    gl.glActiveTexture(GL_TEXTURE0 + 1)
    gl.glBindTexture(GL_TEXTURE_2D, textures[2])
    gl.glTexImage2D(GL_TEXTURE_2D, 0, GL_ALPHA8, 1, 1, 0, GL_ALPHA, GL_UNSIGNED_BYTE, c.byref(c.c_ubyte(127)))
    gl.glActiveTexture(GL_TEXTURE0)

    # Sample RGB32UI and write R32UI through different views of the same buffer before and after replacing its storage.
    buffer = c.c_uint()
    gl.glGenBuffers(1, c.byref(buffer))
    gl.glBindBuffer(GL_TEXTURE_BUFFER, buffer)
    for index, red in enumerate((37, 173)):
        values = (c.c_uint * (6 + index * 6))(red, 53, 211)
        gl.glBufferData(GL_TEXTURE_BUFFER, c.c_ssize_t(c.sizeof(values)), values, GL_DYNAMIC_DRAW)
        if not index:
            gl.glBindTexture(GL_TEXTURE_BUFFER, textures[1])
            gl.glTexBuffer(GL_TEXTURE_BUFFER, GL_R32UI, buffer)
            gl.glBindImageTexture(0, textures[1], 0, 0, 0, GL_WRITE_ONLY, GL_R32UI)
            gl.glBindTexture(GL_TEXTURE_BUFFER, textures[0])
            gl.glTexBuffer(GL_TEXTURE_BUFFER, GL_RGB32UI, buffer)
        gl.glClear(GL_COLOR_BUFFER_BIT)
        gl.glDrawArrays(GL_POINTS, 0, 1)
        gl.glMemoryBarrier(GL_BUFFER_UPDATE_BARRIER_BIT)

        # Check the complete point footprint and read the shader write back through the buffer API.
        pixels = (c.c_ubyte * 100)()
        gl.glReadPixels(0, 0, 5, 5, GL_RGBA, GL_UNSIGNED_BYTE, pixels)
        gl.glGetBufferSubData(GL_TEXTURE_BUFFER, c.c_ssize_t(0), c.c_ssize_t(16), values)
        error = gl.glGetError()
        if error or values[3] != red + 53:
            raise RuntimeError(f'GL error {error:#x}, storage result {values[3]} instead of {red + 53}')
        for offset in range(25):
            expected = [red, 53, 211, 127] if 0 < offset % 5 < 4 and 0 < offset // 5 < 4 else [0] * 4
            actual = pixels[offset * 4:offset * 4 + 4]
            if actual != expected:
                raise RuntimeError(f'Pixel {offset}: {actual} instead of {expected}')
    gl.glDeleteTextures(3, textures)
    gl.glDeleteBuffers(1, c.byref(buffer))
    gl.glDeleteProgram(program)


if __name__ == '__main__':
    egl = c.CDLL('libEGL.so.1')
    gl = c.CDLL('libGL.so.1')
    display = open_display(egl, '--device' in sys.argv)
    try:
        gl.glGetString.restype = c.c_char_p
        renderer = gl.glGetString(GL_RENDERER).decode()
        print('renderer=' + renderer, 'version=' + gl.glGetString(GL_VERSION).decode(), flush=True)
        draw(gl)
        print('texel-views=pass renderer=' + renderer)
    finally:
        egl.eglMakeCurrent(display, None, None, None)
        egl.eglTerminate(display)
