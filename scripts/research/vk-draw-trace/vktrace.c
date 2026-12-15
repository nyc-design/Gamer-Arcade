// Trace-only Linux Vulkan layer. See docs/research/vulkan-game-picture.md.
#define _GNU_SOURCE
#include <vulkan/vk_layer.h>
#include <pthread.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define DEVICE_HOOKS(hook) \
    hook(DestroyDevice) hook(GetSwapchainImagesKHR) hook(DestroySwapchainKHR) \
    hook(CreateImageView) hook(DestroyImageView) hook(CreateFramebuffer) hook(DestroyFramebuffer) \
    hook(CreateRenderPass) hook(CreateRenderPass2) hook(CreateRenderPass2KHR) hook(DestroyRenderPass) \
    hook(AllocateCommandBuffers) hook(FreeCommandBuffers) hook(DestroyCommandPool) hook(BeginCommandBuffer) \
    hook(CmdBeginRenderPass) hook(CmdBeginRenderPass2) hook(CmdBeginRenderPass2KHR) \
    hook(CmdEndRenderPass) hook(CmdEndRenderPass2) hook(CmdEndRenderPass2KHR) \
    hook(CmdBeginRendering) hook(CmdBeginRenderingKHR) hook(CmdEndRendering) hook(CmdEndRenderingKHR) \
    hook(CmdSetViewport) hook(CmdSetViewportWithCount) hook(CmdSetViewportWithCountEXT) \
    hook(CmdSetScissor) hook(CmdSetScissorWithCount) hook(CmdSetScissorWithCountEXT) \
    hook(CmdDraw) hook(CmdDrawIndexed) hook(CmdDrawIndirect) hook(CmdDrawIndexedIndirect) \
    hook(CmdDrawIndirectCount) hook(CmdDrawIndirectCountKHR) \
    hook(CmdDrawIndexedIndirectCount) hook(CmdDrawIndexedIndirectCountKHR) hook(CmdExecuteCommands) \
    hook(QueueSubmit) hook(QueueSubmit2) hook(QueueSubmit2KHR) hook(QueuePresentKHR)

// Only swapchain objects, render pass descriptions and live command buffers need records.
struct text { char *data; size_t length, capacity; };
struct swapchain { VkSwapchainKHR handle; unsigned frame, id; struct swapchain *next; };
struct image {
    VkImage handle;
    struct swapchain *swapchain;
    unsigned index;
    struct text pending;
    struct image *next;
};
struct view { VkImageView handle; VkImage image; struct view *next; };
struct framebuffer { VkFramebuffer handle; unsigned count; VkImageView *views; struct framebuffer *next; };
struct pass { VkRenderPass handle; uint64_t colours; struct pass *next; };
struct scope {
    VkImage targets[16];
    unsigned count, draws;
    struct text events;
    struct scope *next;
};
struct recording {
    VkCommandBuffer handle;
    VkCommandPool pool;
    struct scope *first, *last, *active;
    struct recording *next;
};
struct device {
    void *key;
    PFN_vkGetDeviceProcAddr lookup;
#define DECLARE(name) PFN_vk##name name;
    DEVICE_HOOKS(DECLARE)
#undef DECLARE
    unsigned start, swapchain_count;
    struct swapchain *swapchains;
    struct image *images;
    struct view *views;
    struct framebuffer *framebuffers;
    struct pass *passes;
    struct recording *commands;
    struct device *next;
};
struct instance {
    void *key;
    VkInstance handle;
    PFN_vkGetInstanceProcAddr lookup;
    PFN_vkDestroyInstance destroy;
    struct instance *next;
};
static struct instance *instances;
static struct device *devices;
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;

// Dispatchable children share the first word of their parent handle. Never call another layer under the lock.
static void *dispatch(const void *handle) {
    void *key;
    memcpy(&key, handle, sizeof key);
    return key;
}
#define FIND(list, field, value) ({ __typeof__(list) found = (list); \
    while (found && found->field != (value)) { found = found->next; } found; })
