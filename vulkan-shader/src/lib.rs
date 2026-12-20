//! Vulkan layer that follows the game's picture from the image the emulator renders it into
//! to the draw that puts it in the window. This stage only records what it sees (`trace`).

mod probe;
mod shade;
mod track;

use ash::vk::{self, Handle};
use gamer_shader_common::areas::Area;
use gamer_shader_common::control;
use std::collections::HashMap;
use std::ffi::{c_char, c_void, CStr, CString};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::{Arc, Mutex, MutexGuard, Once, RwLock};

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
    instance: ash::Instance,
    physical: vk::PhysicalDevice,
    core: ash::Device,
    swapchain: ash::khr::swapchain::DeviceFn,
    push: ash::khr::push_descriptor::DeviceFn,
    state: Mutex<track::State>,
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
    fn state(&self) -> MutexGuard<'_, track::State> {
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
    let instance_lookup = link.instance_lookup;
    // The loader that ends the instance chain crashes when it is asked for vkGetDeviceProcAddr,
    // and the right answer for this device is the link's function in any case.
    let load_instance = |name: &CStr| -> *const c_void {
        if name == c"vkGetDeviceProcAddr" {
            return lookup as *const c_void;
        }
        instance_lookup(instance.handle, name.as_ptr())
            .map_or(std::ptr::null(), |function| function as *const c_void)
    };
    let device = Arc::new(Device {
        lookup,
        instance: ash::Instance::load_with(load_instance, instance.handle),
        physical,
        core: ash::Device::load_with(load, handle),
        swapchain: ash::khr::swapchain::DeviceFn::load(load),
        push: ash::khr::push_descriptor::DeviceFn::load(load),
        state: Mutex::new(track::State::new()),
    });
    static SOCKET: Once = Once::new();
    SOCKET.call_once(|| control::start_control_socket("vulkan"));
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
        device.collect(&mut device.state(), true);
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
            info.samples,
            vk::Extent2D {
                width: info.extent.width,
                height: info.extent.height,
            },
            info.usage,
            if info.tiling == vk::ImageTiling::LINEAR {
                track::Origin::WrittenInMemory
            } else {
                track::Origin::Program
            },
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
    {
        let mut state = device.state();
        let pictures = state.image_destroyed(image);
        device.retire(&mut state, pictures);
    }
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
        let mut state = device.state();
        state.views.insert(*out, (*info).image);
        state.view_formats.insert(*out, (*info).format);
        if (*info).view_type != vk::ImageViewType::TYPE_2D {
            let range = (*info).subresource_range;
            let shape = track::ViewShape {
                kind: (*info).view_type,
                format: (*info).format,
                level: range.base_mip_level,
                layer: range.base_array_layer,
            };
            state.view_shapes.insert(*out, shape);
        }
    }
    result
}

unsafe extern "system" fn destroy_image_view(
    handle: vk::Device,
    view: vk::ImageView,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    {
        let mut state = device.state();
        state.views.remove(&view);
        state.view_formats.remove(&view);
        state.view_shapes.remove(&view);
        let pictures = state.pictures.remove(&view).into_iter().collect();
        device.retire(&mut state, pictures);
    }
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
            state.pipelines.insert(
                *pipeline,
                track::Pipeline {
                    layout: info.layout,
                    viewport,
                    scissor,
                },
            );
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
            let kind = write.descriptor_type;
            if IMAGE_DESCRIPTORS.contains(&kind) {
                let infos = slice(write.p_image_info, write.descriptor_count);
                state.set_written(
                    write.dst_set,
                    write.dst_binding,
                    write.dst_array_element,
                    kind,
                    infos,
                );
            } else if kind == vk::DescriptorType::STORAGE_IMAGE {
                let infos = slice(write.p_image_info, write.descriptor_count);
                state.storage_written(
                    write.dst_set,
                    write.dst_binding,
                    write.dst_array_element,
                    infos,
                );
            }
        }
        // The layer does not follow copies, so it no longer knows what the destination holds.
        for copy in slice(copies, copy_count) {
            state.sets.remove(&copy.dst_set);
        }
    }
    (device.core.fp_v1_0().update_descriptor_sets)(handle, write_count, writes, copy_count, copies);
}

use track::IMAGE_DESCRIPTORS;

/// The struct that Vulkan defines for the data of one descriptor.
enum DescriptorData {
    Image,
    Buffer,
    TexelView,
}

/// Returns which struct holds a descriptor of type `kind`, or nothing for a type whose data
/// lies elsewhere, such as an inline uniform block.
fn descriptor_data(kind: vk::DescriptorType) -> Option<DescriptorData> {
    use vk::DescriptorType as Kind;
    Some(match kind {
        Kind::SAMPLER
        | Kind::COMBINED_IMAGE_SAMPLER
        | Kind::SAMPLED_IMAGE
        | Kind::STORAGE_IMAGE
        | Kind::INPUT_ATTACHMENT => DescriptorData::Image,
        Kind::UNIFORM_BUFFER
        | Kind::STORAGE_BUFFER
        | Kind::UNIFORM_BUFFER_DYNAMIC
        | Kind::STORAGE_BUFFER_DYNAMIC => DescriptorData::Buffer,
        Kind::UNIFORM_TEXEL_BUFFER | Kind::STORAGE_TEXEL_BUFFER => DescriptorData::TexelView,
        _ => return None,
    })
}

