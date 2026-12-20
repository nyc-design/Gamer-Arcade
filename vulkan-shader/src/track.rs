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
use gamer_shader_common::areas::{moves_whole_window, Area};
use gamer_shader_common::control::{native_size, Settings};
use std::collections::{HashMap, HashSet};
use std::fmt::Write as _;
use std::fs::File;
use std::hash::{DefaultHasher, Hash, Hasher};
use std::io::Write as _;
use std::sync::Arc;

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
/// Regions kept for one screen. A game that draws two frames in turn in one picture shows two.
const REGIONS: usize = 3;
/// A region that no measurement has seen for this many frames is forgotten.
const REGION_FRAMES_UNSEEN: u64 = 1200;
/// Signatures of composition draws remembered for one picture.
const SIGNATURES: usize = 8;
/// Measurements made at once after a picture is shown with a signature that is not remembered.
const PROBE_BURST: u32 = 6;
/// A picture that is shown with more new signatures than this in `SIGNATURE_FRAMES` frames has
/// draws that change all the time, so its signatures say nothing and are no longer followed.
const SIGNATURE_NEWS: u32 = 16;
const SIGNATURE_FRAMES: u64 = 600;

/// Names an age in frames without a count, so that an unchanged frame gives unchanged text.
fn age(frames: u64) -> &'static str {
    match frames {
        0 => "this frame",
        1 => "last frame",
        _ => "in an earlier frame",
    }
}

/// Where an image comes from, as far as the rules for pictures care.
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Origin {
    /// An image of the window's swapchain.
    Window,
    /// An image of the program with linear tiling, which the program can write in mapped memory.
    WrittenInMemory,
    /// Any other image of the program.
    Program,
}

pub struct Image {
    name: String,
    pub format: vk::Format,
    pub samples: vk::SampleCountFlags,
    pub extent: vk::Extent2D,
    window: bool,
    /// True for an image with linear tiling, whose texels the program writes in mapped memory. No command
    /// shows such a write (RetroArch updates the game's picture in this way).
    written_in_memory: bool,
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
    /// The images that a shader can write through this set, as (binding, element, view).
    storage: Vec<(u32, u32, vk::ImageView)>,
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

/// A part of one screen's area that the program was seen to show, and where it shows it. An
/// emulator can keep more in a picture than it shows: DuckStation's picture is the whole video
/// memory of the PlayStation, of which the window shows the rectangle that the game displays.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Region {
    pub part: Area,
    pub placement: Placement,
    /// The frame of the last measurement that saw the region.
    seen: u64,
}

/// True when each edge of `first` is within a few texels of the same edge of `second`, which is
/// as exactly as a measurement finds an edge.
fn near(first: Area, second: Area) -> bool {
    let close = |one: u32, other: u32, side: u32| one.abs_diff(other) <= 2 + side / 128;
    close(first.x, second.x, first.width)
        && close(first.x + first.width, second.x + second.width, first.width)
        && close(first.y, second.y, first.height)
        && close(
            first.y + first.height,
            second.y + second.height,
            first.height,
        )
}

fn overlap(first: Area, second: Area) -> bool {
    first.x < second.x + second.width
        && second.x < first.x + first.width
        && first.y < second.y + second.height
        && second.y < first.y + first.height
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
    /// The regions of each screen of the picture that the program was measured to show; none
    /// for a screen until that is measured.
    pub regions: Vec<Vec<Region>>,
    /// Raised by every change to `turn` or `regions`.
    pub version: u64,
    /// Hashes of the composition draws that lately showed the picture, oldest first.
    signatures: Vec<u64>,
    /// The frame from which new signatures are counted, their count, and whether they are followed.
    signature_news: (u64, u32),
    signatures_followed: bool,
    /// Measurements still to make at once, without waiting for `probe_due`.
    pub probe_burst: u32,
    /// The screen to measure next, and the frame from which the next measurement is due.
    probe_next: usize,
    pub probe_due: u64,
}

