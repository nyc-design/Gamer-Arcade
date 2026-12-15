//! What the layer remembers about the program's Vulkan objects and command buffers, and the
//! rules that pick the game's picture out of them.
//!
//! The rules use nothing that is specific to one emulator. An image is a *composition target*
//! when it is a window image or is copied into one. A *picture* is a texture that a short render
//! pass into a composition target samples and that the program rewrites in most frames.
//!
//! `GAMER_VULKAN_TRACE` names a file that gets one report for each new frame shape.

use crate::probe::{Kit, Pending};
use crate::shade::{areas_of, upright, Clone, Gpu, Placement, Shaded, Turn};
use ash::vk;
use gamer_shader_common::areas::Area;
use gamer_shader_common::control::{native_size, Settings};
use std::collections::{HashMap, HashSet};
use std::fmt::Write as _;
use std::fs::File;
use std::hash::{DefaultHasher, Hash, Hasher};
use std::io::Write as _;

/// A render pass with more draws than this is the game's own rendering, not the composition of
/// the window, so its textures are not pictures and the trace prints only its first draw.
const COMPOSITION_DRAWS: usize = 8;
/// Distinct frame shapes written before the trace stops, so that a long run stays readable.
const SHAPES_SHOWN: usize = 24;
/// A picture is rewritten in at least this many frames; a font or a menu texture is not.
const PICTURE_FRAMES_WRITTEN: u32 = 3;
/// A picture is at least this many pixels on each side.
const PICTURE_SIDE: u32 = 32;
/// Pictures followed at once: two screens, each possibly once for each eye, with some to spare.
const PICTURES: usize = 6;
/// A picture that no composition pass sampled for this many frames is forgotten.
const PICTURE_FRAMES_UNUSED: u64 = 120;

/// Names an age in frames without a count, so that an unchanged frame gives unchanged text.
fn age(frames: u64) -> &'static str {
    match frames {
        0 => "this frame",
        1 => "last frame",
        _ => "in an earlier frame",
    }
}

pub struct Image {
    name: String,
    pub format: vk::Format,
    pub extent: vk::Extent2D,
    window: bool,
    /// The frame and step that last wrote this image, and the kind of write (trace only).
    written: Option<(u64, usize, &'static str)>,
    /// The number of frames in which the program wrote this image, and the last such frame.
    frames_written: u32,
    pub frame_written: u64,
}

/// One image descriptor that the program wrote into a descriptor set.
#[derive(Clone, Copy)]
pub struct Entry {
    pub binding: u32,
    pub element: u32,
    pub kind: vk::DescriptorType,
    pub info: vk::DescriptorImageInfo,
}

#[derive(Default)]
pub struct Set {
    /// The frame in which the program last wrote this descriptor set.
    written: u64,
    pub entries: Vec<Entry>,
}

/// The bindings of a descriptor set layout, as (binding, type, count).
pub struct SetLayout {
    /// A number that no other layout gets; the handle can be given to a new layout after this one.
    pub id: u64,
    pub bindings: Vec<(u32, vk::DescriptorType, u32)>,
    /// False when the layout uses a feature that the layer does not copy, such as update after bind.
    pub copyable: bool,
}

impl SetLayout {
    /// The number of dynamic offsets that binding a set of this layout takes.
    pub fn dynamic_buffers(&self) -> usize {
        let dynamic = [
            vk::DescriptorType::UNIFORM_BUFFER_DYNAMIC,
            vk::DescriptorType::STORAGE_BUFFER_DYNAMIC,
        ];
        let buffers = self
            .bindings
            .iter()
            .filter(|(_, kind, _)| dynamic.contains(kind));
        buffers.map(|(_, _, count)| *count as usize).sum()
    }
}

/// A texture that the layer shades, keyed by the image view the program samples it through.
pub struct Picture {
    pub image: vk::Image,
    pub layout: vk::ImageLayout,
    /// The last frame in which a composition pass sampled the picture.
    used: u64,
    /// The presets and images for the picture; nothing until the first composition pass after
    /// the picture was found.
    pub shaded: Option<Shaded>,
    /// The version of the presets with which the layer failed to shade the picture, so that it
    /// does not retry every frame.
    pub failed: Option<u64>,
    /// The frame in which the presets last ran over the picture.
    pub shaded_frame: u64,
    /// How the screens lie in the picture, once a measurement has shown it.
    pub turn: Option<Turn>,
    /// Where the program shows each screen of the picture; nothing for a screen until that is measured.
    pub placements: Vec<Option<Placement>>,
    /// Raised by every change to `turn` or `placements`.
    pub version: u64,
    /// The screen to measure next, and the frame from which the next measurement is due.
    pub probe_next: usize,
    pub probe_due: u64,
}

impl Picture {
    /// Divides the picture of `extent` into screens. Returns the multiple by which the emulator
    /// enlarged the picture, the area of each screen, and where the program shows each screen.
    /// A screen that is not measured yet is taken to be shown at its own size.
    pub fn screens(
        &self,
        extent: vk::Extent2D,
        native: Option<(u32, u32)>,
    ) -> (u32, Vec<Area>, Vec<Placement>) {
        let turn = self.turn.unwrap_or(Turn::UPRIGHT);
        let (multiple, areas) = areas_of(extent, native, turn);
        let placements = areas
            .iter()
            .enumerate()
            .map(|(index, area)| {
                let measured = self.placements.get(index).copied().flatten();
                measured.unwrap_or(Placement {
                    size: upright(area, turn),
                    turn,
                })
            })
            .collect();
        (multiple, areas, placements)
    }

