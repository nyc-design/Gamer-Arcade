//! The layer's own Vulkan work: it draws each picture into an image of the layer just before the
//! program's composition pass, and binds copies of the program's descriptor sets that name that
//! image instead of the picture.
//!
//! The commands go into the program's command buffer, so they add no frame and no wait. The
//! program's bound state that they replace is bound again afterwards.

use crate::track::{Picture, Recording, SetLayout, State};
use crate::Device;
use ash::vk;
use std::collections::HashMap;
use std::io::Cursor;

/// Frames between retiring an object of the layer and destroying it. A command buffer that uses
/// the object can still be waiting for the GPU, and the layer cannot see when it finishes.
const RETIRED_FRAMES: u64 = 16;
/// Push constant calls remembered for each command buffer, to set them again after the layer's draws.
const CONSTANTS_KEPT: usize = 16;

/// The push constants of `shaders/copy.vert` and `shaders/copy.frag`.
#[repr(C)]
struct CopyConstants {
    linear: [f32; 4],
    offset: [f32; 2],
    tint: f32,
}

/// An image of the layer that holds the shaded copy of one picture.
pub struct Target {
    image: vk::Image,
    memory: vk::DeviceMemory,
    pub view: vk::ImageView,
    framebuffer: vk::Framebuffer,
    /// The layer's descriptor set that samples the program's picture.
    source: vk::DescriptorSet,
    format: vk::Format,
    extent: vk::Extent2D,
}

/// A descriptor set of the layer with the same layout as one of the program's sets.
pub struct Clone {
    pool: vk::DescriptorPool,
    pub set: vk::DescriptorSet,
}

pub struct Gpu {
    memory: vk::PhysicalDeviceMemoryProperties,
    sampler: vk::Sampler,
    pool: vk::DescriptorPool,
    set_layout: vk::DescriptorSetLayout,
    layout: vk::PipelineLayout,
    vertex: vk::ShaderModule,
    fragment: vk::ShaderModule,
    /// The render pass and pipeline that draw into a target of each format.
    formats: HashMap<vk::Format, (vk::RenderPass, vk::Pipeline)>,
    /// Test aid from `GAMER_VULKAN_SHADER_TINT`: mark the top half of each replaced picture.
    tint: bool,
}

impl Gpu {
    unsafe fn new(device: &Device) -> ash::prelude::VkResult<Self> {
        let core = &device.core;
        let sampler_info = vk::SamplerCreateInfo::default()
            .address_mode_u(vk::SamplerAddressMode::CLAMP_TO_EDGE)
            .address_mode_v(vk::SamplerAddressMode::CLAMP_TO_EDGE)
            .address_mode_w(vk::SamplerAddressMode::CLAMP_TO_EDGE);
        let sampler = core.create_sampler(&sampler_info, None)?;
        let sizes = [vk::DescriptorPoolSize::default()
            .ty(vk::DescriptorType::COMBINED_IMAGE_SAMPLER)
            .descriptor_count(64)];
        let pool_info = vk::DescriptorPoolCreateInfo::default()
            .flags(vk::DescriptorPoolCreateFlags::FREE_DESCRIPTOR_SET)
            .max_sets(64)
            .pool_sizes(&sizes);
        let pool = core.create_descriptor_pool(&pool_info, None)?;
        let bindings = [vk::DescriptorSetLayoutBinding::default()
            .descriptor_type(vk::DescriptorType::COMBINED_IMAGE_SAMPLER)
            .descriptor_count(1)
            .stage_flags(vk::ShaderStageFlags::FRAGMENT)];
        let set_layout_info = vk::DescriptorSetLayoutCreateInfo::default().bindings(&bindings);
        let set_layout = core.create_descriptor_set_layout(&set_layout_info, None)?;
        let set_layouts = [set_layout];
        let ranges = [vk::PushConstantRange::default()
            .stage_flags(vk::ShaderStageFlags::VERTEX | vk::ShaderStageFlags::FRAGMENT)
            .size(size_of::<CopyConstants>() as u32)];
        let layout_info = vk::PipelineLayoutCreateInfo::default()
            .set_layouts(&set_layouts)
            .push_constant_ranges(&ranges);
        let layout = core.create_pipeline_layout(&layout_info, None)?;
        let module = |bytes: &[u8]| {
            let code = ash::util::read_spv(&mut Cursor::new(bytes)).expect("embedded SPIR-V");
            core.create_shader_module(&vk::ShaderModuleCreateInfo::default().code(&code), None)
        };
        Ok(Self {
            memory: device
                .instance
                .get_physical_device_memory_properties(device.physical),
            sampler,
            pool,
            set_layout,
            layout,
            vertex: module(include_bytes!("../shaders/copy.vert.spv"))?,
            fragment: module(include_bytes!("../shaders/copy.frag.spv"))?,
            formats: HashMap::new(),
            tint: std::env::var_os("GAMER_VULKAN_SHADER_TINT").is_some(),
        })
    }

