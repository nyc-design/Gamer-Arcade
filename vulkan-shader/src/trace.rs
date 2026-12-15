//! Records, for each presented frame, which images were written, which draws sampled them and
//! where the result went. `GAMER_VULKAN_TRACE` names the file; each new frame shape is written once.

use ash::vk;
use std::collections::{HashMap, HashSet};
use std::fmt::Write as _;
use std::fs::File;
use std::hash::{DefaultHasher, Hash, Hasher};
use std::io::Write as _;

/// A render pass with more draws than this is the game's own rendering; only its first draw is printed.
const DRAWS_SHOWN: usize = 8;
/// Distinct frame shapes written before the trace stops, so that a long run stays readable.
const SHAPES_SHOWN: usize = 24;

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
    /// The frame and step that last wrote this image, and the kind of write.
    written: Option<(u64, usize, &'static str)>,
}

struct Set {
    /// The frame in which the program last wrote this descriptor set.
    written: u64,
    views: Vec<(u32, u32, vk::ImageView)>,
}

#[derive(Clone, Copy, Default)]
pub enum Bound {
    #[default]
    Nothing,
    Set(vk::DescriptorSet),
    Pushed,
}

struct Texture {
    set: usize,
    binding: u32,
    image: vk::Image,
    /// Frames since the descriptor set was written; nothing for a pushed descriptor.
    set_age: Option<u64>,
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

#[derive(Default)]
pub struct Recording {
    events: Vec<Event>,
    in_pass: bool,
    pub pipeline: vk::Pipeline,
    pub sets: [Bound; 8],
    pushed: Vec<(usize, u32, u32, vk::ImageView)>,
    pub viewport: Option<vk::Viewport>,
    pub scissor: Option<vk::Rect2D>,
}

pub struct State {
    frame: u64,
    image_count: u32,
    pub images: HashMap<vk::Image, Image>,
    pub views: HashMap<vk::ImageView, vk::Image>,
    pub framebuffers: HashMap<vk::Framebuffer, Vec<vk::ImageView>>,
    pub pipelines: HashMap<vk::Pipeline, (Option<vk::Viewport>, Option<vk::Rect2D>)>,
    sets: HashMap<vk::DescriptorSet, Set>,
    pub recordings: HashMap<vk::CommandBuffer, Recording>,
    swapchains: HashMap<vk::SwapchainKHR, (vk::Format, vk::Extent2D)>,
    events: Vec<Event>,
    shapes: HashSet<u64>,
    /// The first frame to report, from `GAMER_VULKAN_TRACE_START`; earlier frames are the emulator starting.
    start: u64,
    output: Option<File>,
}

impl State {
    pub fn new() -> Self {
        let output =
            std::env::var_os("GAMER_VULKAN_TRACE").and_then(|path| File::create(path).ok());
        Self {
            frame: 0,
            image_count: 0,
            images: HashMap::new(),
            views: HashMap::new(),
            framebuffers: HashMap::new(),
            pipelines: HashMap::new(),
            sets: HashMap::new(),
            recordings: HashMap::new(),
            swapchains: HashMap::new(),
            events: Vec::new(),
            shapes: HashSet::new(),
            start: std::env::var("GAMER_VULKAN_TRACE_START")
                .ok()
                .and_then(|start| start.parse().ok())
                .unwrap_or(0),
            output,
        }
    }

    pub fn image_created(
        &mut self,
        image: vk::Image,
        format: vk::Format,
        width: u32,
        height: u32,
        usage: vk::ImageUsageFlags,
        swapchain: bool,
    ) {
        self.image_count += 1;
        let name = if swapchain {
            format!("WINDOW[{width}x{height} {format:?}]")
        } else {
            let target = if usage.contains(vk::ImageUsageFlags::COLOR_ATTACHMENT) {
                " target"
            } else {
                ""
            };
            format!("I{}[{width}x{height} {format:?}{target}]", self.image_count)
        };
        self.images.insert(
            image,
            Image {
                name,
                written: None,
            },
        );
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
            self.image_created(
                *image,
                format,
                extent.width,
                extent.height,
                vk::ImageUsageFlags::empty(),
                true,
            );
        }
    }

    pub fn set_written(
        &mut self,
        set: vk::DescriptorSet,
        binding: u32,
        first: u32,
        views: &[vk::ImageView],
    ) {
        let frame = self.frame;
        let entry = self.sets.entry(set).or_insert_with(|| Set {
            written: frame,
            views: Vec::new(),
        });
        entry.written = frame;
        for (offset, view) in views.iter().enumerate() {
            let element = first + offset as u32;
            entry
                .views
                .retain(|(other, index, _)| (*other, *index) != (binding, element));
            entry.views.push((binding, element, *view));
        }
    }

    pub fn pushed(
        &mut self,
        command: vk::CommandBuffer,
        set: u32,
        binding: u32,
        first: u32,
        views: &[vk::ImageView],
    ) {
        let Some(recording) = self.recordings.get_mut(&command) else {
            return;
        };
        let set = set as usize;
        if let Some(slot) = recording.sets.get_mut(set) {
            *slot = Bound::Pushed;
        }
        for (offset, view) in views.iter().enumerate() {
            let element = first + offset as u32;
            recording.pushed.retain(|(other, slot, index, _)| {
                (*other, *slot, *index) != (set, binding, element)
            });
            recording.pushed.push((set, binding, element, *view));
        }
    }