    /// Takes over a measurement of screen `index`. `extent` and `native` are as for `screens`.
    pub fn measured(
        &mut self,
        index: usize,
        placement: Placement,
        extent: vk::Extent2D,
        native: Option<(u32, u32)>,
    ) {
        if self.turn != Some(placement.turn) {
            // The turn decides how the picture is divided, so earlier measurements are void.
            self.turn = Some(placement.turn);
            self.placements.clear();
            self.version += 1;
        }
        let count = areas_of(extent, native, placement.turn).1.len();
        self.placements.resize(count, None);
        if let Some(slot) = self.placements.get_mut(index) {
            if *slot != Some(placement) {
                *slot = Some(placement);
                self.version += 1;
            }
        }
        self.probe_next = (index + 1) % count.max(1);
    }
}

/// What the layer needs to know of a render pass object, to draw with it into its own images.
pub struct PassShape {
    /// The format, sample count, first layout and last layout of each attachment.
    pub attachments: Vec<(
        vk::Format,
        vk::SampleCountFlags,
        vk::ImageLayout,
        vk::ImageLayout,
    )>,
    pub subpasses: u32,
}

/// The arguments of a draw call that the layer can repeat.
#[derive(Clone, Copy)]
pub enum DrawKind {
    Plain {
        vertices: u32,
        instances: u32,
        first_vertex: u32,
        first_instance: u32,
    },
    Indexed {
        indices: u32,
        instances: u32,
        first_index: u32,
        offset: i32,
        first_instance: u32,
    },
    /// A draw whose arguments are in a buffer.
    Indirect,
}

/// One draw of a composition pass with the state it was made with, kept to repeat it in a measurement.
pub struct DrawCall {
    pub pipeline: vk::Pipeline,
    pub sets: [BoundSet; 8],
    pub constants: Vec<Constants>,
    pub vertex_buffers: Vec<Option<(vk::Buffer, vk::DeviceSize)>>,
    pub index_buffer: Option<(vk::Buffer, vk::DeviceSize, vk::IndexType)>,
    pub viewport: Option<vk::Viewport>,
    pub scissor: Option<vk::Rect2D>,
    pub blend_constants: Option<[f32; 4]>,
    pub kind: DrawKind,
}

/// The composition pass that a command buffer is in or was last in.
#[derive(Default)]
pub struct Pass {
    /// Null for dynamic rendering.
    pub render_pass: vk::RenderPass,
    pub area: vk::Rect2D,
    pub clears: Vec<vk::ClearValue>,
    /// The size of the pass's targets, and which attachment is the composition target.
    pub extent: vk::Extent2D,
    pub output: usize,
    /// The draws of the pass, kept only while a measurement is wanted.
    pub draws: Vec<DrawCall>,
    /// The number of draws in the pass, whether kept or not.
    pub draw_count: usize,
}

/// What the layer needs to know of a graphics pipeline.
#[derive(Clone, Copy, Default)]
pub struct Pipeline {
    pub layout: vk::PipelineLayout,
    /// The viewport and scissor when the pipeline fixes them.
    pub viewport: Option<vk::Viewport>,
    pub scissor: Option<vk::Rect2D>,
}

/// One `vkCmdBindDescriptorSets` slot as the program last set it.
#[derive(Clone, Default)]
pub struct BoundSet {
    /// The position of the bind among the command buffer's binds.
    pub sequence: u64,
    pub layout: vk::PipelineLayout,
    pub set: vk::DescriptorSet,
    pub offsets: Vec<u32>,
}

struct Texture {
    set: usize,
    binding: u32,
    view: vk::ImageView,
    /// Frames since the descriptor set was written.
    set_age: u64,
}

struct Draw {
    vertices: u32,
    viewport: Option<vk::Viewport>,
    scissor: Option<vk::Rect2D>,
    textures: Vec<Texture>,
}

enum Event {
    Pass {
        targets: Vec<vk::Image>,
        area: vk::Rect2D,
        draws: Vec<Draw>,
    },
    Transfer {
        kind: &'static str,
        source: Option<vk::Image>,
        target: vk::Image,
        detail: String,
    },
    Note(String),
}

/// One `vkCmdPushConstants` call.
#[derive(Clone)]
pub struct Constants {
    pub layout: vk::PipelineLayout,
    pub stages: vk::ShaderStageFlags,
    pub offset: u32,
    pub data: Vec<u8>,
}

#[derive(Default)]
pub struct Recording {
    pub pool: vk::CommandPool,
    pub secondary: bool,
    events: Vec<Event>,
    in_pass: bool,
    /// True inside a render pass into a composition target.
    pub composing: bool,
    /// The image descriptors that the draws of the current composition pass sampled.
    sampled: Vec<vk::DescriptorImageInfo>,
    pub pass: Pass,
    /// The picture and the screen of it that this pass is to measure, when a measurement is due.
    pub probing: bool,
    /// The pictures that this command buffer has shaded for the current pass, each with the
    /// image view to show in its place.
    pub ready: HashMap<vk::ImageView, vk::ImageView>,
    /// Descriptor sets of the layer that this command buffer uses; free when it is reset.
    pub clones: Vec<(u64, Clone)>,
    pub pipeline: vk::Pipeline,
    pub sets: [BoundSet; 8],
    pub binds: u64,
    pub constants: Vec<Constants>,
    pub viewport: Option<vk::Viewport>,
    pub scissor: Option<vk::Rect2D>,
    /// The constants of `vkCmdSetBlendConstants`, which a pipeline can multiply its colour by.
    pub blend_constants: Option<[f32; 4]>,
    /// The buffer and offset at each vertex binding, as far as the program bound them.
    pub vertex_buffers: Vec<Option<(vk::Buffer, vk::DeviceSize)>>,
    pub index_buffer: Option<(vk::Buffer, vk::DeviceSize, vk::IndexType)>,
}

impl Recording {
    /// Returns the empty state of a command buffer from `pool`.
    pub fn new(pool: vk::CommandPool, secondary: bool) -> Self {
        Self {
            pool,
            secondary,
            ..Default::default()
        }
    }
}

/// What the layer keeps of one of the program's image views that is not a plain 2D view.
#[derive(Clone, Copy)]
pub struct ViewShape {
    pub kind: vk::ImageViewType,
    pub format: vk::Format,
    /// The first mip level and array layer that the view shows.
    pub level: u32,
    pub layer: u32,
}

pub struct State {
    pub frame: u64,
    image_count: u32,
    pub images: HashMap<vk::Image, Image>,
    pub views: HashMap<vk::ImageView, vk::Image>,
    /// The views that are not plain 2D views, such as the 2D array views Dolphin makes of every texture.
    pub view_shapes: HashMap<vk::ImageView, ViewShape>,
    pub framebuffers: HashMap<vk::Framebuffer, Vec<vk::ImageView>>,
    pub passes: HashMap<vk::RenderPass, PassShape>,
    pub pipelines: HashMap<vk::Pipeline, Pipeline>,
    pub set_layouts: HashMap<vk::DescriptorSetLayout, SetLayout>,
    pub pipeline_layouts: HashMap<vk::PipelineLayout, Vec<vk::DescriptorSetLayout>>,
    pub sets: HashMap<vk::DescriptorSet, Set>,
    pub recordings: HashMap<vk::CommandBuffer, Recording>,
    swapchains: HashMap<vk::SwapchainKHR, (vk::Format, vk::Extent2D)>,
    /// Window images and the images that are copied into them.
    composition: HashSet<vk::Image>,
    pub pictures: HashMap<vk::ImageView, Picture>,
    /// What the control socket asked for, as of the last present.
    pub settings: Settings,
    /// What happened since the last present, for the control socket to report.
    pub status: Option<String>,
    /// A queue of the program; librashader wants one but the layer never submits to it.
    pub queue: vk::Queue,
    /// The size of one screen of the system in its own pixels, when the session gave it.
    pub native: Option<(u32, u32)>,
    pub gpu: Option<Gpu>,
    pub gpu_failed: bool,
    /// Free descriptor sets of the layer, by the `id` of the program's layout they were made from.
    pub clones: HashMap<u64, Vec<Clone>>,
    /// Objects of the layer that are no longer used, with the frame in which they were retired.
    pub retired: Vec<(u64, Shaded)>,
    /// The images for measuring where a screen is shown, and the measurement that is under way.
    pub kit: Option<Kit>,
    pub pending: Option<Pending>,
    pub retired_kits: Vec<(u64, Kit)>,
    pub retired_clones: Vec<(u64, Clone)>,
    events: Vec<Event>,
    shapes: HashSet<u64>,
    /// The first frame to report, from `GAMER_VULKAN_TRACE_START`; earlier frames are the emulator starting.
    start: u64,
    output: Option<File>,
    pub debug: bool,
}

impl State {
    pub fn new() -> Self {
        let output =
            std::env::var_os("GAMER_VULKAN_TRACE").and_then(|path| File::create(path).ok());
        let start = std::env::var("GAMER_VULKAN_TRACE_START").ok();
        Self {
            frame: 0,
            image_count: 0,
            images: HashMap::new(),
            views: HashMap::new(),
            view_shapes: HashMap::new(),
            framebuffers: HashMap::new(),
            passes: HashMap::new(),
            pipelines: HashMap::new(),
            set_layouts: HashMap::new(),
            pipeline_layouts: HashMap::new(),
            sets: HashMap::new(),
            recordings: HashMap::new(),
            swapchains: HashMap::new(),
            composition: HashSet::new(),
            pictures: HashMap::new(),
            gpu: None,
            gpu_failed: false,
            clones: HashMap::new(),
            retired: Vec::new(),
            kit: None,
            pending: None,
            retired_kits: Vec::new(),
            settings: Settings::default(),
            status: None,
            queue: vk::Queue::null(),
            native: native_size(),
            retired_clones: Vec::new(),
            events: Vec::new(),
            shapes: HashSet::new(),
            start: start.and_then(|start| start.parse().ok()).unwrap_or(0),
            output,
            debug: std::env::var_os("GAMER_VULKAN_SHADER_DEBUG").is_some(),
        }
    }