    /// Returns the render pass and pipeline that draw into a target of `format`.
    unsafe fn pipeline(
        &mut self,
        device: &Device,
        format: vk::Format,
    ) -> ash::prelude::VkResult<(vk::RenderPass, vk::Pipeline)> {
        if let Some(found) = self.formats.get(&format) {
            return Ok(*found);
        }
        let core = &device.core;
        let attachments = [vk::AttachmentDescription::default()
            .format(format)
            .samples(vk::SampleCountFlags::TYPE_1)
            .load_op(vk::AttachmentLoadOp::DONT_CARE)
            .store_op(vk::AttachmentStoreOp::STORE)
            .stencil_load_op(vk::AttachmentLoadOp::DONT_CARE)
            .stencil_store_op(vk::AttachmentStoreOp::DONT_CARE)
            .final_layout(vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL)];
        let references = [
            vk::AttachmentReference::default().layout(vk::ImageLayout::COLOR_ATTACHMENT_OPTIMAL)
        ];
        let subpasses = [vk::SubpassDescription::default()
            .pipeline_bind_point(vk::PipelineBindPoint::GRAPHICS)
            .color_attachments(&references)];
        // The target was last read by the composition pass of an earlier frame, and is read next
        // by the composition pass that follows.
        let dependencies = [
            vk::SubpassDependency::default()
                .src_subpass(vk::SUBPASS_EXTERNAL)
                .src_stage_mask(vk::PipelineStageFlags::FRAGMENT_SHADER)
                .src_access_mask(vk::AccessFlags::SHADER_READ)
                .dst_stage_mask(vk::PipelineStageFlags::COLOR_ATTACHMENT_OUTPUT)
                .dst_access_mask(vk::AccessFlags::COLOR_ATTACHMENT_WRITE),
            vk::SubpassDependency::default()
                .dst_subpass(vk::SUBPASS_EXTERNAL)
                .src_stage_mask(vk::PipelineStageFlags::COLOR_ATTACHMENT_OUTPUT)
                .src_access_mask(vk::AccessFlags::COLOR_ATTACHMENT_WRITE)
                .dst_stage_mask(vk::PipelineStageFlags::FRAGMENT_SHADER)
                .dst_access_mask(vk::AccessFlags::SHADER_READ),
        ];
        let pass_info = vk::RenderPassCreateInfo::default()
            .attachments(&attachments)
            .subpasses(&subpasses)
            .dependencies(&dependencies);
        let pass = core.create_render_pass(&pass_info, None)?;
        let stages = [
            vk::PipelineShaderStageCreateInfo::default()
                .stage(vk::ShaderStageFlags::VERTEX)
                .module(self.vertex)
                .name(c"main"),
            vk::PipelineShaderStageCreateInfo::default()
                .stage(vk::ShaderStageFlags::FRAGMENT)
                .module(self.fragment)
                .name(c"main"),
        ];
        let vertex_input = vk::PipelineVertexInputStateCreateInfo::default();
        let assembly = vk::PipelineInputAssemblyStateCreateInfo::default()
            .topology(vk::PrimitiveTopology::TRIANGLE_LIST);
        let viewport = vk::PipelineViewportStateCreateInfo::default()
            .viewport_count(1)
            .scissor_count(1);
        let raster = vk::PipelineRasterizationStateCreateInfo::default()
            .polygon_mode(vk::PolygonMode::FILL)
            .cull_mode(vk::CullModeFlags::NONE)
            .line_width(1.0);
        let multisample = vk::PipelineMultisampleStateCreateInfo::default()
            .rasterization_samples(vk::SampleCountFlags::TYPE_1);
        let blends = [vk::PipelineColorBlendAttachmentState::default()
            .color_write_mask(vk::ColorComponentFlags::RGBA)];
        let blend = vk::PipelineColorBlendStateCreateInfo::default().attachments(&blends);
        let dynamics = [vk::DynamicState::VIEWPORT, vk::DynamicState::SCISSOR];
        let dynamic = vk::PipelineDynamicStateCreateInfo::default().dynamic_states(&dynamics);
        let info = vk::GraphicsPipelineCreateInfo::default()
            .stages(&stages)
            .vertex_input_state(&vertex_input)
            .input_assembly_state(&assembly)
            .viewport_state(&viewport)
            .rasterization_state(&raster)
            .multisample_state(&multisample)
            .color_blend_state(&blend)
            .dynamic_state(&dynamic)
            .layout(self.layout)
            .render_pass(pass);
        let pipelines = core
            .create_graphics_pipelines(vk::PipelineCache::null(), &[info], None)
            .map_err(|(_, error)| error);
        let pipeline = match pipelines {
            Ok(pipelines) => pipelines[0],
            Err(error) => {
                core.destroy_render_pass(pass, None);
                return Err(error);
            }
        };
        self.formats.insert(format, (pass, pipeline));
        Ok((pass, pipeline))
    }