impl Picture {
    /// Returns the index and rectangle to measure from the picture's screen `areas`.
    pub fn next_probe(&mut self, areas: &[Area]) -> Option<(usize, Area)> {
        let screen = std::mem::take(&mut self.probe_next);
        let area = *areas.get(screen)?;
        // A hidden screen yields no measurement, so advance before reading the result.
        self.probe_next = (screen + 1) % areas.len();
        Some((screen, area))
    }

    /// A picture that a composition pass of `frame` was first seen to sample.
    fn new(image: vk::Image, layout: vk::ImageLayout, frame: u64) -> Self {
        Self {
            image,
            layout,
            used: frame,
            shaded: None,
            failed: None,
            shaded_frame: 0,
            turn: None,
            regions: Vec::new(),
            version: 0,
            signatures: Vec::new(),
            signature_news: (0, 0),
            signatures_followed: true,
            probe_burst: 0,
            probe_next: 0,
            probe_due: 0,
        }
    }

    /// Says what the layer shades of the picture of `extent`. Returns the multiple by which the
    /// emulator enlarged the picture, and for each region of each screen its rectangle in the
    /// picture and where the program shows it. A screen that is not measured yet is taken to be
    /// shown whole and at its own size.
    pub fn screens(
        &self,
        extent: vk::Extent2D,
        native: Option<(u32, u32)>,
    ) -> (u32, Vec<Area>, Vec<Placement>) {
        let turn = self.turn.unwrap_or(Turn::UPRIGHT);
        let (multiple, areas) = areas_of(extent, native, turn);
        let (mut parts, mut placements) = (Vec::new(), Vec::new());
        for (index, area) in areas.iter().enumerate() {
            let regions = self.regions.get(index).map_or(&[][..], Vec::as_slice);
            if regions.is_empty() {
                parts.push(*area);
                placements.push(Placement {
                    size: upright(area, turn),
                    turn,
                });
            }
            for region in regions {
                parts.push(region.part);
                placements.push(region.placement);
            }
        }
        (multiple, parts, placements)
    }

    /// Takes over a measurement of screen `index`, made in `frame`: the program shows the
    /// rectangle `part` of the picture as `placement` says. `extent` and `native` are as for
    /// `screens`.
    pub fn measured(
        &mut self,
        index: usize,
        part: Area,
        placement: Placement,
        extent: vk::Extent2D,
        native: Option<(u32, u32)>,
        frame: u64,
    ) {
        if self.turn != Some(placement.turn) {
            // The turn decides how the picture is divided, so this and the earlier measurements
            // are void, and the screens are measured again at once.
            self.turn = Some(placement.turn);
            self.regions.clear();
            self.version += 1;
            self.probe_next = 0;
            self.probe_burst = self.probe_burst.max(2);
            return;
        }
        let count = areas_of(extent, native, placement.turn).1.len();
        self.regions.resize(count, Vec::new());
        let Some(regions) = self.regions.get_mut(index) else {
            return;
        };
        if let Some(known) = regions.iter_mut().find(|known| near(known.part, part)) {
            known.seen = frame;
            if known.placement != placement {
                known.placement = placement;
                self.version += 1;
            }
            return;
        }
        // Two regions that overlap cannot both be shaded into one image, and the program has
        // stopped showing the older one: it changed what it displays.
        regions.retain(|known| !overlap(known.part, part));
        if regions.len() >= REGIONS {
            let oldest = (0..regions.len()).min_by_key(|known| regions[*known].seen);
            regions.remove(oldest.unwrap_or(0));
        }
        regions.push(Region {
            part,
            placement,
            seen: frame,
        });
        self.version += 1;
    }

    /// Forgets the regions that no measurement has seen for a long time before `frame`.
    fn forget_unseen(&mut self, frame: u64) {
        for regions in &mut self.regions {
            let before = regions.len();
            regions.retain(|region| frame - region.seen <= REGION_FRAMES_UNSEEN);
            if regions.len() != before {
                self.version += 1;
            }
        }
    }