    fn tracing(&self) -> bool {
        self.output.is_some()
    }

    pub fn image_created(
        &mut self,
        image: vk::Image,
        format: vk::Format,
        extent: vk::Extent2D,
        usage: vk::ImageUsageFlags,
        window: bool,
    ) {
        self.image_count += 1;
        let (width, height) = (extent.width, extent.height);
        let name = if window {
            self.composition.insert(image);
            format!("WINDOW[{width}x{height} {format:?}]")
        } else {
            let target = if usage.contains(vk::ImageUsageFlags::COLOR_ATTACHMENT) {
                " target"
            } else {
                ""
            };
            format!("I{}[{width}x{height} {format:?}{target}]", self.image_count)
        };
        let image_state = Image {
            name,
            format,
            extent,
            window,
            written: None,
            frames_written: 0,
            frame_written: 0,
        };
        self.images.insert(image, image_state);
    }

    /// Forgets an image the program destroyed and returns the pictures that were views of it.
    pub fn image_destroyed(&mut self, image: vk::Image) -> Vec<Picture> {
        self.images.remove(&image);
        self.composition.remove(&image);
        let views: Vec<_> = self
            .pictures
            .iter()
            .filter(|(_, picture)| picture.image == image)
            .map(|(view, _)| *view)
            .collect();
        views
            .iter()
            .filter_map(|view| self.pictures.remove(view))
            .collect()
    }

