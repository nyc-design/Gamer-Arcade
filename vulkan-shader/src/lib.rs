//! Vulkan layer that follows the game's picture from the image the emulator renders it into
//! to the draw that puts it in the window. This stage only records what it sees (`trace`).

mod trace;

use ash::vk::{self, Handle};
use std::collections::HashMap;
use std::ffi::{c_char, c_void, CStr, CString};
use std::sync::{Arc, Mutex, MutexGuard, RwLock};

/// `VkLayerInstanceLink` and `VkLayerDeviceLink` from `vk_layer.h`; only the last field differs.
#[repr(C)]
struct Link {
    next: *mut Link,
    instance_lookup: vk::PFN_vkGetInstanceProcAddr,
    device_lookup: Option<vk::PFN_vkGetDeviceProcAddr>,
}

/// `VkLayerInstanceCreateInfo` and `VkLayerDeviceCreateInfo` from `vk_layer.h`, up to the link.
#[repr(C)]
struct LinkInfo {
    structure_type: vk::StructureType,
    next: *mut LinkInfo,
    function: i32,
    link: *mut Link,
}

struct Instance {
    handle: vk::Instance,
    lookup: vk::PFN_vkGetInstanceProcAddr,
}

struct Device {
    lookup: vk::PFN_vkGetDeviceProcAddr,
    core: ash::Device,
    swapchain: ash::khr::swapchain::DeviceFn,
    push: ash::khr::push_descriptor::DeviceFn,
    state: Mutex<trace::State>,
}

static INSTANCES: RwLock<Vec<(usize, Arc<Instance>)>> = RwLock::new(Vec::new());
static DEVICES: RwLock<Option<HashMap<usize, Arc<Device>>>> = RwLock::new(None);

/// The loader stores a pointer to its dispatch table at the start of every dispatchable handle.
/// A device, its queues and its command buffers share one table, so the pointer names the device.
unsafe fn dispatch_key<T: Handle>(handle: T) -> usize {
    *(handle.as_raw() as *const usize)
}

unsafe fn device_of<T: Handle>(handle: T) -> Arc<Device> {
    let key = dispatch_key(handle);
    DEVICES
        .read()
        .unwrap()
        .as_ref()
        .and_then(|devices| devices.get(&key))
        .cloned()
        .expect("unknown Vulkan device")
}

impl Device {
    fn state(&self) -> MutexGuard<'_, trace::State> {
        self.state
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
    }
}

/// Finds the loader's link structure in a creation chain and advances it for the next layer.
unsafe fn take_link(chain: *const c_void, structure_type: vk::StructureType) -> Option<Link> {
    let mut info = chain as *mut LinkInfo;
    while !info.is_null() {
        if (*info).structure_type == structure_type
            && (*info).function == 0
            && !(*info).link.is_null()
        {
            let link = std::ptr::read((*info).link);
            (*info).link = link.next;
            return Some(link);
        }
        info = (*info).next;
    }
    None
}

unsafe fn as_void(function: *const ()) -> vk::PFN_vkVoidFunction {
    std::mem::transmute::<*const (), vk::PFN_vkVoidFunction>(function)
}

unsafe fn slice<'a, T>(pointer: *const T, count: u32) -> &'a [T] {
    if pointer.is_null() || count == 0 {
        &[]
    } else {
        std::slice::from_raw_parts(pointer, count as usize)
    }
}

unsafe extern "system" fn create_instance(
    info: *const vk::InstanceCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::Instance,
) -> vk::Result {
    let Some(link) = take_link(
        (*info).p_next,
        vk::StructureType::LOADER_INSTANCE_CREATE_INFO,
    ) else {
        return vk::Result::ERROR_INITIALIZATION_FAILED;
    };
    let Some(create) = (link.instance_lookup)(vk::Instance::null(), c"vkCreateInstance".as_ptr())
    else {
        return vk::Result::ERROR_INITIALIZATION_FAILED;
    };
    let create: vk::PFN_vkCreateInstance = std::mem::transmute(create);
    let result = create(info, allocator, out);
    if result == vk::Result::SUCCESS {
        let instance = Arc::new(Instance {
            handle: *out,
            lookup: link.instance_lookup,
        });
        INSTANCES
            .write()
            .unwrap()
            .push((dispatch_key(*out), instance));
    }
    result
}