#define INSERT(list, item) do { (item)->next = (list); (list) = (item); } while (0)
#define REMOVE(list, condition, cleanup) do { \
    __typeof__(list) *link = &(list); \
    while (*link) { \
        __typeof__(list) item = *link; \
        if (condition) { *link = item->next; cleanup; free(item); } \
        else { link = &item->next; } \
    } \
} while (0)
#define LOCK_DEVICE(handle) pthread_mutex_lock(&mutex); struct device *device = FIND(devices, key, dispatch(handle))
#define LOCK_COMMAND() LOCK_DEVICE(command); struct recording *recording = FIND(device->commands, handle, command)
#define FORWARD(name, ...) do { pthread_mutex_unlock(&mutex); device->name(__VA_ARGS__); } while (0)

// Bound the diagnostic output even if an application submits repeatedly without presenting.
static void append(struct text *text, const char *format, ...) __attribute__((format(printf, 2, 3)));
static void append(struct text *text, const char *format, ...) {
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

static VkResult trace_GetSwapchainImagesKHR(VkDevice handle, VkSwapchainKHR chain, uint32_t *count, VkImage *images) {
    LOCK_DEVICE(handle);
    pthread_mutex_unlock(&mutex);
    VkResult result = device->GetSwapchainImagesKHR(handle, chain, count, images);
    if (!images || (result != VK_SUCCESS && result != VK_INCOMPLETE)) return result;
    pthread_mutex_lock(&mutex);
    struct swapchain *swapchain = FIND(device->swapchains, handle, chain);
    if (!swapchain && (swapchain = calloc(1, sizeof *swapchain))) {
        swapchain->handle = chain;
        swapchain->id = ++device->swapchain_count;
        INSERT(device->swapchains, swapchain);
    }
    for (unsigned index = 0; swapchain && index < *count; index++) {
        if (FIND(device->images, handle, images[index])) continue;
        struct image *image = calloc(1, sizeof *image);
        if (!image) break;
        image->handle = images[index];
        image->swapchain = swapchain;
        image->index = index;
        INSERT(device->images, image);
    }
    pthread_mutex_unlock(&mutex);
    return result;
}

static void trace_DestroySwapchainKHR(VkDevice handle, VkSwapchainKHR chain, const VkAllocationCallbacks *allocator) {
    LOCK_DEVICE(handle);
    REMOVE(device->images, item->swapchain->handle == chain, free(item->pending.data));
    REMOVE(device->swapchains, item->handle == chain, (void)0);
    FORWARD(DestroySwapchainKHR, handle, chain, allocator);
}

#define CREATE(name, type, info_type, ...) \
static VkResult trace_##name(VkDevice handle, const info_type *info, const VkAllocationCallbacks *allocator, type *out) { \
    LOCK_DEVICE(handle); \
    pthread_mutex_unlock(&mutex); \
    VkResult result = device->name(handle, info, allocator, out); \
    if (result != VK_SUCCESS) return result; \
    pthread_mutex_lock(&mutex); \
    __VA_ARGS__ \
    pthread_mutex_unlock(&mutex); \
    return result; \
}
#define DESTROY(name, type, list, cleanup) \
static void trace_##name(VkDevice handle, type object, const VkAllocationCallbacks *allocator) { \
    LOCK_DEVICE(handle); \
    REMOVE(device->list, item->handle == object, cleanup); \
    FORWARD(name, handle, object, allocator); \
}
CREATE(CreateImageView, VkImageView, VkImageViewCreateInfo,
    if (FIND(device->images, handle, info->image)) {
        struct view *view = calloc(1, sizeof *view);
        if (view) {
            view->handle = *out;
            view->image = info->image;
            INSERT(device->views, view);
        }
    }
)
DESTROY(DestroyImageView, VkImageView, views, (void)0)
CREATE(CreateFramebuffer, VkFramebuffer, VkFramebufferCreateInfo,
    if (!(info->flags & VK_FRAMEBUFFER_CREATE_IMAGELESS_BIT)) {
        for (unsigned index = 0; index < info->attachmentCount; index++) {
            if (!FIND(device->views, handle, info->pAttachments[index])) continue;
            struct framebuffer *framebuffer = calloc(1, sizeof *framebuffer);
            if (!framebuffer) break;
            framebuffer->handle = *out;
            framebuffer->count = info->attachmentCount;
            size_t size = sizeof(VkImageView) * framebuffer->count;
            framebuffer->views = malloc(size);
            if (!framebuffer->views) { free(framebuffer); break; }
            memcpy(framebuffer->views, info->pAttachments, size);
            INSERT(device->framebuffers, framebuffer);
            break;
        }
    }
)
DESTROY(DestroyFramebuffer, VkFramebuffer, framebuffers, free(item->views))