    pub fn swapchain_created(
        &mut self,
        swapchain: vk::SwapchainKHR,
        info: &vk::SwapchainCreateInfoKHR,
    ) {
        self.swapchains
            .insert(swapchain, (info.image_format, info.image_extent));
    }

    pub fn swapchain_images(&mut self, swapchain: vk::SwapchainKHR, images: &[vk::Image]) {
        let Some(&(format, extent)) = self.swapchains.get(&swapchain) else {
            return;
        };
        for image in images {
            self.image_created(*image, format, extent, vk::ImageUsageFlags::empty(), true);
        }
    }

    pub fn set_written(
        &mut self,
        set: vk::DescriptorSet,
        binding: u32,
        first: u32,
        kind: vk::DescriptorType,
        infos: &[vk::DescriptorImageInfo],
    ) {
        let entry = self.sets.entry(set).or_default();
        entry.written = self.frame;
        for (offset, info) in infos.iter().enumerate() {
            let element = first + offset as u32;
            entry
                .entries
                .retain(|other| (other.binding, other.element) != (binding, element));
            entry.entries.push(Entry {
                binding,
                element,
                kind,
                info: *info,
            });
        }
    }

    /// Adds a remark to the trace of a command buffer, or of the frame when `command` is nothing.
    pub fn note(&mut self, command: Option<vk::CommandBuffer>, text: String) {
        if !self.tracing() {
            return;
        }
        match command.and_then(|command| self.recordings.get_mut(&command)) {
            Some(recording) => recording.events.push(Event::Note(text)),
            None => self.events.push(Event::Note(text)),
        }
    }

