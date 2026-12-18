/* Verify command submission and pixel readback without a desktop or a shader compiler. */
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan_core.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

/* The probe is cross-compiled with headers only. Each lane supplies its own Vulkan loader. */
static void *loader;
static void *symbol(const char *name)
{
    void *address = dlsym(loader, name);
    if (!address) {
        fprintf(stderr, "Missing Vulkan entry point: %s\n", name);
        exit(1);
    }
    return address;
}
#define CALL(name) ((PFN_vk##name)symbol("vk" #name))
#define CHECK(name, ...) do { \
    VkResult result = CALL(name)(__VA_ARGS__); \
    if (result != VK_SUCCESS) { fprintf(stderr, #name " failed: %d\n", result); exit(1); } \
} while (0)

/* IMPLEMENTED: allocate */
/* Allocate memory on device using the physical device properties, resource requirements and required flags. */
static VkDeviceMemory allocate(VkDevice device, VkPhysicalDeviceMemoryProperties properties,
                               VkMemoryRequirements requirements, VkMemoryPropertyFlags flags)
{
    /* Choose a compatible memory type with all the requested flags and fail if none exists. */
    for (uint32_t index = 0; index < properties.memoryTypeCount; ++index) {
        if ((requirements.memoryTypeBits & (1u << index)) &&
            (properties.memoryTypes[index].propertyFlags & flags) == flags) {
            VkMemoryAllocateInfo info = { .sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
                .allocationSize = requirements.size, .memoryTypeIndex = index };
            VkDeviceMemory memory;
            CHECK(AllocateMemory, device, &info, NULL, &memory);
            return memory;
        }
    }
    fprintf(stderr, "No memory type for flags %#x\n", flags);
    exit(1);
}

/* IMPLEMENTED: main */
int main(void)
{
    /* Identify the sole Vulkan device and find a graphics queue without creating a window. */
    loader = dlopen("libvulkan.so.1", RTLD_NOW);
    if (!loader) {
        fprintf(stderr, "%s\n", dlerror());
        return 1;
    }
    VkInstanceCreateInfo startup = { .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO };
    VkInstance instance;
    CHECK(CreateInstance, &startup, NULL, &instance);
    uint32_t count = 1;
    VkPhysicalDevice physical;
    CHECK(EnumeratePhysicalDevices, instance, &count, &physical);
    if (!count) {
        fprintf(stderr, "No physical device\n");
        return 1;
    }
    VkPhysicalDeviceProperties properties;
    CALL(GetPhysicalDeviceProperties)(physical, &properties);
    printf("device=%s vendor=%#x type=%u driver=%u\n", properties.deviceName,
           properties.vendorID, properties.deviceType, properties.driverVersion);
    VkQueueFamilyProperties families[32];
    count = 32;
    CALL(GetPhysicalDeviceQueueFamilyProperties)(physical, &count, families);
    uint32_t family = 0;
    while (family < count && !(families[family].queueFlags & VK_QUEUE_GRAPHICS_BIT))
        ++family;
    if (family == count) {
        fprintf(stderr, "No graphics queue\n");
        return 1;
    }
    float priority = 1;
    VkDeviceQueueCreateInfo queue_info = { .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
        .queueFamilyIndex = family, .queueCount = 1, .pQueuePriorities = &priority };
    VkDeviceCreateInfo device_info = { .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO,
        .queueCreateInfoCount = 1, .pQueueCreateInfos = &queue_info };
    VkDevice device;
    CHECK(CreateDevice, physical, &device_info, NULL, &device);
    VkQueue queue;
    CALL(GetDeviceQueue)(device, family, 0, &queue);

    /* Allocate an optimal image for the render pass and a coherent buffer for the CPU. */
    enum { SIDE = 32, BYTES = SIDE * SIDE * 4 };
    VkImageCreateInfo image_info = { .sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO,
        .imageType = VK_IMAGE_TYPE_2D, .format = VK_FORMAT_R8G8B8A8_UNORM,
        .extent = {SIDE, SIDE, 1}, .mipLevels = 1, .arrayLayers = 1, .samples = VK_SAMPLE_COUNT_1_BIT,
        .tiling = VK_IMAGE_TILING_OPTIMAL, .usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT };
    VkImage image;
    CHECK(CreateImage, device, &image_info, NULL, &image);
    VkPhysicalDeviceMemoryProperties memory;
    VkMemoryRequirements requirements;
    CALL(GetPhysicalDeviceMemoryProperties)(physical, &memory);
    CALL(GetImageMemoryRequirements)(device, image, &requirements);
    VkDeviceMemory pixels = allocate(device, memory, requirements, VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT);
    CHECK(BindImageMemory, device, image, pixels, 0);
    VkImageViewCreateInfo view_info = { .sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
        .image = image, .viewType = VK_IMAGE_VIEW_TYPE_2D, .format = image_info.format,
        .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1} };
    VkImageView view;
    CHECK(CreateImageView, device, &view_info, NULL, &view);
    VkBufferCreateInfo buffer_info = { .sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,
        .size = BYTES, .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT };
    VkBuffer buffer;
    CHECK(CreateBuffer, device, &buffer_info, NULL, &buffer);
    CALL(GetBufferMemoryRequirements)(device, buffer, &requirements);
    VkDeviceMemory staging = allocate(device, memory, requirements,
        VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT);
    CHECK(BindBufferMemory, device, buffer, staging, 0);

    /* Clear the attachment and make the color writes visible to the image copy. */
    VkAttachmentDescription attachment = { .format = image_info.format, .samples = VK_SAMPLE_COUNT_1_BIT,
        .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR, .storeOp = VK_ATTACHMENT_STORE_OP_STORE,
        .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE, .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
        .finalLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL };
    VkAttachmentReference color = {0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
    VkSubpassDescription subpass = { .pipelineBindPoint = VK_PIPELINE_BIND_POINT_GRAPHICS,
        .colorAttachmentCount = 1, .pColorAttachments = &color };
    VkSubpassDependency dependency = { .srcSubpass = 0, .dstSubpass = VK_SUBPASS_EXTERNAL,
        .srcStageMask = VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, .dstStageMask = VK_PIPELINE_STAGE_TRANSFER_BIT,
        .srcAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT, .dstAccessMask = VK_ACCESS_TRANSFER_READ_BIT };
    VkRenderPassCreateInfo pass_info = { .sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,
        .attachmentCount = 1, .pAttachments = &attachment, .subpassCount = 1, .pSubpasses = &subpass,
        .dependencyCount = 1, .pDependencies = &dependency };
    VkRenderPass pass;
    CHECK(CreateRenderPass, device, &pass_info, NULL, &pass);
    VkFramebufferCreateInfo framebuffer_info = { .sType = VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,
        .renderPass = pass, .attachmentCount = 1, .pAttachments = &view, .width = SIDE, .height = SIDE, .layers = 1 };
    VkFramebuffer framebuffer;
    CHECK(CreateFramebuffer, device, &framebuffer_info, NULL, &framebuffer);
    VkCommandPoolCreateInfo pool_info = { .sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO, .queueFamilyIndex = family };
    VkCommandPool pool;
    CHECK(CreateCommandPool, device, &pool_info, NULL, &pool);
    VkCommandBufferAllocateInfo commands_info = { .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
        .commandPool = pool, .commandBufferCount = 1, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY };
    VkCommandBuffer commands;
    CHECK(AllocateCommandBuffers, device, &commands_info, &commands);
    VkCommandBufferBeginInfo begin = { .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO };
    CHECK(BeginCommandBuffer, commands, &begin);
    VkClearValue clear = { .color.float32 = {17 / 255.f, 83 / 255.f, 207 / 255.f, 1} };
    VkRenderPassBeginInfo render = { .sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,
        .renderPass = pass, .framebuffer = framebuffer, .renderArea.extent = {SIDE, SIDE},
        .clearValueCount = 1, .pClearValues = &clear };
    CALL(CmdBeginRenderPass)(commands, &render, VK_SUBPASS_CONTENTS_INLINE);
    CALL(CmdEndRenderPass)(commands);
    VkBufferImageCopy copy = { .imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1}, .imageExtent = image_info.extent };
    CALL(CmdCopyImageToBuffer)(commands, image, attachment.finalLayout, buffer, 1, &copy);

    /* Wait for the copy and compare every RGBA pixel before reporting the device type. */
    VkMemoryBarrier barrier = { .sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER,
        .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT, .dstAccessMask = VK_ACCESS_HOST_READ_BIT };
    CALL(CmdPipelineBarrier)(commands, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
                             0, 1, &barrier, 0, NULL, 0, NULL);
    CHECK(EndCommandBuffer, commands);
    VkSubmitInfo submit = { .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &commands };
    CHECK(QueueSubmit, queue, 1, &submit, VK_NULL_HANDLE);
    CHECK(QueueWaitIdle, queue);
    void *mapped;
    CHECK(MapMemory, device, staging, 0, BYTES, 0, &mapped);
    const unsigned char expected[] = {17, 83, 207, 255};
    for (size_t offset = 0; offset < BYTES; offset += 4) {
        if (memcmp((unsigned char *)mapped + offset, expected, 4)) {
            fprintf(stderr, "Wrong color at pixel %zu\n", offset / 4);
            return 1;
        }
    }
    CALL(UnmapMemory)(device, staging);
    CALL(DestroyCommandPool)(device, pool, NULL);
    CALL(DestroyFramebuffer)(device, framebuffer, NULL);
    CALL(DestroyRenderPass)(device, pass, NULL);
    CALL(DestroyImageView)(device, view, NULL);
    CALL(DestroyImage)(device, image, NULL);
    CALL(DestroyBuffer)(device, buffer, NULL);
    CALL(FreeMemory)(device, staging, NULL);
    CALL(FreeMemory)(device, pixels, NULL);
    CALL(DestroyDevice)(device, NULL);
    CALL(DestroyInstance)(instance, NULL);
    dlclose(loader);
    printf("vulkan-pixels=pass vendor=%#x type=%u device=%s\n", properties.vendorID, properties.deviceType, properties.deviceName);
    return 0;
}