/// Reads what one descriptor names from `pointer`, which points at a struct of the kind `data`.
unsafe fn content_at(data: &DescriptorData, pointer: *const c_void) -> Option<track::Content> {
    if pointer.is_null() {
        return None;
    }
    Some(match data {
        DescriptorData::Image => {
            track::Content::Image(pointer.cast::<vk::DescriptorImageInfo>().read_unaligned())
        }
        DescriptorData::Buffer => {
            track::Content::Buffer(pointer.cast::<vk::DescriptorBufferInfo>().read_unaligned())
        }
        DescriptorData::TexelView => {
            track::Content::TexelView(pointer.cast::<vk::BufferView>().read_unaligned())
        }
    })
}

/// Returns the descriptors that `writes` name, one for each array element, or nothing when a
/// write is of a type that the layer cannot read.
unsafe fn descriptors_of_writes(
    writes: &[vk::WriteDescriptorSet],
) -> Option<Vec<track::Descriptor>> {
    let mut descriptors = Vec::new();
    for write in writes {
        let kind = write.descriptor_type;
        let data = descriptor_data(kind)?;
        for index in 0..write.descriptor_count as usize {
            let pointer: *const c_void = match data {
                DescriptorData::Image if write.p_image_info.is_null() => return None,
                DescriptorData::Buffer if write.p_buffer_info.is_null() => return None,
                DescriptorData::TexelView if write.p_texel_buffer_view.is_null() => return None,
                DescriptorData::Image => write.p_image_info.add(index).cast(),
                DescriptorData::Buffer => write.p_buffer_info.add(index).cast(),
                DescriptorData::TexelView => write.p_texel_buffer_view.add(index).cast(),
            };
            descriptors.push(track::Descriptor {
                binding: write.dst_binding,
                element: write.dst_array_element + index as u32,
                kind,
                content: content_at(&data, pointer)?,
            });
        }
    }
    Some(descriptors)
}

/// Returns the descriptors that `data` holds for a descriptor update template with `entries`,
/// or nothing when an entry is of a type that the layer cannot read.
unsafe fn descriptors_of_template(
    entries: &[track::TemplateEntry],
    data: *const c_void,
) -> Option<Vec<track::Descriptor>> {
    let mut descriptors = Vec::new();
    if data.is_null() {
        return None;
    }
    for entry in entries {
        let kind = descriptor_data(entry.kind)?;
        for index in 0..entry.count as usize {
            let pointer = data.cast::<u8>().add(entry.offset + index * entry.stride);
            descriptors.push(track::Descriptor {
                binding: entry.binding,
                element: entry.element + index as u32,
                kind: entry.kind,
                content: content_at(&kind, pointer.cast())?,
            });
        }
    }
    Some(descriptors)
}

unsafe extern "system" fn allocate_descriptor_sets(
    handle: vk::Device,
    info: *const vk::DescriptorSetAllocateInfo,
    out: *mut vk::DescriptorSet,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().allocate_descriptor_sets)(handle, info, out);
    if result == vk::Result::SUCCESS {
        // A new set can get the handle of a freed one; what the layer knew of that one is void.
        let mut state = device.state();
        for set in slice(out, (*info).descriptor_set_count) {
            state.sets.remove(set);
        }
    }
    result
}

unsafe extern "system" fn create_descriptor_set_layout(
    handle: vk::Device,
    info: *const vk::DescriptorSetLayoutCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::DescriptorSetLayout,
) -> vk::Result {
    static IDS: AtomicU64 = AtomicU64::new(1);
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().create_descriptor_set_layout)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        let info = &*info;
        let bindings: Vec<_> = slice(info.p_bindings, info.binding_count)
            .iter()
            .map(|binding| {
                (
                    binding.binding,
                    binding.descriptor_type,
                    binding.descriptor_count,
                )
            })
            .collect();
        // Flags and extension structures change how a set is allocated or updated; the layer
        // copies only plain sets.
        let copyable = info.flags.is_empty()
            && info.p_next.is_null()
            && bindings
                .iter()
                .all(|(_, kind, _)| *kind != vk::DescriptorType::MUTABLE_EXT);
        let id = IDS.fetch_add(1, Ordering::Relaxed);
        device.state().set_layouts.insert(
            *out,
            track::SetLayout {
                id,
                bindings,
                copyable,
            },
        );
    }
    result
}

unsafe extern "system" fn destroy_descriptor_set_layout(
    handle: vk::Device,
    layout: vk::DescriptorSetLayout,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    {
        let mut state = device.state();
        let frame = state.frame;
        let clones = state
            .set_layouts
            .remove(&layout)
            .and_then(|found| state.clones.remove(&found.id));
        state
            .retired_clones
            .extend(clones.into_iter().flatten().map(|clone| (frame, clone)));
    }
    (device.core.fp_v1_0().destroy_descriptor_set_layout)(handle, layout, allocator);
}

