//! The layer's own Vulkan work: just before the program's composition pass it runs the shader
//! presets over each picture, and it binds copies of the program's descriptor sets that name the
//! result instead of the picture.
//!
//! The commands go into the program's command buffer, so they add no frame and no wait. The
//! program's bound state that they replace is bound again afterwards.
//!
//! For each screen of a picture the steps are: copy the screen upright into an image of the layer
//! (`Screen::input`), run each preset into the next image of `Screen::outputs`, and, unless one
//! upright screen is the whole picture, draw the results into `Shaded::composed`, which is
//! arranged and turned as the picture is.

use crate::track::{
    BoundSet, Content, Descriptor, Picture, Recording, SetLayout, State, ViewShape,
};
use crate::Device;
use ash::vk;
use gamer_shader_common::areas::{screen_areas, Area};
use gamer_shader_common::control::Settings;
use librashader::presets::{ShaderFeatures, ShaderPreset};
use librashader::runtime::vk::{FilterChain, FilterChainOptions, VulkanImage};
use librashader::runtime::{FilterChainParameters, Size, Viewport};
use std::collections::HashMap;
use std::io::Cursor;

/// Frames between retiring an object of the layer and destroying it. A command buffer that uses
/// the object can still be waiting for the GPU, and the layer cannot see when it finishes.
const RETIRED_FRAMES: u64 = 16;
/// Push constant calls remembered for each command buffer, to set them again after the layer's draws.
const CONSTANTS_KEPT: usize = 16;
/// No image of the layer is made larger than this in either direction.
pub const MAXIMUM_SIDE: u64 = 8192;
/// The format of the images that the presets read and write, as in RetroArch.
pub const PRESET_FORMAT: vk::Format = vk::Format::R8G8B8A8_UNORM;

/// How a screen lies in its picture: a point (x, y) of the upright screen, each from 0 to 1, is
/// at `linear * (x, y) + offset` of the screen's area in the picture. `linear` holds the two
/// columns of a matrix whose entries are 0, 1 or -1, so a turn is a quarter turn or a flip.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Turn {
    pub linear: [f32; 4],
    pub offset: [f32; 2],
}

impl Turn {
    pub const UPRIGHT: Turn = Turn {
        linear: [1.0, 0.0, 0.0, 1.0],
        offset: [0.0, 0.0],
    };

    /// True when the screen's width lies along the picture's height.
    pub fn swaps(&self) -> bool {
        self.linear[0] == 0.0
    }

    /// The turn that takes a point of the area in the picture back to the upright screen.
    pub fn inverse(&self) -> Turn {
        let [a, b, c, d] = self.linear;
        let [x, y] = self.offset;
        Turn {
            linear: [a, c, b, d],
            offset: [-(a * x + b * y), -(c * x + d * y)],
        }
    }
}

/// Where the program shows one screen of a picture.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Placement {
    /// The size in window pixels at which the upright screen is shown.
    pub size: (u32, u32),
    pub turn: Turn,
}

/// The push constants of `shaders/copy.vert` and `shaders/copy.frag`.
#[repr(C)]
struct CopyConstants {
    linear: [f32; 4],
    offset: [f32; 2],
    gamma: f32,
}

/// An image of the layer with its memory and view, and a framebuffer when the layer's own
/// pipeline draws into it.
#[derive(Clone, Copy)]
pub struct Canvas {
    pub image: vk::Image,
    memory: vk::DeviceMemory,
    pub view: vk::ImageView,
    framebuffer: vk::Framebuffer,
    format: vk::Format,
    pub extent: vk::Extent2D,
}

impl Canvas {
    /// A canvas of null handles, which `Gpu::destroy_canvas` accepts.
    pub const NONE: Canvas = Canvas {
        image: vk::Image::null(),
        memory: vk::DeviceMemory::null(),
        view: vk::ImageView::null(),
        framebuffer: vk::Framebuffer::null(),
        format: vk::Format::UNDEFINED,
        extent: vk::Extent2D {
            width: 0,
            height: 0,
        },
    };
}

/// The presets as loaded for one screen of a picture, and the images they are drawn into.
struct Screen {
    area: Area,
    placement: Placement,
    chains: Vec<FilterChain>,
    input: Canvas,
    /// `outputs[n]` is the result of preset n.
    outputs: Vec<Canvas>,
    /// The layer's descriptor sets that sample the program's picture and the last output.
    picture_set: vk::DescriptorSet,
    output_set: vk::DescriptorSet,
}

/// What the layer keeps for one picture.
pub struct Shaded {
    screens: Vec<Screen>,
    composed: Option<Canvas>,
    /// True once `composed` has been drawn into.
    composed_drawn: bool,
    /// The image view to show in the picture's place.
    pub view: vk::ImageView,
    /// The layer's 2D view of the program's image, when the program's own view is a 2D array.
    source: vk::ImageView,
    /// The layer's 2D array view of its result, which is then `view`.
    shown: vk::ImageView,
    /// What the images and presets were made for.
    extent: vk::Extent2D,
    /// The `version` of the picture's placements that the images were made for.
    version: u64,
    presets_version: u64,
    parameters_applied: usize,
}

/// A descriptor set of the layer with the same layout as one of the program's sets.
pub struct Clone {
    pool: vk::DescriptorPool,
    pub set: vk::DescriptorSet,
}

pub struct Gpu {
    memory: vk::PhysicalDeviceMemoryProperties,
    nearest: vk::Sampler,
    linear: vk::Sampler,
    pool: vk::DescriptorPool,
    set_layout: vk::DescriptorSetLayout,
    layout: vk::PipelineLayout,
    vertex: vk::ShaderModule,
    fragment: vk::ShaderModule,
    /// For a canvas of each format: the render pass that draws into it afresh, the render pass
    /// that keeps what the canvas holds outside the pass's area, and the pipeline for both.
    formats: HashMap<vk::Format, (vk::RenderPass, vk::RenderPass, vk::Pipeline)>,
}