// The render pass, not the framebuffer, distinguishes colour and resolve targets from input attachments.
#define PASS(name, info_type) CREATE(name, VkRenderPass, info_type, \
    struct pass *pass = calloc(1, sizeof *pass); \
    if (pass) { \
        pass->handle = *out; \
        for (unsigned index = 0; index < info->subpassCount; index++) { \
            const __typeof__(*info->pSubpasses) *subpass = &info->pSubpasses[index]; \
            for (unsigned slot = 0; slot < subpass->colorAttachmentCount; slot++) { \
                unsigned colour = subpass->pColorAttachments[slot].attachment; \
                if (colour < 64) pass->colours |= UINT64_C(1) << colour; \
                if (subpass->pResolveAttachments && colour != VK_ATTACHMENT_UNUSED) { \
                    unsigned resolve = subpass->pResolveAttachments[slot].attachment; \
                    if (resolve < 64) pass->colours |= UINT64_C(1) << resolve; \
                } \
            } \
        } \
        INSERT(device->passes, pass); \
    } \
)
PASS(CreateRenderPass, VkRenderPassCreateInfo)
PASS(CreateRenderPass2, VkRenderPassCreateInfo2)
PASS(CreateRenderPass2KHR, VkRenderPassCreateInfo2)
DESTROY(DestroyRenderPass, VkRenderPass, passes, (void)0)

static void clear_recording(struct recording *recording) {
    REMOVE(recording->first, 1, free(item->events.data));
    recording->last = recording->active = NULL;
}
static VkResult trace_AllocateCommandBuffers(VkDevice handle, const VkCommandBufferAllocateInfo *info, VkCommandBuffer *out) {
    LOCK_DEVICE(handle);
    pthread_mutex_unlock(&mutex);
    VkResult result = device->AllocateCommandBuffers(handle, info, out);
    if (result != VK_SUCCESS) return result;
    pthread_mutex_lock(&mutex);
    for (unsigned index = 0; index < info->commandBufferCount; index++) {
        struct recording *recording = calloc(1, sizeof *recording);
        if (!recording) break;
        recording->handle = out[index];
        recording->pool = info->commandPool;
        INSERT(device->commands, recording);
    }
    pthread_mutex_unlock(&mutex);
    return result;
}
static void trace_FreeCommandBuffers(VkDevice handle, VkCommandPool pool, uint32_t count, const VkCommandBuffer *commands) {
    LOCK_DEVICE(handle);
    for (unsigned index = 0; index < count; index++) {
        REMOVE(device->commands, item->handle == commands[index], clear_recording(item));
    }
    FORWARD(FreeCommandBuffers, handle, pool, count, commands);
}
static void trace_DestroyCommandPool(VkDevice handle, VkCommandPool pool, const VkAllocationCallbacks *allocator) {
    LOCK_DEVICE(handle);
    REMOVE(device->commands, item->pool == pool, clear_recording(item));
    FORWARD(DestroyCommandPool, handle, pool, allocator);
}

static struct scope *add_scope(struct recording *recording, const struct scope *scope) {
    struct scope *added = malloc(sizeof *added);
    if (!added) return NULL;
    *added = *scope;
    added->events = (struct text){0};
    added->next = NULL;
    if (recording->last) recording->last->next = added;
    else recording->first = added;
    recording->last = added;
    return added;
}
static VkResult trace_BeginCommandBuffer(VkCommandBuffer command, const VkCommandBufferBeginInfo *info) {
    LOCK_COMMAND();
    if (recording) {
        clear_recording(recording);
        if (info->flags & VK_COMMAND_BUFFER_USAGE_RENDER_PASS_CONTINUE_BIT)
            recording->active = add_scope(recording, &(struct scope){0});
    }
    pthread_mutex_unlock(&mutex);
    return device->BeginCommandBuffer(command, info);
}
static void target(struct device *device, struct scope *scope, VkImageView handle) {
    struct view *view = FIND(device->views, handle, handle);
    if (!view || scope->count == 16) return;
    for (unsigned index = 0; index < scope->count; index++)
        if (scope->targets[index] == view->image) return;
    scope->targets[scope->count++] = view->image;
}
static void start_scope(struct recording *recording, const struct scope *scope, VkRect2D area, const char *kind) {
    recording->active = scope->count ? add_scope(recording, scope) : NULL;
    if (recording->active)
        append(&recording->active->events, "  %s area=%d,%d %ux%u\n", kind,
               area.offset.x, area.offset.y, area.extent.width, area.extent.height);
}