    /// Counts a frame in which the program wrote `image`.
    fn touch(&mut self, image: vk::Image) {
        let frame = self.frame;
        if let Some(image) = self.images.get_mut(&image) {
            if image.frames_written == 0 || image.frame_written != frame {
                image.frames_written += 1;
                image.frame_written = frame;
            }
        }
    }

    /// Starts a render pass and returns whether it draws into a composition target.
    /// `render_pass` and `framebuffer` are those of a classic pass, and `views` are the colour
    /// targets of dynamic rendering. `area` and `clears` are the pass's own.
    pub fn pass_begun(
        &mut self,
        command: vk::CommandBuffer,
        render_pass: vk::RenderPass,
        framebuffer: Option<vk::Framebuffer>,
        views: &[vk::ImageView],
        area: vk::Rect2D,
        clears: &[vk::ClearValue],
    ) -> bool {
        let views = framebuffer
            .and_then(|framebuffer| self.framebuffers.get(&framebuffer))
            .map_or(views, Vec::as_slice);
        let targets: Vec<_> = views
            .iter()
            .map(|view| self.views.get(view).copied().unwrap_or_default())
            .collect();
        for target in &targets {
            self.touch(*target);
        }
        let output = targets
            .iter()
            .position(|target| self.composition.contains(target));
        let extent = output
            .and_then(|output| self.images.get(&targets[output]))
            .map_or(vk::Extent2D::default(), |image| image.extent);
        let tracing = self.tracing();
        let Some(recording) = self.recordings.get_mut(&command) else {
            return false;
        };
        if tracing {
            recording.events.push(Event::Pass {
                targets,
                area,
                draws: Vec::new(),
            });
        }
        recording.in_pass = true;
        recording.composing = output.is_some() && !recording.secondary;
        recording.sampled.clear();
        recording.ready.clear();
        recording.probing = false;
        recording.pass = Pass {
            render_pass,
            area,
            clears: if recording.composing {
                clears.to_vec()
            } else {
                Vec::new()
            },
            extent,
            output: output.unwrap_or(0),
            draws: Vec::new(),
            draw_count: 0,
        };
        recording.composing
    }

    /// Ends a render pass and returns whether the layer is to measure a screen with its draws.
    pub fn pass_ended(&mut self, command: vk::CommandBuffer) -> bool {
        let Some(recording) = self.recordings.get_mut(&command) else {
            return false;
        };
        recording.in_pass = false;
        if !std::mem::take(&mut recording.composing)
            || recording.pass.draw_count > COMPOSITION_DRAWS
        {
            return false;
        }
        let probe = recording.probing;
        for info in std::mem::take(&mut recording.sampled) {
            self.sampled_in_composition(info);
        }
        probe
    }