unsafe extern "system" fn destroy_instance(
    handle: vk::Instance,
    allocator: *const vk::AllocationCallbacks,
) {
    let key = dispatch_key(handle);
    let mut instances = INSTANCES.write().unwrap();
    let Some(position) = instances.iter().position(|(other, _)| *other == key) else {
        return;
    };
    let instance = instances.swap_remove(position).1;
    drop(instances);
    if let Some(destroy) = (instance.lookup)(handle, c"vkDestroyInstance".as_ptr()) {
        let destroy: unsafe extern "system" fn(vk::Instance, *const vk::AllocationCallbacks) =
            std::mem::transmute(destroy);
        destroy(handle, allocator);
    }
}

unsafe fn instance_of<T: Handle>(handle: T) -> Option<Arc<Instance>> {
    let key = dispatch_key(handle);
    INSTANCES
        .read()
        .unwrap()
        .iter()
        .find(|(other, _)| *other == key)
        .map(|(_, instance)| instance.clone())
}

unsafe extern "system" fn create_device(
    physical: vk::PhysicalDevice,
    info: *const vk::DeviceCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::Device,
) -> vk::Result {
    let link = take_link((*info).p_next, vk::StructureType::LOADER_DEVICE_CREATE_INFO);
    let (Some(link), Some(instance)) = (link, instance_of(physical)) else {
        return vk::Result::ERROR_INITIALIZATION_FAILED;
    };
    let (Some(lookup), Some(create)) = (
        link.device_lookup,
        (link.instance_lookup)(instance.handle, c"vkCreateDevice".as_ptr()),
    ) else {
        return vk::Result::ERROR_INITIALIZATION_FAILED;
    };
    let create: vk::PFN_vkCreateDevice = std::mem::transmute(create);
    let result = create(physical, info, allocator, out);
    if result != vk::Result::SUCCESS {
        return result;
    }
    let handle = *out;
    // A device older than the version that made a function core only has the extension's name for it.
    let load = |name: &CStr| -> *const c_void {
        for suffix in ["", "KHR", "EXT"] {
            let alias = CString::new([name.to_bytes(), suffix.as_bytes()].concat()).unwrap();
            if let Some(function) = lookup(handle, alias.as_ptr()) {
                return function as *const c_void;
            }
        }
        std::ptr::null()
    };
    let device = Arc::new(Device {
        lookup,
        core: ash::Device::load_with(load, handle),
        swapchain: ash::khr::swapchain::DeviceFn::load(load),
        push: ash::khr::push_descriptor::DeviceFn::load(load),
        state: Mutex::new(trace::State::new()),
    });
    DEVICES
        .write()
        .unwrap()
        .get_or_insert_with(HashMap::new)
        .insert(dispatch_key(handle), device);
    result
}

unsafe extern "system" fn destroy_device(
    handle: vk::Device,
    allocator: *const vk::AllocationCallbacks,
) {
    let key = dispatch_key(handle);
    let device = DEVICES
        .write()
        .unwrap()
        .as_mut()
        .and_then(|devices| devices.remove(&key));
    if let Some(device) = device {
        (device.core.fp_v1_0().destroy_device)(handle, allocator);
    }
}

unsafe extern "system" fn create_swapchain(
    handle: vk::Device,
    info: *const vk::SwapchainCreateInfoKHR,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::SwapchainKHR,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.swapchain.create_swapchain_khr)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        device.state().swapchain_created(*out, &*info);
    }
    result
}

unsafe extern "system" fn get_swapchain_images(
    handle: vk::Device,
    swapchain: vk::SwapchainKHR,
    count: *mut u32,
    images: *mut vk::Image,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.swapchain.get_swapchain_images_khr)(handle, swapchain, count, images);
    if !images.is_null() && (result == vk::Result::SUCCESS || result == vk::Result::INCOMPLETE) {
        device
            .state()
            .swapchain_images(swapchain, slice(images, *count));
    }
    result
}

unsafe extern "system" fn create_image(
    handle: vk::Device,
    info: *const vk::ImageCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::Image,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().create_image)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        let info = &*info;
        device.state().image_created(
            *out,
            info.format,
            info.extent.width,
            info.extent.height,
            info.usage,
            false,
        );
    }
    result
}