    /// Makes the image that holds the shaded copy of a picture.
    /// `view` and `layout` are the program's image view of the picture and the layout it samples it in.
    unsafe fn target(
        &mut self,
        device: &Device,
        view: vk::ImageView,
        layout: vk::ImageLayout,
        format: vk::Format,
        extent: vk::Extent2D,
    ) -> ash::prelude::VkResult<Target> {
        let core = &device.core;
        let (pass, _) = self.pipeline(device, format)?;
        let mut target = Target {
            image: vk::Image::null(),
            memory: vk::DeviceMemory::null(),
            view: vk::ImageView::null(),
            framebuffer: vk::Framebuffer::null(),
            source: vk::DescriptorSet::null(),
            format,
            extent,
        };
        // On an error the partly made target is destroyed; destroying a null handle does nothing.
        let made = (|| {
            let image_info = vk::ImageCreateInfo::default()
                .image_type(vk::ImageType::TYPE_2D)
                .format(format)
                .extent(vk::Extent3D {
                    width: extent.width,
                    height: extent.height,
                    depth: 1,
                })
                .mip_levels(1)
                .array_layers(1)
                .samples(vk::SampleCountFlags::TYPE_1)
                .usage(vk::ImageUsageFlags::COLOR_ATTACHMENT | vk::ImageUsageFlags::SAMPLED);
            target.image = core.create_image(&image_info, None)?;
            let needs = core.get_image_memory_requirements(target.image);
            let kind = (0..self.memory.memory_type_count)
                .find(|index| {
                    let flags = self.memory.memory_types[*index as usize].property_flags;
                    needs.memory_type_bits & (1 << index) != 0
                        && flags.contains(vk::MemoryPropertyFlags::DEVICE_LOCAL)
                })
                .ok_or(vk::Result::ERROR_OUT_OF_DEVICE_MEMORY)?;
            let memory_info = vk::MemoryAllocateInfo::default()
                .allocation_size(needs.size)
                .memory_type_index(kind);
            target.memory = core.allocate_memory(&memory_info, None)?;
            core.bind_image_memory(target.image, target.memory, 0)?;
            let range = vk::ImageSubresourceRange::default()
                .aspect_mask(vk::ImageAspectFlags::COLOR)
                .level_count(1)
                .layer_count(1);
            let view_info = vk::ImageViewCreateInfo::default()
                .image(target.image)
                .view_type(vk::ImageViewType::TYPE_2D)
                .format(format)
                .subresource_range(range);
            target.view = core.create_image_view(&view_info, None)?;
            let views = [target.view];
            let framebuffer_info = vk::FramebufferCreateInfo::default()
                .render_pass(pass)
                .attachments(&views)
                .width(extent.width)
                .height(extent.height)
                .layers(1);
            target.framebuffer = core.create_framebuffer(&framebuffer_info, None)?;
            let layouts = [self.set_layout];
            let set_info = vk::DescriptorSetAllocateInfo::default()
                .descriptor_pool(self.pool)
                .set_layouts(&layouts);
            target.source = core.allocate_descriptor_sets(&set_info)?[0];
            let images = [vk::DescriptorImageInfo::default()
                .sampler(self.sampler)
                .image_view(view)
                .image_layout(layout)];
            let writes = [vk::WriteDescriptorSet::default()
                .dst_set(target.source)
                .descriptor_type(vk::DescriptorType::COMBINED_IMAGE_SAMPLER)
                .image_info(&images)];
            core.update_descriptor_sets(&writes, &[]);
            Ok(())
        })();
        match made {
            Ok(()) => Ok(target),
            Err(error) => {
                self.destroy_target(device, target);
                Err(error)
            }
        }
    }

