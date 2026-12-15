// Exercise the trace bookkeeping without a Vulkan driver. The loader smoke test uses vkcube.
#include "vktrace.c"
#include <assert.h>

static void execute(VkCommandBuffer primary, uint32_t count, const VkCommandBuffer *commands) {
    assert(primary && count == 1 && commands[0]);
}

static VkResult queue_submit(VkQueue queue, uint32_t count, const VkSubmitInfo2 *submissions, VkFence fence) {
    assert(queue && count == 1 && submissions->commandBufferInfoCount == 1 && !fence);
    return VK_SUCCESS;
}

int main(void) {
    struct device device = {.start = 120, .CmdExecuteCommands = execute, .QueueSubmit2 = queue_submit};
    devices = &device;
    device.key = &device;
    void *primary_dispatch = device.key, *secondary_dispatch = device.key, *queue_dispatch = device.key;
    struct recording secondary = {.handle = (VkCommandBuffer)&secondary_dispatch};
    struct recording primary = {.handle = (VkCommandBuffer)&primary_dispatch};
    INSERT(device.commands[bucket(secondary.handle)], &secondary);
    INSERT(device.commands[bucket(primary.handle)], &primary);
    struct swapchain swapchain = {.handle = (VkSwapchainKHR)1};
    struct image image = {.handle = (VkImage)2, .swapchain = &swapchain};
    struct image other = {.handle = (VkImage)3, .swapchain = &swapchain, .index = 1, .next = &image};
    struct view view = {.handle = (VkImageView)4, .image = image.handle};
    device.swapchains = &swapchain;
    device.images = &other;
    device.views = &view;

    // An offscreen colour attachment only targets the swapchain when resolve is enabled.
    VkRenderingAttachmentInfo colour = {.imageView = (VkImageView)5, .resolveImageView = view.handle};
    VkRenderingInfo rendering = {.colorAttachmentCount = 1, .pColorAttachments = &colour, .renderArea.extent = {960, 720}};
    begin_rendering(&device, &primary, &rendering);
    assert(!primary.active);
    colour.resolveMode = VK_RESOLVE_MODE_AVERAGE_BIT;
    begin_rendering(&device, &primary, &rendering);
    assert(primary.active && primary.active->count == 1);

    // Inherited draws belong to the primary's active scope at each execution, not when the secondary was recorded.
    struct scope *inherited = add_scope(&secondary, &(struct scope){.draws = 1});
    viewport(&inherited->events, 0, (VkViewport){.x = 160, .y = 720, .width = 960, .height = -720});
    scissor(&inherited->events, 0, (VkRect2D){{160, 0}, {960, 720}});
    trace_CmdExecuteCommands(primary.handle, 1, &secondary.handle);
    trace_CmdExecuteCommands(primary.handle, 1, &secondary.handle);
    clear_recording(&secondary);
    assert(!image.pending.length && primary.active->draws == 2);
    VkCommandBufferSubmitInfo command = {.commandBuffer = primary.handle};
    VkSubmitInfo2 submission = {.commandBufferInfoCount = 1, .pCommandBufferInfos = &command};
    assert(trace_QueueSubmit2((VkQueue)&queue_dispatch, 1, &submission, NULL) == VK_SUCCESS);
    assert(strstr(image.pending.data, "dynamic area=0,0 960x720"));
    assert(strstr(image.pending.data, "viewport[0]=160,720 960x-720"));
    assert(strstr(image.pending.data, "scissor[0]=160,0 960x720"));
    assert(strstr(image.pending.data, "draws=2"));

    // Presenting a different index must not consume this image's pending scopes.
    VkPresentInfoKHR presentation = {.swapchainCount = 1, .pSwapchains = &swapchain.handle, .pImageIndices = &other.index};
    present(&device, &presentation);
    assert(image.pending.length && swapchain.frame == 1);
    presentation.pImageIndices = &image.index;
    present(&device, &presentation);
    assert(!image.pending.length && swapchain.frame == 2);
    submit(&device, primary.handle);
    assert(image.pending.length && !other.pending.length);
    clear_recording(&primary);

    // An imageless framebuffer can use a swapchain view as an input rather than a colour target.
    struct pass pass = {.handle = (VkRenderPass)6, .colours = 1};
    device.passes = &pass;
    VkImageView views[] = {colour.imageView, view.handle};
    VkRenderPassAttachmentBeginInfo attachments = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_ATTACHMENT_BEGIN_INFO,
                                                    .attachmentCount = 2, .pAttachments = views};
    VkRenderPassBeginInfo begin = {.renderPass = pass.handle, .pNext = &attachments};
    begin_pass(&device, &primary, &begin);
    assert(!primary.active);
    pass.colours = 2;
    begin_pass(&device, &primary, &begin);
    assert(primary.active && primary.active->targets[0] == image.handle);
    clear_recording(&primary);
    free(image.pending.data);
    return 0;
}