unsafe extern "system" fn destroy_image(
    handle: vk::Device,
    image: vk::Image,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    device.state().images.remove(&image);
    (device.core.fp_v1_0().destroy_image)(handle, image, allocator);
}

unsafe extern "system" fn create_image_view(
    handle: vk::Device,
    info: *const vk::ImageViewCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::ImageView,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().create_image_view)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        device.state().views.insert(*out, (*info).image);
    }
    result
}

unsafe extern "system" fn destroy_image_view(
    handle: vk::Device,
    view: vk::ImageView,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    device.state().views.remove(&view);
    (device.core.fp_v1_0().destroy_image_view)(handle, view, allocator);
}

unsafe extern "system" fn create_framebuffer(
    handle: vk::Device,
    info: *const vk::FramebufferCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::Framebuffer,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().create_framebuffer)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS
        && !(*info)
            .flags
            .contains(vk::FramebufferCreateFlags::IMAGELESS)
    {
        let views = slice((*info).p_attachments, (*info).attachment_count).to_vec();
        device.state().framebuffers.insert(*out, views);
    }
    result
}

unsafe extern "system" fn destroy_framebuffer(
    handle: vk::Device,
    framebuffer: vk::Framebuffer,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    device.state().framebuffers.remove(&framebuffer);
    (device.core.fp_v1_0().destroy_framebuffer)(handle, framebuffer, allocator);
}

unsafe extern "system" fn create_graphics_pipelines(
    handle: vk::Device,
    cache: vk::PipelineCache,
    count: u32,
    infos: *const vk::GraphicsPipelineCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::Pipeline,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().create_graphics_pipelines)(
        handle, cache, count, infos, allocator, out,
    );
    if result == vk::Result::SUCCESS {
        let mut state = device.state();
        for (info, pipeline) in slice(infos, count).iter().zip(slice(out, count)) {
            let dynamic = info.p_dynamic_state.as_ref().map_or(&[][..], |dynamic| {
                slice(dynamic.p_dynamic_states, dynamic.dynamic_state_count)
            });
            let is_dynamic =
                |wanted: &[vk::DynamicState]| dynamic.iter().any(|state| wanted.contains(state));
            let fixed = info.p_viewport_state.as_ref();
            let viewport = fixed
                .filter(|_| {
                    !is_dynamic(&[
                        vk::DynamicState::VIEWPORT,
                        vk::DynamicState::VIEWPORT_WITH_COUNT,
                    ])
                })
                .and_then(|fixed| {
                    slice(fixed.p_viewports, fixed.viewport_count)
                        .first()
                        .copied()
                });
            let scissor = fixed
                .filter(|_| {
                    !is_dynamic(&[
                        vk::DynamicState::SCISSOR,
                        vk::DynamicState::SCISSOR_WITH_COUNT,
                    ])
                })
                .and_then(|fixed| {
                    slice(fixed.p_scissors, fixed.scissor_count)
                        .first()
                        .copied()
                });
            state.pipelines.insert(*pipeline, (viewport, scissor));
        }
    }
    result
}

unsafe extern "system" fn update_descriptor_sets(
    handle: vk::Device,
    write_count: u32,
    writes: *const vk::WriteDescriptorSet,
    copy_count: u32,
    copies: *const vk::CopyDescriptorSet,
) {
    let device = device_of(handle);
    {
        let mut state = device.state();
        for write in slice(writes, write_count) {
            if let Some(views) = image_views(write) {
                state.set_written(
                    write.dst_set,
                    write.dst_binding,
                    write.dst_array_element,
                    &views,
                );
            }
        }
        if copy_count > 0 {
            state.note(
                None,
                format!("vkUpdateDescriptorSets copies {copy_count} ranges (not followed)"),
            );
        }
    }
    (device.core.fp_v1_0().update_descriptor_sets)(handle, write_count, writes, copy_count, copies);
}