// IMPLEMENTED: begin_pass
static void begin_pass(struct device *device, struct recording *recording, const VkRenderPassBeginInfo *info) {
    // Resolve ordinary or imageless framebuffer attachments against the render pass's colour and resolve slots.
    struct pass *pass = FIND(device->passes, handle, info->renderPass);
    if (!pass) return;
    struct framebuffer *framebuffer = FIND(device->framebuffers, handle, info->framebuffer);
    const VkImageView *views;
    unsigned count;
    if (framebuffer) {
        views = framebuffer->views;
        count = framebuffer->count;
    } else {
        const VkBaseInStructure *next = info->pNext;
        while (next && next->sType != VK_STRUCTURE_TYPE_RENDER_PASS_ATTACHMENT_BEGIN_INFO) next = next->pNext;
        if (!next) return;
        const VkRenderPassAttachmentBeginInfo *attachments = (const void *)next;
        views = attachments->pAttachments;
        count = attachments->attachmentCount;
    }
    struct scope scope = {0};
    for (unsigned index = 0; index < count && index < 64; index++)
        if (pass->colours & (UINT64_C(1) << index)) target(device, &scope, views[index]);

    // Retain the scope only when at least one slot points to a swapchain image.
    start_scope(recording, &scope, info->renderArea, "pass");
}

// IMPLEMENTED: begin_rendering
static void begin_rendering(struct device *device, struct recording *recording, const VkRenderingInfo *info) {
    // Match each colour view and active resolve view to the images returned for the swapchain.
    struct scope scope = {0};
    for (unsigned index = 0; index < info->colorAttachmentCount; index++) {
        const VkRenderingAttachmentInfo *colour = &info->pColorAttachments[index];
        if (!colour->imageView) continue;
        target(device, &scope, colour->imageView);
        if (colour->resolveMode != VK_RESOLVE_MODE_NONE) target(device, &scope, colour->resolveImageView);
    }

    // Record the render area only for a matching scope.
    start_scope(recording, &scope, info->renderArea, "dynamic");
}

#define BEGIN(name, type, record, ...) \
static void trace_##name(VkCommandBuffer command, const type *info, ##__VA_ARGS__) { \
    LOCK_COMMAND(); \
    if (recording) record(device, recording, info); \
    FORWARD(name, command, info, extra); \
}
BEGIN(CmdBeginRenderPass, VkRenderPassBeginInfo, begin_pass, VkSubpassContents extra)
BEGIN(CmdBeginRenderPass2, VkRenderPassBeginInfo, begin_pass, const VkSubpassBeginInfo *extra)
BEGIN(CmdBeginRenderPass2KHR, VkRenderPassBeginInfo, begin_pass, const VkSubpassBeginInfo *extra)
#define RENDERING(name) \
static void trace_##name(VkCommandBuffer command, const VkRenderingInfo *info) { \
    LOCK_COMMAND(); \
    if (recording) begin_rendering(device, recording, info); \
    FORWARD(name, command, info); \
}
RENDERING(CmdBeginRendering)
RENDERING(CmdBeginRenderingKHR)
#define END(name, parameters, ...) \
static void trace_##name parameters { \
    LOCK_COMMAND(); \
    if (recording) recording->active = NULL; \
    FORWARD(name, command, ##__VA_ARGS__); \
}
END(CmdEndRenderPass, (VkCommandBuffer command))
END(CmdEndRenderPass2, (VkCommandBuffer command, const VkSubpassEndInfo *info), info)
END(CmdEndRenderPass2KHR, (VkCommandBuffer command, const VkSubpassEndInfo *info), info)
END(CmdEndRendering, (VkCommandBuffer command))
END(CmdEndRenderingKHR, (VkCommandBuffer command))