/// True for a format that holds depth or stencil values, into which the layer never draws.
pub fn is_depth(format: vk::Format) -> bool {
    [
        vk::Format::D16_UNORM,
        vk::Format::X8_D24_UNORM_PACK32,
        vk::Format::D32_SFLOAT,
        vk::Format::S8_UINT,
        vk::Format::D16_UNORM_S8_UINT,
        vk::Format::D24_UNORM_S8_UINT,
        vk::Format::D32_SFLOAT_S8_UINT,
    ]
    .contains(&format)
}

fn is_srgb(format: vk::Format) -> bool {
    [
        vk::Format::R8G8B8A8_SRGB,
        vk::Format::B8G8R8A8_SRGB,
        vk::Format::A8B8G8R8_SRGB_PACK32,
    ]
    .contains(&format)
}

/// Divides a picture of `extent` into screens, and returns the multiple by which the emulator
/// enlarged it. `turn` says how the screens lie in the picture, because `native` is the size of
/// an upright screen.
pub fn areas_of(extent: vk::Extent2D, native: Option<(u32, u32)>, turn: Turn) -> (u32, Vec<Area>) {
    if !turn.swaps() {
        return screen_areas((extent.width, extent.height), native);
    }
    let (multiple, areas) = screen_areas((extent.height, extent.width), native);
    let turned = |area: &Area| Area {
        x: area.y,
        y: area.x,
        width: area.height,
        height: area.width,
    };
    (multiple, areas.iter().map(turned).collect())
}

/// The size of an area as the upright screen sees it.
pub fn upright(area: &Area, turn: Turn) -> (u32, u32) {
    if turn.swaps() {
        (area.height, area.width)
    } else {
        (area.width, area.height)
    }
}

impl Gpu {
    unsafe fn new(device: &Device) -> ash::prelude::VkResult<Self> {
        let core = &device.core;
        let sampler = |filter: vk::Filter| {
            let info = vk::SamplerCreateInfo::default()
                .mag_filter(filter)
                .min_filter(filter)
                .address_mode_u(vk::SamplerAddressMode::CLAMP_TO_EDGE)
                .address_mode_v(vk::SamplerAddressMode::CLAMP_TO_EDGE)
                .address_mode_w(vk::SamplerAddressMode::CLAMP_TO_EDGE);
            core.create_sampler(&info, None)
        };
        let sizes = [vk::DescriptorPoolSize::default()
            .ty(vk::DescriptorType::COMBINED_IMAGE_SAMPLER)
            .descriptor_count(128)];
        let pool_info = vk::DescriptorPoolCreateInfo::default()
            .flags(vk::DescriptorPoolCreateFlags::FREE_DESCRIPTOR_SET)
            .max_sets(128)
            .pool_sizes(&sizes);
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
        let module = |bytes: &[u8]| {
            let code = ash::util::read_spv(&mut Cursor::new(bytes)).expect("embedded SPIR-V");
            core.create_shader_module(&vk::ShaderModuleCreateInfo::default().code(&code), None)
        };
        // A failure here leaves a few objects for the device's destruction to report; it happens
        // only when the device is out of memory.
        Ok(Self {
            memory: device
                .instance
                .get_physical_device_memory_properties(device.physical),
            nearest: sampler(vk::Filter::NEAREST)?,
            linear: sampler(vk::Filter::LINEAR)?,
            pool: core.create_descriptor_pool(&pool_info, None)?,
            set_layout,
            layout: core.create_pipeline_layout(&layout_info, None)?,
            vertex: module(include_bytes!("../shaders/copy.vert.spv"))?,
            fragment: module(include_bytes!("../shaders/copy.frag.spv"))?,
            formats: HashMap::new(),
        })
    }