/// Returns the image views of a descriptor write, or nothing when the write is not of images.
unsafe fn image_views(write: &vk::WriteDescriptorSet) -> Option<Vec<vk::ImageView>> {
    let images = [
        vk::DescriptorType::COMBINED_IMAGE_SAMPLER,
        vk::DescriptorType::SAMPLED_IMAGE,
        vk::DescriptorType::INPUT_ATTACHMENT,
    ];
    images.contains(&write.descriptor_type).then(|| {
        slice(write.p_image_info, write.descriptor_count)
            .iter()
            .map(|info| info.image_view)
            .collect()
    })
}

unsafe extern "system" fn update_descriptor_set_with_template(
    handle: vk::Device,
    set: vk::DescriptorSet,
    template: vk::DescriptorUpdateTemplate,
    data: *const c_void,
) {
    let device = device_of(handle);
    device.state().note(
        None,
        "vkUpdateDescriptorSetWithTemplate (not followed)".into(),
    );
    (device.core.fp_v1_1().update_descriptor_set_with_template)(handle, set, template, data);
}

unsafe extern "system" fn begin_command_buffer(
    command: vk::CommandBuffer,
    info: *const vk::CommandBufferBeginInfo,
) -> vk::Result {
    let device = device_of(command);
    device
        .state()
        .recordings
        .insert(command, trace::Recording::default());
    (device.core.fp_v1_0().begin_command_buffer)(command, info)
}

unsafe extern "system" fn cmd_begin_render_pass(
    command: vk::CommandBuffer,
    info: *const vk::RenderPassBeginInfo,
    contents: vk::SubpassContents,
) {
    let device = device_of(command);
    device
        .state()
        .pass_begun(command, Some((*info).framebuffer), &[], (*info).render_area);
    (device.core.fp_v1_0().cmd_begin_render_pass)(command, info, contents);
}

unsafe extern "system" fn cmd_begin_render_pass2(
    command: vk::CommandBuffer,
    info: *const vk::RenderPassBeginInfo,
    subpass: *const vk::SubpassBeginInfo,
) {
    let device = device_of(command);
    device
        .state()
        .pass_begun(command, Some((*info).framebuffer), &[], (*info).render_area);
    (device.core.fp_v1_2().cmd_begin_render_pass2)(command, info, subpass);
}

unsafe extern "system" fn cmd_begin_rendering(
    command: vk::CommandBuffer,
    info: *const vk::RenderingInfo,
) {
    let device = device_of(command);
    let attachments = slice((*info).p_color_attachments, (*info).color_attachment_count);
    let views: Vec<_> = attachments
        .iter()
        .map(|attachment| attachment.image_view)
        .collect();
    device
        .state()
        .pass_begun(command, None, &views, (*info).render_area);
    (device.core.fp_v1_3().cmd_begin_rendering)(command, info);
}

unsafe extern "system" fn cmd_end_render_pass(command: vk::CommandBuffer) {
    let device = device_of(command);
    device.state().pass_ended(command);
    (device.core.fp_v1_0().cmd_end_render_pass)(command);
}

unsafe extern "system" fn cmd_end_render_pass2(
    command: vk::CommandBuffer,
    info: *const vk::SubpassEndInfo,
) {
    let device = device_of(command);
    device.state().pass_ended(command);
    (device.core.fp_v1_2().cmd_end_render_pass2)(command, info);
}

unsafe extern "system" fn cmd_end_rendering(command: vk::CommandBuffer) {
    let device = device_of(command);
    device.state().pass_ended(command);
    (device.core.fp_v1_3().cmd_end_rendering)(command);
}

unsafe extern "system" fn cmd_bind_pipeline(
    command: vk::CommandBuffer,
    point: vk::PipelineBindPoint,
    pipeline: vk::Pipeline,
) {
    let device = device_of(command);
    if point == vk::PipelineBindPoint::GRAPHICS {
        if let Some(recording) = device.state().recordings.get_mut(&command) {
            recording.pipeline = pipeline;
        }
    }
    (device.core.fp_v1_0().cmd_bind_pipeline)(command, point, pipeline);
}