static void viewport(struct text *events, unsigned index, VkViewport value) {
    append(events, "    viewport[%u]=%g,%g %gx%g\n", index, value.x, value.y, value.width, value.height);
}
static void scissor(struct text *events, unsigned index, VkRect2D value) {
    append(events, "    scissor[%u]=%d,%d %ux%u\n", index, value.offset.x, value.offset.y, value.extent.width, value.extent.height);
}
#define STATE(name, type, record) \
static void trace_##name(VkCommandBuffer command, uint32_t first, uint32_t count, const type *values) { \
    LOCK_COMMAND(); \
    if (recording && recording->active) \
        for (unsigned index = 0; index < count; index++) record(&recording->active->events, first + index, values[index]); \
    FORWARD(name, command, first, count, values); \
}
#define WITH_COUNT(name, type, record) \
static void trace_##name(VkCommandBuffer command, uint32_t count, const type *values) { \
    LOCK_COMMAND(); \
    if (recording && recording->active) \
        for (unsigned index = 0; index < count; index++) record(&recording->active->events, index, values[index]); \
    FORWARD(name, command, count, values); \
}
STATE(CmdSetViewport, VkViewport, viewport)
STATE(CmdSetScissor, VkRect2D, scissor)
WITH_COUNT(CmdSetViewportWithCount, VkViewport, viewport)
WITH_COUNT(CmdSetScissorWithCount, VkRect2D, scissor)
WITH_COUNT(CmdSetViewportWithCountEXT, VkViewport, viewport)
WITH_COUNT(CmdSetScissorWithCountEXT, VkRect2D, scissor)

#define DRAW(name, parameters, ...) \
static void trace_##name parameters { \
    LOCK_COMMAND(); \
    if (recording && recording->active) { \
        recording->active->draws++; \
        append(&recording->active->events, "    " #name "\n"); \
    } \
    FORWARD(name, command, __VA_ARGS__); \
}
DRAW(CmdDraw, (VkCommandBuffer command, uint32_t vertices, uint32_t instances, uint32_t first, uint32_t base),
     vertices, instances, first, base)
DRAW(CmdDrawIndexed, (VkCommandBuffer command, uint32_t indices, uint32_t instances, uint32_t first, int32_t vertex, uint32_t base),
     indices, instances, first, vertex, base)
#define INDIRECT(name) DRAW(name, (VkCommandBuffer command, VkBuffer buffer, VkDeviceSize offset, uint32_t count, uint32_t stride), \
                            buffer, offset, count, stride)
INDIRECT(CmdDrawIndirect)
INDIRECT(CmdDrawIndexedIndirect)
#define COUNT(name) DRAW(name, (VkCommandBuffer command, VkBuffer buffer, VkDeviceSize offset, VkBuffer counts, \
                                 VkDeviceSize count_offset, uint32_t maximum, uint32_t stride), \
                         buffer, offset, counts, count_offset, maximum, stride)
COUNT(CmdDrawIndirectCount)
COUNT(CmdDrawIndirectCountKHR)
COUNT(CmdDrawIndexedIndirectCount)
COUNT(CmdDrawIndexedIndirectCountKHR)

static void trace_CmdExecuteCommands(VkCommandBuffer command, uint32_t count, const VkCommandBuffer *commands) {
    LOCK_COMMAND();
    for (unsigned index = 0; recording && index < count; index++) {
        struct recording *secondary = FIND(device->commands, handle, commands[index]);
        if (!secondary) continue;
        for (struct scope *scope = secondary->first; scope; scope = scope->next) {
            struct scope *destination = recording->active;
            if (scope->count) destination = add_scope(recording, scope);
            else if (destination) destination->draws += scope->draws;
            if (destination && scope->events.data) append(&destination->events, "    secondary\n%s", scope->events.data);
        }
    }
    FORWARD(CmdExecuteCommands, command, count, commands);
}

