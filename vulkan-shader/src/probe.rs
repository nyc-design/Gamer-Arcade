//! Measures where the program shows one screen of a picture, which part of the screen it shows,
//! and how the screen is turned.
//!
//! The program places a picture with its own vertices, shaders and constants, which the layer
//! cannot read in general. So the layer repeats the program's few composition draws into images
//! of its own, with a pattern in the picture's place whose red rises with the picture's x and
//! whose green rises with its y. Where the pattern lands gives the size, the directions in which
//! red and green rise there give the turn, and the values they rise between give the part of the
//! screen that is shown. The result is read some frames later, when the GPU has signalled an
//! event, so nothing waits for it.
//!
//! A measurement that does not show one clean rectangle is dropped, and the screen keeps its
//! earlier regions.
//!
//! A screen is measured when it is found, then every `PROBE_INTERVAL` frames or so, and at once
//! when the draws that show it change (`Picture::shown_with`).

use crate::shade::{areas_of, is_depth, Canvas, Gpu, Placement, Turn, MAXIMUM_SIDE, PRESET_FORMAT};
use crate::track::{DrawCall, DrawKind, PassShape, State};
use crate::Device;
use ash::vk;
use ash::vk::Handle;
use gamer_shader_common::areas::Area;
use std::collections::HashMap;
use std::hash::{DefaultHasher, Hash, Hasher};

/// A measurement is repeated after about this many frames, to follow a change of layout inside
/// the program. The number of frames varies, so that a game which shows two parts of a picture
/// in turn is not always measured on the same one.
const PROBE_INTERVAL: u64 = 60;
/// The pattern's colours may lie this far from a straight line, in steps of 255, and no further.
const PROBE_BEND: f32 = 4.0;
/// A measurement whose result has not arrived after this many frames is given up.
const PROBE_FRAMES_WAITED: u64 = 120;
/// A pixel at least this bright in any colour shows the pattern, whose darkest value is 64.
const PROBE_LIT: u8 = 24;
/// The first search for the pattern looks at every pixel of this many in each direction.
const PROBE_STEP: usize = 8;
/// A screen is shown at least this many pixels large in each direction.
const PROBE_SMALLEST: usize = 16;
/// The value of `gamma` that makes `shaders/copy.frag` draw the pattern.
const PATTERN: f32 = 2.0;

/// The images and the buffer for one measurement, made for one render pass and target size.
pub struct Kit {
    /// Null when the program's pass is dynamic rendering, which `formats` then describes.
    pub render_pass: vk::RenderPass,
    formats: Vec<vk::Format>,
    extent: vk::Extent2D,
    pattern_extent: vk::Extent2D,
    output: usize,
    /// One image for each attachment of the program's pass, and the framebuffer of them.
    attachments: Vec<Canvas>,
    framebuffer: vk::Framebuffer,
    /// The measured attachment as plain RGBA, which is copied to `buffer`.
    readable: Canvas,
    pattern: Canvas,
    black: Canvas,
    /// 2D array views of `pattern` and `black`, for a program that samples 2D array views.
    pattern_array: vk::ImageView,
    black_array: vk::ImageView,
    output_set: vk::DescriptorSet,
    black_set: vk::DescriptorSet,
    buffer: vk::Buffer,
    memory: vk::DeviceMemory,
    /// The address at which `memory` is mapped.
    mapped: usize,
    /// Set by the GPU when it has written `buffer`.
    event: vk::Event,
}

/// A measurement whose commands are recorded and whose result is awaited.
pub struct Pending {
    view: vk::ImageView,
    screen: usize,
    /// The screen's area of the picture, which the pattern stood in for.
    area: Area,
    started: u64,
}

/// What a measurement found: where the pattern is shown, and the part of the pattern that is
/// shown, as its left, top, right and bottom edges, each from 0 to 1 of the pattern.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Measured {
    pub placement: Placement,
    pub part: [f32; 4],
}

/// Fits a straight line through `values`, which are a colour of the pattern at the pixels from
/// `first` on along a row or column, and returns the pattern's coordinate, from 0 to 1, at the
/// two edges `from` and `to`. Returns nothing when the values do not lie on a line.
fn edges(values: &[i32], first: usize, from: usize, to: usize) -> Option<(f32, f32)> {
    let count = values.len() as f32;
    let middle = |index: usize| (first + index) as f32 + 0.5;
    let mean_position = (0..values.len()).map(middle).sum::<f32>() / count;
    let mean_value = values.iter().sum::<i32>() as f32 / count;
    let (mut above, mut below) = (0.0, 0.0);
    for (index, value) in values.iter().enumerate() {
        let offset = middle(index) - mean_position;
        above += offset * (*value as f32 - mean_value);
        below += offset * offset;
    }
    if below == 0.0 {
        return None;
    }
    let slope = above / below;
    let line = |position: f32| mean_value + slope * (position - mean_position);
    let straight = values
        .iter()
        .enumerate()
        .all(|(index, value)| (line(middle(index)) - *value as f32).abs() <= PROBE_BEND);
    // The pattern runs from a quarter of full brightness to full brightness.
    let coordinate = |position: usize| (line(position as f32) / 255.0 - 0.25) / 0.75;
    straight.then(|| (coordinate(from), coordinate(to)))
}