#[allow(clippy::too_many_arguments)]
unsafe extern "system" fn cmd_bind_descriptor_sets(
    command: vk::CommandBuffer,
    point: vk::PipelineBindPoint,
    layout: vk::PipelineLayout,
    first: u32,
    count: u32,
    sets: *const vk::DescriptorSet,
    offset_count: u32,
    offsets: *const u32,
) {
    let device = device_of(command);
    if point == vk::PipelineBindPoint::GRAPHICS {
        if let Some(recording) = device.state().recordings.get_mut(&command) {
            for (index, set) in slice(sets, count).iter().enumerate() {
                if let Some(slot) = recording.sets.get_mut(first as usize + index) {
                    *slot = trace::Bound::Set(*set);
                }
            }
        }
    }
    (device.core.fp_v1_0().cmd_bind_descriptor_sets)(
        command,
        point,
        layout,
        first,
        count,
        sets,
        offset_count,
        offsets,
    );
}

unsafe extern "system" fn cmd_push_descriptor_set(
    command: vk::CommandBuffer,
    point: vk::PipelineBindPoint,
    layout: vk::PipelineLayout,
    set: u32,
    count: u32,
    writes: *const vk::WriteDescriptorSet,
) {
    let device = device_of(command);
    if point == vk::PipelineBindPoint::GRAPHICS {
        let mut state = device.state();
        for write in slice(writes, count) {
            if let Some(views) = image_views(write) {
                state.pushed(
                    command,
                    set,
                    write.dst_binding,
                    write.dst_array_element,
                    &views,
                );
            }
        }
    }
    (device.push.cmd_push_descriptor_set_khr)(command, point, layout, set, count, writes);
}

unsafe extern "system" fn cmd_push_descriptor_set_with_template(
    command: vk::CommandBuffer,
    template: vk::DescriptorUpdateTemplate,
    layout: vk::PipelineLayout,
    set: u32,
    data: *const c_void,
) {
    let device = device_of(command);
    device.state().note(
        Some(command),
        format!("vkCmdPushDescriptorSetWithTemplateKHR set {set} (not followed)"),
    );
    (device.push.cmd_push_descriptor_set_with_template_khr)(command, template, layout, set, data);
}

unsafe extern "system" fn cmd_set_viewport(
    command: vk::CommandBuffer,
    first: u32,
    count: u32,
    viewports: *const vk::Viewport,
) {
    let device = device_of(command);
    if first == 0 && count > 0 {
        if let Some(recording) = device.state().recordings.get_mut(&command) {
            recording.viewport = Some(*viewports);
        }
    }
    (device.core.fp_v1_0().cmd_set_viewport)(command, first, count, viewports);
}

unsafe extern "system" fn cmd_set_scissor(
    command: vk::CommandBuffer,
    first: u32,
    count: u32,
    scissors: *const vk::Rect2D,
) {
    let device = device_of(command);
    if first == 0 && count > 0 {
        if let Some(recording) = device.state().recordings.get_mut(&command) {
            recording.scissor = Some(*scissors);
        }
    }
    (device.core.fp_v1_0().cmd_set_scissor)(command, first, count, scissors);
}

unsafe extern "system" fn cmd_set_viewport_with_count(
    command: vk::CommandBuffer,
    count: u32,
    viewports: *const vk::Viewport,
) {
    let device = device_of(command);
    if count > 0 {
        if let Some(recording) = device.state().recordings.get_mut(&command) {
            recording.viewport = Some(*viewports);
        }
    }
    (device.core.fp_v1_3().cmd_set_viewport_with_count)(command, count, viewports);
}

unsafe extern "system" fn cmd_set_scissor_with_count(
    command: vk::CommandBuffer,
    count: u32,
    scissors: *const vk::Rect2D,
) {
    let device = device_of(command);
    if count > 0 {
        if let Some(recording) = device.state().recordings.get_mut(&command) {
            recording.scissor = Some(*scissors);
        }
    }
    (device.core.fp_v1_3().cmd_set_scissor_with_count)(command, count, scissors);
}

unsafe extern "system" fn cmd_draw(
    command: vk::CommandBuffer,
    vertices: u32,
    instances: u32,
    first: u32,
    base: u32,
) {
    let device = device_of(command);
    device.state().drawn(command, vertices);
    (device.core.fp_v1_0().cmd_draw)(command, vertices, instances, first, base);
}

unsafe extern "system" fn cmd_draw_indexed(
    command: vk::CommandBuffer,
    indices: u32,
    instances: u32,
    first: u32,
    offset: i32,
    base: u32,
) {
    let device = device_of(command);
    device.state().drawn(command, indices);
    (device.core.fp_v1_0().cmd_draw_indexed)(command, indices, instances, first, offset, base);
}

