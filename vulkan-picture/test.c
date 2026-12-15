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
static _Thread_local unsigned draws;
static void draw(VkCommandBuffer command, unsigned vertices, unsigned instances, unsigned first, unsigned base) {
    assert(command && vertices == 3 && instances == 1 && !first && !base);
    draws++;
}
static VkResult allocate(VkDevice device, const VkCommandBufferAllocateInfo *info, VkCommandBuffer *commands) {
    (void)device;
    (void)info;
    (void)commands;
    return VK_SUCCESS;
}
static void release(VkDevice device, VkCommandPool pool, unsigned count, const VkCommandBuffer *commands) {
    (void)device;
    (void)pool;
    (void)count;
    (void)commands;
}
static void *draw_many(void *command) {
    draws = 0;
    for (unsigned index = 0; index < 1000000; index++) trace_CmdDraw(command, 3, 1, 0, 0);
    assert(draws == 1000000);
    return NULL;
}
static void test_commands(bool benchmark) {
    struct device device = {.CmdDraw = draw, .AllocateCommandBuffers = allocate, .FreeCommandBuffers = release};
    device.key = &device;
    devices = &device;
    void *dispatches[500];
    VkCommandBuffer commands[500];
    for (unsigned index = 0; index < 500; index++) {
        dispatches[index] = device.key;
        commands[index] = (VkCommandBuffer)&dispatches[index];
    }
    VkDevice handle = (VkDevice)&device.key;
    VkCommandBufferAllocateInfo info = {.commandBufferCount = 500};
    assert(trace_AllocateCommandBuffers(handle, &info, commands) == VK_SUCCESS);
    if (benchmark) {
        // Allocation prepends to the old list. The first handle exercises all 500 entries on that implementation.
        for (unsigned run = 0; run < 3; run++) {
            struct timespec start, end;
            clock_gettime(CLOCK_MONOTONIC, &start);
            draw_many(commands[0]);
            clock_gettime(CLOCK_MONOTONIC, &end);
            printf("1,000,000 non-swapchain draws took %.3f ms.\n",
                   1000.0 * (end.tv_sec - start.tv_sec) + (end.tv_nsec - start.tv_nsec) / 1e6);
        }
    } else {
        pthread_t thread;
        assert(!pthread_create(&thread, NULL, draw_many, commands[1]));
        draw_many(commands[0]);
        trace_FreeCommandBuffers(handle, NULL, 1, commands);
        trace_CmdDraw(commands[0], 3, 1, 0, 0);
        assert(draws == 1000001);
        info.commandBufferCount = 1;
        assert(trace_AllocateCommandBuffers(handle, &info, commands) == VK_SUCCESS);
        trace_CmdDraw(commands[0], 3, 1, 0, 0);
        assert(draws == 1000002);
        assert(!pthread_join(thread, NULL));
    }
    trace_FreeCommandBuffers(handle, NULL, 500, commands);
    devices = NULL;
}
int main(int argc, char **argv) {
    bool benchmark = argc == 2 && !strcmp(argv[1], "--bench");
    test_commands(benchmark);
    if (benchmark) return 0;
    trace_DestroyInstance(NULL, NULL);
    trace_DestroyDevice(NULL, NULL);
    trace_CmdDraw(NULL, 3, 1, 0, 0);
    assert(trace_BeginCommandBuffer(NULL, NULL) == VK_ERROR_DEVICE_LOST);
    assert(trace_QueuePresentKHR(NULL, NULL) == VK_ERROR_DEVICE_LOST);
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