    /// Notes that a composition pass of `frame` showed the picture with draws whose hash is
    /// `signature`. Draws that the layer has not seen lately can show another part of the
    /// picture, so the picture is then measured at once, a few times over.
    pub fn shown_with(&mut self, signature: u64, frame: u64) {
        if !self.signatures_followed || self.signatures.contains(&signature) {
            return;
        }
        if self.signatures.len() >= SIGNATURES {
            self.signatures.remove(0);
        }
        self.signatures.push(signature);
        if frame - self.signature_news.0 > SIGNATURE_FRAMES {
            self.signature_news = (frame, 0);
        }
        self.signature_news.1 += 1;
        if self.signature_news.1 > SIGNATURE_NEWS {
            self.signatures_followed = false;
            self.probe_burst = 0;
            return;
        }
        self.probe_burst = PROBE_BURST;
    }
}

/// What the layer needs to know of a render pass object, or of the targets of dynamic rendering,
/// to draw into its own images in the same way.
#[derive(Clone)]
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
    /// Null for dynamic rendering, which `shape` then describes.
    pub render_pass: vk::RenderPass,
    pub shape: Option<PassShape>,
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

/// What one pushed descriptor names.
#[derive(Clone, Copy)]
pub enum Content {
    Image(vk::DescriptorImageInfo),
    Buffer(vk::DescriptorBufferInfo),
    TexelView(vk::BufferView),
}

/// One descriptor that the program pushed into a slot with `vkCmdPushDescriptorSetKHR`, or
/// that a descriptor update template describes.
#[derive(Clone, Copy)]
pub struct Descriptor {
    pub binding: u32,
    pub element: u32,
    pub kind: vk::DescriptorType,
    pub content: Content,
}

impl Descriptor {
    /// The descriptor as an image that a shader samples, or nothing when it is of another kind.
    pub fn sampled(&self) -> Option<Entry> {
        match self.content {
            Content::Image(info) if IMAGE_DESCRIPTORS.contains(&self.kind) => Some(Entry {
                binding: self.binding,
                element: self.element,
                kind: self.kind,
                info,
            }),
            _ => None,
        }
    }
}

/// The descriptor types through which a shader samples an image.
pub const IMAGE_DESCRIPTORS: [vk::DescriptorType; 2] = [
    vk::DescriptorType::COMBINED_IMAGE_SAMPLER,
    vk::DescriptorType::SAMPLED_IMAGE,
];

/// One entry of a descriptor update template: `count` descriptors of one kind, read from the
/// program's data at `offset` and then every `stride` bytes.
#[derive(Clone, Copy)]
pub struct TemplateEntry {
    pub binding: u32,
    pub element: u32,
    pub count: u32,
    pub kind: vk::DescriptorType,
    pub offset: usize,
    pub stride: usize,
}

/// One descriptor set slot of a command buffer as the program last set it, with
/// `vkCmdBindDescriptorSets` or with `vkCmdPushDescriptorSetKHR`.
#[derive(Clone, Default)]
pub struct BoundSet {
    /// The position of the bind among the command buffer's binds.
    pub sequence: u64,
    pub layout: vk::PipelineLayout,
    /// The bound descriptor set. Null when the slot holds pushed descriptors or nothing.
    pub set: vk::DescriptorSet,
    pub offsets: Vec<u32>,
    /// The descriptors that the program pushed into the slot. Shared, because every recorded
    /// draw keeps a copy of its slots.
    pub pushed: Arc<Vec<Descriptor>>,
}