    unsafe fn destroy_target(&self, device: &Device, target: Target) {
        let core = &device.core;
        if target.source != vk::DescriptorSet::null() {
            let _ = core.free_descriptor_sets(self.pool, &[target.source]);
        }
        core.destroy_framebuffer(target.framebuffer, None);
        core.destroy_image_view(target.view, None);
        core.destroy_image(target.image, None);
        core.free_memory(target.memory, None);
    }

    /// Records the draw that copies a picture into its target.
    unsafe fn copy(&mut self, device: &Device, command: vk::CommandBuffer, target: &Target) {
        let Ok((pass, pipeline)) = self.pipeline(device, target.format) else {
            return;
        };
        let core = &device.core;
        let area = vk::Rect2D {
            offset: vk::Offset2D::default(),
            extent: target.extent,
        };
        let begin = vk::RenderPassBeginInfo::default()
            .render_pass(pass)
            .framebuffer(target.framebuffer)
            .render_area(area);
        core.cmd_begin_render_pass(command, &begin, vk::SubpassContents::INLINE);
        core.cmd_bind_pipeline(command, vk::PipelineBindPoint::GRAPHICS, pipeline);
        let sets = [target.source];
        let point = vk::PipelineBindPoint::GRAPHICS;
        core.cmd_bind_descriptor_sets(command, point, self.layout, 0, &sets, &[]);
        let constants = CopyConstants {
            linear: [1.0, 0.0, 0.0, 1.0],
            offset: [0.0, 0.0],
            tint: if self.tint { 1.0 } else { 0.0 },
        };
        let bytes = std::slice::from_raw_parts(
            (&constants as *const CopyConstants).cast::<u8>(),
            size_of::<CopyConstants>(),
        );
        let stages = vk::ShaderStageFlags::VERTEX | vk::ShaderStageFlags::FRAGMENT;
        core.cmd_push_constants(command, self.layout, stages, 0, bytes);
        let viewport = vk::Viewport {
            x: 0.0,
            y: 0.0,
            width: target.extent.width as f32,
            height: target.extent.height as f32,
            min_depth: 0.0,
            max_depth: 1.0,
        };
        core.cmd_set_viewport(command, 0, &[viewport]);
        core.cmd_set_scissor(command, 0, &[area]);
        core.cmd_draw(command, 3, 1, 0, 0);
        core.cmd_end_render_pass(command);
    }

