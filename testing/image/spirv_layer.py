"""Check OpenGL SPIR-V fragment Layer reads on a two-layer framebuffer."""

import ctypes as c
from pathlib import Path
import subprocess
import tempfile

from texel_views import (GL_FRAGMENT_SHADER, GL_LINK_STATUS, GL_RENDERER, GL_RGBA,
                         GL_UNSIGNED_BYTE, GL_VERTEX_SHADER, open_display)

GL_SHADER_BINARY_FORMAT_SPIR_V, GL_COMPILE_STATUS = 0x9551, 0x8B81
GL_TEXTURE_2D_ARRAY, GL_RGBA8 = 0x8C1A, 0x8058
GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, GL_FRAMEBUFFER_COMPLETE = 0x8D40, 0x8CE0, 0x8CD5
GL_TRIANGLES = 4

STAGES = [
    ('vert', GL_VERTEX_SHADER, '''#version 460
        #extension GL_ARB_shader_viewport_layer_array : require
        void main() {
            vec2 corners[3] = vec2[3](vec2(-1, -1), vec2(3, -1), vec2(-1, 3));
            gl_Position = vec4(corners[gl_VertexID], 0, 1);
            gl_Layer = gl_InstanceID;
        }'''),
    ('frag', GL_FRAGMENT_SHADER, '''#version 460
        layout(location = 0) out vec4 color;
        void main() {
            color = gl_Layer == 0 ? vec4(1, 0, 0, 1) : vec4(0, 1, 0, 1);
        }'''),
]

if __name__ == '__main__':
    egl = c.CDLL('libEGL.so.1')
    gl = c.CDLL('libGL.so.1')
    display = open_display(egl, False)
    try:
        gl.glGetString.restype = c.c_char_p
        print('renderer=' + gl.glGetString(GL_RENDERER).decode(), flush=True)
        program = gl.glCreateProgram()
        status = c.c_int()
        log = c.create_string_buffer(2048)

        # GLSL alone uses a varying instead of the fragment Layer system value.
        with tempfile.TemporaryDirectory() as directory:
            binary = Path(directory, 'shader.spv')
            for name, stage, source in STAGES:
                subprocess.run(['glslangValidator', '-G', '--stdin', '-S', name, '-o', binary],
                               input=source, text=True, check=True)
                subprocess.run(['spirv-val', '--target-env', 'opengl4.5', binary], check=True)
                code = binary.read_bytes()
                shader = c.c_uint(gl.glCreateShader(stage))
                gl.glShaderBinary(1, c.byref(shader), GL_SHADER_BINARY_FORMAT_SPIR_V, code, len(code))
                gl.glSpecializeShader(shader, b'main', 0, None, None)
                gl.glGetShaderiv(shader, GL_COMPILE_STATUS, c.byref(status))
                if not status.value:
                    gl.glGetShaderInfoLog(shader, len(log), None, log)
                    raise RuntimeError(f'{name} specialization failed: {log.value!r}, GL error {gl.glGetError():#x}')
                gl.glAttachShader(program, shader)
                gl.glDeleteShader(shader)
        gl.glLinkProgram(program)
        gl.glGetProgramiv(program, GL_LINK_STATUS, c.byref(status))
        if not status.value:
            gl.glGetProgramInfoLog(program, len(log), None, log)
            raise RuntimeError(f'Link failed: {log.value!r}')
        gl.glUseProgram(program)

        # One instance covers each layer. A constant layer ID cannot produce both colors.
        texture, framebuffer = c.c_uint(), c.c_uint()
        gl.glGenTextures(1, c.byref(texture))
        gl.glBindTexture(GL_TEXTURE_2D_ARRAY, texture)
        gl.glTexStorage3D(GL_TEXTURE_2D_ARRAY, 1, GL_RGBA8, 1, 1, 2)
        gl.glGenFramebuffers(1, c.byref(framebuffer))
        gl.glBindFramebuffer(GL_FRAMEBUFFER, framebuffer)
        gl.glFramebufferTexture(GL_FRAMEBUFFER, GL_COLOR_ATTACHMENT0, texture, 0)
        if gl.glCheckFramebufferStatus(GL_FRAMEBUFFER) != GL_FRAMEBUFFER_COMPLETE:
            raise RuntimeError('Incomplete layered framebuffer')
        gl.glViewport(0, 0, 1, 1)
        gl.glDrawArraysInstanced(GL_TRIANGLES, 0, 3, 2)
        pixels = (c.c_ubyte * 8)()
        gl.glGetTexImage(GL_TEXTURE_2D_ARRAY, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels)
        error = gl.glGetError()
        if error or pixels[:] != [255, 0, 0, 255, 0, 255, 0, 255]:
            raise RuntimeError(f'Expected red then green, got {pixels[:]}, GL error {error:#x}')
        gl.glDeleteFramebuffers(1, c.byref(framebuffer))
        gl.glDeleteTextures(1, c.byref(texture))
        gl.glDeleteProgram(program)
        print('spirv-layer=pass')
    finally:
        egl.eglMakeCurrent(display, None, None, None)
        egl.eglTerminate(display)