    /// Returns the two render passes and the pipeline that draw into a canvas of `format`.
    unsafe fn pipeline(
        &mut self,
        device: &Device,
        format: vk::Format,
    ) -> ash::prelude::VkResult<(vk::RenderPass, vk::RenderPass, vk::Pipeline)> {
        if let Some(found) = self.formats.get(&format) {
            return Ok(*found);
        }
        let core = &device.core;
        let sampled = vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL;
        let attachments = [vk::AttachmentDescription::default()
            .format(format)
            .samples(vk::SampleCountFlags::TYPE_1)
            .load_op(vk::AttachmentLoadOp::CLEAR)
            .store_op(vk::AttachmentStoreOp::STORE)
            .stencil_load_op(vk::AttachmentLoadOp::DONT_CARE)
            .stencil_store_op(vk::AttachmentStoreOp::DONT_CARE)
            .final_layout(sampled)];
        // Starting from the layout the canvas is in keeps what lies outside the pass's area.
        let keeping_attachments = [attachments[0].initial_layout(sampled)];
        let references = [
            vk::AttachmentReference::default().layout(vk::ImageLayout::COLOR_ATTACHMENT_OPTIMAL)
        ];
        let subpasses = [vk::SubpassDescription::default()
            .pipeline_bind_point(vk::PipelineBindPoint::GRAPHICS)
            .color_attachments(&references)];
        // The canvas was last read by a draw of an earlier frame, and is read next by the draw
        // that follows.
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
        let keeping_info = pass_info.attachments(&keeping_attachments);
        let keeping = match core.create_render_pass(&keeping_info, None) {
            Ok(keeping) => keeping,
            Err(error) => {
                core.destroy_render_pass(pass, None);
                return Err(error);
            }
        };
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
                core.destroy_render_pass(keeping, None);
                return Err(error);
            }
        };
        self.formats.insert(format, (pass, keeping, pipeline));
        Ok((pass, keeping, pipeline))
    }

    /// Returns a memory type that is among `allowed`, a mask of type indices, and has `flags`.
    pub fn memory_type(&self, allowed: u32, flags: vk::MemoryPropertyFlags) -> Option<u32> {
        (0..self.memory.memory_type_count).find(|index| {
            let has = self.memory.memory_types[*index as usize].property_flags;
            allowed & (1 << index) != 0 && has.contains(flags)
        })
    }

    /// Frees descriptor sets that `sampling_set` made; null handles are skipped.
    pub unsafe fn free_sets(&self, device: &Device, sets: &[vk::DescriptorSet]) {
        for set in sets.iter().filter(|set| **set != vk::DescriptorSet::null()) {
            let _ = device.core.free_descriptor_sets(self.pool, &[*set]);
        }
    }

    /// Makes an image of the layer. `drawn` is true when the layer's own pipeline draws into it.
    pub unsafe fn canvas(
        &mut self,
        device: &Device,
        format: vk::Format,
        extent: vk::Extent2D,
        drawn: bool,
    ) -> ash::prelude::VkResult<Canvas> {
        let core = &device.core;
        let mut canvas = Canvas {
            image: vk::Image::null(),
            memory: vk::DeviceMemory::null(),
            view: vk::ImageView::null(),
            framebuffer: vk::Framebuffer::null(),
            format,
            extent,
        };
        // On an error the partly made canvas is destroyed; destroying a null handle does nothing.
        let made = (|| {
            // A preset copies its input to keep earlier frames, and may make mipmaps of it.
            let usage = vk::ImageUsageFlags::COLOR_ATTACHMENT
                | vk::ImageUsageFlags::SAMPLED
                | vk::ImageUsageFlags::TRANSFER_SRC
                | vk::ImageUsageFlags::TRANSFER_DST;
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
                .usage(usage);
            canvas.image = core.create_image(&image_info, None)?;
            let needs = core.get_image_memory_requirements(canvas.image);
            let kind = self
                .memory_type(
                    needs.memory_type_bits,
                    vk::MemoryPropertyFlags::DEVICE_LOCAL,
                )
                .ok_or(vk::Result::ERROR_OUT_OF_DEVICE_MEMORY)?;
            let memory_info = vk::MemoryAllocateInfo::default()
                .allocation_size(needs.size)
                .memory_type_index(kind);
            canvas.memory = core.allocate_memory(&memory_info, None)?;
            core.bind_image_memory(canvas.image, canvas.memory, 0)?;
            let range = vk::ImageSubresourceRange::default()
                .aspect_mask(vk::ImageAspectFlags::COLOR)
                .level_count(1)
                .layer_count(1);
            let view_info = vk::ImageViewCreateInfo::default()
                .image(canvas.image)
                .view_type(vk::ImageViewType::TYPE_2D)
                .format(format)
                .subresource_range(range);
            canvas.view = core.create_image_view(&view_info, None)?;
            if drawn {
                let (pass, ..) = self.pipeline(device, format)?;
                let views = [canvas.view];
                let framebuffer_info = vk::FramebufferCreateInfo::default()
                    .render_pass(pass)
                    .attachments(&views)
                    .width(extent.width)
                    .height(extent.height)
                    .layers(1);
                canvas.framebuffer = core.create_framebuffer(&framebuffer_info, None)?;
            }
            Ok(())
        })();
        match made {
            Ok(()) => Ok(canvas),
            Err(error) => {
                self.destroy_canvas(device, canvas);
                Err(error)
            }
        }
    }

    /// Makes a view of `kind` of one mip level and one array layer of `image`.
    pub unsafe fn view_of(
        &self,
        device: &Device,
        image: vk::Image,
        format: vk::Format,
        kind: vk::ImageViewType,
        level: u32,
        layer: u32,
    ) -> ash::prelude::VkResult<vk::ImageView> {
        let range = vk::ImageSubresourceRange::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .base_mip_level(level)
            .level_count(1)
            .base_array_layer(layer)
            .layer_count(1);
        let info = vk::ImageViewCreateInfo::default()
            .image(image)
            .view_type(kind)
            .format(format)
            .subresource_range(range);
        device.core.create_image_view(&info, None)
    }

    pub unsafe fn destroy_canvas(&self, device: &Device, canvas: Canvas) {
        let core = &device.core;
        core.destroy_framebuffer(canvas.framebuffer, None);
        core.destroy_image_view(canvas.view, None);
        core.destroy_image(canvas.image, None);
        core.free_memory(canvas.memory, None);
    }

    /// Makes one of the layer's descriptor sets that samples `view` in `layout`.
    pub unsafe fn sampling_set(
        &self,
        device: &Device,
        view: vk::ImageView,
        layout: vk::ImageLayout,
        smooth: bool,
    ) -> ash::prelude::VkResult<vk::DescriptorSet> {
        let layouts = [self.set_layout];
        let set_info = vk::DescriptorSetAllocateInfo::default()
            .descriptor_pool(self.pool)
            .set_layouts(&layouts);
        let set = device.core.allocate_descriptor_sets(&set_info)?[0];
        let images = [vk::DescriptorImageInfo::default()
            .sampler(if smooth { self.linear } else { self.nearest })
            .image_view(view)
            .image_layout(layout)];
        let writes = [vk::WriteDescriptorSet::default()
            .dst_set(set)
            .descriptor_type(vk::DescriptorType::COMBINED_IMAGE_SAMPLER)
            .image_info(&images)];
        device.core.update_descriptor_sets(&writes, &[]);
        Ok(set)
    }

    /// Makes what the layer keeps for one picture: the presets and the images for each screen.
    /// `view` and `layout` are the program's image view of the picture and the layout it samples
    /// it in; `format` and `extent` are the picture's. `screens` is what `Picture::screens`
    /// returned, and `version` the picture's version of it. `old` is what was kept before; its
    /// presets are taken over when they are still the wanted ones.
    #[allow(clippy::too_many_arguments)]
    unsafe fn shaded(
        &mut self,
        device: &Device,
        queue: vk::Queue,
        command: vk::CommandBuffer,
        view: (vk::ImageView, vk::Image, Option<ViewShape>),
        layout: vk::ImageLayout,
        format: vk::Format,
        extent: vk::Extent2D,
        screens: (u32, Vec<Area>, Vec<Placement>),
        version: u64,
        settings: &Settings,
        old: Option<&mut Shaded>,
    ) -> Result<Shaded, String> {
        let (multiple, areas, placements) = screens;
        let mut parameters_applied = 0;
        let mut kept: Vec<Vec<FilterChain>> = match old {
            // The presets go to the screens in order. A screen beyond those kept loads its own.
            Some(old) if old.presets_version == settings.presets_version => {
                parameters_applied = old.parameters_applied;
                old.screens
                    .iter_mut()
                    .map(|screen| std::mem::take(&mut screen.chains))
                    .collect()
            }
            _ => Vec::new(),
        };
        let mut shaded = Shaded {
            screens: Vec::new(),
            composed: None,
            composed_drawn: false,
            view: vk::ImageView::null(),
            source: vk::ImageView::null(),
            shown: vk::ImageView::null(),
            extent,
            version,
            presets_version: settings.presets_version,
            parameters_applied,
        };
        let failed = |gpu: &Gpu, shaded: Shaded, error: String| {
            gpu.destroy_shaded(device, shaded);
            Err(error)
        };
        let vulkan = |error: vk::Result| error.to_string();
        // The layer's shaders sample a plain 2D image, and the program's shader samples the kind
        // of view it made. So a 2D array view is read through a 2D view of its first layer, and
        // the result is handed over as a 2D array view. Only that first layer is shaded.
        let (mut view, image, shape) = view;
        let array = vk::ImageViewType::TYPE_2D_ARRAY;
        if let Some(shape) = shape {
            if shape.kind != array {
                let error = format!("a picture with a {:?} view is not shaded", shape.kind);
                return failed(self, shaded, error);
            }
            let plain = vk::ImageViewType::TYPE_2D;
            match self.view_of(device, image, shape.format, plain, shape.level, shape.layer) {
                Ok(source) => {
                    shaded.source = source;
                    view = source;
                }
                Err(error) => return failed(self, shaded, vulkan(error)),
            }
        }
        for (area, placement) in areas.iter().zip(&placements) {
            let size = upright(area, placement.turn);
            let input_extent = vk::Extent2D {
                width: (size.0 / multiple).max(1),
                height: (size.1 / multiple).max(1),
            };
            let input = match self.canvas(device, PRESET_FORMAT, input_extent, true) {
                Ok(input) => input,
                Err(error) => return failed(self, shaded, vulkan(error)),
            };
            let mut screen = Screen {
                area: *area,
                placement: *placement,
                chains: if kept.is_empty() {
                    Vec::new()
                } else {
                    kept.remove(0)
                },
                input,
                outputs: Vec::new(),
                picture_set: vk::DescriptorSet::null(),
                output_set: vk::DescriptorSet::null(),
            };
            let made = (|| {
                screen.picture_set = self
                    .sampling_set(device, view, layout, multiple > 1)
                    .map_err(vulkan)?;
                if screen.chains.is_empty() {
                    // Each screen gets its own copy of the presets, because a preset keeps
                    // earlier frames of its input.
                    let options = FilterChainOptions {
                        frames_in_flight: RETIRED_FRAMES as u32,
                        force_no_mipmaps: false,
                        use_dynamic_rendering: false,
                        disable_cache: true,
                    };
                    for path in &settings.presets {
                        let objects = (
                            device.physical,
                            device.instance.clone(),
                            device.core.clone(),
                            queue,
                        );
                        let preset = ShaderPreset::try_parse(path, ShaderFeatures::NONE)
                            .map_err(|error| format!("error loading {path}: {error}"))?;
                        let chain = FilterChain::load_from_preset_deferred(
                            preset,
                            objects,
                            command,
                            Some(&options),
                        )
                        .map_err(|error| format!("error loading {path}: {error}"))?;
                        screen.chains.push(chain);
                    }
                }
                let output_extent = vk::Extent2D {
                    width: placement.size.0,
                    height: placement.size.1,
                };
                for _ in 0..screen.chains.len() {
                    let output = self
                        .canvas(device, PRESET_FORMAT, output_extent, false)
                        .map_err(vulkan)?;
                    screen.outputs.push(output);
                }
                Ok(())
            })();
            shaded.screens.push(screen);
            if let Err(error) = made {
                return failed(self, shaded, error);
            }
        }
        // The program samples what it is given with the coordinates it uses for the picture. One
        // upright screen that is the whole picture can be handed over as the presets drew it.
        // Anything else is put together in `composed`, which is the picture enlarged so that the
        // screen shown largest has one texel for each pixel it covers in the window.
        let all = Area {
            x: 0,
            y: 0,
            width: extent.width,
            height: extent.height,
        };
        let whole = areas[..] == [all] && placements[0].turn == Turn::UPRIGHT && !is_srgb(format);
        if let (true, Some(last)) = (whole, shaded.screens[0].outputs.last()) {
            shaded.view = last.view;
            if shape.is_some() {
                match self.view_of(device, last.image, last.format, array, 0, 0) {
                    Ok(shown) => (shaded.shown, shaded.view) = (shown, shown),
                    Err(error) => return failed(self, shaded, vulkan(error)),
                }
            }
            return Ok(shaded);
        }
        let enlarged = |picture: u32, shown: u32, area: u32| {
            ((picture as u64 * shown as u64 + area as u64 / 2) / area.max(1) as u64)
                .clamp(1, MAXIMUM_SIDE) as u32
        };
        let composed_extent = areas
            .iter()
            .zip(&placements)
            .max_by_key(|(_, placement)| placement.size.0 as u64 * placement.size.1 as u64)
            .map(|(area, placement)| {
                let shown = if placement.turn.swaps() {
                    (placement.size.1, placement.size.0)
                } else {
                    placement.size
                };
                vk::Extent2D {
                    width: enlarged(extent.width, shown.0, area.width),
                    height: enlarged(extent.height, shown.1, area.height),
                }
            })
            .unwrap_or(extent);
        let composed = match self.canvas(device, format, composed_extent, true) {
            Ok(composed) => composed,
            Err(error) => return failed(self, shaded, vulkan(error)),
        };
        shaded.view = composed.view;
        shaded.composed = Some(composed);
        if shape.is_some() {
            match self.view_of(device, composed.image, composed.format, array, 0, 0) {
                Ok(shown) => (shaded.shown, shaded.view) = (shown, shown),
                Err(error) => return failed(self, shaded, vulkan(error)),
            }
        }
        for index in 0..shaded.screens.len() {
            let screen = &shaded.screens[index];
            let last = screen
                .outputs
                .last()
                .map_or(screen.input.view, |output| output.view);
            let place = screen.area.scaled((extent.width, extent.height), {
                (composed_extent.width, composed_extent.height)
            });
            let exact = upright(&place, screen.placement.turn) == screen.placement.size;
            let layout = vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL;
            match self.sampling_set(device, last, layout, !exact) {
                Ok(set) => shaded.screens[index].output_set = set,
                Err(error) => return failed(self, shaded, vulkan(error)),
            }
        }
        Ok(shaded)
    }

    unsafe fn destroy_shaded(&self, device: &Device, shaded: Shaded) {
        device.core.destroy_image_view(shaded.source, None);
        device.core.destroy_image_view(shaded.shown, None);
        for screen in shaded.screens {
            self.free_sets(device, &[screen.picture_set, screen.output_set]);
            // Dropping a preset frees its own Vulkan objects.
            drop(screen.chains);
            self.destroy_canvas(device, screen.input);
            for output in screen.outputs {
                self.destroy_canvas(device, output);
            }
        }
        if let Some(composed) = shaded.composed {
            self.destroy_canvas(device, composed);
        }
    }

    /// Records one pass of the layer's pipeline into `canvas`. Each draw is the descriptor set to
    /// sample, the rectangle of the canvas to fill, the turn that takes a point of that rectangle
    /// to a point of the sampled image, and the `gamma` constant of `shaders/copy.frag`.
    /// `keeping` is true to leave the canvas as it is outside the rectangles of the draws; the
    /// canvas must then have been drawn into before.
    pub unsafe fn draw(
        &mut self,
        device: &Device,
        command: vk::CommandBuffer,
        canvas: &Canvas,
        draws: &[(vk::DescriptorSet, vk::Rect2D, Turn, f32)],
        keeping: bool,
    ) {
        let Ok((fresh, kept, pipeline)) = self.pipeline(device, canvas.format) else {
            return;
        };
        let core = &device.core;
        let point = vk::PipelineBindPoint::GRAPHICS;
        let mut area = vk::Rect2D {
            offset: vk::Offset2D::default(),
            extent: canvas.extent,
        };
        if keeping {
            // The pass clears and draws only the smallest rectangle that holds every draw.
            let (mut left, mut top, mut right, mut bottom) = (i32::MAX, i32::MAX, 0, 0);
            for (_, place, ..) in draws {
                left = left.min(place.offset.x);
                top = top.min(place.offset.y);
                right = right.max(place.offset.x + place.extent.width as i32);
                bottom = bottom.max(place.offset.y + place.extent.height as i32);
            }
            if left >= right || top >= bottom {
                return;
            }
            area = vk::Rect2D {
                offset: vk::Offset2D { x: left, y: top },
                extent: vk::Extent2D {
                    width: (right - left) as u32,
                    height: (bottom - top) as u32,
                },
            };
        }
        let pass = if keeping { kept } else { fresh };
        // Black where no screen is, such as the gap between two screens.
        let clears = [vk::ClearValue {
            color: vk::ClearColorValue {
                float32: [0.0, 0.0, 0.0, 1.0],
            },
        }];
        let begin = vk::RenderPassBeginInfo::default()
            .render_pass(pass)
            .framebuffer(canvas.framebuffer)
            .render_area(area)
            .clear_values(&clears);
        core.cmd_begin_render_pass(command, &begin, vk::SubpassContents::INLINE);
        core.cmd_bind_pipeline(command, point, pipeline);
        for (set, place, turn, gamma) in draws {
            core.cmd_bind_descriptor_sets(command, point, self.layout, 0, &[*set], &[]);
            let constants = CopyConstants {
                linear: turn.linear,
                offset: turn.offset,
                gamma: *gamma,
            };
            let bytes = std::slice::from_raw_parts(
                (&constants as *const CopyConstants).cast::<u8>(),
                size_of::<CopyConstants>(),
            );
            let stages = vk::ShaderStageFlags::VERTEX | vk::ShaderStageFlags::FRAGMENT;
            core.cmd_push_constants(command, self.layout, stages, 0, bytes);
            let viewport = vk::Viewport {
                x: place.offset.x as f32,
                y: place.offset.y as f32,
                width: place.extent.width as f32,
                height: place.extent.height as f32,
                min_depth: 0.0,
                max_depth: 1.0,
            };
            core.cmd_set_viewport(command, 0, &[viewport]);
            core.cmd_set_scissor(command, 0, &[*place]);
            core.cmd_draw(command, 3, 1, 0, 0);
        }
        core.cmd_end_render_pass(command);
    }

    /// Records the commands that shade one picture of `format`.
    unsafe fn shade(
        &mut self,
        device: &Device,
        command: vk::CommandBuffer,
        shaded: &mut Shaded,
        format: vk::Format,
        frame: u64,
    ) -> Result<(), String> {
        let core = &device.core;
        let picture = (shaded.extent.width as f32, shaded.extent.height as f32);
        let range = vk::ImageSubresourceRange::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .level_count(1)
            .layer_count(1);
        for index in 0..shaded.screens.len() {
            // Copy the screen upright into the presets' input. A point of the input lies at
            // `turn` of the screen's area, and the area is a part of the picture.
            let screen = &shaded.screens[index];
            let (area, turn) = (screen.area, screen.placement.turn);
            let scale = (
                area.width as f32 / picture.0,
                area.height as f32 / picture.1,
            );
            let [a, b, c, d] = turn.linear;
            let from_picture = Turn {
                linear: [a * scale.0, b * scale.1, c * scale.0, d * scale.1],
                offset: [
                    area.x as f32 / picture.0 + turn.offset[0] * scale.0,
                    area.y as f32 / picture.1 + turn.offset[1] * scale.1,
                ],
            };
            let whole = vk::Rect2D {
                offset: vk::Offset2D::default(),
                extent: screen.input.extent,
            };
            // The presets work on the values as the program stored them. Sampling an sRGB
            // picture decodes them, so the copy encodes them again.
            let gamma = if is_srgb(format) { 1.0 } else { 0.0 };
            let draws = [(screen.picture_set, whole, from_picture, gamma)];
            let input = screen.input;
            self.draw(device, command, &input, &draws, false);

            let screen = &mut shaded.screens[index];
            let output_size = Size::new(screen.placement.size.0, screen.placement.size.1);
            for (preset, chain) in screen.chains.iter_mut().enumerate() {
                let source = if preset == 0 {
                    &screen.input
                } else {
                    &screen.outputs[preset - 1]
                };
                let output = &screen.outputs[preset];
                // librashader draws into an image that is laid out as a colour attachment and
                // leaves it so; the next reader samples it.
                let to_attachment = vk::ImageMemoryBarrier::default()
                    .src_access_mask(vk::AccessFlags::SHADER_READ)
                    .dst_access_mask(vk::AccessFlags::COLOR_ATTACHMENT_WRITE)
                    .old_layout(vk::ImageLayout::UNDEFINED)
                    .new_layout(vk::ImageLayout::COLOR_ATTACHMENT_OPTIMAL)
                    .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .image(output.image)
                    .subresource_range(range);
                core.cmd_pipeline_barrier(
                    command,
                    vk::PipelineStageFlags::FRAGMENT_SHADER,
                    vk::PipelineStageFlags::COLOR_ATTACHMENT_OUTPUT,
                    vk::DependencyFlags::empty(),
                    &[],
                    &[],
                    &[to_attachment],
                );
                let input_image = VulkanImage {
                    image: source.image,
                    size: Size::new(source.extent.width, source.extent.height),
                    format: PRESET_FORMAT,
                };
                let output_image = VulkanImage {
                    image: output.image,
                    size: output_size,
                    format: PRESET_FORMAT,
                };
                let viewport = Viewport {
                    x: 0.0,
                    y: 0.0,
                    mvp: None,
                    output: output_image,
                    size: output_size,
                };
                chain
                    .frame(&input_image, &viewport, command, frame as usize, None)
                    .map_err(|error| format!("error drawing: {error}"))?;
                let to_sampled = vk::ImageMemoryBarrier::default()
                    .src_access_mask(vk::AccessFlags::COLOR_ATTACHMENT_WRITE)
                    .dst_access_mask(vk::AccessFlags::SHADER_READ)
                    .old_layout(vk::ImageLayout::COLOR_ATTACHMENT_OPTIMAL)
                    .new_layout(vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL)
                    .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
                    .image(output.image)
                    .subresource_range(range);
                core.cmd_pipeline_barrier(
                    command,
                    vk::PipelineStageFlags::COLOR_ATTACHMENT_OUTPUT,
                    vk::PipelineStageFlags::FRAGMENT_SHADER,
                    vk::DependencyFlags::empty(),
                    &[],
                    &[],
                    &[to_sampled],
                );
            }
        }
        let Some(composed) = &shaded.composed else {
            return Ok(());
        };
        // Put each screen's result where the screen is in the picture, turned as the picture is,
        // so that the program's own draw shows it as before. The program's sampling decodes an
        // sRGB picture, so the values are decoded here to be stored encoded.
        let gamma = if is_srgb(format) { -1.0 } else { 0.0 };
        let size = (composed.extent.width, composed.extent.height);
        let draws: Vec<_> = shaded
            .screens
            .iter()
            .map(|screen| {
                let place = screen
                    .area
                    .scaled((shaded.extent.width, shaded.extent.height), size);
                let rectangle = vk::Rect2D {
                    offset: vk::Offset2D {
                        x: place.x as i32,
                        y: place.y as i32,
                    },
                    extent: vk::Extent2D {
                        width: place.width,
                        height: place.height,
                    },
                };
                (
                    screen.output_set,
                    rectangle,
                    screen.placement.turn.inverse(),
                    gamma,
                )
            })
            .collect();
        // The composed image can be far larger than what is shown of it, so after the first time
        // only the screens' own rectangles are cleared and drawn.
        let composed = *composed;
        self.draw(device, command, &composed, &draws, shaded.composed_drawn);
        shaded.composed_drawn = true;
        Ok(())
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
        for (_, (pass, keeping, pipeline)) in self.formats.drain() {
            core.destroy_pipeline(pipeline, None);
            core.destroy_render_pass(pass, None);
            core.destroy_render_pass(keeping, None);
        }
        core.destroy_shader_module(self.vertex, None);
        core.destroy_shader_module(self.fragment, None);
        core.destroy_pipeline_layout(self.layout, None);
        core.destroy_descriptor_set_layout(self.set_layout, None);
        core.destroy_descriptor_pool(self.pool, None);
        core.destroy_sampler(self.nearest, None);
        core.destroy_sampler(self.linear, None);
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
    /// Shades every picture. Call it just before the program begins a render pass into a
    /// composition target in `command`.
    pub unsafe fn before_pass(&self, state: &mut State, command: vk::CommandBuffer) {
        let settings = &state.settings;
        if state.pictures.is_empty()
            || state.gpu_failed
            || !settings.enabled
            || settings.presets.is_empty()
        {
            return;
        }
        if state.gpu.is_none() {
            match Gpu::new(self) {
                Ok(gpu) => state.gpu = Some(gpu),
                Err(error) => {
                    state.status = Some(format!("error making the layer's objects: {error}"));
                    state.gpu_failed = true;
                    return;
                }
            }
        }
        let Some(gpu) = state.gpu.as_mut() else {
            return;
        };
        let mut ready = HashMap::new();
        for (view, picture) in state.pictures.iter_mut() {
            let Some(image) = state.images.get(&picture.image) else {
                continue;
            };
            let current = picture.shaded.as_ref().is_some_and(|shaded| {
                shaded.presets_version == settings.presets_version
                    && shaded.extent == image.extent
                    && shaded.version == picture.version
            });
            if !current && picture.failed != Some(settings.presets_version) {
                let made = gpu.shaded(
                    self,
                    state.queue,
                    command,
                    (*view, picture.image, state.view_shapes.get(view).copied()),
                    picture.layout,
                    image.format,
                    image.extent,
                    picture.screens(image.extent, state.native),
                    picture.version,
                    settings,
                    picture.shaded.as_mut(),
                );
                let old = match made {
                    Ok(shaded) => {
                        let names: Vec<_> = settings
                            .presets
                            .iter()
                            .map(|path| path.rsplit('/').next().unwrap_or(path))
                            .collect();
                        state.status = Some(format!("running {}", names.join(" + ")));
                        picture.shaded.replace(shaded)
                    }
                    Err(error) => {
                        state.status = Some(error);
                        picture.failed = Some(settings.presets_version);
                        picture.shaded.take()
                    }
                };
                state.retired.extend(old.map(|old| (state.frame, old)));
            }
            let Some(shaded) = picture.shaded.as_mut() else {
                continue;
            };
            // The presets run again only over a picture that the program has drawn anew. A
            // program that keeps several pictures and shows them in turn, as Dolphin does,
            // would otherwise pay for all of them in every frame.
            let drawn_anew = image.frame_written >= picture.shaded_frame;
            let changed = !current || shaded.parameters_applied != settings.parameters.len();
            if !drawn_anew && !changed {
                ready.insert(*view, shaded.view);
                continue;
            }
            picture.shaded_frame = state.frame;
            let new =
                &settings.parameters[shaded.parameters_applied.min(settings.parameters.len())..];
            for (parameter, value) in new {
                for chain in shaded.screens.iter().flat_map(|screen| &screen.chains) {
                    chain.parameters().set_parameter_value(parameter, *value);
                }
            }
            shaded.parameters_applied = settings.parameters.len();
            match gpu.shade(self, command, shaded, image.format, state.frame) {
                Ok(()) => {
                    ready.insert(*view, shaded.view);
                }
                Err(error) => {
                    state.status = Some(error);
                    picture.failed = Some(settings.presets_version);
                    state
                        .retired
                        .extend(picture.shaded.take().map(|old| (state.frame, old)));
                }
            }
        }
        if let Some(recording) = state.recordings.get_mut(&command) {
            recording.ready = ready;
        }
        self.choose_probe(state, command);
        // Even a picture that failed may have left the layer's pipeline bound.
        self.restore(state, command);
    }

    /// Binds again what the program had bound before the layer's draws replaced it.
    pub unsafe fn restore(&self, state: &mut State, command: vk::CommandBuffer) {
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
        if let Some(blend_constants) = recording.blend_constants {
            core.cmd_set_blend_constants(command, &blend_constants);
        }
        for (binding, bound) in recording.vertex_buffers.iter().enumerate() {
            if let Some((buffer, offset)) = bound {
                core.cmd_bind_vertex_buffers(command, binding as u32, &[*buffer], &[*offset]);
            }
        }
        if let Some((buffer, offset, kind)) = recording.index_buffer {
            core.cmd_bind_index_buffer(command, buffer, offset, kind);
        }
        for constants in &recording.constants {
            let (layout, stages) = (constants.layout, constants.stages);
            core.cmd_push_constants(command, layout, stages, constants.offset, &constants.data);
        }
        // Bind the sets in the order the program bound them, because a later bind with another
        // layout can disturb an earlier one.
        let mut slots: Vec<_> = (0..recording.sets.len())
            .filter(|index| recording.sets[*index].filled())
            .collect();
        slots.sort_by_key(|index| recording.sets[*index].sequence);
        let ready = recording.ready.clone();
        for index in slots {
            let Some(bound) = state
                .recordings
                .get(&command)
                .map(|found| found.sets[index].clone())
            else {
                return;
            };
            self.bind_slot(state, command, point, index as u32, &bound, &ready);
        }
    }

    /// Sets slot `slot` of `command` to what `bound` holds: its descriptor set, or the
    /// descriptors that the program pushed. Each image view in `replaced` is exchanged for its
    /// replacement on the way.
    pub unsafe fn bind_slot(
        &self,
        state: &mut State,
        command: vk::CommandBuffer,
        point: vk::PipelineBindPoint,
        slot: u32,
        bound: &BoundSet,
        replaced: &HashMap<vk::ImageView, vk::ImageView>,
    ) {
        if !bound.pushed.is_empty() {
            self.push_descriptors(command, point, bound.layout, slot, &bound.pushed, replaced);
            return;
        }
        let sets = self
            .substitute(state, command, bound.layout, slot, &[bound.set], replaced)
            .unwrap_or_else(|| vec![bound.set]);
        self.core.cmd_bind_descriptor_sets(
            command,
            point,
            bound.layout,
            slot,
            &sets,
            &bound.offsets,
        );
    }

    /// Pushes `descriptors` into slot `slot` of `command`, with each sampled image view in
    /// `replaced` exchanged for its replacement. A pushed set needs no copy for that, because
    /// the descriptors travel with the command.
    pub unsafe fn push_descriptors(
        &self,
        command: vk::CommandBuffer,
        point: vk::PipelineBindPoint,
        layout: vk::PipelineLayout,
        slot: u32,
        descriptors: &[Descriptor],
        replaced: &HashMap<vk::ImageView, vk::ImageView>,
    ) {
        // The three lists are filled first, because the writes point into them.
        let mut images = vec![vk::DescriptorImageInfo::default(); descriptors.len()];
        let mut buffers = vec![vk::DescriptorBufferInfo::default(); descriptors.len()];
        let mut views = vec![vk::BufferView::null(); descriptors.len()];
        for (index, descriptor) in descriptors.iter().enumerate() {
            match descriptor.content {
                Content::Image(info) => {
                    let replacement = descriptor
                        .sampled()
                        .and_then(|entry| replaced.get(&entry.info.image_view));
                    images[index] = match replacement {
                        Some(replacement) => info
                            .image_view(*replacement)
                            .image_layout(vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL),
                        None => info,
                    };
                }
                Content::Buffer(info) => buffers[index] = info,
                Content::TexelView(view) => views[index] = view,
            }
        }
        let writes: Vec<_> = descriptors
            .iter()
            .enumerate()
            .map(|(index, descriptor)| vk::WriteDescriptorSet {
                dst_binding: descriptor.binding,
                dst_array_element: descriptor.element,
                descriptor_count: 1,
                descriptor_type: descriptor.kind,
                p_image_info: &images[index],
                p_buffer_info: &buffers[index],
                p_texel_buffer_view: &views[index],
                ..Default::default()
            })
            .collect();
        (self.push.cmd_push_descriptor_set_khr)(
            command,
            point,
            layout,
            slot,
            writes.len() as u32,
            writes.as_ptr(),
        );
    }

    /// Returns `sets` with each set that names an image view in `replaced` exchanged for a copy
    /// of the set that names the view's replacement, or nothing when no set names such a view.
    /// `layout` and `first` are the arguments of the program's `vkCmdBindDescriptorSets`.
    pub unsafe fn substitute(
        &self,
        state: &mut State,
        command: vk::CommandBuffer,
        layout: vk::PipelineLayout,
        first: u32,
        sets: &[vk::DescriptorSet],
        replaced: &HashMap<vk::ImageView, vk::ImageView>,
    ) -> Option<Vec<vk::DescriptorSet>> {
        if replaced.is_empty() {
            return None;
        }
        let set_layouts = state.pipeline_layouts.get(&layout)?;
        let gpu = state.gpu.as_ref()?;
        let mut exchanged = None;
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
                .filter(|entry| replaced.contains_key(&entry.info.image_view))
                .filter(|entry| {
                    bindings.bindings.iter().any(|(binding, kind, count)| {
                        (*binding, *kind) == (entry.binding, entry.kind) && entry.element < *count
                    })
                })
                .filter_map(|entry| {
                    let replacement = *replaced.get(&entry.info.image_view)?;
                    let info = vk::DescriptorImageInfo::default()
                        .sampler(entry.info.sampler)
                        .image_view(replacement)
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
            exchanged.get_or_insert_with(|| sets.to_vec())[index] = clone.set;
            used.push((bindings.id, clone));
        }
        state.recordings.get_mut(&command)?.clones.append(&mut used);
        exchanged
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
        let shaded = pictures.into_iter().filter_map(|picture| picture.shaded);
        state.retired.extend(shaded.map(|shaded| (frame, shaded)));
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
        let retired_shaded = std::mem::take(&mut state.retired);
        for (retired, shaded) in retired_shaded {
            match &state.gpu {
                Some(gpu) if old(retired) => gpu.destroy_shaded(self, shaded),
                _ => state.retired.push((retired, shaded)),
            }
        }
        let kits = std::mem::take(&mut state.retired_kits);
        for (retired, kit) in kits {
            match &state.gpu {
                Some(gpu) if old(retired) => gpu.destroy_kit(self, kit),
                _ => state.retired_kits.push((retired, kit)),
            }
        }
        if !all {
            return;
        }
        state.pending = None;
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
            for shaded in pictures.into_values().filter_map(|picture| picture.shaded) {
                gpu.destroy_shaded(self, shaded);
            }
            if let Some(kit) = state.kit.take() {
                gpu.destroy_kit(self, kit);
            }
            gpu.destroy(self);
        }
    }
}
