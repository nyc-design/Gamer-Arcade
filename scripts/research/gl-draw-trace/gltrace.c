// Trace-only preload: records which textures a program draws into which framebuffers.
// It answers one question: can the game's picture be recognised from OpenGL calls alone, without knowing the emulator?
// For frames 120, 121 and 300 it writes one line per distinct (target framebuffer, program, first texture) to /tmp/gltrace.<pid>.log.
#define _GNU_SOURCE
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

#define MAX_TEXTURES 65536
#define MAX_GROUPS 256

struct texture_record {
    int width, height;          // size of level 0
    int upload_frame, uploads;  // last frame with a pixel upload, and how many uploads so far
    int upload_width, upload_height;
    int render_frame;           // last frame in which it was drawn into as a framebuffer attachment
};
static struct texture_record textures[MAX_TEXTURES];

struct draw_group {
    int framebuffer, attachment, program, texture[4], viewport[4], scissor[4], scissor_on, blend_on;
    unsigned mode;
    int first_count, draws, is_blit, blit[8], read_framebuffer, read_attachment;
};
static struct draw_group groups[MAX_GROUPS];
static int group_count, frame;
static FILE *log_file;

static void *real_dlsym(void *handle, const char *name) {
    static void *(*original)(void *, const char *);
    const char *versions[] = {"GLIBC_2.34", "GLIBC_2.17", "GLIBC_2.2.5"};
    for (int index = 0; !original && index < 3; index++) original = dlvsym(RTLD_NEXT, "dlsym", versions[index]);
    return original(handle, name);
}

// The real OpenGL function `name`, taken from the system's dispatch library so that it works whichever way the program loaded OpenGL.
static void *gl(const char *name) {
    static void *library;
    if (!library) library = dlopen("libGL.so.1", RTLD_LAZY);
    return library ? real_dlsym(library, name) : NULL;
}
#define REAL(type, name) static __typeof__(type) real; if (!real) real = (__typeof__(type))gl(name)

static int tracing(void) { return frame == 120 || frame == 121 || frame == 300; }

static void get(unsigned name, int *out) {
    REAL(void (*)(unsigned, int *), "glGetIntegerv");
    real(name, out);
}

// Reads the size of the texture bound to GL_TEXTURE_2D on the active unit into its record.
static void measure_bound(int id) {
    static void (*level)(unsigned, int, unsigned, int *);
    if (!level) level = gl("glGetTexLevelParameteriv");
    if (id <= 0 || id >= MAX_TEXTURES || !level) return;
    level(0x0DE1, 0, 0x1000, &textures[id].width);
    level(0x0DE1, 0, 0x1001, &textures[id].height);
}

static int attachment_of(unsigned target) {
    static void (*query)(unsigned, unsigned, unsigned, int *);
    if (!query) query = gl("glGetFramebufferAttachmentParameteriv");
    int kind = 0, name = 0;
    query(target, 0x8CE0, 0x8CD0, &kind);
    if (kind != 0x1702) return 0;  // not a texture
    query(target, 0x8CE0, 0x8CD1, &name);
    return name;
}

static void measure_unbound(int id) {
    static void (*bind)(unsigned, unsigned);
    if (!bind) bind = gl("glBindTexture");
    if (id <= 0 || id >= MAX_TEXTURES || textures[id].width) return;
    int previous = 0;
    get(0x8069, &previous);
    bind(0x0DE1, id);
    measure_bound(id);
    bind(0x0DE1, previous);
}

static void record(int is_blit, unsigned mode, int count, const int *blit) {
    static int calls;
    if (calls++ < 3 && getenv("GLTRACE_DEBUG")) fprintf(stderr, "gltrace: draw call %d in frame %d\n", calls, frame);
    int framebuffer = 0;
    get(0x8CA6, &framebuffer);
    int attachment = framebuffer ? attachment_of(0x8CA9) : 0;
    if (attachment > 0 && attachment < MAX_TEXTURES) textures[attachment].render_frame = frame;
    if (!tracing()) return;
    measure_unbound(attachment);
    struct draw_group group = {0};
    group.framebuffer = framebuffer;
    group.attachment = attachment;
    group.mode = mode;
    group.first_count = count;
    group.is_blit = is_blit;
    get(0x8B8D, &group.program);
    get(0x0BA2, group.viewport);
    get(0x0C10, group.scissor);
    static unsigned char (*enabled)(unsigned);
    static void (*active)(unsigned);
    if (!enabled) enabled = gl("glIsEnabled");
    if (!active) active = gl("glActiveTexture");
    group.scissor_on = enabled(0x0C11);
    group.blend_on = enabled(0x0BE2);
    if (is_blit) {
        memcpy(group.blit, blit, sizeof group.blit);
        get(0x8CAA, &group.read_framebuffer);
        group.read_attachment = group.read_framebuffer ? attachment_of(0x8CA8) : 0;
        measure_unbound(group.read_attachment);
    } else {
        int unit = 0;
        get(0x84E0, &unit);
        for (int index = 0; index < 4; index++) {
            active(0x84C0 + index);
            get(0x8069, &group.texture[index]);
            measure_bound(group.texture[index]);
        }
        active(unit);
    }
    for (int index = 0; index < group_count; index++) {
        struct draw_group *seen = &groups[index];
        if (seen->framebuffer == group.framebuffer && seen->program == group.program && seen->is_blit == is_blit &&
            seen->texture[0] == group.texture[0] && seen->read_framebuffer == group.read_framebuffer) {
            seen->draws++;
            return;
        }
    }
    if (group_count < MAX_GROUPS) {
        group.draws = 1;
        groups[group_count++] = group;
    }
}