    /// Decides whether a texture that a composition pass sampled is one of the game's pictures.
    fn sampled_in_composition(&mut self, info: vk::DescriptorImageInfo) {
        if let Some(picture) = self.pictures.get_mut(&info.image_view) {
            picture.used = self.frame;
            return;
        }
        let Some(&image) = self.views.get(&info.image_view) else {
            return;
        };
        let Some(state) = self.images.get(&image) else {
            return;
        };
        let extent = state.extent;
        if state.window
            || state.frames_written < PICTURE_FRAMES_WRITTEN
            || extent.width.min(extent.height) < PICTURE_SIDE
            || self.pictures.len() >= PICTURES
        {
            return;
        }
        if self.debug {
            eprintln!(
                "gamer-vulkan-shader: picture {} (frame {})",
                state.name, self.frame
            );
        }
        let picture = Picture {
            image,
            layout: info.image_layout,
            used: self.frame,
            shaded: None,
            failed: None,
            shaded_frame: 0,
            turn: None,
            placements: Vec::new(),
            version: 0,
            probe_next: 0,
            probe_due: 0,
        };
        self.pictures.insert(info.image_view, picture);
    }

    pub fn drawn(&mut self, command: vk::CommandBuffer, kind: DrawKind) {
        let tracing = self.tracing();
        let Some(recording) = self.recordings.get_mut(&command) else {
            return;
        };
        if !recording.composing && !tracing {
            return;
        }
        recording.pass.draw_count += 1;
        if recording.probing && recording.pass.draw_count <= COMPOSITION_DRAWS {
            recording.pass.draws.push(DrawCall {
                pipeline: recording.pipeline,
                sets: recording.sets.clone(),
                constants: recording.constants.clone(),
                vertex_buffers: recording.vertex_buffers.clone(),
                index_buffer: recording.index_buffer,
                viewport: recording.viewport,
                scissor: recording.scissor,
                blend_constants: recording.blend_constants,
                kind,
            });
        }
        let pipeline = self
            .pipelines
            .get(&recording.pipeline)
            .copied()
            .unwrap_or_default();
        // A slot beyond the pipeline's layout holds a set that an earlier pipeline used.
        let slots = self
            .pipeline_layouts
            .get(&pipeline.layout)
            .map_or(0, Vec::len);
        let mut textures = Vec::new();
        for (index, bound) in recording.sets.iter().enumerate().take(slots) {
            let Some(set) = self.sets.get(&bound.set) else {
                continue;
            };
            for entry in &set.entries {
                if recording.composing && recording.pass.draw_count <= COMPOSITION_DRAWS {
                    recording.sampled.push(entry.info);
                }
                textures.push(Texture {
                    set: index,
                    binding: entry.binding,
                    view: entry.info.image_view,
                    set_age: self.frame - set.written,
                });
            }
        }
        if !tracing {
            return;
        }
        let vertices = match kind {
            DrawKind::Plain { vertices, .. } => vertices,
            DrawKind::Indexed { indices, .. } => indices,
            DrawKind::Indirect => 0,
        };
        let draw = Draw {
            vertices,
            viewport: pipeline.viewport.or(recording.viewport),
            scissor: pipeline.scissor.or(recording.scissor),
            textures,
        };
        match recording.events.last_mut() {
            Some(Event::Pass { draws, .. }) if recording.in_pass => draws.push(draw),
            // A secondary command buffer draws inside its caller's pass.
            _ => recording.events.push(Event::Pass {
                targets: Vec::new(),
                area: vk::Rect2D::default(),
                draws: vec![draw],
            }),
        }
    }

    pub fn transferred(
        &mut self,
        command: vk::CommandBuffer,
        kind: &'static str,
        source: Option<vk::Image>,
        target: vk::Image,
        detail: String,
    ) {
        self.touch(target);
        // An image that is copied into the window holds the composed window.
        if let Some(source) = source.filter(|_| self.composition.contains(&target)) {
            if self.composition.insert(source) && self.debug {
                let name = self.name(source);
                eprintln!("gamer-vulkan-shader: composition target {name}");
            }
        }
        if !self.tracing() {
            return;
        }
        if let Some(recording) = self.recordings.get_mut(&command) {
            recording.events.push(Event::Transfer {
                kind,
                source,
                target,
                detail,
            });
        }
    }

    pub fn executed(&mut self, command: vk::CommandBuffer, secondaries: &[vk::CommandBuffer]) {
        let text = format!(
            "vkCmdExecuteCommands: {} secondary buffers",
            secondaries.len()
        );
        self.note(Some(command), text);
    }

    pub fn submitted(&mut self, command: vk::CommandBuffer) {
        if let Some(recording) = self.recordings.get_mut(&command) {
            self.events.append(&mut recording.events);
        }
    }