unsafe extern "system" fn create_pipeline_layout(
    handle: vk::Device,
    info: *const vk::PipelineLayoutCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::PipelineLayout,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().create_pipeline_layout)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        let layouts = slice((*info).p_set_layouts, (*info).set_layout_count).to_vec();
        device.state().pipeline_layouts.insert(*out, layouts);
    }
    result
}

unsafe extern "system" fn destroy_pipeline_layout(
    handle: vk::Device,
    layout: vk::PipelineLayout,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    device.state().pipeline_layouts.remove(&layout);
    (device.core.fp_v1_0().destroy_pipeline_layout)(handle, layout, allocator);
}

unsafe extern "system" fn update_descriptor_set_with_template(
    handle: vk::Device,
    set: vk::DescriptorSet,
    template: vk::DescriptorUpdateTemplate,
    data: *const c_void,
) {
    let device = device_of(handle);
    {
        let mut state = device.state();
        let entries = state.templates.get(&template);
        match entries.and_then(|entries| descriptors_of_template(entries, data)) {
            Some(descriptors) => {
                for entry in descriptors.iter().filter_map(track::Descriptor::sampled) {
                    state.set_written(set, entry.binding, entry.element, entry.kind, &[entry.info]);
                }
            }
            // The layer could not read the data, so it no longer knows what the set holds.
            None => {
                state.sets.remove(&set);
                state.note(
                    None,
                    "vkUpdateDescriptorSetWithTemplate (not followed)".into(),
                );
            }
        }
    }
    (device.core.fp_v1_1().update_descriptor_set_with_template)(handle, set, template, data);
}

unsafe extern "system" fn create_descriptor_update_template(
    handle: vk::Device,
    info: *const vk::DescriptorUpdateTemplateCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::DescriptorUpdateTemplate,
) -> vk::Result {
    let device = device_of(handle);
    let create = device.core.fp_v1_1().create_descriptor_update_template;
    let result = create(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        let entries = slice(
            (*info).p_descriptor_update_entries,
            (*info).descriptor_update_entry_count,
        );
        let entries = entries.iter().map(|entry| track::TemplateEntry {
            binding: entry.dst_binding,
            element: entry.dst_array_element,
            count: entry.descriptor_count,
            kind: entry.descriptor_type,
            offset: entry.offset,
            stride: entry.stride,
        });
        device.state().templates.insert(*out, entries.collect());
    }
    result
}

unsafe extern "system" fn destroy_descriptor_update_template(
    handle: vk::Device,
    template: vk::DescriptorUpdateTemplate,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    device.state().templates.remove(&template);
    (device.core.fp_v1_1().destroy_descriptor_update_template)(handle, template, allocator);
}

unsafe extern "system" fn allocate_command_buffers(
    handle: vk::Device,
    info: *const vk::CommandBufferAllocateInfo,
    out: *mut vk::CommandBuffer,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().allocate_command_buffers)(handle, info, out);
    if result == vk::Result::SUCCESS {
        let mut state = device.state();
        for command in slice(out, (*info).command_buffer_count) {
            let secondary = (*info).level == vk::CommandBufferLevel::SECONDARY;
            let recording = track::Recording::new((*info).command_pool, secondary);
            state.recordings.insert(*command, recording);
        }
    }
    result
}

/// Forgets what the program recorded in the command buffers that `chosen` accepts.
/// `forget` is true when the command buffers themselves are gone.
fn reset_commands(
    device: &Device,
    forget: bool,
    chosen: impl Fn(vk::CommandBuffer, &track::Recording) -> bool,
) {
    let mut state = device.state();
    let commands: Vec<_> = state
        .recordings
        .iter()
        .filter(|(command, recording)| chosen(**command, recording))
        .map(|(command, _)| *command)
        .collect();
    for command in commands {
        let Some(mut recording) = state.recordings.remove(&command) else {
            continue;
        };
        device.release(&mut state, &mut recording);
        if !forget {
            let fresh = track::Recording::new(recording.pool, recording.secondary);
            state.recordings.insert(command, fresh);
        }
    }
}

unsafe extern "system" fn free_command_buffers(
    handle: vk::Device,
    pool: vk::CommandPool,
    count: u32,
    commands: *const vk::CommandBuffer,
) {
    let device = device_of(handle);
    let freed = slice(commands, count);
    reset_commands(&device, true, |command, _| freed.contains(&command));
    (device.core.fp_v1_0().free_command_buffers)(handle, pool, count, commands);
}

unsafe extern "system" fn reset_command_buffer(
    command: vk::CommandBuffer,
    flags: vk::CommandBufferResetFlags,
) -> vk::Result {
    let device = device_of(command);
    reset_commands(&device, false, |other, _| other == command);
    (device.core.fp_v1_0().reset_command_buffer)(command, flags)
}

unsafe extern "system" fn reset_command_pool(
    handle: vk::Device,
    pool: vk::CommandPool,
    flags: vk::CommandPoolResetFlags,
) -> vk::Result {
    let device = device_of(handle);
    reset_commands(&device, false, |_, recording| recording.pool == pool);
    (device.core.fp_v1_0().reset_command_pool)(handle, pool, flags)
}

