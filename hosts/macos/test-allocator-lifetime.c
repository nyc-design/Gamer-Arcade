/* Run against the packaged KosmicKrisp driver with LIMINA_KK_ALLOC_STATS=8.
 * The first eight recordings must own eight distinct allocators before submission. */
#include <stdio.h>
#include <vulkan/vulkan.h>

#define CHECK(call) do { VkResult result = (call); if (result != VK_SUCCESS) { \
   fprintf(stderr, "%s returned %d\n", #call, result); return 1; } } while (0)

int main(void)
{
   VkApplicationInfo app = {.sType = VK_STRUCTURE_TYPE_APPLICATION_INFO, .apiVersion = VK_API_VERSION_1_2};
   VkInstanceCreateInfo setup = {.sType = VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO, .pApplicationInfo = &app};
   VkInstance instance;
   CHECK(vkCreateInstance(&setup, NULL, &instance));
   uint32_t count = 1;
   VkPhysicalDevice gpu;
   CHECK(vkEnumeratePhysicalDevices(instance, &count, &gpu));
   if (count != 1)
      return 1;
   float priority = 1;
   VkDeviceQueueCreateInfo family = {.sType = VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO,
                                     .queueCount = 1, .pQueuePriorities = &priority};
   VkPhysicalDeviceTimelineSemaphoreFeatures timeline = {
      .sType = VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_TIMELINE_SEMAPHORE_FEATURES, .timelineSemaphore = VK_TRUE};
   VkDeviceCreateInfo request = {.sType = VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO, .pNext = &timeline,
                                 .queueCreateInfoCount = 1, .pQueueCreateInfos = &family};
   VkDevice device;
   CHECK(vkCreateDevice(gpu, &request, NULL, &device));
   VkQueue queue;
   vkGetDeviceQueue(device, 0, 0, &queue);
   VkCommandPoolCreateInfo create = {.sType = VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
   VkCommandPool pool;
   CHECK(vkCreateCommandPool(device, &create, NULL, &pool));
   VkCommandBuffer commands[9];
   VkCommandBufferAllocateInfo allocate = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO,
                                           .commandPool = pool, .commandBufferCount = 9};
   CHECK(vkAllocateCommandBuffers(device, &allocate, commands));
   VkCommandBufferBeginInfo begin = {.sType = VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
   for (unsigned index = 0; index < 8; ++index) {
      CHECK(vkBeginCommandBuffer(commands[index], &begin));
      CHECK(vkEndCommandBuffer(commands[index]));
   }

   /* Only this thread can signal the semaphore. Acquiring command 9 must not
    * require one of the first eight commands to finish. */
   VkSemaphoreTypeCreateInfo type = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_TYPE_CREATE_INFO,
                                     .semaphoreType = VK_SEMAPHORE_TYPE_TIMELINE};
   VkSemaphoreCreateInfo semaphore = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_CREATE_INFO, .pNext = &type};
   VkSemaphore gate;
   CHECK(vkCreateSemaphore(device, &semaphore, NULL, &gate));
   uint64_t value = 1;
   VkPipelineStageFlags stage = VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT;
   VkTimelineSemaphoreSubmitInfo wait = {.sType = VK_STRUCTURE_TYPE_TIMELINE_SEMAPHORE_SUBMIT_INFO,
                                         .waitSemaphoreValueCount = 1, .pWaitSemaphoreValues = &value};
   VkSubmitInfo submit = {.sType = VK_STRUCTURE_TYPE_SUBMIT_INFO, .pNext = &wait,
                          .waitSemaphoreCount = 1, .pWaitSemaphores = &gate, .pWaitDstStageMask = &stage,
                          .commandBufferCount = 8, .pCommandBuffers = commands};
   CHECK(vkQueueSubmit(queue, 1, &submit, VK_NULL_HANDLE));
   CHECK(vkBeginCommandBuffer(commands[8], &begin));
   CHECK(vkEndCommandBuffer(commands[8]));
   VkSemaphoreSignalInfo signal = {.sType = VK_STRUCTURE_TYPE_SEMAPHORE_SIGNAL_INFO,
                                   .semaphore = gate, .value = value};
   CHECK(vkSignalSemaphore(device, &signal));
   CHECK(vkQueueWaitIdle(queue));
   CHECK(vkResetCommandPool(device, pool, 0));
   vkDestroySemaphore(device, gate, NULL);
   vkDestroyCommandPool(device, pool, NULL);
   vkDestroyDevice(device, NULL);
   vkDestroyInstance(instance, NULL);
   return 0;
}