/// Returns the texels of `area` that the part `part` of it covers. An edge that the measurement
/// puts close to a texel's edge is taken to be there, and any other is moved outward, so that
/// the result holds all that is shown.
pub fn part_of(area: Area, part: [f32; 4]) -> Area {
    let edge = |fraction: f32, side: u32, low: bool| {
        let exact = fraction * side as f32;
        let texel = match (exact - exact.round()).abs() < 0.3 {
            true => exact.round(),
            false if low => exact.floor(),
            false => exact.ceil(),
        };
        (texel.max(0.0) as u32).min(side)
    };
    let (left, right) = (
        edge(part[0], area.width, true),
        edge(part[2], area.width, false),
    );
    let (top, bottom) = (
        edge(part[1], area.height, true),
        edge(part[3], area.height, false),
    );
    Area {
        x: area.x + left.min(area.width - 1),
        y: area.y + top.min(area.height - 1),
        width: right.saturating_sub(left).max(1),
        height: bottom.saturating_sub(top).max(1),
    }
}

/// Finds the pattern in `pixels`, which are `width` by `height` RGBA pixels with the top row
/// first, and returns where it is shown, the part of it that is shown, and its turn.
pub fn measure(pixels: &[u8], width: usize, height: usize) -> Option<Measured> {
    let at = |x: usize, y: usize| {
        let index = (y * width + x) * 4;
        (
            pixels[index] as i32,
            pixels[index + 1] as i32,
            pixels[index + 2] as i32,
        )
    };
    let lit = |x: usize, y: usize| {
        let (red, green, blue) = at(x, y);
        red.max(green).max(blue) >= PROBE_LIT as i32
    };
    // Find roughly where the pattern is, then follow its middle row and column to its edges.
    let (mut left, mut right, mut top, mut bottom) = (usize::MAX, 0, usize::MAX, 0);
    for y in (0..height).step_by(PROBE_STEP) {
        for x in (0..width).step_by(PROBE_STEP) {
            if lit(x, y) {
                left = left.min(x);
                right = right.max(x);
                top = top.min(y);
                bottom = bottom.max(y);
            }
        }
    }
    if left == usize::MAX {
        return None;
    }
    let (middle_x, middle_y) = ((left + right) / 2, (top + bottom) / 2);
    if !lit(middle_x, middle_y) {
        return None;
    }
    let (mut left, mut right, mut top, mut bottom) = (middle_x, middle_x, middle_y, middle_y);
    while left > 0 && lit(left - 1, middle_y) {
        left -= 1;
    }
    while right + 1 < width && lit(right + 1, middle_y) {
        right += 1;
    }
    while top > 0 && lit(middle_x, top - 1) {
        top -= 1;
    }
    while bottom + 1 < height && lit(middle_x, bottom + 1) {
        bottom += 1;
    }
    let size = (right - left + 1, bottom - top + 1);
    if size.0 < PROBE_SMALLEST || size.1 < PROBE_SMALLEST {
        return None;
    }
    // Compare the colours an eighth in from each edge, where filtering at the edge has no part.
    let (inset_x, inset_y) = (size.0 / 8, size.1 / 8);
    let (west, east) = (at(left + inset_x, middle_y), at(right - inset_x, middle_y));
    let (north, south) = (at(middle_x, top + inset_y), at(middle_x, bottom - inset_y));
    let red = (east.0 - west.0, south.0 - north.0);
    let green = (east.1 - west.1, south.1 - north.1);
    let clear = |along: i32, across: i32| along.abs() >= 32 && along.abs() >= 2 * across.abs();
    let start = |rise: f32| if rise < 0.0 { 1.0 } else { 0.0 };
    // The colours between the insets along the middle row and the middle column.
    let row = |colour: fn((i32, i32, i32)) -> i32| -> Vec<i32> {
        let pixels = left + inset_x..=right - inset_x;
        pixels.map(|x| colour(at(x, middle_y))).collect()
    };
    let column = |colour: fn((i32, i32, i32)) -> i32| -> Vec<i32> {
        let pixels = top + inset_y..=bottom - inset_y;
        pixels.map(|y| colour(at(middle_x, y))).collect()
    };
    let along_row = |values: Vec<i32>| edges(&values, left + inset_x, left, right + 1);
    let along_column = |values: Vec<i32>| edges(&values, top + inset_y, top, bottom + 1);
    let (across, down);
    let turn = if clear(red.0, red.1) && clear(green.1, green.0) {
        (across, down) = (
            along_row(row(|pixel| pixel.0))?,
            along_column(column(|pixel| pixel.1))?,
        );
        let (x, y) = (red.0.signum() as f32, green.1.signum() as f32);
        Turn {
            linear: [x, 0.0, 0.0, y],
            offset: [start(x), start(y)],
        }
    } else if clear(red.1, red.0) && clear(green.0, green.1) {
        // The picture's x runs down the window and its y runs across.
        (across, down) = (
            along_column(column(|pixel| pixel.0))?,
            along_row(row(|pixel| pixel.1))?,
        );
        let (x, y) = (red.1.signum() as f32, green.0.signum() as f32);
        Turn {
            linear: [0.0, y, x, 0.0],
            offset: [start(x), start(y)],
        }
    } else {
        return None;
    };
    let part = [
        across.0.min(across.1),
        down.0.min(down.1),
        across.0.max(across.1),
        down.0.max(down.1),
    ];
    Some(Measured {
        placement: Placement {
            size: (size.0 as u32, size.1 as u32),
            turn,
        },
        part: part.map(|edge| edge.clamp(0.0, 1.0)),
    })
}