unsafe extern "system" fn cmd_draw_indirect(
    command: vk::CommandBuffer,
    buffer: vk::Buffer,
    offset: vk::DeviceSize,
    count: u32,
    stride: u32,
) {
    let device = device_of(command);
    device.state().drawn(command, 0);
    (device.core.fp_v1_0().cmd_draw_indirect)(command, buffer, offset, count, stride);
}

unsafe extern "system" fn cmd_draw_indexed_indirect(
    command: vk::CommandBuffer,
    buffer: vk::Buffer,
    offset: vk::DeviceSize,
    count: u32,
    stride: u32,
) {
    let device = device_of(command);
    device.state().drawn(command, 0);
    (device.core.fp_v1_0().cmd_draw_indexed_indirect)(command, buffer, offset, count, stride);
}

fn offsets(corners: &[vk::Offset3D; 2]) -> String {
    format!(
        "{},{}..{},{}",
        corners[0].x, corners[0].y, corners[1].x, corners[1].y
    )
}

#[allow(clippy::too_many_arguments)]
unsafe extern "system" fn cmd_blit_image(
    command: vk::CommandBuffer,
    source: vk::Image,
    source_layout: vk::ImageLayout,
    target: vk::Image,
    target_layout: vk::ImageLayout,
    count: u32,
    regions: *const vk::ImageBlit,
    filter: vk::Filter,
) {
    let device = device_of(command);
    let detail = slice(regions, count)
        .iter()
        .map(|region| {
            format!(
                "{} to {}",
                offsets(&region.src_offsets),
                offsets(&region.dst_offsets)
            )
        })
        .collect::<Vec<_>>()
        .join("; ");
    device
        .state()
        .transferred(command, "blit", Some(source), target, detail);
    (device.core.fp_v1_0().cmd_blit_image)(
        command,
        source,
        source_layout,
        target,
        target_layout,
        count,
        regions,
        filter,
    );
}

unsafe extern "system" fn cmd_blit_image2(
    command: vk::CommandBuffer,
    info: *const vk::BlitImageInfo2,
) {
    let device = device_of(command);
    let detail = slice((*info).p_regions, (*info).region_count)
        .iter()
        .map(|region| {
            format!(
                "{} to {}",
                offsets(&region.src_offsets),
                offsets(&region.dst_offsets)
            )
        })
        .collect::<Vec<_>>()
        .join("; ");
    device.state().transferred(
        command,
        "blit",
        Some((*info).src_image),
        (*info).dst_image,
        detail,
    );
    (device.core.fp_v1_3().cmd_blit_image2)(command, info);
}

unsafe extern "system" fn cmd_copy_image(
    command: vk::CommandBuffer,
    source: vk::Image,
    source_layout: vk::ImageLayout,
    target: vk::Image,
    target_layout: vk::ImageLayout,
    count: u32,
    regions: *const vk::ImageCopy,
) {
    let device = device_of(command);
    device.state().transferred(
        command,
        "copy",
        Some(source),
        target,
        format!("{count} regions"),
    );
    (device.core.fp_v1_0().cmd_copy_image)(
        command,
        source,
        source_layout,
        target,
        target_layout,
        count,
        regions,
    );
}

unsafe extern "system" fn cmd_copy_image2(
    command: vk::CommandBuffer,
    info: *const vk::CopyImageInfo2,
) {
    let device = device_of(command);
    let detail = format!("{} regions", (*info).region_count);
    device.state().transferred(
        command,
        "copy",
        Some((*info).src_image),
        (*info).dst_image,
        detail,
    );
    (device.core.fp_v1_3().cmd_copy_image2)(command, info);
}

unsafe extern "system" fn cmd_copy_buffer_to_image(
    command: vk::CommandBuffer,
    buffer: vk::Buffer,
    target: vk::Image,
    layout: vk::ImageLayout,
    count: u32,
    regions: *const vk::BufferImageCopy,
) {
    let device = device_of(command);
    device
        .state()
        .transferred(command, "upload", None, target, format!("{count} regions"));
    (device.core.fp_v1_0().cmd_copy_buffer_to_image)(
        command, buffer, target, layout, count, regions,
    );
}