    /// Makes a descriptor set of the layer with the program's layout `layout`.
    unsafe fn clone_set(
        &self,
        device: &Device,
        layout: vk::DescriptorSetLayout,
        bindings: &SetLayout,
    ) -> ash::prelude::VkResult<Clone> {
        let mut counts: HashMap<vk::DescriptorType, u32> = HashMap::new();
        for (_, kind, count) in &bindings.bindings {
            *counts.entry(*kind).or_default() += count;
        }
        let sizes: Vec<_> = counts
            .iter()
            .filter(|(_, count)| **count > 0)
            .map(|(kind, count)| {
                vk::DescriptorPoolSize::default()
                    .ty(*kind)
                    .descriptor_count(*count)
            })
            .collect();
        let pool_info = vk::DescriptorPoolCreateInfo::default()
            .max_sets(1)
            .pool_sizes(&sizes);
        let pool = device.core.create_descriptor_pool(&pool_info, None)?;
        let layouts = [layout];
        let set_info = vk::DescriptorSetAllocateInfo::default()
            .descriptor_pool(pool)
            .set_layouts(&layouts);
        match device.core.allocate_descriptor_sets(&set_info) {
            Ok(sets) => Ok(Clone { pool, set: sets[0] }),
            Err(error) => {
                device.core.destroy_descriptor_pool(pool, None);
                Err(error)
            }
        }
    }

    unsafe fn destroy(mut self, device: &Device) {
        let core = &device.core;
        for (_, (pass, pipeline)) in self.formats.drain() {
            core.destroy_pipeline(pipeline, None);
            core.destroy_render_pass(pass, None);
        }
        core.destroy_shader_module(self.vertex, None);
        core.destroy_shader_module(self.fragment, None);
        core.destroy_pipeline_layout(self.layout, None);
        core.destroy_descriptor_set_layout(self.set_layout, None);
        core.destroy_descriptor_pool(self.pool, None);
        core.destroy_sampler(self.sampler, None);
    }
}

impl Recording {
    /// Remembers a `vkCmdPushConstants` call, replacing an earlier call for the same range.
    pub fn pushed_constants(
        &mut self,
        layout: vk::PipelineLayout,
        stages: vk::ShaderStageFlags,
        offset: u32,
        data: &[u8],
    ) {
        self.constants.retain(|other| {
            (other.layout, other.stages, other.offset, other.data.len())
                != (layout, stages, offset, data.len())
        });
        if self.constants.len() >= CONSTANTS_KEPT {
            self.constants.remove(0);
        }
        self.constants.push(crate::track::Constants {
            layout,
            stages,
            offset,
            data: data.to_vec(),
        });
    }
}

impl Device {
    /// Draws the shaded copy of every picture. Call it just before the program begins a render
    /// pass into a composition target in `command`.
    pub unsafe fn before_pass(&self, state: &mut State, command: vk::CommandBuffer) {
        if state.pictures.is_empty() || state.gpu_failed {
            return;
        }
        if state.gpu.is_none() {
            match Gpu::new(self) {
                Ok(gpu) => state.gpu = Some(gpu),
                Err(error) => {
                    eprintln!("gamer-vulkan-shader: cannot make the layer's objects: {error}");
                    state.gpu_failed = true;
                    return;
                }
            }
        }
        let Some(gpu) = state.gpu.as_mut() else {
            return;
        };
        let mut ready = Vec::new();
        for (view, picture) in state.pictures.iter_mut() {
            if picture.target.is_none() && !picture.failed {
                let Some(image) = state.images.get(&picture.image) else {
                    continue;
                };
                match gpu.target(self, *view, picture.layout, image.format, image.extent) {
                    Ok(target) => picture.target = Some(target),
                    Err(error) => {
                        eprintln!("gamer-vulkan-shader: cannot make a picture's copy: {error}");
                        picture.failed = true;
                    }
                }
            }
            if let Some(target) = &picture.target {
                gpu.copy(self, command, target);
                ready.push(*view);
            }
        }
        if ready.is_empty() {
            return;
        }
        if let Some(recording) = state.recordings.get_mut(&command) {
            recording.ready = ready;
        }
        self.restore(state, command);
    }