unsafe extern "system" fn destroy_command_pool(
    handle: vk::Device,
    pool: vk::CommandPool,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    reset_commands(&device, true, |_, recording| recording.pool == pool);
    (device.core.fp_v1_0().destroy_command_pool)(handle, pool, allocator);
}

unsafe extern "system" fn begin_command_buffer(
    command: vk::CommandBuffer,
    info: *const vk::CommandBufferBeginInfo,
) -> vk::Result {
    let device = device_of(command);
    reset_commands(&device, false, |other, _| other == command);
    (device.core.fp_v1_0().begin_command_buffer)(command, info)
}

/// Starts a render pass of the program. The layer draws its shaded pictures first when the pass
/// composes the window.
#[allow(clippy::too_many_arguments)]
unsafe fn pass_begun(
    device: &Device,
    command: vk::CommandBuffer,
    render_pass: vk::RenderPass,
    framebuffer: Option<vk::Framebuffer>,
    views: &[vk::ImageView],
    shape: Option<track::PassShape>,
    area: vk::Rect2D,
    clears: &[vk::ClearValue],
) {
    let mut state = device.state();
    if state.pass_begun(
        command,
        render_pass,
        framebuffer,
        views,
        shape,
        area,
        clears,
    ) {
        // A panic must not cross into the program; the layer stops shading instead.
        let state = &mut *state;
        let shaded = catch_unwind(AssertUnwindSafe(|| device.before_pass(state, command)));
        if shaded.is_err() {
            state.gpu_failed = true;
            state.status = Some("error: the shader layer failed and is switched off".into());
        }
    }
}

/// Ends a render pass of the program for the layer. Call it after the program's own end of the
/// pass went to the driver, because a measurement is recorded behind the pass.
unsafe fn pass_ended(device: &Device, command: vk::CommandBuffer, probe: bool) {
    if !probe {
        return;
    }
    let mut state = device.state();
    let state = &mut *state;
    if catch_unwind(AssertUnwindSafe(|| device.probe(state, command))).is_err() {
        state.gpu_failed = true;
        state.status = Some("error: the shader layer failed and is switched off".into());
    }
}

/// Remembers the attachments of a render pass that the program made.
fn pass_created(
    device: &Device,
    pass: vk::RenderPass,
    attachments: impl Iterator<
        Item = (
            vk::Format,
            vk::SampleCountFlags,
            vk::ImageLayout,
            vk::ImageLayout,
        ),
    >,
    subpasses: u32,
) {
    let shape = track::PassShape {
        attachments: attachments.collect(),
        subpasses,
    };
    device.state().passes.insert(pass, shape);
}

unsafe extern "system" fn create_render_pass(
    handle: vk::Device,
    info: *const vk::RenderPassCreateInfo,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::RenderPass,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_0().create_render_pass)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        let attachments = slice((*info).p_attachments, (*info).attachment_count).iter();
        let attachments =
            attachments.map(|a| (a.format, a.samples, a.initial_layout, a.final_layout));
        pass_created(&device, *out, attachments, (*info).subpass_count);
    }
    result
}

unsafe extern "system" fn create_render_pass2(
    handle: vk::Device,
    info: *const vk::RenderPassCreateInfo2,
    allocator: *const vk::AllocationCallbacks,
    out: *mut vk::RenderPass,
) -> vk::Result {
    let device = device_of(handle);
    let result = (device.core.fp_v1_2().create_render_pass2)(handle, info, allocator, out);
    if result == vk::Result::SUCCESS {
        let attachments = slice((*info).p_attachments, (*info).attachment_count).iter();
        let attachments =
            attachments.map(|a| (a.format, a.samples, a.initial_layout, a.final_layout));
        pass_created(&device, *out, attachments, (*info).subpass_count);
    }
    result
}

unsafe extern "system" fn destroy_render_pass(
    handle: vk::Device,
    pass: vk::RenderPass,
    allocator: *const vk::AllocationCallbacks,
) {
    let device = device_of(handle);
    {
        // A new render pass can get this handle, so the images made for this one are void.
        let mut state = device.state();
        state.passes.remove(&pass);
        let frame = state.frame;
        if let Some(kit) = state.kit.take_if(|kit| kit.render_pass == pass) {
            state.retired_kits.push((frame, kit));
        }
    }
    (device.core.fp_v1_0().destroy_render_pass)(handle, pass, allocator);
}

unsafe extern "system" fn cmd_begin_render_pass(
    command: vk::CommandBuffer,
    info: *const vk::RenderPassBeginInfo,
    contents: vk::SubpassContents,
) {
    let device = device_of(command);
    let info_ref = &*info;
    let clears = slice(info_ref.p_clear_values, info_ref.clear_value_count);
    let framebuffer = Some(info_ref.framebuffer);
    pass_begun(
        &device,
        command,
        info_ref.render_pass,
        framebuffer,
        &[],
        None,
        info_ref.render_area,
        clears,
    );
    (device.core.fp_v1_0().cmd_begin_render_pass)(command, info, contents);
}