// IMPLEMENTED: submit
static void submit(struct device *device, VkCommandBuffer command) {
    // Visit recorded scopes in submission order, including each reuse of a command buffer.
    struct recording *recording = FIND(device->commands, handle, command);
    if (!recording) return;

    // Attach the dynamic state changes and draw counts to each affected swapchain image until presentation.
    for (struct scope *scope = recording->first; scope; scope = scope->next) {
        for (unsigned index = 0; index < scope->count; index++) {
            struct image *image = FIND(device->images, handle, scope->targets[index]);
            if (!image) continue;
            append(&image->pending, "%s    draws=%u\n%s", scope->events.data ?: "", scope->draws,
                   scope->events.length >= 65536 ? "    events truncated\n" : "");
        }
    }
}
#define SUBMIT(name, type, length, buffer) \
static VkResult trace_##name(VkQueue queue, uint32_t count, const type *submissions, VkFence fence) { \
    LOCK_DEVICE(queue); \
    for (unsigned index = 0; index < count; index++) { \
        const type *info = &submissions[index]; \
        for (unsigned slot = 0; slot < info->length; slot++) submit(device, info->buffer); \
    } \
    pthread_mutex_unlock(&mutex); \
    return device->name(queue, count, submissions, fence); \
}
SUBMIT(QueueSubmit, VkSubmitInfo, commandBufferCount, pCommandBuffers[slot])
SUBMIT(QueueSubmit2, VkSubmitInfo2, commandBufferInfoCount, pCommandBufferInfos[slot].commandBuffer)
SUBMIT(QueueSubmit2KHR, VkSubmitInfo2, commandBufferInfoCount, pCommandBufferInfos[slot].commandBuffer)

// IMPLEMENTED: present
static void present(struct device *device, const VkPresentInfoKHR *info) {
    // Match each presented index to its own swapchain and count presentations independently for each swapchain.
    for (unsigned slot = 0; slot < info->swapchainCount; slot++) {
        struct swapchain *swapchain = FIND(device->swapchains, handle, info->pSwapchains[slot]);
        if (!swapchain) continue;
        unsigned frame = swapchain->frame++;
        for (struct image *image = device->images; image; image = image->next) {
            if (image->swapchain != swapchain || image->index != info->pImageIndices[slot]) continue;

            // Print the collected scopes for the selected frames and discard the presented image's trace before reuse.
            if (frame >= device->start && frame - device->start < 3)
                fprintf(stderr, "vktrace: swapchain=%u frame=%u image=%u\n%s%s", swapchain->id, frame, image->index,
                        image->pending.length ? image->pending.data : "  no matching scopes\n",
                        image->pending.length >= 65536 ? "  trace truncated\n" : "");
            image->pending.length = 0;
        }
    }
}
static VkResult trace_QueuePresentKHR(VkQueue queue, const VkPresentInfoKHR *info) {
    LOCK_DEVICE(queue);
    present(device, info);
    pthread_mutex_unlock(&mutex);
    return device->QueuePresentKHR(queue, info);
}

static void trace_DestroyDevice(VkDevice handle, const VkAllocationCallbacks *allocator) {
    LOCK_DEVICE(handle);
    PFN_vkDestroyDevice destroy = device->DestroyDevice;
    REMOVE(device->commands, 1, clear_recording(item));
    REMOVE(device->passes, 1, (void)0);
    REMOVE(device->framebuffers, 1, free(item->views));
    REMOVE(device->views, 1, (void)0);
    REMOVE(device->images, 1, free(item->pending.data));
    REMOVE(device->swapchains, 1, (void)0);
    REMOVE(devices, item == device, (void)0);
    pthread_mutex_unlock(&mutex);
    destroy(handle, allocator);
}
static void trace_DestroyInstance(VkInstance handle, const VkAllocationCallbacks *allocator) {
    pthread_mutex_lock(&mutex);
    struct instance *instance = FIND(instances, handle, handle);
    PFN_vkDestroyInstance destroy = instance->destroy;
    REMOVE(instances, item == instance, (void)0);
    pthread_mutex_unlock(&mutex);
    destroy(handle, allocator);
}

// The loader passes the next layer's entry points in the creation chain. Advance the link before forwarding.
#define LINK(type, structure) \
    type *link = (type *)info->pNext; \
    while (link && (link->sType != structure || link->function != VK_LAYER_LINK_INFO)) link = (type *)link->pNext; \
    if (!link || !link->u.pLayerInfo) return VK_ERROR_INITIALIZATION_FAILED; \
    __typeof__(link->u.pLayerInfo) layer = link->u.pLayerInfo; \
    link->u.pLayerInfo = layer->pNext
