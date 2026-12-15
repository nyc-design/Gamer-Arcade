// No GPU is required. Use the real worker against a local socket owned by this process.
#include "picture.c"
#include <assert.h>
#include <poll.h>
#include <sys/stat.h>

static void frame(struct image *image, VkRect2D rectangle, unsigned triangles) {
    struct scope scope = {.count = 1};
    record_area(&scope.events, "pass", (VkRect2D){.extent = image->swapchain->extent});
    viewport(&scope.events, 0, (VkViewport){.x = rectangle.offset.x, .y = rectangle.extent.height,
                                          .width = rectangle.extent.width, .height = -(float)rectangle.extent.height});
    scissor(&scope.events, 0, rectangle);
    for (unsigned index = 0; index < triangles; index++) {
        scope.draws++;
        record_draw(&scope, "CmdDraw", 3, 1);
    }
    scope.draws++;
    record_draw(&scope, "CmdDrawIndexed", 0, 0);
    pthread_mutex_lock(&mutex);
    submitted(&image->pending, &scope);
    submitted(&image->pending, &(struct scope){0});
    presented(devices, image, 0);
    discard(&image->pending);
    pthread_mutex_unlock(&mutex);
}
static int receive_request(int server, const char *region) {
    struct pollfd event = {.fd = server, .events = POLLIN};
    assert(poll(&event, 1, 2000) == 1);
    int client = accept(server, NULL, NULL);
    assert(client >= 0);
    char expected[320], received[320];
    int length = snprintf(expected, sizeof expected,
        "{\"cmd\":\"set_source\",\"source\":{\"rect\":\"%s\",\"display\":\"%s\",\"res\":{\"mode\":\"fixed\",\"size\":[640,480]}}}\n", region, region);
    assert(recv(client, received, length, MSG_WAITALL) == length && !memcmp(expected, received, length));
    return client;
}
static void acknowledge(int client) {
    const char response[] = "{\"type\":\"state\"}\n";
    assert(send(client, response, sizeof response - 1, MSG_NOSIGNAL) == sizeof response - 1);
    close(client);
}
int main(void) {
    char directory[] = "/tmp/gamer-picture-XXXXXX";
    assert(mkdtemp(directory));
    setenv("XDG_RUNTIME_DIR", directory, 1);
    unsetenv("ENABLE_VKSLANG");
    unsetenv("DISABLE_VKSLANG");
    assert(!configure());
    setenv("ENABLE_VKSLANG", "1", 1);
    setenv("VKSLANG_SOURCE_RES", "/2", 1);
    assert(!configure());
    setenv("VKSLANG_SOURCE_RES", "640x480", 1);
    assert(configure());
    assert(!send_source(full));
    char socket_dir[128];
    snprintf(socket_dir, sizeof socket_dir, "%s/vkslang", directory);
    assert(!mkdir(socket_dir, 0700));
    int server = socket(AF_UNIX, SOCK_STREAM, 0);
    assert(server >= 0 && !bind(server, (struct sockaddr *)&address, sizeof address) && !listen(server, 2));
    struct swapchain chain = {.extent = {1078, 578}}, second = {0};
    struct device device = {.swapchains = &chain};
    struct image image = {.swapchain = &chain};
    VkRect2D picture = {{187, 0}, {704, 578}};
    devices = &device;
    pthread_mutex_lock(&mutex);
    swapchains_changed();
    pthread_mutex_unlock(&mutex);
    assert(started);
    for (unsigned index = 0; index < 2; index++) frame(&image, picture, 1);
    assert(same(requested, full));
    frame(&image, picture, 1);
    int client = receive_request(server, "187,0,704x578");
    // Rendering must proceed even while the socket reply is withheld.
    for (unsigned index = 0; index < 10; index++) frame(&image, picture, 1);
    acknowledge(client);
    frame(&image, picture, 2);
    acknowledge(receive_request(server, "full"));
    for (unsigned index = 0; index < 3; index++) frame(&image, picture, 1);
    acknowledge(receive_request(server, "187,0,704x578"));
    pthread_mutex_lock(&mutex);
    chain.next = &second;
    swapchains_changed();
    pthread_mutex_unlock(&mutex);
    acknowledge(receive_request(server, "full"));
    for (unsigned index = 0; index < 4; index++) frame(&image, picture, 1);
    assert(same(requested, full));
    pthread_mutex_lock(&mutex);
    chain.next = NULL;
    swapchains_changed();
    pthread_mutex_unlock(&mutex);
    for (unsigned index = 0; index < 4; index++) frame(&image, (VkRect2D){{900, 0}, {500, 578}}, 1);
    assert(same(requested, full));
    close(server);
    assert(!unlink(address.sun_path) && !rmdir(socket_dir) && !rmdir(directory));
    return 0;
}
