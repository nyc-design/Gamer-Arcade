/* Test aid: Vulkan submit-to-wake latency.
 *   empty: vkQueueSubmit with no command buffer and a fence, then vkWaitForFences
 *   draw:  one command buffer drawing a triangle into a 64x64 image (dynamic rendering), fence, wait
 *   batchN: N submits of the draw command buffer, a fence on the last, one wait (time per batch)
 * Prints p50/p95/p99 in microseconds. Loads the Vulkan loader with dlopen (VK_LOADER_PATH overrides).
 * Build: cc -O2 -I<vulkan headers> -o vklat TESTAID-vk-submit-latency.c -ldl   (shaders: vert.h and frag.h, made with glslangValidator -V --vn vert_spv / frag_spv from a full-screen triangle and a constant red) */
#define VK_NO_PROTOTYPES
#include <vulkan/vulkan.h>
#include <dlfcn.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include "vert.h"
#include "frag.h"

static PFN_vkGetInstanceProcAddr gipa;
#define IF(name) PFN_##name name = (PFN_##name)gipa(inst, #name)
#define CHECK(x) do { VkResult r_ = (x); if (r_) { fprintf(stderr, "%s failed: %d\n", #x, r_); exit(1); } } while (0)

static double now_us(void)
{
   struct timespec t;
   clock_gettime(CLOCK_MONOTONIC, &t);
   return t.tv_sec * 1e6 + t.tv_nsec / 1e3;
}

static int cmp(const void *a, const void *b)
{
   double x = *(const double *)a, y = *(const double *)b;
   return x < y ? -1 : x > y;
}

static void report(const char *name, double *v, int n)
{
   qsort(v, n, sizeof(*v), cmp);
   printf("%-8s n=%5d p50=%8.1f p95=%8.1f p99=%8.1f us\n", name, n, v[n / 2], v[n * 95 / 100],
          v[n * 99 / 100]);
}