unsafe extern "system" fn cmd_execute_commands(
    command: vk::CommandBuffer,
    count: u32,
    commands: *const vk::CommandBuffer,
) {
    let device = device_of(command);
    device.state().executed(command, slice(commands, count));
    (device.core.fp_v1_0().cmd_execute_commands)(command, count, commands);
}

unsafe extern "system" fn queue_submit(
    queue: vk::Queue,
    count: u32,
    submits: *const vk::SubmitInfo,
    fence: vk::Fence,
) -> vk::Result {
    let device = device_of(queue);
    {
        let mut state = device.state();
        for submit in slice(submits, count) {
            for command in slice(submit.p_command_buffers, submit.command_buffer_count) {
                state.submitted(*command);
            }
        }
    }
    (device.core.fp_v1_0().queue_submit)(queue, count, submits, fence)
}

unsafe extern "system" fn queue_submit2(
    queue: vk::Queue,
    count: u32,
    submits: *const vk::SubmitInfo2,
    fence: vk::Fence,
) -> vk::Result {
    let device = device_of(queue);
    {
        let mut state = device.state();
        for submit in slice(submits, count) {
            for info in slice(
                submit.p_command_buffer_infos,
                submit.command_buffer_info_count,
            ) {
                state.submitted(info.command_buffer);
            }
        }
    }
    (device.core.fp_v1_3().queue_submit2)(queue, count, submits, fence)
}

unsafe extern "system" fn queue_present(
    queue: vk::Queue,
    info: *const vk::PresentInfoKHR,
) -> vk::Result {
    let device = device_of(queue);
    device.state().presented();
    (device.swapchain.queue_present_khr)(queue, info)
}

/// Returns this layer's function for a device-level Vulkan name, if the layer follows that call.
fn device_hook(name: &[u8]) -> Option<*const ()> {
    Some(match name {
        b"vkDestroyDevice" => destroy_device as *const (),
        b"vkCreateSwapchainKHR" => create_swapchain as *const (),
        b"vkGetSwapchainImagesKHR" => get_swapchain_images as *const (),
        b"vkCreateImage" => create_image as *const (),
        b"vkDestroyImage" => destroy_image as *const (),
        b"vkCreateImageView" => create_image_view as *const (),
        b"vkDestroyImageView" => destroy_image_view as *const (),
        b"vkCreateFramebuffer" => create_framebuffer as *const (),
        b"vkDestroyFramebuffer" => destroy_framebuffer as *const (),
        b"vkCreateGraphicsPipelines" => create_graphics_pipelines as *const (),
        b"vkUpdateDescriptorSets" => update_descriptor_sets as *const (),
        b"vkUpdateDescriptorSetWithTemplate" | b"vkUpdateDescriptorSetWithTemplateKHR" => {
            update_descriptor_set_with_template as *const ()
        }
        b"vkBeginCommandBuffer" => begin_command_buffer as *const (),
        b"vkCmdBeginRenderPass" => cmd_begin_render_pass as *const (),
        b"vkCmdBeginRenderPass2" | b"vkCmdBeginRenderPass2KHR" => {
            cmd_begin_render_pass2 as *const ()
        }
        b"vkCmdBeginRendering" | b"vkCmdBeginRenderingKHR" => cmd_begin_rendering as *const (),
        b"vkCmdEndRenderPass" => cmd_end_render_pass as *const (),
        b"vkCmdEndRenderPass2" | b"vkCmdEndRenderPass2KHR" => cmd_end_render_pass2 as *const (),
        b"vkCmdEndRendering" | b"vkCmdEndRenderingKHR" => cmd_end_rendering as *const (),
        b"vkCmdBindPipeline" => cmd_bind_pipeline as *const (),
        b"vkCmdBindDescriptorSets" => cmd_bind_descriptor_sets as *const (),
        b"vkCmdPushDescriptorSetKHR" => cmd_push_descriptor_set as *const (),
        b"vkCmdPushDescriptorSetWithTemplateKHR" => {
            cmd_push_descriptor_set_with_template as *const ()
        }
        b"vkCmdSetViewport" => cmd_set_viewport as *const (),
        b"vkCmdSetScissor" => cmd_set_scissor as *const (),
        b"vkCmdSetViewportWithCount" | b"vkCmdSetViewportWithCountEXT" => {
            cmd_set_viewport_with_count as *const ()
        }
        b"vkCmdSetScissorWithCount" | b"vkCmdSetScissorWithCountEXT" => {
            cmd_set_scissor_with_count as *const ()
        }
        b"vkCmdDraw" => cmd_draw as *const (),
        b"vkCmdDrawIndexed" => cmd_draw_indexed as *const (),
        b"vkCmdDrawIndirect" => cmd_draw_indirect as *const (),
        b"vkCmdDrawIndexedIndirect" => cmd_draw_indexed_indirect as *const (),
        b"vkCmdBlitImage" => cmd_blit_image as *const (),
        b"vkCmdBlitImage2" | b"vkCmdBlitImage2KHR" => cmd_blit_image2 as *const (),
        b"vkCmdCopyImage" => cmd_copy_image as *const (),
        b"vkCmdCopyImage2" | b"vkCmdCopyImage2KHR" => cmd_copy_image2 as *const (),
        b"vkCmdCopyBufferToImage" => cmd_copy_buffer_to_image as *const (),
        b"vkCmdExecuteCommands" => cmd_execute_commands as *const (),
        b"vkQueueSubmit" => queue_submit as *const (),
        b"vkQueueSubmit2" | b"vkQueueSubmit2KHR" => queue_submit2 as *const (),
        b"vkQueuePresentKHR" => queue_present as *const (),
        _ => return None,
    })
}