    /// Adds a remark to a command buffer, or to the frame when `command` is nothing.
    pub fn note(&mut self, command: Option<vk::CommandBuffer>, text: String) {
        match command.and_then(|command| self.recordings.get_mut(&command)) {
            Some(recording) => recording.events.push(Event::Note(text)),
            None => self.events.push(Event::Note(text)),
        }
    }

    /// Starts a render pass. `framebuffer` gives the targets of a classic pass and `views` those of dynamic rendering.
    pub fn pass_begun(
        &mut self,
        command: vk::CommandBuffer,
        framebuffer: Option<vk::Framebuffer>,
        views: &[vk::ImageView],
        area: vk::Rect2D,
    ) {
        let views = framebuffer
            .and_then(|framebuffer| self.framebuffers.get(&framebuffer))
            .map_or(views, Vec::as_slice);
        let targets = views
            .iter()
            .map(|view| self.views.get(view).copied().unwrap_or_default())
            .collect();
        if let Some(recording) = self.recordings.get_mut(&command) {
            recording.events.push(Event::Pass {
                targets,
                area,
                draws: Vec::new(),
            });
            recording.in_pass = true;
        }
    }

    pub fn pass_ended(&mut self, command: vk::CommandBuffer) {
        if let Some(recording) = self.recordings.get_mut(&command) {
            recording.in_pass = false;
        }
    }

    pub fn drawn(&mut self, command: vk::CommandBuffer, vertices: u32) {
        let Some(recording) = self.recordings.get_mut(&command) else {
            return;
        };
        let (fixed_viewport, fixed_scissor) = self
            .pipelines
            .get(&recording.pipeline)
            .copied()
            .unwrap_or_default();
        let mut textures = Vec::new();
        for (index, bound) in recording.sets.iter().enumerate() {
            match bound {
                Bound::Nothing => {}
                Bound::Set(handle) => {
                    let Some(set) = self.sets.get(handle) else {
                        continue;
                    };
                    for (binding, _, view) in &set.views {
                        let image = self.views.get(view).copied().unwrap_or_default();
                        let set_age = Some(self.frame - set.written);
                        textures.push(Texture {
                            set: index,
                            binding: *binding,
                            image,
                            set_age,
                        });
                    }
                }
                Bound::Pushed => {
                    for (_, binding, _, view) in
                        recording.pushed.iter().filter(|pushed| pushed.0 == index)
                    {
                        let image = self.views.get(view).copied().unwrap_or_default();
                        textures.push(Texture {
                            set: index,
                            binding: *binding,
                            image,
                            set_age: None,
                        });
                    }
                }
            }
        }
        let draw = Draw {
            vertices,
            viewport: fixed_viewport.or(recording.viewport),
            scissor: fixed_scissor.or(recording.scissor),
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
        let draws: usize = secondaries
            .iter()
            .filter_map(|secondary| self.recordings.get(secondary))
            .flat_map(|recording| &recording.events)
            .map(|event| {
                if let Event::Pass { draws, .. } = event {
                    draws.len()
                } else {
                    0
                }
            })
            .sum();
        self.note(
            Some(command),
            format!(
                "vkCmdExecuteCommands: {} secondary buffers with {draws} draws",
                secondaries.len()
            ),
        );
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

    pub fn presented(&mut self) {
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
                    for draw in draws.iter().take(if draws.len() > DRAWS_SHOWN {
                        1
                    } else {
                        DRAWS_SHOWN
                    }) {
                        let viewport = draw.viewport.map_or("none".into(), |viewport| {
                            format!(
                                "{}x{}+{}+{}",
                                viewport.width, viewport.height, viewport.x, viewport.y
                            )
                        });
                        let scissor = draw.scissor.map_or("none".into(), |scissor| {
                            let size = scissor.extent;
                            format!(
                                "{}x{}+{}+{}",
                                size.width, size.height, scissor.offset.x, scissor.offset.y
                            )
                        });
                        let _ = writeln!(
                            report,
                            "   draw {} vertices, viewport {viewport}, scissor {scissor}",
                            draw.vertices
                        );
                        for texture in &draw.textures {
                            let binding = match texture.set_age {
                                Some(frames) => format!("descriptor set written {}", age(frames)),
                                None => "pushed descriptor".into(),
                            };
                            let _ = writeln!(
                                report,
                                "      set {} binding {}: {} ({}; {binding})",
                                texture.set,
                                texture.binding,
                                self.name(texture.image),
                                self.history(texture.image)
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
        self.frame += 1;
        // Image names and steps are stable between frames, so equal text means an equal frame shape.
        let mut hasher = DefaultHasher::new();
        report.hash(&mut hasher);
        if self.frame > self.start
            && self.shapes.len() < SHAPES_SHOWN
            && self.shapes.insert(hasher.finish())
        {
            if let Some(output) = &mut self.output {
                let _ = writeln!(output, "=== frame {} ===\n{report}", self.frame - 1);
            }
        }
    }
}