unsafe extern "system" fn cmd_begin_render_pass2(
    command: vk::CommandBuffer,
    info: *const vk::RenderPassBeginInfo,
    subpass: *const vk::SubpassBeginInfo,
) {
    let device = device_of(command);
    let info_ref = &*info;
    let clears = slice(info_ref.p_clear_values, info_ref.clear_value_count);
    let framebuffer = Some(info_ref.framebuffer);
    pass_begun(
        &device,
        command,
        info_ref.render_pass,
        framebuffer,
        &[],
        None,
        info_ref.render_area,
        clears,
    );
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
    // Describe the targets as a render pass object would, so that a measurement can draw into
    // images of its own in the same way. A depth or stencil target comes after the colours.
    let shape = {
        let state = device.state();
        let described = |attachment: &vk::RenderingAttachmentInfo| {
            let view = attachment.image_view;
            let image = state
                .views
                .get(&view)
                .and_then(|image| state.images.get(image));
            (
                state.view_formats.get(&view).copied().unwrap_or_default(),
                image.map_or(vk::SampleCountFlags::TYPE_1, |image| image.samples),
                attachment.image_layout,
                attachment.image_layout,
            )
        };
        let used = |attachment: &&vk::RenderingAttachmentInfo| {
            attachment.image_view != vk::ImageView::null()
        };
        let others = [(*info).p_depth_attachment, (*info).p_stencil_attachment];
        let others = others
            .iter()
            .filter_map(|other| other.as_ref())
            .filter(used);
        // A pass that is recorded in parts, or once for each of several views, is not repeated.
        let whole = (*info).flags.is_empty() && (*info).view_mask == 0;
        track::PassShape {
            attachments: attachments.iter().chain(others).map(described).collect(),
            subpasses: if whole { 1 } else { 0 },
        }
    };
    let none = vk::RenderPass::null();
    pass_begun(
        &device,
        command,
        none,
        None,
        &views,
        Some(shape),
        (*info).render_area,
        &[],
    );
    (device.core.fp_v1_3().cmd_begin_rendering)(command, info);
}

unsafe extern "system" fn cmd_end_render_pass(command: vk::CommandBuffer) {
    let device = device_of(command);
    let probe = device.state().pass_ended(command);
    (device.core.fp_v1_0().cmd_end_render_pass)(command);
    pass_ended(&device, command, probe);
}

unsafe extern "system" fn cmd_end_render_pass2(
    command: vk::CommandBuffer,
    info: *const vk::SubpassEndInfo,
) {
    let device = device_of(command);
    let probe = device.state().pass_ended(command);
    (device.core.fp_v1_2().cmd_end_render_pass2)(command, info);
    pass_ended(&device, command, probe);
}