    /// Binds again what the program had bound before the layer's draws replaced it.
    unsafe fn restore(&self, state: &mut State, command: vk::CommandBuffer) {
        let core = &self.core;
        let point = vk::PipelineBindPoint::GRAPHICS;
        let Some(recording) = state.recordings.get(&command) else {
            return;
        };
        if recording.pipeline != vk::Pipeline::null() {
            core.cmd_bind_pipeline(command, point, recording.pipeline);
        }
        if let Some(viewport) = recording.viewport {
            core.cmd_set_viewport(command, 0, &[viewport]);
        }
        if let Some(scissor) = recording.scissor {
            core.cmd_set_scissor(command, 0, &[scissor]);
        }
        for constants in &recording.constants {
            let (layout, stages) = (constants.layout, constants.stages);
            core.cmd_push_constants(command, layout, stages, constants.offset, &constants.data);
        }
        // Bind the sets in the order the program bound them, because a later bind with another
        // layout can disturb an earlier one.
        let mut slots: Vec<_> = (0..recording.sets.len())
            .filter(|index| recording.sets[*index].set != vk::DescriptorSet::null())
            .collect();
        slots.sort_by_key(|index| recording.sets[*index].sequence);
        for index in slots {
            let Some(bound) = state
                .recordings
                .get(&command)
                .map(|found| found.sets[index].clone())
            else {
                return;
            };
            let first = index as u32;
            let sets = self
                .substitute(state, command, bound.layout, first, &[bound.set])
                .unwrap_or_else(|| vec![bound.set]);
            core.cmd_bind_descriptor_sets(
                command,
                point,
                bound.layout,
                first,
                &sets,
                &bound.offsets,
            );
        }
    }

    /// Returns `sets` with each set that names a picture replaced by a copy that names the
    /// picture's shaded image, or nothing when no set names a picture that is ready.
    /// `layout` and `first` are the arguments of the program's `vkCmdBindDescriptorSets`.
    pub unsafe fn substitute(
        &self,
        state: &mut State,
        command: vk::CommandBuffer,
        layout: vk::PipelineLayout,
        first: u32,
        sets: &[vk::DescriptorSet],
    ) -> Option<Vec<vk::DescriptorSet>> {
        let ready = &state.recordings.get(&command)?.ready;
        if ready.is_empty() {
            return None;
        }
        let set_layouts = state.pipeline_layouts.get(&layout)?;
        let gpu = state.gpu.as_ref()?;
        let mut replaced = None;
        let mut used = Vec::new();
        for (index, set) in sets.iter().enumerate() {
            let Some(shadow) = state.sets.get(set) else {
                continue;
            };
            let Some(set_layout) = set_layouts.get(first as usize + index) else {
                continue;
            };
            let Some(bindings) = state
                .set_layouts
                .get(set_layout)
                .filter(|found| found.copyable)
            else {
                continue;
            };
            // The shadow of a set can be older than the set's present layout, so check each entry.
            let images: Vec<_> = shadow
                .entries
                .iter()
                .filter(|entry| ready.contains(&entry.info.image_view))
                .filter(|entry| {
                    bindings.bindings.iter().any(|(binding, kind, count)| {
                        (*binding, *kind) == (entry.binding, entry.kind) && entry.element < *count
                    })
                })
                .filter_map(|entry| {
                    let target = state
                        .pictures
                        .get(&entry.info.image_view)?
                        .target
                        .as_ref()?;
                    let info = vk::DescriptorImageInfo::default()
                        .sampler(entry.info.sampler)
                        .image_view(target.view)
                        .image_layout(vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL);
                    Some((entry.binding, entry.element, entry.kind, [info]))
                })
                .collect();
            if images.is_empty() {
                continue;
            }
            let free = state.clones.entry(bindings.id).or_default().pop();
            let Some(clone) = free.or_else(|| gpu.clone_set(self, *set_layout, bindings).ok())
            else {
                continue;
            };
            let copies: Vec<_> = bindings
                .bindings
                .iter()
                .filter(|(_, _, count)| *count > 0)
                .map(|(binding, _, count)| {
                    vk::CopyDescriptorSet::default()
                        .src_set(*set)
                        .src_binding(*binding)
                        .dst_set(clone.set)
                        .dst_binding(*binding)
                        .descriptor_count(*count)
                })
                .collect();
            // One call would apply its writes before its copies, and the copies would undo them.
            self.core.update_descriptor_sets(&[], &copies);
            let writes: Vec<_> = images
                .iter()
                .map(|(binding, element, kind, info)| {
                    vk::WriteDescriptorSet::default()
                        .dst_set(clone.set)
                        .dst_binding(*binding)
                        .dst_array_element(*element)
                        .descriptor_type(*kind)
                        .image_info(info)
                })
                .collect();
            self.core.update_descriptor_sets(&writes, &[]);
            replaced.get_or_insert_with(|| sets.to_vec())[index] = clone.set;
            used.push((bindings.id, clone));
        }
        state.recordings.get_mut(&command)?.clones.append(&mut used);
        replaced
    }

