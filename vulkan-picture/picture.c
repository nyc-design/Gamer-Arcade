// Measure a single picture from the emulator's first swapchain scope. No Vulkan commands are added.
#define _GNU_SOURCE
#include <vulkan/vulkan.h>
#include <stdbool.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/un.h>
#include <unistd.h>
#include <time.h>

struct observation {
    VkRect2D area, scissor, picture;
    VkViewport viewport;
    bool seen, unsupported;
};
#include "layer.h"

// vkSlang has one source for the whole process. All shared state below uses the dispatch mutex.
static struct swapchain *only_swapchain;
static const VkRect2D full = {0};
static VkRect2D candidate, requested;
static unsigned repeats;
static pthread_t worker;
static pthread_cond_t changed = PTHREAD_COND_INITIALIZER;
static bool started, stopping;
static char resolution[80];
static struct sockaddr_un address = {.sun_family = AF_UNIX};

static bool same(VkRect2D left, VkRect2D right) {
    return left.offset.x == right.offset.x && left.offset.y == right.offset.y &&
           left.extent.width == right.extent.width && left.extent.height == right.extent.height;
}
static bool inside(VkRect2D picture, VkRect2D area) {
    return picture.extent.width && picture.extent.height &&
           picture.offset.x >= area.offset.x && picture.offset.y >= area.offset.y &&
           (int64_t)picture.offset.x + picture.extent.width <= (int64_t)area.offset.x + area.extent.width &&
           (int64_t)picture.offset.y + picture.extent.height <= (int64_t)area.offset.y + area.extent.height;
}
static void discard(struct observation *events) { *events = (struct observation){0}; }
static void record_area(struct observation *events, const char *kind, VkRect2D area) {
    (void)kind;
    events->area = area;
}
static void viewport(struct observation *events, unsigned index, VkViewport value) {
    if (index) events->unsupported = true;
    else events->viewport = value;
}
static void scissor(struct observation *events, unsigned index, VkRect2D value) {
    if (index) events->unsupported = true;
    else events->scissor = value;
}

// IMPLEMENTED: record_draw
static void record_draw(struct scope *scope, const char *name, unsigned vertices, unsigned instances) {
    struct observation *events = &scope->events;
    // Accept only a single-instance triangle with a matching integer viewport and scissor at the start of the scope.
    if (scope->draws == 1) {
        VkViewport view = events->viewport;
        VkRect2D clip = events->scissor;
        if (view.height < 0) { view.y += view.height; view.height = -view.height; }
        if (vertices == 3 && instances == 1 && scope->count == 1 && inside(clip, events->area) &&
            view.x == clip.offset.x && view.y == clip.offset.y && view.width == clip.extent.width &&
            view.height == clip.extent.height) events->picture = clip;
        return;
    }

    // Ignore later indexed overlays but reject a second direct draw, which could be another screen.
    if (strcmp(name, "CmdDrawIndexed")) events->unsupported = true;
}
static void execute_secondary(struct scope *destination, const struct scope *secondary) {
    (void)secondary;
    destination->events.unsupported = true;
}
static void submitted(struct observation *pending, const struct scope *scope) {
    // An implicit vkSlang above this layer submits its own final pass after the application.
    if (!pending->seen) {
        *pending = scope->events;
        pending->seen = true;
    }
}
static void request(VkRect2D rectangle) {
    if (same(requested, rectangle)) return;
    requested = rectangle;
    pthread_cond_signal(&changed);
}
static void reset_crop(void) {
    repeats = 0;
    request(full);
}

// IMPLEMENTED: presented
static void presented(const struct device *device, const struct image *image, unsigned frame) {
    (void)device;
    (void)frame;
    // A missing or ambiguous picture immediately cancels any outstanding crop.
    VkRect2D picture = image->pending.picture;
    VkRect2D window = {.extent = image->swapchain->extent};
    if (only_swapchain != image->swapchain || image->pending.unsupported ||
        !inside(picture, window) || same(picture, window)) {
        reset_crop();
        return;
    }

    // Require three consecutive presentations of the same rectangle before notifying the socket worker.
    if (!same(candidate, picture)) {
        candidate = picture;
        repeats = 0;
    }
    if (repeats < 3 && ++repeats == 3) request(picture);
}