unsafe extern "system" fn cmd_end_rendering(command: vk::CommandBuffer) {
    let device = device_of(command);
    let probe = device.state().pass_ended(command);
    (device.core.fp_v1_3().cmd_end_rendering)(command);
    pass_ended(&device, command, probe);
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
    let mut replaced = None;
    if point == vk::PipelineBindPoint::COMPUTE {
        device
            .state()
            .compute_sets_bound(command, first, slice(sets, count));
    }
    if point == vk::PipelineBindPoint::GRAPHICS {
        let mut state = device.state();
        let state = &mut *state;
        let sets = slice(sets, count);
        if let Some(recording) = state.recordings.get_mut(&command) {
            // The offsets are for the dynamic buffers of all the sets in order, so the layer needs
            // each set's layout to know which offsets belong to it.
            let layouts = state.pipeline_layouts.get(&layout);
            let mut remaining = slice(offsets, offset_count);
            for (index, set) in sets.iter().enumerate() {
                let slot = first as usize + index;
                let dynamic = layouts
                    .and_then(|layouts| layouts.get(slot))
                    .and_then(|layout| state.set_layouts.get(layout))
                    .map(|layout| layout.dynamic_buffers());
                let Some(bound) = recording.sets.get_mut(slot) else {
                    continue;
                };
                recording.binds += 1;
                // Without the layout the layer cannot bind the set again, so it forgets the slot.
                *bound = match dynamic.filter(|dynamic| *dynamic <= remaining.len()) {
                    Some(dynamic) => {
                        let (own, rest) = remaining.split_at(dynamic);
                        remaining = rest;
                        track::BoundSet {
                            sequence: recording.binds,
                            layout,
                            set: *set,
                            offsets: own.to_vec(),
                            pushed: Default::default(),
                        }
                    }
                    None => track::BoundSet::default(),
                };
            }
            if recording.composing && !recording.ready.is_empty() {
                let ready = std::mem::take(&mut recording.ready);
                replaced = device.substitute(state, command, layout, first, sets, &ready);
                if let Some(recording) = state.recordings.get_mut(&command) {
                    recording.ready = ready;
                }
            }
        }
    }
    let sets = replaced.as_ref().map_or(sets, |replaced| replaced.as_ptr());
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

unsafe extern "system" fn cmd_push_constants(
    command: vk::CommandBuffer,
    layout: vk::PipelineLayout,
    stages: vk::ShaderStageFlags,
    offset: u32,
    size: u32,
    values: *const c_void,
) {
    let device = device_of(command);
    if let Some(recording) = device.state().recordings.get_mut(&command) {
        recording.pushed_constants(layout, stages, offset, slice(values.cast::<u8>(), size));
    }
    (device.core.fp_v1_0().cmd_push_constants)(command, layout, stages, offset, size, values);
}

unsafe extern "system" fn cmd_bind_vertex_buffers(
    command: vk::CommandBuffer,
    first: u32,
    count: u32,
    buffers: *const vk::Buffer,
    offsets: *const vk::DeviceSize,
) {
    let device = device_of(command);
    if let Some(recording) = device.state().recordings.get_mut(&command) {
        let bound = slice(buffers, count).iter().zip(slice(offsets, count));
        for (index, (buffer, offset)) in bound.enumerate() {
            let binding = first as usize + index;
            if recording.vertex_buffers.len() <= binding {
                recording.vertex_buffers.resize(binding + 1, None);
            }
            recording.vertex_buffers[binding] = Some((*buffer, *offset));
        }
    }
    (device.core.fp_v1_0().cmd_bind_vertex_buffers)(command, first, count, buffers, offsets);
}

unsafe extern "system" fn cmd_bind_index_buffer(
    command: vk::CommandBuffer,
    buffer: vk::Buffer,
    offset: vk::DeviceSize,
    kind: vk::IndexType,
) {
    let device = device_of(command);
    if let Some(recording) = device.state().recordings.get_mut(&command) {
        recording.index_buffer = Some((buffer, offset, kind));
    }
    (device.core.fp_v1_0().cmd_bind_index_buffer)(command, buffer, offset, kind);
}

/// Records a push of `descriptors` into slot `set` and returns the image views to exchange in
/// it, when the command buffer is drawing a window picture for which shaded pictures are ready.
fn push_recorded(
    device: &Device,
    command: vk::CommandBuffer,
    point: vk::PipelineBindPoint,
    layout: vk::PipelineLayout,
    set: u32,
    descriptors: &Option<Vec<track::Descriptor>>,
    call: &str,
) -> Option<HashMap<vk::ImageView, vk::ImageView>> {
    if point != vk::PipelineBindPoint::GRAPHICS {
        return None;
    }
    let mut state = device.state();
    if descriptors.is_none() {
        state.note(Some(command), format!("{call} set {set} (not followed)"));
    }
    state.pushed(command, layout, set, descriptors.clone());
    let recording = state.recordings.get(&command)?;
    let sampled = descriptors
        .iter()
        .flatten()
        .filter_map(track::Descriptor::sampled);
    let exchange = recording.composing
        && sampled
            .into_iter()
            .any(|entry| recording.ready.contains_key(&entry.info.image_view));
    exchange.then(|| recording.ready.clone())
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
    let descriptors = descriptors_of_writes(slice(writes, count));
    let call = "vkCmdPushDescriptorSetKHR";
    match push_recorded(&device, command, point, layout, set, &descriptors, call) {
        Some(ready) => {
            let descriptors = descriptors.unwrap_or_default();
            device.push_descriptors(command, point, layout, set, &descriptors, &ready);
        }
        None => {
            (device.push.cmd_push_descriptor_set_khr)(command, point, layout, set, count, writes)
        }
    }
}

unsafe extern "system" fn cmd_push_descriptor_set_with_template(
    command: vk::CommandBuffer,
    template: vk::DescriptorUpdateTemplate,
    layout: vk::PipelineLayout,
    set: u32,
    data: *const c_void,
) {
    let device = device_of(command);
    let entries = device.state().templates.get(&template).cloned();
    let descriptors = entries.and_then(|entries| descriptors_of_template(&entries, data));
    // A template is made for one bind point, and the layer shades only what graphics draws.
    let point = vk::PipelineBindPoint::GRAPHICS;
    let call = "vkCmdPushDescriptorSetWithTemplateKHR";
    match push_recorded(&device, command, point, layout, set, &descriptors, call) {
        Some(ready) => {
            let descriptors = descriptors.unwrap_or_default();
            device.push_descriptors(command, point, layout, set, &descriptors, &ready);
        }
        None => (device.push.cmd_push_descriptor_set_with_template_khr)(
            command, template, layout, set, data,
        ),
    }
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

unsafe extern "system" fn cmd_set_blend_constants(
    command: vk::CommandBuffer,
    blend_constants: *const [f32; 4],
) {
    let device = device_of(command);
    if let Some(recording) = device.state().recordings.get_mut(&command) {
        recording.blend_constants = Some(*blend_constants);
    }
    (device.core.fp_v1_0().cmd_set_blend_constants)(command, blend_constants);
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

unsafe extern "system" fn cmd_dispatch(command: vk::CommandBuffer, x: u32, y: u32, z: u32) {
    let device = device_of(command);
    device.state().dispatched(command);
    (device.core.fp_v1_0().cmd_dispatch)(command, x, y, z);
}

unsafe extern "system" fn cmd_dispatch_indirect(
    command: vk::CommandBuffer,
    buffer: vk::Buffer,
    offset: vk::DeviceSize,
) {
    let device = device_of(command);
    device.state().dispatched(command);
    (device.core.fp_v1_0().cmd_dispatch_indirect)(command, buffer, offset);
}

unsafe extern "system" fn cmd_draw(
    command: vk::CommandBuffer,
    vertices: u32,
    instances: u32,
    first_vertex: u32,
    first_instance: u32,
) {
    let device = device_of(command);
    let kind = track::DrawKind::Plain {
        vertices,
        instances,
        first_vertex,
        first_instance,
    };
    device.state().drawn(command, kind);
    (device.core.fp_v1_0().cmd_draw)(command, vertices, instances, first_vertex, first_instance);
}

unsafe extern "system" fn cmd_draw_indexed(
    command: vk::CommandBuffer,
    indices: u32,
    instances: u32,
    first_index: u32,
    offset: i32,
    first_instance: u32,
) {
    let device = device_of(command);
    let kind = track::DrawKind::Indexed {
        indices,
        instances,
        first_index,
        offset,
        first_instance,
    };
    device.state().drawn(command, kind);
    (device.core.fp_v1_0().cmd_draw_indexed)(
        command,
        indices,
        instances,
        first_index,
        offset,
        first_instance,
    );
}

unsafe extern "system" fn cmd_draw_indirect(
    command: vk::CommandBuffer,
    buffer: vk::Buffer,
    offset: vk::DeviceSize,
    count: u32,
    stride: u32,
) {
    let device = device_of(command);
    device.state().drawn(command, track::DrawKind::Indirect);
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
    device.state().drawn(command, track::DrawKind::Indirect);
    (device.core.fp_v1_0().cmd_draw_indexed_indirect)(command, buffer, offset, count, stride);
}

fn offsets(corners: &[vk::Offset3D; 2]) -> String {
    format!(
        "{},{}..{},{}",
        corners[0].x, corners[0].y, corners[1].x, corners[1].y
    )
}

/// The rectangle between the two corners of one side of a scaled copy.
fn area_between(corners: &[vk::Offset3D; 2]) -> Area {
    Area {
        x: corners[0].x.min(corners[1].x).max(0) as u32,
        y: corners[0].y.min(corners[1].y).max(0) as u32,
        width: (corners[1].x - corners[0].x).unsigned_abs(),
        height: (corners[1].y - corners[0].y).unsigned_abs(),
    }
}

/// The rectangle of `extent` texels at `offset`, which is one side of a copy that keeps the size.
fn area_at(offset: vk::Offset3D, extent: vk::Extent3D) -> Area {
    Area {
        x: offset.x.max(0) as u32,
        y: offset.y.max(0) as u32,
        width: extent.width,
        height: extent.height,
    }
}

/// The rectangles that a copy reads and writes, when the copy has one region and both sides are the largest
/// level of their image. `regions` gives for each region the level of each side and the two rectangles.
fn copied_areas(mut regions: impl Iterator<Item = (u32, u32, Area, Area)>) -> Option<(Area, Area)> {
    match (regions.next(), regions.next()) {
        (Some((0, 0, read, written)), None) => Some((read, written)),
        _ => None,
    }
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
    let areas = copied_areas(slice(regions, count).iter().map(|region| {
        (
            region.src_subresource.mip_level,
            region.dst_subresource.mip_level,
            area_between(&region.src_offsets),
            area_between(&region.dst_offsets),
        )
    }));
    device
        .state()
        .transferred(command, "blit", Some(source), target, areas, detail);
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
    let areas = copied_areas(
        slice((*info).p_regions, (*info).region_count)
            .iter()
            .map(|region| {
                (
                    region.src_subresource.mip_level,
                    region.dst_subresource.mip_level,
                    area_between(&region.src_offsets),
                    area_between(&region.dst_offsets),
                )
            }),
    );
    device.state().transferred(
        command,
        "blit",
        Some((*info).src_image),
        (*info).dst_image,
        areas,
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
    let areas = copied_areas(slice(regions, count).iter().map(|region| {
        (
            region.src_subresource.mip_level,
            region.dst_subresource.mip_level,
            area_at(region.src_offset, region.extent),
            area_at(region.dst_offset, region.extent),
        )
    }));
    device.state().transferred(
        command,
        "copy",
        Some(source),
        target,
        areas,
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
    let areas = copied_areas(
        slice((*info).p_regions, (*info).region_count)
            .iter()
            .map(|region| {
                (
                    region.src_subresource.mip_level,
                    region.dst_subresource.mip_level,
                    area_at(region.src_offset, region.extent),
                    area_at(region.dst_offset, region.extent),
                )
            }),
    );
    device.state().transferred(
        command,
        "copy",
        Some((*info).src_image),
        (*info).dst_image,
        areas,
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
    device.state().transferred(
        command,
        "upload",
        None,
        target,
        None,
        format!("{count} regions"),
    );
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
    {
        // Take over what the control socket asked for, and report what the last frame did.
        let mut state = device.state();
        state.queue = queue;
        let version = state.settings.version;
        state.settings = control::current_settings();
        let status = state.status.take();
        if let (true, Some(status)) = (state.debug, &status) {
            eprintln!("gamer-vulkan-shader: {status}");
        }
        control::applied(version, status);
        device.read_probe(&mut state);
        let unused = state.presented();
        device.retire(&mut state, unused);
        device.collect(&mut state, false);
    }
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
        b"vkAllocateDescriptorSets" => allocate_descriptor_sets as *const (),
        b"vkCreateDescriptorSetLayout" => create_descriptor_set_layout as *const (),
        b"vkDestroyDescriptorSetLayout" => destroy_descriptor_set_layout as *const (),
        b"vkCreatePipelineLayout" => create_pipeline_layout as *const (),
        b"vkDestroyPipelineLayout" => destroy_pipeline_layout as *const (),
        b"vkAllocateCommandBuffers" => allocate_command_buffers as *const (),
        b"vkFreeCommandBuffers" => free_command_buffers as *const (),
        b"vkResetCommandBuffer" => reset_command_buffer as *const (),
        b"vkResetCommandPool" => reset_command_pool as *const (),
        b"vkDestroyCommandPool" => destroy_command_pool as *const (),
        b"vkCmdPushConstants" => cmd_push_constants as *const (),
        b"vkCmdBindVertexBuffers" => cmd_bind_vertex_buffers as *const (),
        b"vkCmdBindIndexBuffer" => cmd_bind_index_buffer as *const (),
        b"vkCreateRenderPass" => create_render_pass as *const (),
        b"vkCreateRenderPass2" | b"vkCreateRenderPass2KHR" => create_render_pass2 as *const (),
        b"vkDestroyRenderPass" => destroy_render_pass as *const (),
        b"vkUpdateDescriptorSets" => update_descriptor_sets as *const (),
        b"vkUpdateDescriptorSetWithTemplate" | b"vkUpdateDescriptorSetWithTemplateKHR" => {
            update_descriptor_set_with_template as *const ()
        }
        b"vkCreateDescriptorUpdateTemplate" | b"vkCreateDescriptorUpdateTemplateKHR" => {
            create_descriptor_update_template as *const ()
        }
        b"vkDestroyDescriptorUpdateTemplate" | b"vkDestroyDescriptorUpdateTemplateKHR" => {
            destroy_descriptor_update_template as *const ()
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
        b"vkCmdSetBlendConstants" => cmd_set_blend_constants as *const (),
        b"vkCmdSetViewportWithCount" | b"vkCmdSetViewportWithCountEXT" => {
            cmd_set_viewport_with_count as *const ()
        }
        b"vkCmdSetScissorWithCount" | b"vkCmdSetScissorWithCountEXT" => {
            cmd_set_scissor_with_count as *const ()
        }
        b"vkCmdDispatch" => cmd_dispatch as *const (),
        b"vkCmdDispatchIndirect" => cmd_dispatch_indirect as *const (),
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

#[cfg(test)]
mod tests {
    use super::*;

    /// Ryujinx's shape of template data: an image info, then two buffer infos one stride apart.
    #[test]
    fn template_data_becomes_descriptors() {
        #[repr(C)]
        struct Data {
            image: vk::DescriptorImageInfo,
            buffers: [(vk::DescriptorBufferInfo, u64); 2],
        }
        let buffer = |raw| vk::DescriptorBufferInfo::default().buffer(vk::Buffer::from_raw(raw));
        let data = Data {
            image: vk::DescriptorImageInfo::default().image_view(vk::ImageView::from_raw(7)),
            buffers: [(buffer(8), 0), (buffer(9), 0)],
        };
        let entry = |binding, count, kind, offset, stride| track::TemplateEntry {
            binding,
            element: 0,
            count,
            kind,
            offset,
            stride,
        };
        let stride = std::mem::size_of::<(vk::DescriptorBufferInfo, u64)>();
        let entries = [
            entry(3, 1, vk::DescriptorType::COMBINED_IMAGE_SAMPLER, 0, 0),
            entry(
                5,
                2,
                vk::DescriptorType::UNIFORM_BUFFER,
                std::mem::offset_of!(Data, buffers),
                stride,
            ),
        ];
        let pointer = std::ptr::from_ref(&data).cast();
        let descriptors = unsafe { descriptors_of_template(&entries, pointer) }.unwrap();
        assert_eq!(descriptors.len(), 3);
        let sampled = descriptors[0].sampled().unwrap();
        assert_eq!((sampled.binding, sampled.info.image_view.as_raw()), (3, 7));
        let buffers: Vec<_> = descriptors[1..]
            .iter()
            .map(|descriptor| match descriptor.content {
                track::Content::Buffer(info) => (descriptor.element, info.buffer.as_raw()),
                _ => panic!("not a buffer"),
            })
            .collect();
        assert_eq!(buffers, [(0, 8), (1, 9)]);
        // An inline uniform block keeps its data elsewhere, so the layer does not follow it.
        let inline = [entry(0, 4, vk::DescriptorType::INLINE_UNIFORM_BLOCK, 0, 0)];
        assert!(unsafe { descriptors_of_template(&inline, pointer) }.is_none());
    }
}