    /// Takes back the layer's descriptor sets that a command buffer used. Call it when the
    /// program resets or frees the command buffer, which it may only do after the GPU ran it.
    pub fn release(&self, state: &mut State, recording: &mut Recording) {
        for (id, clone) in recording.clones.drain(..) {
            if state.set_layouts.values().any(|layout| layout.id == id) {
                state.clones.entry(id).or_default().push(clone);
            } else {
                state.retired_clones.push((state.frame, clone));
            }
        }
    }

    pub fn retire(&self, state: &mut State, pictures: Vec<Picture>) {
        let frame = state.frame;
        let targets = pictures.into_iter().filter_map(|picture| picture.target);
        state
            .retired_targets
            .extend(targets.map(|target| (frame, target)));
    }

    /// Destroys the retired objects that are old enough, or all of the layer's objects when
    /// `all` is true because the device is being destroyed.
    pub unsafe fn collect(&self, state: &mut State, all: bool) {
        let frame = state.frame;
        let old = |retired: u64| all || frame >= retired + RETIRED_FRAMES;
        let clones = std::mem::take(&mut state.retired_clones);
        for (retired, clone) in clones {
            if old(retired) {
                self.core.destroy_descriptor_pool(clone.pool, None);
            } else {
                state.retired_clones.push((retired, clone));
            }
        }
        let targets = std::mem::take(&mut state.retired_targets);
        for (retired, target) in targets {
            match &state.gpu {
                Some(gpu) if old(retired) => gpu.destroy_target(self, target),
                _ => state.retired_targets.push((retired, target)),
            }
        }
        if !all {
            return;
        }
        let pictures = std::mem::take(&mut state.pictures);
        let recordings = std::mem::take(&mut state.recordings);
        let clones = std::mem::take(&mut state.clones);
        let used = recordings
            .into_values()
            .flat_map(|recording| recording.clones);
        for clone in clones
            .into_values()
            .flatten()
            .chain(used.map(|(_, clone)| clone))
        {
            self.core.destroy_descriptor_pool(clone.pool, None);
        }
        if let Some(gpu) = state.gpu.take() {
            for target in pictures.into_values().filter_map(|picture| picture.target) {
                gpu.destroy_target(self, target);
            }
            gpu.destroy(self);
        }
    }
}