static VkResult trace_CreateInstance(const VkInstanceCreateInfo *info, const VkAllocationCallbacks *allocator, VkInstance *out) {
    LINK(VkLayerInstanceCreateInfo, VK_STRUCTURE_TYPE_LOADER_INSTANCE_CREATE_INFO);
    PFN_vkGetInstanceProcAddr lookup = layer->pfnNextGetInstanceProcAddr;
    PFN_vkCreateInstance create = (PFN_vkCreateInstance)lookup(NULL, "vkCreateInstance");
    if (!create) return VK_ERROR_INITIALIZATION_FAILED;
    struct instance *instance = calloc(1, sizeof *instance);
    if (!instance) return VK_ERROR_OUT_OF_HOST_MEMORY;
    VkResult result = create(info, allocator, out);
    if (result != VK_SUCCESS) { free(instance); return result; }
    instance->key = dispatch(*out);
    instance->handle = *out;
    instance->lookup = lookup;
    instance->destroy = (PFN_vkDestroyInstance)lookup(*out, "vkDestroyInstance");
    pthread_mutex_lock(&mutex);
    INSERT(instances, instance);
    pthread_mutex_unlock(&mutex);
    return result;
}
static VkResult trace_CreateDevice(VkPhysicalDevice physical, const VkDeviceCreateInfo *info,
                                   const VkAllocationCallbacks *allocator, VkDevice *out) {
    LINK(VkLayerDeviceCreateInfo, VK_STRUCTURE_TYPE_LOADER_DEVICE_CREATE_INFO);
    pthread_mutex_lock(&mutex);
    struct instance *instance = FIND(instances, key, dispatch(physical));
    pthread_mutex_unlock(&mutex);
    if (!instance) return VK_ERROR_INITIALIZATION_FAILED;
    PFN_vkCreateDevice create = (PFN_vkCreateDevice)layer->pfnNextGetInstanceProcAddr(instance->handle, "vkCreateDevice");
    if (!create) return VK_ERROR_INITIALIZATION_FAILED;
    struct device *device = calloc(1, sizeof *device);
    if (!device) return VK_ERROR_OUT_OF_HOST_MEMORY;
    device->lookup = layer->pfnNextGetDeviceProcAddr;
    VkResult result = create(physical, info, allocator, out);
    if (result != VK_SUCCESS) { free(device); return result; }
    device->key = dispatch(*out);
#define LOAD(name) device->name = (PFN_vk##name)device->lookup(*out, "vk" #name);
    DEVICE_HOOKS(LOAD)
#undef LOAD
    const char *start = getenv("VKTRACE_START");
    device->start = start ? strtoul(start, NULL, 10) : 120;
    pthread_mutex_lock(&mutex);
    INSERT(devices, device);
    pthread_mutex_unlock(&mutex);
    return result;
}

#define INTERCEPT(name) if (!strcmp(request, "vk" #name)) return (PFN_vkVoidFunction)trace_##name;
static PFN_vkVoidFunction trace_GetDeviceProcAddr(VkDevice handle, const char *request) {
    INTERCEPT(GetDeviceProcAddr)
    if (!handle) return NULL;
    LOCK_DEVICE(handle);
    pthread_mutex_unlock(&mutex);
    if (!device) return NULL;
    PFN_vkVoidFunction original = device->lookup(handle, request);
    if (!original) return NULL;
    DEVICE_HOOKS(INTERCEPT)
    return original;
}
static PFN_vkVoidFunction trace_GetInstanceProcAddr(VkInstance handle, const char *request) {
    INTERCEPT(GetInstanceProcAddr)
    INTERCEPT(GetDeviceProcAddr)
    INTERCEPT(CreateInstance)
    INTERCEPT(DestroyInstance)
    INTERCEPT(CreateDevice)
    if (!handle) return NULL;
    pthread_mutex_lock(&mutex);
    struct instance *instance = FIND(instances, key, dispatch(handle));
    pthread_mutex_unlock(&mutex);
    if (!instance) return NULL;
    PFN_vkVoidFunction original = instance->lookup(handle, request);
    if (!original) return NULL;
    DEVICE_HOOKS(INTERCEPT)
    return original;
}
VKAPI_ATTR VkResult VKAPI_CALL vkNegotiateLoaderLayerInterfaceVersion(VkNegotiateLayerInterface *version) {
    if (!version || version->loaderLayerInterfaceVersion < 2) return VK_ERROR_INITIALIZATION_FAILED;
    version->loaderLayerInterfaceVersion = 2;
    version->pfnGetInstanceProcAddr = trace_GetInstanceProcAddr;
    version->pfnGetDeviceProcAddr = trace_GetDeviceProcAddr;
    version->pfnGetPhysicalDeviceProcAddr = NULL;
    return VK_SUCCESS;
}