fn rectangle(extent: vk::Extent2D) -> vk::Rect2D {
    vk::Rect2D {
        offset: vk::Offset2D::default(),
        extent,
    }
}

impl Gpu {
    /// Makes the images for measuring with the program's render pass `render_pass`, whose
    /// targets are `extent` large and whose attachment `output` is the composition target.
    /// `pattern_extent` is the size of the picture that the pattern stands in for.
    unsafe fn kit(
        &mut self,
        device: &Device,
        render_pass: vk::RenderPass,
        shape: &PassShape,
        extent: vk::Extent2D,
        pattern_extent: vk::Extent2D,
        output: usize,
    ) -> ash::prelude::VkResult<Kit> {
        let core = &device.core;
        let mut kit = Kit {
            render_pass,
            formats: shape.attachments.iter().map(|found| found.0).collect(),
            extent,
            pattern_extent,
            output,
            attachments: Vec::new(),
            framebuffer: vk::Framebuffer::null(),
            readable: Canvas::NONE,
            pattern: Canvas::NONE,
            black: Canvas::NONE,
            pattern_array: vk::ImageView::null(),
            black_array: vk::ImageView::null(),
            output_set: vk::DescriptorSet::null(),
            black_set: vk::DescriptorSet::null(),
            buffer: vk::Buffer::null(),
            memory: vk::DeviceMemory::null(),
            mapped: 0,
            event: vk::Event::null(),
        };
        // On an error the partly made kit is destroyed; destroying a null handle does nothing.
        let made = (|| {
            for (format, ..) in &shape.attachments {
                kit.attachments
                    .push(self.canvas(device, *format, extent, false)?);
            }
            let views: Vec<_> = kit.attachments.iter().map(|canvas| canvas.view).collect();
            // Dynamic rendering names its targets when it begins and has no framebuffer.
            if render_pass != vk::RenderPass::null() {
                let framebuffer_info = vk::FramebufferCreateInfo::default()
                    .render_pass(render_pass)
                    .attachments(&views)
                    .width(extent.width)
                    .height(extent.height)
                    .layers(1);
                kit.framebuffer = core.create_framebuffer(&framebuffer_info, None)?;
            }
            kit.readable = self.canvas(device, PRESET_FORMAT, extent, true)?;
            kit.pattern = self.canvas(device, PRESET_FORMAT, pattern_extent, true)?;
            let one = vk::Extent2D {
                width: 1,
                height: 1,
            };
            kit.black = self.canvas(device, PRESET_FORMAT, one, true)?;
            let array = vk::ImageViewType::TYPE_2D_ARRAY;
            kit.pattern_array =
                self.view_of(device, kit.pattern.image, PRESET_FORMAT, array, 0, 0)?;
            kit.black_array = self.view_of(device, kit.black.image, PRESET_FORMAT, array, 0, 0)?;
            let sampled = vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL;
            kit.output_set = self.sampling_set(device, views[output], sampled, false)?;
            kit.black_set = self.sampling_set(device, kit.black.view, sampled, false)?;
            let size = extent.width as u64 * extent.height as u64 * 4;
            let buffer_info = vk::BufferCreateInfo::default()
                .size(size)
                .usage(vk::BufferUsageFlags::TRANSFER_DST);
            kit.buffer = core.create_buffer(&buffer_info, None)?;
            let needs = core.get_buffer_memory_requirements(kit.buffer);
            let kind = self
                .memory_type(
                    needs.memory_type_bits,
                    vk::MemoryPropertyFlags::HOST_VISIBLE,
                )
                .ok_or(vk::Result::ERROR_OUT_OF_DEVICE_MEMORY)?;
            let memory_info = vk::MemoryAllocateInfo::default()
                .allocation_size(needs.size)
                .memory_type_index(kind);
            kit.memory = core.allocate_memory(&memory_info, None)?;
            core.bind_buffer_memory(kit.buffer, kit.memory, 0)?;
            let whole = vk::WHOLE_SIZE;
            kit.mapped =
                core.map_memory(kit.memory, 0, whole, vk::MemoryMapFlags::empty())? as usize;
            kit.event = core.create_event(&vk::EventCreateInfo::default(), None)?;
            Ok(())
        })();
        match made {
            Ok(()) => Ok(kit),
            Err(error) => {
                self.destroy_kit(device, kit);
                Err(error)
            }
        }
    }