int main(int argc, char **argv)
{
   const int iters = argc > 1 ? atoi(argv[1]) : 2000;
   const int batch = argc > 2 ? atoi(argv[2]) : 8;
   const char *lib = getenv("VK_LOADER_PATH");
#ifdef __APPLE__
   if (!lib) lib = "libvulkan.1.dylib";
#else
   if (!lib) lib = "libvulkan.so.1";
#endif
   void *h = dlopen(lib, RTLD_NOW);
   if (!h) { fprintf(stderr, "dlopen %s: %s\n", lib, dlerror()); return 1; }
   gipa = (PFN_vkGetInstanceProcAddr)dlsym(h, "vkGetInstanceProcAddr");
   VkInstance inst = VK_NULL_HANDLE;
   IF(vkCreateInstance);
   IF(vkEnumerateInstanceExtensionProperties);
   uint32_t ne = 0;
   vkEnumerateInstanceExtensionProperties(NULL, &ne, NULL);
   VkExtensionProperties *ep = calloc(ne, sizeof(*ep));
   vkEnumerateInstanceExtensionProperties(NULL, &ne, ep);
   const char *iext[1];
   uint32_t niext = 0;
   VkInstanceCreateFlags iflags = 0;
   for (uint32_t i = 0; i < ne; i++)
      if (!strcmp(ep[i].extensionName, VK_KHR_PORTABILITY_ENUMERATION_EXTENSION_NAME)) {
         iext[niext++] = VK_KHR_PORTABILITY_ENUMERATION_EXTENSION_NAME;
         iflags |= VK_INSTANCE_CREATE_ENUMERATE_PORTABILITY_BIT_KHR;
      }
   VkApplicationInfo app = { .sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_3 };
   CHECK(vkCreateInstance(&(VkInstanceCreateInfo){ .sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO,
                                                   .flags = iflags, .pApplicationInfo = &app,
                                                   .enabledExtensionCount = niext,
                                                   .ppEnabledExtensionNames = iext },
                          NULL, &inst));
   IF(vkEnumeratePhysicalDevices); IF(vkGetPhysicalDeviceProperties);
   IF(vkGetPhysicalDeviceQueueFamilyProperties); IF(vkGetPhysicalDeviceMemoryProperties);
   IF(vkCreateDevice); IF(vkGetDeviceQueue); IF(vkCreateCommandPool); IF(vkAllocateCommandBuffers);
   IF(vkBeginCommandBuffer); IF(vkEndCommandBuffer); IF(vkCreateFence); IF(vkResetFences);
   IF(vkWaitForFences); IF(vkQueueSubmit); IF(vkCreateImage); IF(vkGetImageMemoryRequirements);
   IF(vkAllocateMemory); IF(vkBindImageMemory); IF(vkCreateImageView); IF(vkCreateShaderModule);
   IF(vkCreatePipelineLayout); IF(vkCreateGraphicsPipelines); IF(vkCmdBeginRendering);
   IF(vkCmdEndRendering); IF(vkCmdBindPipeline); IF(vkCmdDraw); IF(vkCmdPipelineBarrier);
   IF(vkQueueWaitIdle);

   uint32_t npd = 1;
   VkPhysicalDevice pd;
   vkEnumeratePhysicalDevices(inst, &npd, &pd);
   VkPhysicalDeviceProperties props;
   vkGetPhysicalDeviceProperties(pd, &props);
   printf("device: %s, iterations %d, batch %d\n", props.deviceName, iters, batch);
   uint32_t nq = 0;
   vkGetPhysicalDeviceQueueFamilyProperties(pd, &nq, NULL);
   VkQueueFamilyProperties qf[16];
   vkGetPhysicalDeviceQueueFamilyProperties(pd, &nq, qf);
   uint32_t fam = 0;
   while (fam < nq && !(qf[fam].queueFlags & VK_QUEUE_GRAPHICS_BIT)) fam++;
   float prio = 1;
   VkPhysicalDeviceVulkan13Features f13 = { .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES,
                                            .dynamicRendering = VK_TRUE };
   const char *dext[] = { "VK_KHR_portability_subset" };
   IF(vkEnumerateDeviceExtensionProperties);
   uint32_t nde = 0, has_subset = 0;
   vkEnumerateDeviceExtensionProperties(pd, NULL, &nde, NULL);
   VkExtensionProperties *dep = calloc(nde, sizeof(*dep));
   vkEnumerateDeviceExtensionProperties(pd, NULL, &nde, dep);
   for (uint32_t i = 0; i < nde; i++)
      has_subset |= !strcmp(dep[i].extensionName, dext[0]);
   VkDevice dev;
   CHECK(vkCreateDevice(pd, &(VkDeviceCreateInfo){
      .sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .pNext = &f13, .queueCreateInfoCount = 1,
      .pQueueCreateInfos = &(VkDeviceQueueCreateInfo){ .sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
                                                       .queueFamilyIndex = fam, .queueCount = 1,
                                                       .pQueuePriorities = &prio },
      .enabledExtensionCount = has_subset, .ppEnabledExtensionNames = dext }, NULL, &dev));
   VkQueue q;
   vkGetDeviceQueue(dev, fam, 0, &q);

   VkImage img;
   CHECK(vkCreateImage(dev, &(VkImageCreateInfo){
      .sType = VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO, .imageType = VK_IMAGE_TYPE_2D,
      .format = VK_FORMAT_R8G8B8A8_UNORM, .extent = { 64, 64, 1 }, .mipLevels = 1, .arrayLayers = 1,
      .samples = VK_SAMPLE_COUNT_1_BIT, .tiling = VK_IMAGE_TILING_OPTIMAL,
      .usage = VK_IMAGE_USAGE_COLOR_ATTACHMENT_BIT }, NULL, &img));
   VkMemoryRequirements mr;
   vkGetImageMemoryRequirements(dev, img, &mr);
   VkPhysicalDeviceMemoryProperties mp;
   vkGetPhysicalDeviceMemoryProperties(pd, &mp);
   uint32_t mt = 0;
   while (!(mr.memoryTypeBits & (1u << mt))) mt++;
   VkDeviceMemory mem;
   CHECK(vkAllocateMemory(dev, &(VkMemoryAllocateInfo){ .sType = VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO,
                                                        .allocationSize = mr.size, .memoryTypeIndex = mt },
                          NULL, &mem));
   CHECK(vkBindImageMemory(dev, img, mem, 0));
   VkImageView view;
   CHECK(vkCreateImageView(dev, &(VkImageViewCreateInfo){
      .sType = VK_STRUCTURE_TYPE_IMAGE_VIEW_CREATE_INFO, .image = img, .viewType = VK_IMAGE_VIEW_TYPE_2D,
      .format = VK_FORMAT_R8G8B8A8_UNORM,
      .subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 } }, NULL, &view));

   VkShaderModule vs, fs;
   CHECK(vkCreateShaderModule(dev, &(VkShaderModuleCreateInfo){ .sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
                                                               .codeSize = sizeof(vert_spv), .pCode = vert_spv },
                              NULL, &vs));
   CHECK(vkCreateShaderModule(dev, &(VkShaderModuleCreateInfo){ .sType = VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO,
                                                               .codeSize = sizeof(frag_spv), .pCode = frag_spv },
                              NULL, &fs));
   VkPipelineLayout layout;
   CHECK(vkCreatePipelineLayout(dev, &(VkPipelineLayoutCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO },
                                NULL, &layout));
   VkFormat fmt = VK_FORMAT_R8G8B8A8_UNORM;
   VkPipelineShaderStageCreateInfo stages[2] = {
      { .sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_VERTEX_BIT, .module = vs, .pName = "main" },
      { .sType = VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, .stage = VK_SHADER_STAGE_FRAGMENT_BIT, .module = fs, .pName = "main" },
   };
   VkPipeline pipe;
   CHECK(vkCreateGraphicsPipelines(dev, VK_NULL_HANDLE, 1, &(VkGraphicsPipelineCreateInfo){
      .sType = VK_STRUCTURE_TYPE_GRAPHICS_PIPELINE_CREATE_INFO,
      .pNext = &(VkPipelineRenderingCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_RENDERING_CREATE_INFO,
                                                 .colorAttachmentCount = 1, .pColorAttachmentFormats = &fmt },
      .stageCount = 2, .pStages = stages,
      .pVertexInputState = &(VkPipelineVertexInputStateCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_VERTEX_INPUT_STATE_CREATE_INFO },
      .pInputAssemblyState = &(VkPipelineInputAssemblyStateCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_INPUT_ASSEMBLY_STATE_CREATE_INFO,
                                                                       .topology = VK_PRIMITIVE_TOPOLOGY_TRIANGLE_LIST },
      .pViewportState = &(VkPipelineViewportStateCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_VIEWPORT_STATE_CREATE_INFO,
                                                             .viewportCount = 1, .pViewports = &(VkViewport){ 0, 0, 64, 64, 0, 1 },
                                                             .scissorCount = 1, .pScissors = &(VkRect2D){ { 0, 0 }, { 64, 64 } } },
      .pRasterizationState = &(VkPipelineRasterizationStateCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_RASTERIZATION_STATE_CREATE_INFO,
                                                                       .polygonMode = VK_POLYGON_MODE_FILL, .lineWidth = 1 },
      .pMultisampleState = &(VkPipelineMultisampleStateCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_MULTISAMPLE_STATE_CREATE_INFO,
                                                                   .rasterizationSamples = VK_SAMPLE_COUNT_1_BIT },
      .pColorBlendState = &(VkPipelineColorBlendStateCreateInfo){ .sType = VK_STRUCTURE_TYPE_PIPELINE_COLOR_BLEND_STATE_CREATE_INFO,
                                                                 .attachmentCount = 1,
                                                                 .pAttachments = &(VkPipelineColorBlendAttachmentState){ .colorWriteMask = 0xf } },
      .layout = layout }, NULL, &pipe));

   VkCommandPool pool;
   CHECK(vkCreateCommandPool(dev, &(VkCommandPoolCreateInfo){ .sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO,
                                                              .queueFamilyIndex = fam }, NULL, &pool));
   VkCommandBuffer cb;
   CHECK(vkAllocateCommandBuffers(dev, &(VkCommandBufferAllocateInfo){ .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
                                                                       .commandPool = pool, .level = VK_COMMAND_BUFFER_LEVEL_PRIMARY,
                                                                       .commandBufferCount = 1 }, &cb));
   CHECK(vkBeginCommandBuffer(cb, &(VkCommandBufferBeginInfo){ .sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO,
                                                               .flags = VK_COMMAND_BUFFER_USAGE_SIMULTANEOUS_USE_BIT }));
   vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, VK_PIPELINE_STAGE_COLOR_ATTACHMENT_OUTPUT_BIT, 0, 0, NULL, 0, NULL, 1,
                        &(VkImageMemoryBarrier){ .sType = VK_STRUCTURE_TYPE_IMAGE_MEMORY_BARRIER,
                                                 .dstAccessMask = VK_ACCESS_COLOR_ATTACHMENT_WRITE_BIT,
                                                 .oldLayout = VK_IMAGE_LAYOUT_UNDEFINED,
                                                 .newLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,
                                                 .srcQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED,
                                                 .dstQueueFamilyIndex = VK_QUEUE_FAMILY_IGNORED, .image = img,
                                                 .subresourceRange = { VK_IMAGE_ASPECT_COLOR_BIT, 0, 1, 0, 1 } });
   vkCmdBeginRendering(cb, &(VkRenderingInfo){ .sType = VK_STRUCTURE_TYPE_RENDERING_INFO,
                                               .renderArea = { { 0, 0 }, { 64, 64 } }, .layerCount = 1,
                                               .colorAttachmentCount = 1,
                                               .pColorAttachments = &(VkRenderingAttachmentInfo){
                                                  .sType = VK_STRUCTURE_TYPE_RENDERING_ATTACHMENT_INFO, .imageView = view,
                                                  .imageLayout = VK_IMAGE_LAYOUT_COLOR_ATTACHMENT_OPTIMAL,
                                                  .loadOp = VK_ATTACHMENT_LOAD_OP_CLEAR, .storeOp = VK_ATTACHMENT_STORE_OP_STORE } });
   vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_GRAPHICS, pipe);
   vkCmdDraw(cb, 3, 1, 0, 0);
   vkCmdEndRendering(cb);
   CHECK(vkEndCommandBuffer(cb));

   VkFence fence;
   CHECK(vkCreateFence(dev, &(VkFenceCreateInfo){ .sType = VK_STRUCTURE_TYPE_FENCE_CREATE_INFO }, NULL, &fence));
   double *v = calloc(iters, sizeof(*v));
   VkSubmitInfo empty = { .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO };
   VkSubmitInfo draw = { .sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .commandBufferCount = 1, .pCommandBuffers = &cb };

   for (int pass = 0; pass < 3; pass++) {
      int n = pass == 2 ? iters / batch : iters;
      for (int i = 0; i < n + 20; i++) { /* first 20 are warm-up */
         double t = now_us();
         if (pass == 2) {
            for (int k = 0; k < batch - 1; k++)
               CHECK(vkQueueSubmit(q, 1, &draw, VK_NULL_HANDLE));
            CHECK(vkQueueSubmit(q, 1, &draw, fence));
         } else {
            CHECK(vkQueueSubmit(q, 1, pass ? &draw : &empty, fence));
         }
         CHECK(vkWaitForFences(dev, 1, &fence, VK_TRUE, UINT64_MAX));
         double d = now_us() - t;
         CHECK(vkResetFences(dev, 1, &fence));
         if (i >= 20) v[i - 20] = d;
      }
      char name[16];
      snprintf(name, sizeof(name), "batch%d", batch);
      report(pass == 0 ? "empty" : pass == 1 ? "draw" : name, v, n);
   }
   vkQueueWaitIdle(q);
   return 0;
}