static bool configure(void) {
    const char *runtime = getenv("XDG_RUNTIME_DIR");
    const char *enabled = getenv("ENABLE_VKSLANG");
    if (!runtime || *runtime != '/' || !enabled || strcmp(enabled, "1") || getenv("DISABLE_VKSLANG")) return false;
    int length = snprintf(address.sun_path, sizeof address.sun_path, "%s/vkslang/%d.sock", runtime, getpid());
    if (length < 0 || (size_t)length >= sizeof address.sun_path) return false;
    const char *size = getenv("VKSLANG_SOURCE_RES");
    if (!size || !strcmp(size, "native")) {
        strcpy(resolution, "{\"mode\":\"native\"}");
        return true;
    }
    unsigned width, height;
    char separator, extra;
    if (strspn(size, "0123456789xX") != strlen(size) ||
        sscanf(size, "%5u%c%5u%c", &width, &separator, &height, &extra) != 3 ||
        (separator != 'x' && separator != 'X') || !width || !height ||
        width > 16384 || height > 16384) return false;
    snprintf(resolution, sizeof resolution, "{\"mode\":\"fixed\",\"size\":[%u,%u]}", width, height);
    return true;
}

// IMPLEMENTED: send_source
static bool send_source(VkRect2D rectangle) {
    // Connect only to the current process's vkSlang socket with a bounded wait.
    int connection = socket(AF_UNIX, SOCK_STREAM | SOCK_CLOEXEC, 0);
    if (connection < 0) return false;
    bool success = false;
    struct timeval timeout = {.tv_usec = 200000};
    struct ucred peer;
    socklen_t size = sizeof peer;
    if (setsockopt(connection, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof timeout) ||
        setsockopt(connection, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof timeout) ||
        connect(connection, (struct sockaddr *)&address, sizeof address) ||
        getsockopt(connection, SOL_SOCKET, SO_PEERCRED, &peer, &size) || peer.pid != getpid()) goto done;

    // Replace source and display together and check that vkSlang acknowledges the request.
    char region[64] = "full", message[320];
    if (rectangle.extent.width)
        snprintf(region, sizeof region, "%d,%d,%ux%u", rectangle.offset.x, rectangle.offset.y,
                 rectangle.extent.width, rectangle.extent.height);
    int length = snprintf(message, sizeof message,
        "{\"cmd\":\"set_source\",\"source\":{\"rect\":\"%s\",\"display\":\"%s\",\"res\":%s}}\n", region, region, resolution);
    const char prefix[] = "{\"type\":\"state\"";
    char reply[sizeof prefix - 1];
    success = length > 0 && (size_t)length < sizeof message &&
              send(connection, message, length, MSG_NOSIGNAL) == length &&
              recv(connection, reply, sizeof reply, MSG_WAITALL) == sizeof reply &&
              !memcmp(reply, prefix, sizeof reply);
done:
    close(connection);
    return success;
}

// IMPLEMENTED: control_worker
static void *control_worker(void *unused) {
    (void)unused;
    VkRect2D applied = full;
    bool uncertain = false;
    pthread_mutex_lock(&mutex);
    for (;;) {
        // Sleep until a different rectangle is requested or the layer unloads.
        while (!stopping && !uncertain && same(requested, applied)) pthread_cond_wait(&changed, &mutex);
        if (stopping) break;

        // Exchange the request without holding the recording lock and retry failed requests at a limited rate.
        VkRect2D next = requested;
        pthread_mutex_unlock(&mutex);
        bool success = send_source(next);
        pthread_mutex_lock(&mutex);
        uncertain = !success;
        if (success) applied = next;
        else if (!stopping && same(requested, next)) {
            struct timespec deadline;
            clock_gettime(CLOCK_REALTIME, &deadline);
            deadline.tv_sec++;
            pthread_cond_timedwait(&changed, &mutex, &deadline);
        }
    }
    pthread_mutex_unlock(&mutex);
    return NULL;
}
static void swapchains_changed(void) {
    reset_crop();
    only_swapchain = NULL;
    for (struct device *device = devices; device; device = device->next) {
        if (!device->swapchains) continue;
        if (only_swapchain || device->swapchains->next) { only_swapchain = NULL; return; }
        only_swapchain = device->swapchains;
    }
    if (only_swapchain && !started && configure())
        started = pthread_create(&worker, NULL, control_worker, NULL) == 0;
}
__attribute__((destructor)) static void stop_worker(void) {
    pthread_mutex_lock(&mutex);
    stopping = true;
    pthread_cond_signal(&changed);
    pthread_mutex_unlock(&mutex);
    if (started) pthread_join(worker, NULL);
}