    pub unsafe fn destroy_kit(&self, device: &Device, kit: Kit) {
        let core = &device.core;
        core.destroy_event(kit.event, None);
        core.destroy_buffer(kit.buffer, None);
        // Freeing mapped memory unmaps it.
        core.free_memory(kit.memory, None);
        self.free_sets(device, &[kit.output_set, kit.black_set]);
        core.destroy_framebuffer(kit.framebuffer, None);
        core.destroy_image_view(kit.pattern_array, None);
        core.destroy_image_view(kit.black_array, None);
        for canvas in kit
            .attachments
            .into_iter()
            .chain([kit.readable, kit.pattern, kit.black])
        {
            self.destroy_canvas(device, canvas);
        }
    }
}

impl Device {
    /// Decides whether the composition pass that is about to begin in `command` is to measure a
    /// screen, and which. The pass must be one that the layer can repeat into its own images.
    pub fn choose_probe(&self, state: &mut State, command: vk::CommandBuffer) {
        if state.pending.is_some() {
            return;
        }
        let Some(recording) = state.recordings.get_mut(&command) else {
            return;
        };
        let pass = &recording.pass;
        let shape = pass.shape.as_ref();
        let shape = shape.or_else(|| state.passes.get(&pass.render_pass));
        let plain = shape.is_some_and(|shape| {
            let one_sample = vk::SampleCountFlags::TYPE_1;
            let colour = |format: vk::Format| format != vk::Format::UNDEFINED && !is_depth(format);
            shape.subpasses == 1
                && shape
                    .attachments
                    .iter()
                    .all(|(format, samples, ..)| *samples == one_sample && colour(*format))
        });
        if !plain {
            if state.debug && state.frame.is_multiple_of(600) {
                eprintln!("gamer-vulkan-shader: no measurement, the pass is not a plain one");
            }
            return;
        }
        // The draws of the pass are kept whenever it shows a shaded picture. Whether a picture
        // is measured, and which, is decided when the pass has ended, because only then is it
        // known which pictures the pass showed and with which draws.
        recording.probing = !recording.ready.is_empty();
    }