impl BoundSet {
    /// True when the slot holds a descriptor set or pushed descriptors.
    pub fn filled(&self) -> bool {
        self.set != vk::DescriptorSet::null() || !self.pushed.is_empty()
    }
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

/// Returns the images that a shader samples through the slot `bound`, and the number of frames
/// since the program wrote them. Pushed descriptors are written in the frame itself. `sets` and
/// `frame` are the fields of `State`, so that a caller can hold other fields meanwhile.
pub fn sampled_through(
    sets: &HashMap<vk::DescriptorSet, Set>,
    frame: u64,
    bound: &BoundSet,
) -> (Vec<Entry>, u64) {
    if !bound.pushed.is_empty() {
        let entries = bound.pushed.iter().filter_map(Descriptor::sampled);
        return (entries.collect(), 0);
    }
    match sets.get(&bound.set) {
        Some(set) => (set.entries.clone(), frame - set.written),
        None => (Vec::new(), 0),
    }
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
    /// The descriptor sets bound for compute shaders, by slot.
    compute_sets: [vk::DescriptorSet; 8],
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
    /// The format of each image view, which can differ from its image's.
    pub view_formats: HashMap<vk::ImageView, vk::Format>,
    /// The views that are not plain 2D views, such as the 2D array views Dolphin makes of every texture.
    pub view_shapes: HashMap<vk::ImageView, ViewShape>,
    pub framebuffers: HashMap<vk::Framebuffer, Vec<vk::ImageView>>,
    pub passes: HashMap<vk::RenderPass, PassShape>,
    pub pipelines: HashMap<vk::Pipeline, Pipeline>,
    pub set_layouts: HashMap<vk::DescriptorSetLayout, SetLayout>,
    pub pipeline_layouts: HashMap<vk::PipelineLayout, Vec<vk::DescriptorSetLayout>>,
    pub sets: HashMap<vk::DescriptorSet, Set>,
    pub templates: HashMap<vk::DescriptorUpdateTemplate, Vec<TemplateEntry>>,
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
            view_formats: HashMap::new(),
            view_shapes: HashMap::new(),
            framebuffers: HashMap::new(),
            passes: HashMap::new(),
            pipelines: HashMap::new(),
            set_layouts: HashMap::new(),
            pipeline_layouts: HashMap::new(),
            sets: HashMap::new(),
            templates: HashMap::new(),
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
        samples: vk::SampleCountFlags,
        extent: vk::Extent2D,
        usage: vk::ImageUsageFlags,
        origin: Origin,
    ) {
        let window = origin == Origin::Window;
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
            samples,
            extent,
            window,
            written_in_memory: origin == Origin::WrittenInMemory,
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
            let (one, none) = (vk::SampleCountFlags::TYPE_1, vk::ImageUsageFlags::empty());
            self.image_created(*image, format, one, extent, none, Origin::Window);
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

    /// Records that the program wrote storage image descriptors into `set`, from element `first` of `binding`.
    pub fn storage_written(
        &mut self,
        set: vk::DescriptorSet,
        binding: u32,
        first: u32,
        infos: &[vk::DescriptorImageInfo],
    ) {
        let entry = self.sets.entry(set).or_default();
        for (offset, info) in infos.iter().enumerate() {
            let element = first + offset as u32;
            entry
                .storage
                .retain(|other| (other.0, other.1) != (binding, element));
            entry.storage.push((binding, element, info.image_view));
        }
    }

    /// Records the descriptor sets that the program bound for compute shaders from slot `first` on.
    pub fn compute_sets_bound(
        &mut self,
        command: vk::CommandBuffer,
        first: u32,
        sets: &[vk::DescriptorSet],
    ) {
        let Some(recording) = self.recordings.get_mut(&command) else {
            return;
        };
        let slots = recording.compute_sets.iter_mut().skip(first as usize);
        for (slot, set) in slots.zip(sets) {
            *slot = *set;
        }
    }

    /// Records a run of a compute shader, which may write every storage image bound for it. RetroArch
    /// turns a game picture of 16 bits for each pixel into one of 32 in this way, with no other write.
    pub fn dispatched(&mut self, command: vk::CommandBuffer) {
        let Some(recording) = self.recordings.get(&command) else {
            return;
        };
        let images: Vec<vk::Image> = recording
            .compute_sets
            .iter()
            .filter_map(|set| self.sets.get(set))
            .flat_map(|set| &set.storage)
            .filter_map(|(_, _, view)| self.views.get(view).copied())
            .collect();
        for image in images {
            self.touch(image);
        }
    }

    /// Records that the program pushed `descriptors` into slot `slot` of `command` with the
    /// pipeline layout `layout`. Descriptors pushed earlier with the same layout stay, as
    /// Vulkan keeps them; nothing means the layer could not read the push and forgets the slot.
    pub fn pushed(
        &mut self,
        command: vk::CommandBuffer,
        layout: vk::PipelineLayout,
        slot: u32,
        descriptors: Option<Vec<Descriptor>>,
    ) {
        let set_layout = |layout: &vk::PipelineLayout| {
            let layouts = self.pipeline_layouts.get(layout)?;
            layouts.get(slot as usize).copied()
        };
        let Some(recording) = self.recordings.get(&command) else {
            return;
        };
        let Some(before) = recording.sets.get(slot as usize) else {
            return;
        };
        let kept = before.layout == layout
            || (set_layout(&layout).is_some() && set_layout(&before.layout) == set_layout(&layout));
        let merged = descriptors.map(|descriptors| {
            let mut merged = if kept {
                before.pushed.to_vec()
            } else {
                Vec::new()
            };
            for descriptor in descriptors {
                let place = (descriptor.binding, descriptor.element);
                merged.retain(|other| (other.binding, other.element) != place);
                merged.push(descriptor);
            }
            merged
        });
        let Some(recording) = self.recordings.get_mut(&command) else {
            return;
        };
        recording.binds += 1;
        recording.sets[slot as usize] = match merged {
            Some(merged) => BoundSet {
                sequence: recording.binds,
                layout,
                set: vk::DescriptorSet::null(),
                offsets: Vec::new(),
                pushed: Arc::new(merged),
            },
            None => BoundSet::default(),
        };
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
    /// `render_pass` and `framebuffer` are those of a classic pass; `views` are the colour
    /// targets of dynamic rendering and `shape` describes all its targets. `area` and `clears`
    /// are the pass's own.
    #[allow(clippy::too_many_arguments)]
    pub fn pass_begun(
        &mut self,
        command: vk::CommandBuffer,
        render_pass: vk::RenderPass,
        framebuffer: Option<vk::Framebuffer>,
        views: &[vk::ImageView],
        shape: Option<PassShape>,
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
            shape,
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
        let Some(&image) = self.views.get(&info.image_view) else {
            return;
        };
        // A write in mapped memory cannot be seen, so each frame that shows such an image counts as one.
        if self
            .images
            .get(&image)
            .is_some_and(|image| image.written_in_memory)
        {
            self.touch(image);
        }
        if let Some(picture) = self.pictures.get_mut(&info.image_view) {
            picture.used = self.frame;
            return;
        }
        let Some(state) = self.images.get(&image) else {
            return;
        };
        let extent = state.extent;
        let refused = if state.window {
            Some("it is a window image")
        } else if state.frames_written < PICTURE_FRAMES_WRITTEN {
            Some("the program wrote it in too few frames")
        } else if extent.width.min(extent.height) < PICTURE_SIDE {
            Some("it is too small")
        } else if self.pictures.len() >= PICTURES {
            Some("the layer follows as many pictures as it can")
        } else {
            None
        };
        if let Some(reason) = refused {
            if self.tracing() {
                let text = format!("not a picture: {}, {reason}", state.name);
                self.note(None, text);
            }
            return;
        }
        if self.debug {
            eprintln!(
                "gamer-vulkan-shader: picture {} (frame {})",
                state.name, self.frame
            );
        }
        let picture = Picture::new(image, info.image_layout, self.frame);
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
        for index in 0..recording.sets.len().min(slots) {
            let (entries, set_age) =
                sampled_through(&self.sets, self.frame, &recording.sets[index]);
            for entry in entries {
                if recording.composing && recording.pass.draw_count <= COMPOSITION_DRAWS {
                    recording.sampled.push(entry.info);
                }
                textures.push(Texture {
                    set: index,
                    binding: entry.binding,
                    view: entry.info.image_view,
                    set_age,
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
        areas: Option<(Area, Area)>,
        detail: String,
    ) {
        self.touch(target);
        // An image that is copied whole, at its own size, onto the whole window holds the composed window.
        // `areas` are the rectangles that the copy reads and writes.
        let size = |image: &vk::Image| {
            let extent = self.images.get(image)?.extent;
            Some((extent.width, extent.height))
        };
        let moves_window = match (areas, source.as_ref().and_then(size), size(&target)) {
            (Some((read, written)), Some(source_size), Some(window_size)) => {
                moves_whole_window(read, source_size, written, window_size)
            }
            _ => false,
        };
        let composed = moves_window && self.composition.contains(&target);
        if let Some(source) = source.filter(|_| composed) {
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
        for picture in self.pictures.values_mut() {
            picture.forget_unseen(frame);
        }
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

#[cfg(test)]
mod tests {
    use super::*;

    const VIDEO_MEMORY: vk::Extent2D = vk::Extent2D {
        width: 1024,
        height: 512,
    };

    fn pushed_image(binding: u32, view: u64) -> Descriptor {
        use ash::vk::Handle;
        let info = vk::DescriptorImageInfo::default().image_view(vk::ImageView::from_raw(view));
        Descriptor {
            binding,
            element: 0,
            kind: vk::DescriptorType::COMBINED_IMAGE_SAMPLER,
            content: Content::Image(info),
        }
    }

    /// A push with the same layout adds to what the slot holds and replaces the same binding;
    /// a push with another layout starts the slot again; an unreadable push empties it.
    #[test]
    fn pushed_slot_follows_vulkan() {
        use ash::vk::Handle;
        let mut state = State::new();
        let command = vk::CommandBuffer::from_raw(1);
        let (first, second) = (
            vk::PipelineLayout::from_raw(1),
            vk::PipelineLayout::from_raw(2),
        );
        let recording = Recording::new(vk::CommandPool::null(), false);
        state.recordings.insert(command, recording);
        let views = |state: &State| {
            let (entries, _) = sampled_through(&state.sets, 0, &state.recordings[&command].sets[0]);
            let mut views: Vec<_> = entries
                .iter()
                .map(|entry| (entry.binding, entry.info.image_view.as_raw()))
                .collect();
            views.sort();
            views
        };
        state.pushed(command, first, 0, Some(vec![pushed_image(0, 10)]));
        state.pushed(command, first, 0, Some(vec![pushed_image(1, 11)]));
        assert_eq!(views(&state), [(0, 10), (1, 11)]);
        state.pushed(command, first, 0, Some(vec![pushed_image(0, 12)]));
        assert_eq!(views(&state), [(0, 12), (1, 11)]);
        state.pushed(command, second, 0, Some(vec![pushed_image(2, 13)]));
        assert_eq!(views(&state), [(2, 13)]);
        assert!(state.recordings[&command].sets[0].filled());
        state.pushed(command, second, 0, None);
        assert!(!state.recordings[&command].sets[0].filled());
    }

    fn area(x: u32, y: u32, width: u32, height: u32) -> Area {
        Area {
            x,
            y,
            width,
            height,
        }
    }

    fn placement(size: (u32, u32)) -> Placement {
        Placement {
            size,
            turn: Turn::UPRIGHT,
        }
    }

    /// A picture whose turn is already measured, so that the next measurement adds a region.
    fn picture() -> Picture {
        let mut picture = Picture::new(vk::Image::null(), vk::ImageLayout::UNDEFINED, 0);
        picture.turn = Some(Turn::UPRIGHT);
        picture
    }

    fn parts(picture: &Picture) -> Vec<Area> {
        picture.screens(VIDEO_MEMORY, None).1
    }

    #[test]
    fn an_unmeasured_picture_is_one_whole_screen() {
        let mut picture = Picture::new(vk::Image::null(), vk::ImageLayout::UNDEFINED, 0);
        assert_eq!(parts(&picture), [area(0, 0, 1024, 512)]);
        // The first measurement only settles the turn, and asks for the screens again at once.
        picture.measured(
            0,
            area(0, 0, 320, 240),
            placement((800, 600)),
            VIDEO_MEMORY,
            None,
            1,
        );
        assert_eq!(picture.turn, Some(Turn::UPRIGHT));
        assert_eq!(parts(&picture), [area(0, 0, 1024, 512)]);
        assert!(picture.probe_burst > 0);
    }

    #[test]
    fn a_hidden_first_screen_does_not_prevent_measuring_the_second() {
        let mut picture = picture();
        let extent = vk::Extent2D {
            width: 256,
            height: 386,
        };
        let native = Some((256, 192));
        let (_, areas) = areas_of(extent, native, Turn::UPRIGHT);
        let shown = placement((800, 600));

        // Only the bottom screen is visible, so the top screen never yields a measurement.
        assert_eq!(picture.next_probe(&areas), Some((0, areas[0])));
        let (screen, area) = picture.next_probe(&areas).unwrap();
        assert_eq!((screen, area), (1, areas[1]));
        picture.measured(screen, area, shown, extent, native, 2);
        assert_eq!(picture.next_probe(&areas), Some((0, areas[0])));
        assert_eq!(picture.next_probe(&areas), Some((1, areas[1])));
        assert_eq!(
            picture.screens(extent, native).2,
            [placement((256, 192)), shown]
        );
    }

    #[test]
    fn a_game_that_alternates_between_two_rectangles_gives_two_regions() {
        let mut picture = picture();
        let shown = placement((800, 600));
        picture.measured(0, area(0, 0, 320, 240), shown, VIDEO_MEMORY, None, 1);
        picture.measured(0, area(0, 256, 320, 240), shown, VIDEO_MEMORY, None, 2);
        let version = picture.version;
        // A measurement that is a texel off is the same region, and changes nothing.
        picture.measured(0, area(1, 0, 320, 239), shown, VIDEO_MEMORY, None, 3);
        assert_eq!(picture.version, version);
        assert_eq!(
            parts(&picture),
            [area(0, 0, 320, 240), area(0, 256, 320, 240)]
        );
    }

    #[test]
    fn a_region_that_overlaps_older_ones_replaces_them() {
        let mut picture = picture();
        picture.measured(
            0,
            area(0, 0, 320, 240),
            placement((800, 600)),
            VIDEO_MEMORY,
            None,
            1,
        );
        picture.measured(
            0,
            area(0, 256, 320, 240),
            placement((800, 600)),
            VIDEO_MEMORY,
            None,
            2,
        );
        picture.measured(
            0,
            area(0, 16, 640, 448),
            placement((800, 600)),
            VIDEO_MEMORY,
            None,
            3,
        );
        assert_eq!(parts(&picture), [area(0, 16, 640, 448)]);
    }

    #[test]
    fn a_region_is_forgotten_when_it_is_no_longer_seen() {
        let mut picture = picture();
        picture.measured(
            0,
            area(0, 0, 320, 240),
            placement((800, 600)),
            VIDEO_MEMORY,
            None,
            1,
        );
        picture.measured(
            0,
            area(0, 256, 320, 240),
            placement((800, 600)),
            VIDEO_MEMORY,
            None,
            900,
        );
        picture.forget_unseen(REGION_FRAMES_UNSEEN + 2);
        assert_eq!(parts(&picture), [area(0, 256, 320, 240)]);
    }

    #[test]
    fn a_change_of_placement_or_turn_is_taken_over() {
        let mut picture = picture();
        picture.measured(
            0,
            area(0, 0, 320, 240),
            placement((800, 600)),
            VIDEO_MEMORY,
            None,
            1,
        );
        picture.measured(
            0,
            area(0, 0, 320, 240),
            placement((1600, 1200)),
            VIDEO_MEMORY,
            None,
            2,
        );
        assert_eq!(
            picture.screens(VIDEO_MEMORY, None).2,
            [placement((1600, 1200))]
        );
        let flipped = Placement {
            size: (800, 600),
            turn: Turn {
                linear: [1.0, 0.0, 0.0, -1.0],
                offset: [0.0, 1.0],
            },
        };
        picture.measured(0, area(0, 0, 320, 240), flipped, VIDEO_MEMORY, None, 3);
        assert_eq!(picture.turn, Some(flipped.turn));
        assert!(picture.regions.is_empty());
    }

    #[test]
    fn new_draws_are_measured_at_once_until_they_change_too_often() {
        let mut picture = picture();
        picture.shown_with(1, 10);
        assert_eq!(picture.probe_burst, PROBE_BURST);
        picture.probe_burst = 0;
        picture.shown_with(1, 11);
        assert_eq!(picture.probe_burst, 0);
        // A program whose draws differ in every frame is measured at the usual interval only.
        for signature in 2..3 + u64::from(SIGNATURE_NEWS) {
            picture.shown_with(signature, 12);
        }
        assert_eq!(picture.probe_burst, 0);
        picture.shown_with(1000, 5000);
        assert_eq!(picture.probe_burst, 0);
    }
}