    fn name(&self, image: vk::Image) -> &str {
        self.images
            .get(&image)
            .map_or("unknown image", |image| image.name.as_str())
    }

    /// Says when `image` was last written, relative to the frame being reported.
    fn history(&self, image: vk::Image) -> String {
        match self.images.get(&image).and_then(|image| image.written) {
            Some((frame, step, kind)) if frame == self.frame => {
                format!("written by {kind} at step {step}")
            }
            Some((frame, _, kind)) => format!("last written by {kind} {}", age(self.frame - frame)),
            None => "never written".into(),
        }
    }

    fn mark(&mut self, image: vk::Image, step: usize, kind: &'static str) {
        let frame = self.frame;
        if let Some(image) = self.images.get_mut(&image) {
            image.written = Some((frame, step, kind));
        }
    }

    /// Ends the frame and returns the pictures that no composition pass has sampled for a long time.
    pub fn presented(&mut self) -> Vec<Picture> {
        if self.tracing() {
            self.report();
        }
        self.frame += 1;
        let frame = self.frame;
        let unused: Vec<_> = self
            .pictures
            .iter()
            .filter(|(_, picture)| frame - picture.used > PICTURE_FRAMES_UNUSED)
            .map(|(view, _)| *view)
            .collect();
        unused
            .iter()
            .filter_map(|view| self.pictures.remove(view))
            .collect()
    }

    fn report(&mut self) {
        let events = std::mem::take(&mut self.events);
        let mut report = String::new();
        for (step, event) in events.iter().enumerate() {
            match event {
                Event::Pass {
                    targets,
                    area,
                    draws,
                } => {
                    let names: Vec<_> = targets.iter().map(|image| self.name(*image)).collect();
                    let size = area.extent;
                    let _ = writeln!(
                        report,
                        "{step}: pass into {} area {}x{}+{}+{}, {} draws",
                        names.join(" + "),
                        size.width,
                        size.height,
                        area.offset.x,
                        area.offset.y,
                        draws.len()
                    );
                    let shown = if draws.len() > COMPOSITION_DRAWS {
                        1
                    } else {
                        draws.len()
                    };
                    for draw in draws.iter().take(shown) {
                        let viewport = draw.viewport.map_or("none".into(), |viewport| {
                            format!(
                                "{}x{}+{}+{}",
                                viewport.width, viewport.height, viewport.x, viewport.y
                            )
                        });
                        let scissor = draw.scissor.map_or("none".into(), |scissor| {
                            let size = scissor.extent;
                            let offset = scissor.offset;
                            format!("{}x{}+{}+{}", size.width, size.height, offset.x, offset.y)
                        });
                        let _ = writeln!(
                            report,
                            "   draw {} vertices, viewport {viewport}, scissor {scissor}",
                            draw.vertices
                        );
                        for texture in &draw.textures {
                            let image = self.views.get(&texture.view).copied().unwrap_or_default();
                            let picture = if self.pictures.contains_key(&texture.view) {
                                "; PICTURE"
                            } else {
                                ""
                            };
                            let _ = writeln!(
                                report,
                                "      set {} binding {}: {} ({}; descriptor set written {}{picture})",
                                texture.set,
                                texture.binding,
                                self.name(image),
                                self.history(image),
                                age(texture.set_age)
                            );
                        }
                    }
                    for target in targets {
                        self.mark(*target, step, "pass");
                    }
                }
                Event::Transfer {
                    kind,
                    source,
                    target,
                    detail,
                } => {
                    let source = source.map_or(String::new(), |source| {
                        format!("{} ({}) to ", self.name(source), self.history(source))
                    });
                    let _ = writeln!(
                        report,
                        "{step}: {kind} {source}{}: {detail}",
                        self.name(*target)
                    );
                    self.mark(*target, step, kind);
                }
                Event::Note(text) => {
                    let _ = writeln!(report, "{step}: {text}");
                }
            }
        }
        // Image names and steps are stable between frames, so equal text means an equal frame shape.
        let mut hasher = DefaultHasher::new();
        report.hash(&mut hasher);
        if self.frame >= self.start
            && self.shapes.len() < SHAPES_SHOWN
            && self.shapes.insert(hasher.finish())
        {
            if let Some(output) = &mut self.output {
                let _ = writeln!(output, "=== frame {} ===\n{report}", self.frame);
            }
        }
    }
}
