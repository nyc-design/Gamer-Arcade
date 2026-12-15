// Diagnostic preload: logs OpenGL buffer swaps and paints a magenta square before each swap.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>
#include <unistd.h>

typedef void (*generic_function)(void);
static FILE *log_file;
static int glx_swaps, egl_swaps;

static void (*real_glx_swap)(void *, unsigned long);
static unsigned (*real_egl_swap)(void *, void *);

// The C library's own dlsym. This file defines dlsym, so the original is looked up by symbol version.
static void *real_dlsym(void *handle, const char *name) {
    static void *(*original)(void *, const char *);
    const char *versions[] = {"GLIBC_2.34", "GLIBC_2.17", "GLIBC_2.2.5"};
    for (int index = 0; !original && index < 3; index++) original = dlvsym(RTLD_NEXT, "dlsym", versions[index]);
    return original(handle, name);
}

static void *gl_symbol(const char *name) {
    void *symbol = real_dlsym(RTLD_DEFAULT, name);
    if (!symbol) {
        void *library = dlopen("libGL.so.1", RTLD_LAZY | RTLD_GLOBAL);
        if (library) symbol = real_dlsym(library, name);
    }
    if (!symbol) {
        void *library = dlopen("libGLESv2.so.2", RTLD_LAZY | RTLD_GLOBAL);
        if (library) symbol = real_dlsym(library, name);
    }
    return symbol;
}

static void paint(const char *kind, void *drawable, int count) {
    void (*get_integers)(unsigned, int *) = gl_symbol("glGetIntegerv");
    const unsigned char *(*get_string)(unsigned) = gl_symbol("glGetString");
    void (*bind_framebuffer)(unsigned, unsigned) = gl_symbol("glBindFramebuffer");
    void (*enable)(unsigned) = gl_symbol("glEnable");
    void (*disable)(unsigned) = gl_symbol("glDisable");
    void (*scissor)(int, int, int, int) = gl_symbol("glScissor");
    void (*clear_color)(float, float, float, float) = gl_symbol("glClearColor");
    void (*clear)(unsigned) = gl_symbol("glClear");
    if (!get_integers || !clear) return;
    int viewport[4] = {0}, draw_framebuffer = -1, read_framebuffer = -1;
    get_integers(0x0BA2, viewport);
    get_integers(0x8CA6, &draw_framebuffer);
    get_integers(0x8CAA, &read_framebuffer);
    if (!log_file) {
        char path[64];
        snprintf(path, sizeof path, "/tmp/swapprobe.%d.log", getpid());
        log_file = fopen(path, "w");
    }
    if (log_file && count < 5) {
        fprintf(log_file, "%s swap %d drawable=%p viewport=%dx%d draw_fbo=%d read_fbo=%d version='%s' renderer='%s'\n",
                kind, count, drawable, viewport[2], viewport[3], draw_framebuffer, read_framebuffer,
                get_string ? (const char *)get_string(0x1F02) : "?", get_string ? (const char *)get_string(0x1F01) : "?");
        fflush(log_file);
    }
    if (bind_framebuffer) bind_framebuffer(0x8CA9, 0);
    enable(0x0C11);
    scissor(20, 20, 120, 120);
    clear_color(1.0f, 0.0f, 1.0f, 1.0f);
    clear(0x4000);
    disable(0x0C11);
    if (bind_framebuffer) bind_framebuffer(0x8CA9, (unsigned)draw_framebuffer);
}

void glXSwapBuffers(void *display, unsigned long drawable) {
    if (!real_glx_swap) real_glx_swap = real_dlsym(RTLD_NEXT, "glXSwapBuffers");
    paint("glx", (void *)drawable, glx_swaps++);
    real_glx_swap(display, drawable);
}

unsigned eglSwapBuffers(void *display, void *surface) {
    if (!real_egl_swap) real_egl_swap = real_dlsym(RTLD_NEXT, "eglSwapBuffers");
    paint("egl", surface, egl_swaps++);
    return real_egl_swap(display, surface);
}

static generic_function wrap(const char *name, generic_function original) {
    if (!strcmp(name, "glXSwapBuffers")) return (generic_function)glXSwapBuffers;
    if (!strcmp(name, "eglSwapBuffers")) return (generic_function)eglSwapBuffers;
    return original;
}

generic_function glXGetProcAddress(const unsigned char *name) {
    static generic_function (*real)(const unsigned char *);
    if (!real) real = real_dlsym(RTLD_NEXT, "glXGetProcAddress");
    return wrap((const char *)name, real(name));
}

generic_function glXGetProcAddressARB(const unsigned char *name) {
    static generic_function (*real)(const unsigned char *);
    if (!real) real = real_dlsym(RTLD_NEXT, "glXGetProcAddressARB");
    return wrap((const char *)name, real(name));
}

generic_function eglGetProcAddress(const char *name) {
    static generic_function (*real)(const char *);
    if (!real) real = real_dlsym(RTLD_NEXT, "eglGetProcAddress");
    return wrap(name, real(name));
}

// Programs that load OpenGL with dlopen and dlsym (melonDS does) never reach the exported wrappers above.
void *dlsym(void *handle, const char *name) {
    void *symbol = real_dlsym(handle, name);
    if (!symbol || !name || handle == RTLD_NEXT) return symbol;
    if (!strcmp(name, "glXSwapBuffers")) { real_glx_swap = symbol; return glXSwapBuffers; }
    if (!strcmp(name, "eglSwapBuffers")) { real_egl_swap = symbol; return eglSwapBuffers; }
    if (!strcmp(name, "glXGetProcAddress")) return glXGetProcAddress;
    if (!strcmp(name, "glXGetProcAddressARB")) return glXGetProcAddressARB;
    if (!strcmp(name, "eglGetProcAddress")) return eglGetProcAddress;
    return symbol;
}