static void describe(char *out, size_t size, int id) {
    if (id <= 0 || id >= MAX_TEXTURES) { snprintf(out, size, "%d", id); return; }
    struct texture_record *t = &textures[id];
    int used = snprintf(out, size, "%d[%dx%d", id, t->width, t->height);
    if (t->uploads) used += snprintf(out + used, size - used, " uploaded f%d n=%d %dx%d", t->upload_frame, t->uploads, t->upload_width, t->upload_height);
    if (t->render_frame) used += snprintf(out + used, size - used, " rendered f%d", t->render_frame);
    snprintf(out + used, size - used, "]");
}

static void end_frame(const char *kind, unsigned long drawable) {
    if (tracing()) {
        if (!log_file) {
            char path[64];
            snprintf(path, sizeof path, "/tmp/gltrace.%d.log", getpid());
            log_file = fopen(path, "w");
        }
        const unsigned char *(*string)(unsigned) = gl("glGetString");
        fprintf(log_file, "== frame %d, %s swap of %lx, %s\n", frame, kind, drawable, string ? (const char *)string(0x1F02) : "?");
        for (int index = 0; index < group_count && log_file; index++) {
            struct draw_group *g = &groups[index];
            char target[96], a[96], b[96], c[96];
            if (g->framebuffer) describe(target, sizeof target, g->attachment); else snprintf(target, sizeof target, "WINDOW");
            if (g->is_blit) {
                if (g->read_framebuffer) describe(a, sizeof a, g->read_attachment); else snprintf(a, sizeof a, "WINDOW");
                fprintf(log_file, "  blit  fbo %d %s <- fbo %d %s  src %d,%d-%d,%d dst %d,%d-%d,%d x%d\n", g->framebuffer, target, g->read_framebuffer, a,
                        g->blit[0], g->blit[1], g->blit[2], g->blit[3], g->blit[4], g->blit[5], g->blit[6], g->blit[7], g->draws);
            } else {
                describe(a, sizeof a, g->texture[0]); describe(b, sizeof b, g->texture[1]); describe(c, sizeof c, g->texture[2]);
                fprintf(log_file, "  draw  fbo %d %s  prog %d  tex0 %s tex1 %s tex2 %s  viewport %d,%d %dx%d", g->framebuffer, target, g->program, a, b, c,
                        g->viewport[0], g->viewport[1], g->viewport[2], g->viewport[3]);
                if (g->scissor_on) fprintf(log_file, "  scissor %d,%d %dx%d", g->scissor[0], g->scissor[1], g->scissor[2], g->scissor[3]);
                fprintf(log_file, "  mode %u count %d%s  x%d\n", g->mode, g->first_count, g->blend_on ? " blend" : "", g->draws);
            }
        }
        fflush(log_file);
    }
    group_count = 0;
    frame++;
}

static void uploaded(int width, int height) {
    int id = 0;
    get(0x8069, &id);
    if (id <= 0 || id >= MAX_TEXTURES) return;
    textures[id].upload_frame = frame;
    textures[id].uploads++;
    textures[id].upload_width = width;
    textures[id].upload_height = height;
}

