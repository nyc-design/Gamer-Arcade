// Trace-only Linux Vulkan layer. See docs/research/vulkan-game-picture.md.
#define _GNU_SOURCE
#include <stdarg.h>
#include <stddef.h>
struct observation { char *data; size_t length, capacity; };
#include "../../../vulkan-picture/layer.h"

// Bound the diagnostic output even if an application submits repeatedly without presenting.
static void append(struct observation *text, const char *format, ...) __attribute__((format(printf, 2, 3)));
static void append(struct observation *text, const char *format, ...) {
    if (text->length >= 65536) return;
    va_list args;
    va_start(args, format);
    va_list copy;
    va_copy(copy, args);
    int length = vsnprintf(NULL, 0, format, copy);
    va_end(copy);
    if (length > 0) {
        size_t needed = text->length + length + 1;
        if (needed > text->capacity) {
            char *data = realloc(text->data, needed * 2);
            if (!data) { va_end(args); return; }
            text->data = data;
            text->capacity = needed * 2;
        }
        vsnprintf(text->data + text->length, length + 1, format, args);
        text->length += length;
    }
    va_end(args);
}
static void swapchains_changed(void) {}
static void discard(struct observation *events) {
    free(events->data);
    *events = (struct observation){0};
}
static void record_area(struct observation *events, const char *kind, VkRect2D area) {
    append(events, "  %s area=%d,%d %ux%u\n", kind, area.offset.x, area.offset.y, area.extent.width, area.extent.height);
}
static void viewport(struct observation *events, unsigned index, VkViewport value) {
    append(events, "    viewport[%u]=%g,%g %gx%g\n", index, value.x, value.y, value.width, value.height);
}
static void scissor(struct observation *events, unsigned index, VkRect2D value) {
    append(events, "    scissor[%u]=%d,%d %ux%u\n", index, value.offset.x, value.offset.y, value.extent.width, value.extent.height);
}
static void record_draw(struct scope *scope, const char *name, unsigned vertices, unsigned instances) {
    (void)vertices;
    (void)instances;
    append(&scope->events, "    %s\n", name);
}
static void execute_secondary(struct scope *destination, const struct scope *secondary) {
    if (secondary->events.data) append(&destination->events, "    secondary\n%s", secondary->events.data);
}
static void submitted(struct observation *pending, const struct scope *scope) {
    append(pending, "%s    draws=%u\n%s", scope->events.data ?: "", scope->draws,
           scope->events.length >= 65536 ? "    events truncated\n" : "");
}
static void presented(const struct device *device, const struct image *image, unsigned frame) {
    if (frame >= device->start && frame - device->start < 3)
        fprintf(stderr, "vktrace: swapchain=%u frame=%u image=%u\n%s%s", image->swapchain->id, frame, image->index,
                image->pending.length ? image->pending.data : "  no matching scopes\n",
                image->pending.length >= 65536 ? "  trace truncated\n" : "");
}