unsafe extern "system" fn get_device_proc_addr(
    handle: vk::Device,
    name: *const c_char,
) -> vk::PFN_vkVoidFunction {
    let bytes = CStr::from_ptr(name).to_bytes();
    if bytes == b"vkGetDeviceProcAddr" {
        return as_void(get_device_proc_addr as *const ());
    }
    if handle == vk::Device::null() {
        return None;
    }
    // A name the device does not have must stay absent, so ask the next layer first.
    let original = (device_of(handle).lookup)(handle, name)?;
    device_hook(bytes).map_or(Some(original), |hook| as_void(hook))
}

unsafe extern "system" fn get_instance_proc_addr(
    handle: vk::Instance,
    name: *const c_char,
) -> vk::PFN_vkVoidFunction {
    match CStr::from_ptr(name).to_bytes() {
        b"vkGetInstanceProcAddr" => return as_void(get_instance_proc_addr as *const ()),
        b"vkGetDeviceProcAddr" => return as_void(get_device_proc_addr as *const ()),
        b"vkCreateInstance" => return as_void(create_instance as *const ()),
        b"vkDestroyInstance" => return as_void(destroy_instance as *const ()),
        b"vkCreateDevice" => return as_void(create_device as *const ()),
        _ => {}
    }
    if handle == vk::Instance::null() {
        return None;
    }
    let original = (instance_of(handle)?.lookup)(handle, name)?;
    device_hook(CStr::from_ptr(name).to_bytes()).map_or(Some(original), |hook| as_void(hook))
}

/// `VkNegotiateLayerInterface` from `vk_layer.h`.
#[repr(C)]
pub struct NegotiateLayerInterface {
    structure_type: i32,
    next: *mut c_void,
    version: u32,
    instance_lookup: Option<vk::PFN_vkGetInstanceProcAddr>,
    device_lookup: Option<vk::PFN_vkGetDeviceProcAddr>,
    physical_device_lookup: Option<vk::PFN_vkGetInstanceProcAddr>,
}

/// The loader calls this first to learn the layer's entry points.
///
/// # Safety
/// `interface` must be null or point to a structure the loader filled in.
#[no_mangle]
pub unsafe extern "system" fn vkNegotiateLoaderLayerInterfaceVersion(
    interface: *mut NegotiateLayerInterface,
) -> vk::Result {
    let Some(interface) = interface
        .as_mut()
        .filter(|interface| interface.version >= 2)
    else {
        return vk::Result::ERROR_INITIALIZATION_FAILED;
    };
    interface.version = 2;
    interface.instance_lookup = Some(get_instance_proc_addr);
    interface.device_lookup = Some(get_device_proc_addr);
    interface.physical_device_lookup = None;
    vk::Result::SUCCESS
}
