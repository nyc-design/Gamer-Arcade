#include <IOSurface/IOSurfaceRef.h>
#include "virgl_context.h"
#include "virglrenderer.h"
#include "content-vert.h"
#include "content-frag.h"
#define CHECK(call)                                                                                          \
   do {                                                                                                      \
      VkResult result = (call);                                                                              \
      if (result != VK_SUCCESS) {                                                                            \
         printf("%s failed: %d\n", #call, result);                                                           \
         return BROKEN;                                                                                      \
      }                                                                                                      \
   } while (0)
#define REQUIRE(condition)                                                                                   \
   do {                                                                                                      \
      if (!(condition)) {                                                                                    \
         printf("failed: %s\n", #condition);                                                                 \
         return BROKEN;                                                                                      \
      }                                                                                                      \
   } while (0)

/* IMPLEMENTED: shared_image_content */
/* Check the native LINEAR modifier across two Venus contexts. flags selects ordinary or extended mutable usage. */
static int shared_image_content(VkImageCreateFlags flags) {
   struct virgl_context_blob blob = {0};
   VkSubresourceLayout plane = {0};
   VkDevice producer = VK_NULL_HANDLE;
   VkDeviceSize exported_size = 0;
   const VkFormat format = BGRA;
   const VkImageUsageFlags usage = S | TS | TD | CA | IA;
   const uint64_t linear = 0;
   const uint32_t resource = 73;
   const bool iosurface = vkr_iosurface_windows_wanted();
   for (int importing = 0; importing <= 1; importing++) {
      if (importing)
         setup();
      /* Require a hardware Vulkan device, a native BGRA LINEAR modifier and the attachment features used by the four cases. */
      VkDevice device = dev->base.handle.device;
      REQUIRE(device && device != producer);
      REQUIRE(props.deviceType == VK_PHYSICAL_DEVICE_TYPE_INTEGRATED_GPU ||
              props.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU);
      REQUIRE(pdev->EXT_image_drm_format_modifier && pdev->is_metal_export_supported);
      VkDrmFormatModifierPropertiesEXT modifiers[16];
      VkDrmFormatModifierPropertiesListEXT list = {
          .sType = VK_STRUCTURE_TYPE_DRM_FORMAT_MODIFIER_PROPERTIES_LIST_EXT,
          .drmFormatModifierCount = 16,
          .pDrmFormatModifierProperties = modifiers};
      VkFormatProperties2 properties = {.sType = VK_STRUCTURE_TYPE_FORMAT_PROPERTIES_2, .pNext = &list};
      pdev->proc_table.GetPhysicalDeviceFormatProperties2(pdev->base.handle.physical_device, format,
                                                          &properties);
      bool supported = false;
      for (uint32_t index = 0; index < list.drmFormatModifierCount; index++)
         supported |=
             modifiers[index].drmFormatModifier == linear &&
             modifiers[index].drmFormatModifierPlaneCount == 1 &&
             (modifiers[index].drmFormatModifierTilingFeatures & VK_FORMAT_FEATURE_COLOR_ATTACHMENT_BIT);
      REQUIRE(supported);
      printf("device=%s type=%d importing=%d flags=%x\n", props.deviceName, props.deviceType, importing,
             flags);

      /* Ask Venus for the guest DMA-BUF properties and compare pre-creation memory requirements with the image Venus creates. */
      VkPhysicalDeviceImageDrmFormatModifierInfoEXT modifier = {
          .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_DRM_FORMAT_MODIFIER_INFO_EXT};
      VkPhysicalDeviceExternalImageFormatInfo external = {
          .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_EXTERNAL_IMAGE_FORMAT_INFO,
          .pNext = &modifier,
          .handleType = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT};
      VkPhysicalDeviceImageFormatInfo2 query = {.sType =
                                                    VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_IMAGE_FORMAT_INFO_2,
                                                .pNext = &external,
                                                .format = format,
                                                .type = VK_IMAGE_TYPE_2D,
                                                .tiling = DRM,
                                                .usage = usage,
                                                .flags = flags};
      VkExternalImageFormatProperties handles = {.sType = VK_STRUCTURE_TYPE_EXTERNAL_IMAGE_FORMAT_PROPERTIES};
      VkImageFormatProperties2 answer = {.sType = VK_STRUCTURE_TYPE_IMAGE_FORMAT_PROPERTIES_2,
                                         .pNext = &handles};
      struct vn_command_vkGetPhysicalDeviceImageFormatProperties2 request = {
          .physicalDevice = (VkPhysicalDevice)pdev,
          .pImageFormatInfo = &query,
          .pImageFormatProperties = &answer};
      D->dispatch_vkGetPhysicalDeviceImageFormatProperties2(D, &request);
      CHECK(request.ret);
      REQUIRE(answer.imageFormatProperties.maxArrayLayers == 1);
      VkExternalMemoryProperties caps = handles.externalMemoryProperties;
      printf("query handle=%x features=%x compatible=%x\n", external.handleType, caps.externalMemoryFeatures,
             caps.compatibleHandleTypes);
      REQUIRE(caps.compatibleHandleTypes & VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT);
      REQUIRE(caps.exportFromImportedHandleTypes & VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT);
      REQUIRE(caps.externalMemoryFeatures & VK_EXTERNAL_MEMORY_FEATURE_IMPORTABLE_BIT);
      REQUIRE(caps.externalMemoryFeatures & VK_EXTERNAL_MEMORY_FEATURE_EXPORTABLE_BIT);
      VkImageDrmFormatModifierListCreateInfoEXT choices = {
          .sType = VK_STRUCTURE_TYPE_IMAGE_DRM_FORMAT_MODIFIER_LIST_CREATE_INFO_EXT,
          .drmFormatModifierCount = 1,
          .pDrmFormatModifiers = &linear};
      VkImageDrmFormatModifierExplicitCreateInfoEXT explicit_layout = {
          .sType = VK_STRUCTURE_TYPE_IMAGE_DRM_FORMAT_MODIFIER_EXPLICIT_CREATE_INFO_EXT,
          .drmFormatModifierPlaneCount = 1,
          .pPlaneLayouts = &plane};
      VkExternalMemoryImageCreateInfo share = {.sType = VK_STRUCTURE_TYPE_EXTERNAL_MEMORY_IMAGE_CREATE_INFO,
                                               .pNext =
                                                   importing ? (void *)&explicit_layout : (void *)&choices,
                                               .handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT};
      VkImageCreateInfo info = image_info(format, DRM, usage);
      info.pNext = &share;
      info.extent.width = 61;
      info.flags = flags;
      VkMemoryRequirements2 predicted = {.sType = VK_STRUCTURE_TYPE_MEMORY_REQUIREMENTS_2};
      if (!importing) {
         VkDeviceImageMemoryRequirements description = {
             .sType = VK_STRUCTURE_TYPE_DEVICE_IMAGE_MEMORY_REQUIREMENTS, .pCreateInfo = &info};
         struct vn_command_vkGetDeviceImageMemoryRequirements requirements = {
             .device = (VkDevice)dev, .pInfo = &description, .pMemoryRequirements = &predicted};
         D->dispatch_vkGetDeviceImageMemoryRequirements(D, &requirements);
         share.handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
      }
      VkResult created;
      struct vkr_image *shared = create_image(&info, &created);
      REQUIRE(shared && created == VK_SUCCESS);
      VkImage image = shared->base.handle.image;
      VkMemoryRequirements memory = image_requirements(shared);
      REQUIRE(memory.size && memory.memoryTypeBits);
      if (!importing) {
         REQUIRE(memory.size == predicted.memoryRequirements.size);
         REQUIRE(memory.alignment == predicted.memoryRequirements.alignment);
         REQUIRE(memory.memoryTypeBits == predicted.memoryRequirements.memoryTypeBits);
      }

      /* The second context must use the producer's storage and a compatible memory type. */
      if (importing) {
         REQUIRE(memory.size == exported_size);
         void *storage = iosurface ? blob.u.iosurface : blob.u.metal_heap;
         REQUIRE(vkr_context_import_resource_metal_shared(ctx, resource, blob.type, storage, memory.size));
         const struct vkr_resource *imported = vkr_context_get_resource(ctx, resource);
         REQUIRE(imported && imported->fd_type == blob.type);
         REQUIRE((iosurface ? imported->u.iosurface : imported->u.metal_heap) == storage);
         VkMemoryResourcePropertiesMESA properties = {.sType = VK_STRUCTURE_TYPE_MEMORY_RESOURCE_PROPERTIES_MESA};
         struct vn_command_vkGetMemoryResourcePropertiesMESA resource_query = {
             .device = (VkDevice)dev, .resourceId = resource, .pMemoryResourceProperties = &properties};
         D->dispatch_vkGetMemoryResourcePropertiesMESA(D, &resource_query);
         CHECK(resource_query.ret);
         memory.memoryTypeBits &= properties.memoryTypeBits;
         REQUIRE(memory.memoryTypeBits);
      }
      VkImportMemoryResourceInfoMESA receive = {.sType = VK_STRUCTURE_TYPE_IMPORT_MEMORY_RESOURCE_INFO_MESA,
                                                .resourceId = resource};
      VkExportMemoryAllocateInfo send = {.sType = VK_STRUCTURE_TYPE_EXPORT_MEMORY_ALLOCATE_INFO,
                                         .handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT};
      VkMemoryDedicatedAllocateInfo dedicated = {.sType = VK_STRUCTURE_TYPE_MEMORY_DEDICATED_ALLOCATE_INFO,
                                                 .image = (VkImage)shared,
                                                 .pNext = importing ? (void *)&receive : (void *)&send};
      VkMemoryAllocateInfo allocation = {.sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
                                         .pNext = &dedicated,
                                         .allocationSize = memory.size,
                                         .memoryTypeIndex = memory_type(memory.memoryTypeBits, 0)};
      uint64_t id = next_id++;
      VkDeviceMemory handle = (VkDeviceMemory)(uintptr_t)id;
      struct vn_command_vkAllocateMemory allocate_memory = {
          .device = (VkDevice)dev, .pAllocateInfo = &allocation, .pMemory = &handle};
      D->dispatch_vkAllocateMemory(D, &allocate_memory);
      CHECK(allocate_memory.ret);
      struct vkr_device_memory *backing = object(id);
      REQUIRE(backing);
      CHECK(bind_image(shared, backing, 0, NULL));
      if (!importing) {
         producer = device;
         exported_size = memory.size;
         REQUIRE(vkr_context_create_resource(ctx, resource, id, memory.size,
                                             VIRGL_RENDERER_BLOB_FLAG_USE_SHAREABLE, &blob));
         if (iosurface) {
            REQUIRE(blob.type == VIRGL_RESOURCE_IOSURFACE && blob.u.iosurface);
            REQUIRE(backing->iosurface == blob.u.iosurface);
         } else {
            REQUIRE(blob.type == VIRGL_RESOURCE_METAL_HEAP && blob.u.metal_heap);
         }
         VkImageSubresource sub = {.aspectMask = VK_IMAGE_ASPECT_MEMORY_PLANE_0_BIT_EXT};
         dev->proc_table.GetImageSubresourceLayout(device, image, &sub, &plane);
         printf("rowPitch=%llu size=%llu\n", plane.rowPitch, memory.size);
         REQUIRE(plane.rowPitch > 61 * 4);
         if (iosurface) {
            REQUIRE(!plane.offset && IOSurfaceGetBytesPerRow(blob.u.iosurface) == plane.rowPitch);
            REQUIRE(IOSurfaceGetHeight(blob.u.iosurface) == info.extent.height);
            REQUIRE(IOSurfaceGetAllocSize(blob.u.iosurface) >= memory.size);
         }
         plane.size = plane.arrayPitch = plane.depthPitch = 0;
      } else if (iosurface) {
         REQUIRE(backing->iosurface == blob.u.iosurface);
      }
      /* Draw an asymmetric pattern on the producer and read the imported input attachment without clearing it, using an sRGB view for mutable images. */
      VkImageViewCreateInfo view_info = {.sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO,
                                         .image = image,
                                         .viewType = VK_IMAGE_VIEW_TYPE_2D,
                                         .format = importing && flags ? VK_FORMAT_B8G8R8A8_SRGB : format,
                                         .subresourceRange = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1}};
      VkImageView view;
      CHECK(dev->proc_table.CreateImageView(device, &view_info, NULL, &view));
      dedicated.pNext = NULL;
      allocation.pNext = &dedicated;
      // Write known pixels to the bound image and read them in the next subpass through an input attachment.
      VkImage destination;
      VkImageView output;
      VkDeviceMemory destination_memory;
      info.tiling = VK_IMAGE_TILING_OPTIMAL;
      info.pNext = NULL;
      info.flags = 0;
      info.usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT | VK_IMAGE_USAGE_TRANSFER_SRC_BIT;
      CHECK(dev->proc_table.CreateImage(device, &info, NULL, &destination));
      dev->proc_table.GetImageMemoryRequirements(device, destination, &memory);
      dedicated.image = destination;
      allocation.allocationSize = memory.size;
      allocation.memoryTypeIndex = __builtin_ctz(memory.memoryTypeBits);
      CHECK(dev->proc_table.AllocateMemory(device, &allocation, NULL, &destination_memory));
      CHECK(dev->proc_table.BindImageMemory(device, destination, destination_memory, 0));
      view_info.image = destination;
      view_info.format = format;
      CHECK(dev->proc_table.CreateImageView(device, &view_info, NULL, &output));
      VkAttachmentDescription attachments[2] = {{.format = format,
                                                 .samples = 1,
                                                 .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR,
                                                 .storeOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
                                                 .stencilLoadOp = VK_ATTACHMENT_LOAD_OP_DONT_CARE,
                                                 .stencilStoreOp = VK_ATTACHMENT_STORE_OP_DONT_CARE,
                                                 .finalLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL}};
      attachments[1] = attachments[0];
      if (importing && flags)
         attachments[0].format = VK_FORMAT_B8G8R8A8_SRGB;
      attachments[1].storeOp = VK_ATTACHMENT_STORE_OP_STORE;
      attachments[1].finalLayout = VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL;
      // Load on the importer. A separate allocation or a repeated clear cannot supply the original color.
      attachments[0].storeOp = VK_ATTACHMENT_STORE_OP_STORE;
      if (importing) {
         attachments[0].loadOp =
             getenv("GAMER_TEST_CORRUPT_IMPORT") ? VK_ATTACHMENT_LOAD_OP_CLEAR : VK_ATTACHMENT_LOAD_OP_LOAD;
         attachments[0].initialLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL;
      }
      VkAttachmentReference first = {0, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL},
                            input_reference = {0, VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL},
                            second = {1, VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL};
      VkSubpassDescription passes[2] = {{.colorAttachmentCount = 1, .pColorAttachments = &first},
                                        {.inputAttachmentCount = 1,
                                         .pInputAttachments = &input_reference,
                                         .colorAttachmentCount = 1,
                                         .pColorAttachments = &second}};
      VkSubpassDependency dependencies[2] = {
          {0, 1, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, VK_PIPELINE_STAGE_FRAGMENT_SHADER_BIT,
           VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT, VK_ACCESS_INPUT_ATTACHMENT_READ_BIT,
           VK_DEPENDENCY_BY_REGION_BIT},
          {1, VK_SUBPASS_EXTERNAL, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT,
           VK_PIPELINE_STAGE_TRANSFER_BIT, VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT, VK_ACCESS_TRANSFER_READ_BIT,
           0}};
      VkRenderPassCreateInfo render_info = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_CREATE_INFO,
                                            .attachmentCount = 2,
                                            .pAttachments = attachments,
                                            .subpassCount = 2,
                                            .pSubpasses = passes,
                                            .dependencyCount = 2,
                                            .pDependencies = dependencies};
      VkRenderPass render;
      CHECK(dev->proc_table.CreateRenderPass(device, &render_info, NULL, &render));
      VkImageView views[] = {view, output};
      VkFramebufferCreateInfo frame_info = {.sType = VK_STRUCTURE_TYPE_FRAMEBUFFER_CREATE_INFO,
                                            .renderPass = render,
                                            .attachmentCount = 2,
                                            .pAttachments = views,
                                            .width = 61,
                                            .height = 64,
                                            .layers = 1};
      VkFramebuffer frame;
      CHECK(dev->proc_table.CreateFramebuffer(device, &frame_info, NULL, &frame));
      VkDescriptorSetLayoutBinding binding = {0, VK_DESCRIPTOR_TYPE_INPUT_ATTACHMENT, 1,
                                              VK_SHADER_STAGE_FRAGMENT_BIT, NULL};
      VkDescriptorSetLayoutCreateInfo layout_info = {.sType =
                                                         VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO,
                                                     .bindingCount = 1,
                                                     .pBindings = &binding};
      VkDescriptorSetLayout layout;
      CHECK(dev->proc_table.CreateDescriptorSetLayout(device, &layout_info, NULL, &layout));
      VkDescriptorPoolSize poolsize = {binding.descriptorType, 1};
      VkDescriptorPoolCreateInfo pool_info = {.sType = VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO,
                                              .maxSets = 1,
                                              .poolSizeCount = 1,
                                              .pPoolSizes = &poolsize};
      VkDescriptorPool pool;
      CHECK(dev->proc_table.CreateDescriptorPool(device, &pool_info, NULL, &pool));
      VkDescriptorSetAllocateInfo set_info = {.sType = VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO,
                                              .descriptorPool = pool,
                                              .descriptorSetCount = 1,
                                              .pSetLayouts = &layout};
      VkDescriptorSet set;
      CHECK(dev->proc_table.AllocateDescriptorSets(device, &set_info, &set));
      VkDescriptorImageInfo source = {.imageView = view, .imageLayout = input_reference.layout};
      VkWriteDescriptorSet write = {.sType = VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET,
                                    .dstSet = set,
                                    .descriptorCount = 1,
                                    .descriptorType = binding.descriptorType,
                                    .pImageInfo = &source};
      dev->proc_table.UpdateDescriptorSets(device, 1, &write, 0, NULL);
      VkPipelineLayoutCreateInfo pipeline_layout_info = {.sType =
                                                             VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO,
                                                         .setLayoutCount = 1,
                                                         .pSetLayouts = &layout};
      VkPipelineLayout pipeline_layout;
      CHECK(dev->proc_table.CreatePipelineLayout(device, &pipeline_layout_info, NULL, &pipeline_layout));
      VkPipelineShaderStageCreateInfo stages[2] = {
          {.sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,
           .stage = VK_SHADER_STAGE_VERTEX_BIT,
           .pName = "main"}};
      stages[1] = stages[0];
      stages[1].stage = VK_SHADER_STAGE_FRAGMENT_BIT;
      VkShaderModuleCreateInfo shader = {.sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
                                         .codeSize = sizeof(vertexCode),
                                         .pCode = vertexCode};
      CHECK(dev->proc_table.CreateShaderModule(device, &shader, NULL, &stages[0].module));
      shader.pCode = fragmentCode;
      shader.codeSize = sizeof(fragmentCode);
      CHECK(dev->proc_table.CreateShaderModule(device, &shader, NULL, &stages[1].module));
      VkPipelineVertexInputStateCreateInfo vertex = {
          .sType = VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO};
      VkPipelineInputAssemblyStateCreateInfo assembly = {
          .sType = VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,
          .topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST};
      VkViewport viewport = {0, 0, 61, 64, 0, 1};
      VkRect2D area = {{0, 0}, {61, 64}};
      VkPipelineViewportStateCreateInfo region = {.sType =
                                                      VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,
                                                  .viewportCount = 1,
                                                  .pViewports = &viewport,
                                                  .scissorCount = 1,
                                                  .pScissors = &area};
      VkPipelineRasterizationStateCreateInfo raster = {
          .sType = VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO, .lineWidth = 1};
      VkPipelineMultisampleStateCreateInfo samples = {
          .sType = VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO, .rasterizationSamples = 1};
      VkPipelineColorBlendAttachmentState blend = {.colorWriteMask = 15};
      VkPipelineColorBlendStateCreateInfo colors = {
          .sType = VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,
          .attachmentCount = 1,
          .pAttachments = &blend};
      VkGraphicsPipelineCreateInfo pipeline_info = {.sType = VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,
                                                    .stageCount = 2,
                                                    .pStages = stages,
                                                    .pVertexInputState = &vertex,
                                                    .pInputAssemblyState = &assembly,
                                                    .pViewportState = &region,
                                                    .pRasterizationState = &raster,
                                                    .pMultisampleState = &samples,
                                                    .pColorBlendState = &colors,
                                                    .layout = pipeline_layout,
                                                    .renderPass = render,
                                                    .subpass = 1};
      VkPipeline pipeline;
      CHECK(dev->proc_table.CreateGraphicsPipelines(device, VK_NULL_HANDLE, 1, &pipeline_info, NULL,
                                                    &pipeline));
      // Copy the result to CPU-visible memory and compare every pixel against the expected BGRA value.
      VkBufferCreateInfo buffer_info = {.sType = VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO,
                                        .size = 61 * 64 * 4,
                                        .usage = VK_BUFFER_USAGE_TRANSFER_DST_BIT};
      VkBuffer buffer;
      CHECK(dev->proc_table.CreateBuffer(device, &buffer_info, NULL, &buffer));
      dev->proc_table.GetBufferMemoryRequirements(device, buffer, &memory);
      VkPhysicalDeviceMemoryProperties types = pdev->memory_properties;
      allocation.pNext = NULL;
      allocation.allocationSize = memory.size;
      VkMemoryPropertyFlags wanted =
          VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
      for (allocation.memoryTypeIndex = 0; allocation.memoryTypeIndex < types.memoryTypeCount;
           allocation.memoryTypeIndex++)
         if ((memory.memoryTypeBits & (1u << allocation.memoryTypeIndex)) &&
             (types.memoryTypes[allocation.memoryTypeIndex].propertyFlags & wanted) == wanted)
            break;
      if (allocation.memoryTypeIndex == types.memoryTypeCount)
         return BROKEN;
      VkDeviceMemory staging;
      CHECK(dev->proc_table.AllocateMemory(device, &allocation, NULL, &staging));
      CHECK(dev->proc_table.BindBufferMemory(device, buffer, staging, 0));
      VkCommandPoolCreateInfo command_pool_info = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
      VkCommandPool command_pool;
      CHECK(dev->proc_table.CreateCommandPool(device, &command_pool_info, NULL, &command_pool));
      VkCommandBufferAllocateInfo command_info = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
                                                  .commandPool = command_pool,
                                                  .commandBufferCount = 1};
      VkCommandBuffer command;
      CHECK(dev->proc_table.AllocateCommandBuffers(device, &command_info, &command));
      VkCommandBufferBeginInfo begin = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
      CHECK(dev->proc_table.BeginCommandBuffer(command, &begin));
      VkClearValue clears[2] = {{.color.float32 = {128.0f / 255, 0, 0, 1}}, {.color.float32 = {0, 1, 0, 1}}};
      VkRenderPassBeginInfo draw = {.sType = VK_STRUCTURE_TYPE_RENDER_PASS_BEGIN_INFO,
                                    .renderPass = render,
                                    .framebuffer = frame,
                                    .renderArea = area,
                                    .clearValueCount = 2,
                                    .pClearValues = clears};
      VkImageMemoryBarrier ownership = {.sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,
                                        .image = image,
                                        .subresourceRange = view_info.subresourceRange,
                                        .oldLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,
                                        .newLayout = VK_IMAGE_LAYOUT_SHADER_READ_ONLY_OPTIMAL,
                                        .srcQueueFamilyIndex = importing ? VK_QUEUE_FAMILY_EXTERNAL : 0,
                                        .dstQueueFamilyIndex = importing ? 0 : VK_QUEUE_FAMILY_EXTERNAL,
                                        .srcAccessMask = importing ? 0 : VK_ACCESS_MEMORY_WRITE_BIT,
                                        .dstAccessMask = importing ? VK_ACCESS_MEMORY_READ_BIT : 0};

      if (importing) {
         clears[0].color.float32[0] = 0;
         dev->proc_table.CmdPipelineBarrier(command, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
                                            VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, NULL, 0, NULL, 1,
                                            &ownership);
      }
      dev->proc_table.CmdBeginRenderPass(command, &draw, VK_SUBPASS_CONTENTS_INLINE);
      if (!importing) {
         VkClearAttachment green = {.aspectMask = VK_IMAGE_ASPECT_COLOR_BIT,
                                    .clearValue.color.float32 = {0, 1, 0, 1}};
         VkClearRect rect = {.rect = {{5, 7}, {33, 41}}, .layerCount = 1};
         dev->proc_table.CmdClearAttachments(command, 1, &green, 1, &rect);
      }
      dev->proc_table.CmdNextSubpass(command, VK_SUBPASS_CONTENTS_INLINE);
      dev->proc_table.CmdBindPipeline(command, VK_PIPELINE_BIND_POINT_GRAPHICS, pipeline);
      dev->proc_table.CmdBindDescriptorSets(command, VK_PIPELINE_BIND_POINT_GRAPHICS, pipeline_layout, 0, 1,
                                            &set, 0, NULL);
      dev->proc_table.CmdDraw(command, 3, 1, 0, 0);
      dev->proc_table.CmdEndRenderPass(command);
      if (!importing)
         dev->proc_table.CmdPipelineBarrier(command, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT,
                                            VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, 0, 0, NULL, 0, NULL, 1,
                                            &ownership);
      VkBufferImageCopy copy = {.imageSubresource = {VK_IMAGE_ASPECT_COLOR_BIT, 0, 0, 1},
                                .imageExtent = {61, 64, 1}};
      dev->proc_table.CmdCopyImageToBuffer(command, destination, VK_IMAGE_LAYOUT_TRANSFER_SRC_OPTIMAL, buffer,
                                           1, &copy);
      VkMemoryBarrier barrier = {.sType = VK_STRUCTURE_TYPE_MEMORY_BARRIER,
                                 .srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT,
                                 .dstAccessMask = VK_ACCESS_HOST_READ_BIT};
      dev->proc_table.CmdPipelineBarrier(command, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_HOST_BIT,
                                         0, 1, &barrier, 0, NULL, 0, NULL);
      CHECK(dev->proc_table.EndCommandBuffer(command));
      VkQueue graphics;
      dev->proc_table.GetDeviceQueue(device, 0, 0, &graphics);
      VkSubmitInfo submit = {
          .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &command};
      CHECK(dev->proc_table.QueueSubmit(graphics, 1, &submit, VK_NULL_HANDLE));
      CHECK(dev->proc_table.QueueWaitIdle(graphics));
      uint32_t *pixels;
      CHECK(dev->proc_table.MapMemory(device, staging, 0, VK_WHOLE_SIZE, 0, (void **)&pixels));
      int mismatches = 0;
      // Swapping red and blue gives 128 in the ordinary view. The mutable view decodes sRGB 128 to linear 55.
      uint32_t background = importing && flags ? 0xff000037 : 0xff000080;
      for (int pixel = 0; pixel < 61 * 64; pixel++) {
         int column = pixel % 61, row = pixel / 61;
         bool green = column >= 5 && column < 38 && row >= 7 && row < 48;
         mismatches += pixels[pixel] != (green ? 0xff00ff00 : background);
      }
      printf("first=%08x mismatches=%d/3904\n", pixels[0], mismatches);
      dev->proc_table.UnmapMemory(device, staging);
      dev->proc_table.DestroyCommandPool(device, command_pool, NULL);
      dev->proc_table.DestroyBuffer(device, buffer, NULL);
      dev->proc_table.FreeMemory(device, staging, NULL);
      dev->proc_table.DestroyPipeline(device, pipeline, NULL);
      dev->proc_table.DestroyShaderModule(device, stages[0].module, NULL);
      dev->proc_table.DestroyShaderModule(device, stages[1].module, NULL);
      dev->proc_table.DestroyPipelineLayout(device, pipeline_layout, NULL);
      dev->proc_table.DestroyDescriptorPool(device, pool, NULL);
      dev->proc_table.DestroyDescriptorSetLayout(device, layout, NULL);
      dev->proc_table.DestroyFramebuffer(device, frame, NULL);
      dev->proc_table.DestroyRenderPass(device, render, NULL);
      dev->proc_table.DestroyImageView(device, output, NULL);
      dev->proc_table.DestroyImage(device, destination, NULL);
      dev->proc_table.FreeMemory(device, destination_memory, NULL);
      dev->proc_table.DestroyImageView(device, view, NULL);

      /* Reject incorrect pixels and unexpected support for a two-layer modifier image. */
      REQUIRE(mismatches == 0 && !vkr_context_get_fatal(ctx));
      info = image_info(format, DRM, usage);
      info.arrayLayers = 2;
      info.flags = flags;
      info.pNext = &share;
      share.pNext = &choices;
      share.handleTypes = VK_EXTERNAL_MEMORY_HANDLE_TYPE_DMA_BUF_BIT_EXT;
      REQUIRE(!create_image(&info, &created) && created == VK_ERROR_FORMAT_NOT_SUPPORTED &&
              !vkr_context_get_fatal(ctx));
   }
   return WORKS;
}

#undef CHECK
#undef REQUIRE