void glDrawArrays(unsigned mode, int first, int count) {
    REAL(void (*)(unsigned, int, int), "glDrawArrays");
    record(0, mode, count, NULL);
    real(mode, first, count);
}
void glDrawElements(unsigned mode, int count, unsigned type, const void *indices) {
    REAL(void (*)(unsigned, int, unsigned, const void *), "glDrawElements");
    record(0, mode, count, NULL);
    real(mode, count, type, indices);
}
void glDrawElementsBaseVertex(unsigned mode, int count, unsigned type, const void *indices, int base) {
    REAL(void (*)(unsigned, int, unsigned, const void *, int), "glDrawElementsBaseVertex");
    record(0, mode, count, NULL);
    real(mode, count, type, indices, base);
}
void glDrawRangeElements(unsigned mode, unsigned start, unsigned end, int count, unsigned type, const void *indices) {
    REAL(void (*)(unsigned, unsigned, unsigned, int, unsigned, const void *), "glDrawRangeElements");
    record(0, mode, count, NULL);
    real(mode, start, end, count, type, indices);
}
void glDrawRangeElementsBaseVertex(unsigned mode, unsigned start, unsigned end, int count, unsigned type, const void *indices, int base) {
    REAL(void (*)(unsigned, unsigned, unsigned, int, unsigned, const void *, int), "glDrawRangeElementsBaseVertex");
    record(0, mode, count, NULL);
    real(mode, start, end, count, type, indices, base);
}
void glDrawArraysInstanced(unsigned mode, int first, int count, int instances) {
    REAL(void (*)(unsigned, int, int, int), "glDrawArraysInstanced");
    record(0, mode, count, NULL);
    real(mode, first, count, instances);
}
void glDrawElementsInstanced(unsigned mode, int count, unsigned type, const void *indices, int instances) {
    REAL(void (*)(unsigned, int, unsigned, const void *, int), "glDrawElementsInstanced");
    record(0, mode, count, NULL);
    real(mode, count, type, indices, instances);
}
void glBlitFramebuffer(int a, int b, int c, int d, int e, int f, int g, int h, unsigned mask, unsigned filter) {
    REAL(void (*)(int, int, int, int, int, int, int, int, unsigned, unsigned), "glBlitFramebuffer");
    int box[8] = {a, b, c, d, e, f, g, h};
    record(1, 0, 0, box);
    real(a, b, c, d, e, f, g, h, mask, filter);
}
void glTexImage2D(unsigned target, int level, int format, int width, int height, int border, unsigned data_format, unsigned type, const void *data) {
    REAL(void (*)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *), "glTexImage2D");
    real(target, level, format, width, height, border, data_format, type, data);
    if (target == 0x0DE1 && level == 0 && data) uploaded(width, height);
}
void glTexSubImage2D(unsigned target, int level, int x, int y, int width, int height, unsigned format, unsigned type, const void *data) {
    REAL(void (*)(unsigned, int, int, int, int, int, unsigned, unsigned, const void *), "glTexSubImage2D");
    real(target, level, x, y, width, height, format, type, data);
    if (target == 0x0DE1 && level == 0) uploaded(width, height);
}
void glXSwapBuffers(void *display, unsigned long drawable) {
    REAL(void (*)(void *, unsigned long), "glXSwapBuffers");
    end_frame("glx", drawable);
    real(display, drawable);
}
unsigned eglSwapBuffers(void *display, void *surface) {
    static unsigned (*real)(void *, void *);
    if (!real) { void *library = dlopen("libEGL.so.1", RTLD_LAZY); real = real_dlsym(library, "eglSwapBuffers"); }
    end_frame("egl", (unsigned long)surface);
    return real(display, surface);
}

static const struct { const char *name; void *wrapper; } wrappers[] = {
    {"glDrawArrays", glDrawArrays}, {"glDrawElements", glDrawElements}, {"glDrawElementsBaseVertex", glDrawElementsBaseVertex},
    {"glDrawRangeElements", glDrawRangeElements}, {"glDrawRangeElementsBaseVertex", glDrawRangeElementsBaseVertex},
    {"glDrawArraysInstanced", glDrawArraysInstanced}, {"glDrawElementsInstanced", glDrawElementsInstanced},
    {"glBlitFramebuffer", glBlitFramebuffer}, {"glTexImage2D", glTexImage2D}, {"glTexSubImage2D", glTexSubImage2D},
    {"glXSwapBuffers", glXSwapBuffers}, {"eglSwapBuffers", eglSwapBuffers},
};

void *glXGetProcAddress(const unsigned char *name);
void *glXGetProcAddressARB(const unsigned char *name);
void *eglGetProcAddress(const char *name);

static void *wrapped(const char *name, void *original) {
    if (!original || !name) return original;
    // A loader may ask one lookup function for another (melonDS does), so those names are wrapped as well.
    if (!strcmp(name, "glXGetProcAddress")) return glXGetProcAddress;
    if (!strcmp(name, "glXGetProcAddressARB")) return glXGetProcAddressARB;
    if (!strcmp(name, "eglGetProcAddress")) return eglGetProcAddress;
    for (size_t index = 0; index < sizeof wrappers / sizeof wrappers[0]; index++)
        if (!strcmp(name, wrappers[index].name)) {
            if (getenv("GLTRACE_DEBUG")) fprintf(stderr, "gltrace: handing out wrapper for %s\n", name);
            return wrappers[index].wrapper;
        }
    return original;
}

void *glXGetProcAddress(const unsigned char *name) {
    REAL(void *(*)(const unsigned char *), "glXGetProcAddress");
    return wrapped((const char *)name, real(name));
}
void *glXGetProcAddressARB(const unsigned char *name) {
    REAL(void *(*)(const unsigned char *), "glXGetProcAddressARB");
    return wrapped((const char *)name, real(name));
}
void *eglGetProcAddress(const char *name) {
    static void *(*real)(const char *);
    if (!real) { void *library = dlopen("libEGL.so.1", RTLD_LAZY); real = real_dlsym(library, "eglGetProcAddress"); }
    return wrapped(name, real(name));
}
void *dlsym(void *handle, const char *name) {
    void *symbol = real_dlsym(handle, name);
    if (!symbol || handle == RTLD_NEXT) return symbol;
    if (!strcmp(name, "glXGetProcAddress")) return glXGetProcAddress;
    if (!strcmp(name, "glXGetProcAddressARB")) return glXGetProcAddressARB;
    if (!strcmp(name, "eglGetProcAddress")) return eglGetProcAddress;
    return wrapped(name, symbol);
}