    /// Records a measurement. Call it just after the program ended, in `command`, a composition
    /// pass that `choose_probe` marked. It measures a picture that the pass showed and that is due.
    pub unsafe fn probe(&self, state: &mut State, command: vk::CommandBuffer) {
        let core = &self.core;
        let frame = state.frame;
        let Some(recording) = state.recordings.get_mut(&command) else {
            return;
        };
        if !std::mem::take(&mut recording.probing) {
            return;
        }
        let pass = std::mem::take(&mut recording.pass);
        let shaded: Vec<_> = recording.ready.keys().copied().collect();
        let samples = |draw: &DrawCall, view: vk::ImageView| {
            let sets = draw
                .sets
                .iter()
                .filter_map(|bound| state.sets.get(&bound.set));
            sets.flat_map(|set| &set.entries)
                .any(|entry| entry.info.image_view == view)
        };
        // A hash of what decides where a draw puts the picture, as far as the layer sees it: the
        // pipeline, its push constants, the viewport, the scissor and the number of vertices.
        // Offsets into buffers are left out, because many programs move them in every frame.
        let signature = |view: vk::ImageView| {
            let mut hasher = DefaultHasher::new();
            for draw in pass.draws.iter().filter(|draw| samples(draw, view)) {
                draw.pipeline.as_raw().hash(&mut hasher);
                let layout = state
                    .pipelines
                    .get(&draw.pipeline)
                    .map(|found| found.layout);
                for constants in &draw.constants {
                    if Some(constants.layout) == layout {
                        (constants.offset, &constants.data).hash(&mut hasher);
                    }
                }
                if let Some(viewport) = draw.viewport {
                    let sides = [viewport.x, viewport.y, viewport.width, viewport.height];
                    sides.map(f32::to_bits).hash(&mut hasher);
                }
                if let Some(scissor) = draw.scissor {
                    let (offset, extent) = (scissor.offset, scissor.extent);
                    (offset.x, offset.y, extent.width, extent.height).hash(&mut hasher);
                }
                match draw.kind {
                    DrawKind::Plain { vertices, .. } => vertices.hash(&mut hasher),
                    DrawKind::Indexed { indices, .. } => indices.hash(&mut hasher),
                    DrawKind::Indirect => {}
                }
            }
            hasher.finish()
        };
        let shown = |view: &vk::ImageView| pass.draws.iter().any(|draw| samples(draw, *view));
        let shown: Vec<_> = shaded.iter().copied().filter(shown).collect();
        let signatures: Vec<_> = shown.iter().map(|view| signature(*view)).collect();
        let mut due = None;
        for (view, signature) in shown.iter().zip(signatures) {
            let Some(picture) = state.pictures.get_mut(view) else {
                continue;
            };
            picture.shown_with(signature, frame);
            if due.is_none() && (picture.probe_due <= frame || picture.probe_burst > 0) {
                due = Some(*view);
            }
        }
        let Some(view) = due else {
            return;
        };
        let Some(picture) = state.pictures.get_mut(&view) else {
            return;
        };
        let screen = picture.probe_next;
        // Whatever comes of this measurement, the next one waits its turn.
        picture.probe_due = frame + PROBE_INTERVAL + frame % 7;
        picture.probe_burst = picture.probe_burst.saturating_sub(1);
        let Some(extent) = state.images.get(&picture.image).map(|image| image.extent) else {
            return;
        };
        let turn = picture.turn.unwrap_or(Turn::UPRIGHT);
        let (_, areas) = areas_of(extent, state.native, turn);
        let Some(area) = areas.get(screen).copied() else {
            picture.probe_next = 0;
            return;
        };
        let samples_picture = |draw: &&DrawCall| samples(draw, view);
        let draws: Vec<_> = pass.draws.iter().filter(samples_picture).collect();
        let repeatable = draws
            .iter()
            .all(|draw| !matches!(draw.kind, DrawKind::Indirect));
        let shape = pass.shape.as_ref();
        let Some(shape) = shape.or_else(|| state.passes.get(&pass.render_pass)) else {
            return;
        };
        if !repeatable || pass.output >= shape.attachments.len() {
            return;
        }
        let layouts: Vec<_> = shape
            .attachments
            .iter()
            .map(|(_, _, first, last)| (*first, *last))
            .collect();
        let Some(gpu) = state.gpu.as_mut() else {
            return;
        };
        let pattern_extent = vk::Extent2D {
            width: extent.width.min(MAXIMUM_SIDE as u32),
            height: extent.height.min(MAXIMUM_SIDE as u32),
        };
        let formats: Vec<_> = shape.attachments.iter().map(|found| found.0).collect();
        let wanted = (pass.render_pass, pass.extent, pattern_extent, pass.output);
        let fits = |kit: &Kit| {
            (kit.render_pass, kit.extent, kit.pattern_extent, kit.output) == wanted
                && kit.formats == formats
        };
        if let Some(old) = state.kit.take_if(|kit| !fits(kit)) {
            state.retired_kits.push((frame, old));
        }
        if state.kit.is_none() {
            let made = gpu.kit(
                self,
                pass.render_pass,
                shape,
                pass.extent,
                pattern_extent,
                pass.output,
            );
            state.kit = made.ok();
        }
        let Some(kit) = state.kit.take() else { return };
        if core.reset_event(kit.event).is_err() {
            state.retired_kits.push((frame, kit));
            return;
        }

        // The pattern fills the screen's area of the picture; the rest of the picture is black,
        // and so is every other picture.
        gpu.draw(self, command, &kit.black, &[], false);
        let place = area.scaled(
            (extent.width, extent.height),
            (pattern_extent.width, pattern_extent.height),
        );
        let lit = vk::Rect2D {
            offset: vk::Offset2D {
                x: place.x as i32,
                y: place.y as i32,
            },
            extent: vk::Extent2D {
                width: place.width,
                height: place.height,
            },
        };
        gpu.draw(
            self,
            command,
            &kit.pattern,
            &[(kit.black_set, lit, Turn::UPRIGHT, PATTERN)],
            false,
        );

        // Each attachment starts in the layout the program's pass expects, and the measured one
        // starts black, because the pass may keep what its target held. A pass that starts
        // from the undefined layout keeps nothing, so its target needs no preparing.
        for (canvas, (first, _)) in kit.attachments.iter().zip(&layouts) {
            let mut layout = vk::ImageLayout::UNDEFINED;
            if *first == vk::ImageLayout::UNDEFINED {
                continue;
            }
            if canvas.image == kit.attachments[pass.output].image {
                layout = vk::ImageLayout::TRANSFER_DST_OPTIMAL;
                self.transition(command, canvas.image, vk::ImageLayout::UNDEFINED, layout);
                let range = vk::ImageSubresourceRange::default()
                    .aspect_mask(vk::ImageAspectFlags::COLOR)
                    .level_count(1)
                    .layer_count(1);
                let black = vk::ClearColorValue { float32: [0.0; 4] };
                core.cmd_clear_color_image(command, canvas.image, layout, &black, &[range]);
            }
            self.transition(command, canvas.image, layout, *first);
        }

        let is_array = |view: &vk::ImageView| state.view_shapes.contains_key(view);
        let black = |view: &vk::ImageView| match is_array(view) {
            true => kit.black_array,
            false => kit.black.view,
        };
        let mut replaced: HashMap<_, _> =
            shaded.iter().map(|other| (*other, black(other))).collect();
        let pattern = match is_array(&view) {
            true => kit.pattern_array,
            false => kit.pattern.view,
        };
        replaced.insert(view, pattern);
        let dynamic = pass.render_pass == vk::RenderPass::null();
        if dynamic {
            // Each target was prepared above, so the pass loads what it holds.
            let targets: Vec<_> = kit
                .attachments
                .iter()
                .zip(&layouts)
                .map(|(canvas, (first, _))| {
                    vk::RenderingAttachmentInfo::default()
                        .image_view(canvas.view)
                        .image_layout(*first)
                        .load_op(vk::AttachmentLoadOp::LOAD)
                        .store_op(vk::AttachmentStoreOp::STORE)
                })
                .collect();
            let begin = vk::RenderingInfo::default()
                .render_area(pass.area)
                .layer_count(1)
                .color_attachments(&targets);
            (core.fp_v1_3().cmd_begin_rendering)(command, &begin);
        } else {
            let begin = vk::RenderPassBeginInfo::default()
                .render_pass(pass.render_pass)
                .framebuffer(kit.framebuffer)
                .render_area(pass.area)
                .clear_values(&pass.clears);
            core.cmd_begin_render_pass(command, &begin, vk::SubpassContents::INLINE);
        }
        let point = vk::PipelineBindPoint::GRAPHICS;
        for draw in draws {
            core.cmd_bind_pipeline(command, point, draw.pipeline);
            if let Some(viewport) = draw.viewport {
                core.cmd_set_viewport(command, 0, &[viewport]);
            }
            if let Some(scissor) = draw.scissor {
                core.cmd_set_scissor(command, 0, &[scissor]);
            }
            if let Some(blend_constants) = draw.blend_constants {
                core.cmd_set_blend_constants(command, &blend_constants);
            }
            for (binding, bound) in draw.vertex_buffers.iter().enumerate() {
                if let Some((buffer, offset)) = bound {
                    core.cmd_bind_vertex_buffers(command, binding as u32, &[*buffer], &[*offset]);
                }
            }
            if let Some((buffer, offset, kind)) = draw.index_buffer {
                core.cmd_bind_index_buffer(command, buffer, offset, kind);
            }
            for constants in &draw.constants {
                let (layout, stages) = (constants.layout, constants.stages);
                core.cmd_push_constants(command, layout, stages, constants.offset, &constants.data);
            }
            let mut slots: Vec<_> = draw
                .sets
                .iter()
                .enumerate()
                .filter(|(_, bound)| bound.sequence > 0)
                .collect();
            slots.sort_by_key(|(_, bound)| bound.sequence);
            for (slot, bound) in slots {
                let first = slot as u32;
                let sets = self
                    .substitute(state, command, bound.layout, first, &[bound.set], &replaced)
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
            match draw.kind {
                DrawKind::Plain {
                    vertices,
                    instances,
                    first_vertex,
                    first_instance,
                } => {
                    core.cmd_draw(command, vertices, instances, first_vertex, first_instance);
                }
                DrawKind::Indexed {
                    indices,
                    instances,
                    first_index,
                    offset,
                    first_instance,
                } => {
                    core.cmd_draw_indexed(
                        command,
                        indices,
                        instances,
                        first_index,
                        offset,
                        first_instance,
                    );
                }
                DrawKind::Indirect => {}
            }
        }
        if dynamic {
            (core.fp_v1_3().cmd_end_rendering)(command);
        } else {
            core.cmd_end_render_pass(command);
        }

        // Bring the result into plain RGBA whatever the target's format is, and copy it out.
        let sampled = vk::ImageLayout::SHADER_READ_ONLY_OPTIMAL;
        let measured = kit.attachments[pass.output].image;
        self.transition(command, measured, layouts[pass.output].1, sampled);
        if let Some(gpu) = state.gpu.as_mut() {
            let whole = rectangle(kit.extent);
            gpu.draw(
                self,
                command,
                &kit.readable,
                &[(kit.output_set, whole, Turn::UPRIGHT, 0.0)],
                false,
            );
        }
        let source = vk::ImageLayout::TRANSFER_SRC_OPTIMAL;
        self.transition(command, kit.readable.image, sampled, source);
        let layers = vk::ImageSubresourceLayers::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .layer_count(1);
        let region = vk::BufferImageCopy::default()
            .image_subresource(layers)
            .image_extent(vk::Extent3D {
                width: kit.extent.width,
                height: kit.extent.height,
                depth: 1,
            });
        core.cmd_copy_image_to_buffer(command, kit.readable.image, source, kit.buffer, &[region]);
        core.cmd_set_event(command, kit.event, vk::PipelineStageFlags::ALL_COMMANDS);
        state.kit = Some(kit);
        state.pending = Some(Pending {
            view,
            screen,
            area,
            started: frame,
        });
        self.restore(state, command);
    }

    /// Records a change of layout of one of the layer's colour images.
    unsafe fn transition(
        &self,
        command: vk::CommandBuffer,
        image: vk::Image,
        old: vk::ImageLayout,
        new: vk::ImageLayout,
    ) {
        let range = vk::ImageSubresourceRange::default()
            .aspect_mask(vk::ImageAspectFlags::COLOR)
            .level_count(1)
            .layer_count(1);
        let every = vk::AccessFlags::MEMORY_READ | vk::AccessFlags::MEMORY_WRITE;
        let barrier = vk::ImageMemoryBarrier::default()
            .src_access_mask(every)
            .dst_access_mask(every)
            .old_layout(old)
            .new_layout(new)
            .src_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
            .dst_queue_family_index(vk::QUEUE_FAMILY_IGNORED)
            .image(image)
            .subresource_range(range);
        let stages = vk::PipelineStageFlags::ALL_COMMANDS;
        let none = vk::DependencyFlags::empty();
        self.core
            .cmd_pipeline_barrier(command, stages, stages, none, &[], &[], &[barrier]);
    }

    /// Takes over the result of the measurement that is under way, once the GPU has written it.
    /// Call it once in every frame.
    pub unsafe fn read_probe(&self, state: &mut State) {
        let Some(pending) = &state.pending else {
            return;
        };
        let frame = state.frame;
        let Some(kit) = &state.kit else {
            state.pending = None;
            return;
        };
        if !self.core.get_event_status(kit.event).unwrap_or(false) {
            // The program may never have submitted the command buffer.
            if frame > pending.started + PROBE_FRAMES_WAITED {
                if state.debug {
                    eprintln!(
                        "gamer-vulkan-shader: the measurement of {:?} did not arrive",
                        pending.view
                    );
                }
                state.pending = None;
                state
                    .retired_kits
                    .extend(state.kit.take().map(|kit| (frame, kit)));
            }
            return;
        }
        let range = vk::MappedMemoryRange::default()
            .memory(kit.memory)
            .size(vk::WHOLE_SIZE);
        let _ = self.core.invalidate_mapped_memory_ranges(&[range]);
        let (width, height) = (kit.extent.width as usize, kit.extent.height as usize);
        let pixels = std::slice::from_raw_parts(kit.mapped as *const u8, width * height * 4);
        let measured = measure(pixels, width, height);
        let Some(pending) = state.pending.take() else {
            return;
        };
        let Some(picture) = state.pictures.get_mut(&pending.view) else {
            return;
        };
        let Some(extent) = state.images.get(&picture.image).map(|image| image.extent) else {
            return;
        };
        let found = measured.map(|found| (part_of(pending.area, found.part), found.placement));
        if state.debug {
            eprintln!(
                "gamer-vulkan-shader: screen {} of the {}x{} picture {:?} measured as {found:?}",
                pending.screen, extent.width, extent.height, pending.view
            );
        }
        match found {
            Some((part, placement)) => {
                let (screen, native) = (pending.screen, state.native);
                picture.measured(screen, part, placement, extent, native, frame);
            }
            None => picture.probe_next = 0,
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// A window of `window` pixels that shows the pattern in the rectangle at `corner` of `size`
    /// pixels. `picture_of` gives the picture's point, each coordinate from 0 to 1, that is
    /// shown at a point of the rectangle.
    fn window(
        window: (usize, usize),
        corner: (usize, usize),
        size: (usize, usize),
        picture_of: impl Fn(f32, f32) -> (f32, f32),
    ) -> Vec<u8> {
        let mut pixels = vec![0; window.0 * window.1 * 4];
        for y in 0..size.1 {
            for x in 0..size.0 {
                let point = (
                    (x as f32 + 0.5) / size.0 as f32,
                    (y as f32 + 0.5) / size.1 as f32,
                );
                let (u, v) = picture_of(point.0, point.1);
                let index = ((corner.1 + y) * window.0 + corner.0 + x) * 4;
                // Rounded to the nearest level, as a graphics card writes a colour.
                pixels[index] = (255.0 * (0.25 + 0.75 * u)).round() as u8;
                pixels[index + 1] = (255.0 * (0.25 + 0.75 * v)).round() as u8;
                pixels[index + 2] = 255;
            }
        }
        pixels
    }

    #[test]
    fn an_upright_screen_is_measured() {
        let pixels = window((640, 480), (37, 51), (400, 300), |x, y| (x, y));
        let measured = measure(&pixels, 640, 480).unwrap();
        assert_eq!(
            measured.placement,
            Placement {
                size: (400, 300),
                turn: Turn::UPRIGHT
            }
        );
        let whole = Area {
            x: 0,
            y: 0,
            width: 256,
            height: 192,
        };
        assert_eq!(part_of(whole, measured.part), whole);
    }

    #[test]
    fn a_flipped_screen_is_measured() {
        let pixels = window((640, 480), (0, 0), (640, 480), |x, y| (x, 1.0 - y));
        let placement = measure(&pixels, 640, 480).unwrap().placement;
        assert_eq!(placement.size, (640, 480));
        assert_eq!(
            placement.turn,
            Turn {
                linear: [1.0, 0.0, 0.0, -1.0],
                offset: [0.0, 1.0]
            }
        );
    }

    #[test]
    fn a_screen_on_its_side_is_measured() {
        // The picture's x runs up the window and its y runs across, as a quarter turn does.
        let pixels = window((853, 480), (226, 0), (400, 240), |x, y| (1.0 - y, x));
        let placement = measure(&pixels, 853, 480).unwrap().placement;
        assert_eq!(placement.size, (400, 240));
        let turn = placement.turn;
        assert_eq!(
            turn,
            Turn {
                linear: [0.0, 1.0, -1.0, 0.0],
                offset: [1.0, 0.0]
            }
        );
        assert!(turn.swaps());
        // A point of the window's rectangle goes to the picture and back.
        let forward = |x: f32, y: f32, turn: Turn| {
            let [a, b, c, d] = turn.linear;
            (
                a * x + c * y + turn.offset[0],
                b * x + d * y + turn.offset[1],
            )
        };
        let (u, v) = forward(0.25, 0.75, turn);
        assert_eq!((u, v), (0.25, 0.25));
        assert_eq!(forward(u, v, turn.inverse()), (0.25, 0.75));
    }

    #[test]
    fn the_shown_part_of_a_picture_is_measured() {
        // DuckStation shows 320 by 240 texels of the 1024 by 512 video memory, from (0, 256).
        let pixels = window((800, 610), (0, 5), (800, 600), |x, y| {
            (x * 0.3125, 0.5 + y * 0.46875)
        });
        let measured = measure(&pixels, 800, 610).unwrap();
        assert_eq!(measured.placement.size, (800, 600));
        let memory = Area {
            x: 0,
            y: 0,
            width: 1024,
            height: 512,
        };
        assert_eq!(
            part_of(memory, measured.part),
            Area {
                x: 0,
                y: 256,
                width: 320,
                height: 240
            }
        );
    }

    #[test]
    fn an_edge_between_texels_is_moved_outward() {
        let area = Area {
            x: 100,
            y: 0,
            width: 200,
            height: 100,
        };
        // 10.5 to 150.1 texels across, and 0.2 to 99.5 texels down.
        assert_eq!(
            part_of(area, [0.0525, 0.002, 0.7505, 0.995]),
            Area {
                x: 110,
                y: 0,
                width: 140,
                height: 100
            }
        );
    }

    #[test]
    fn nothing_or_two_rectangles_give_no_measurement() {
        assert_eq!(measure(&vec![0; 640 * 480 * 4], 640, 480), None);
        let mut pixels = window((640, 480), (0, 0), (200, 200), |x, y| (x, y));
        let second = window((640, 480), (400, 200), (200, 200), |x, y| (x, y));
        for (pixel, other) in pixels.iter_mut().zip(second) {
            *pixel = (*pixel).max(other);
        }
        assert_eq!(measure(&pixels, 640, 480), None);
    }
}
