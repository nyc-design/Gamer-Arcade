//! Draws the session's RetroArch shader presets in a program that presents its picture with OpenGL.
//!
//! The library is loaded with `LD_PRELOAD` and replaces a few OpenGL functions. It watches which textures the
//! program changes in every frame; such a texture is the game's picture. When the program draws that texture
//! into its window, the library runs the presets over the texture with librashader and binds the result in the
//! texture's place for that one draw. The program's own layout then puts the picture on the screen, so menus,
//! black bars and the arrangement of two screens are untouched, and no frame of delay is added.
//!
//! It answers requests on a socket in `$XDG_RUNTIME_DIR/gamer-shader/`, so the `apply`
//! procedure changes the appearance of an OpenGL program and a Vulkan program the same way.
//! See docs/opengl-shader.md.

use std::cell::RefCell;
use std::collections::{BTreeMap, HashMap};
use std::ffi::{c_char, c_int, c_uint, c_ulong, c_void, CStr, CString};
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, Once};

use gamer_shader_common::areas::{moves_whole_window, screen_areas, Area};
use gamer_shader_common::control::{self, current_settings, wanted, Settings};
use gamer_shader_common::measure::{
    measure, part_of, Placement, Reading, References, Turn, CHANNELS_AS_STORED, GREY,
};
use glow::HasContext;
use librashader::presets::{ShaderFeatures, ShaderPreset};
use librashader::runtime::gl::{FilterChain, FilterChainOptions, GLImage};
use librashader::runtime::{FilterChainParameters, Size, Viewport};

type GenericFunction = *const c_void;
/// Returns the address of the C library's own `dlsym`, or 0. This library defines `dlsym`, so the original
/// is found by its symbol version.
extern "C" fn real_dlsym_address() -> usize {
    static ORIGINAL: AtomicUsize = AtomicUsize::new(0);
    let mut original = ORIGINAL.load(Ordering::Relaxed);
    if original == 0 {
        for version in [c"GLIBC_2.34", c"GLIBC_2.17", c"GLIBC_2.2.5"] {
            original = unsafe {
                libc::dlvsym(libc::RTLD_NEXT, c"dlsym".as_ptr(), version.as_ptr()) as usize
            };
            if original != 0 {
                break;
            }
        }
        ORIGINAL.store(original, Ordering::Relaxed);
    }
    original
}

/// Calls the C library's own `dlsym`.
unsafe fn real_dlsym(handle: *mut c_void, name: &CStr) -> *mut c_void {
    let original = real_dlsym_address();
    if original == 0 {
        return std::ptr::null_mut();
    }
    let original: unsafe extern "C" fn(*mut c_void, *const c_char) -> *mut c_void =
        std::mem::transmute(original);
    original(handle, name.as_ptr())
}

/// Finds `name` in the already loaded OpenGL library `library`, such as "libGL.so.1".
unsafe fn library_symbol(library: &CStr, name: &CStr) -> *mut c_void {
    let handle = libc::dlopen(library.as_ptr(), libc::RTLD_LAZY);
    if handle.is_null() {
        return std::ptr::null_mut();
    }
    real_dlsym(handle, name)
}

/// The real addresses that the program was given when it looked up OpenGL functions by name.
static LOOKED_UP: Mutex<BTreeMap<Vec<u8>, usize>> = Mutex::new(BTreeMap::new());

/// The libraries that hold the OpenGL functions themselves.
const OPENGL_LIBRARIES: [&CStr; 2] = [c"libGL.so.1", c"libGLESv2.so.2"];

/// Returns the address of the real function `name`, which is the one the program would call without this
/// library: the address a lookup gave the program, or else the next definition after this library in the
/// program's search order. Only when neither exists is one of `libraries` asked by its file name, because that
/// may load a second copy of a library, which does not know the program's context. Returns 0 when nothing has it.
unsafe fn real_address(name: &CStr, libraries: &[&CStr]) -> usize {
    let looked_up = LOOKED_UP
        .lock()
        .ok()
        .and_then(|addresses| addresses.get(name.to_bytes()).copied());
    if let Some(address) = looked_up {
        return address;
    }
    let next = real_dlsym(libc::RTLD_NEXT, name) as usize;
    if next != 0 {
        return next;
    }
    libraries
        .iter()
        .map(|library| library_symbol(library, name) as usize)
        .find(|&address| address != 0)
        .unwrap_or(0)
}

/// The window system binding that the swap came through. It names where the other functions of that binding are.
#[derive(Clone, Copy, PartialEq)]
enum Binding {
    Glx,
    Egl,
}

impl Binding {
    fn library(self) -> &'static CStr {
        match self {
            Binding::Glx => c"libGL.so.1",
            Binding::Egl => c"libEGL.so.1",
        }
    }

    /// Returns the address of the OpenGL function `name` for the current context.
    unsafe fn function_address(self, name: &str) -> *const c_void {
        let Ok(name) = CString::new(name) else {
            return std::ptr::null();
        };
        let lookup_name = if self == Binding::Glx {
            c"glXGetProcAddressARB"
        } else {
            c"eglGetProcAddress"
        };
        // What the program reaches without a lookup is what the hook must reach too.
        let direct = real_address(&name, &[]);
        if direct != 0 {
            return direct as *const c_void;
        }
        let lookup = real_address(lookup_name, &[self.library()]) as *mut c_void;
        if lookup.is_null() {
            return std::ptr::null();
        }
        let lookup: unsafe extern "C" fn(*const c_char) -> *const c_void =
            std::mem::transmute(lookup);
        lookup(name.as_ptr())
    }

    /// Returns the width and height in pixels of the window that is about to be swapped.
    unsafe fn drawable_size(self, display: *mut c_void, drawable: usize) -> Option<(u32, u32)> {
        let (mut width, mut height) = (0u32, 0u32);
        match self {
            Binding::Glx => {
                let symbol = real_address(c"glXQueryDrawable", &[self.library()]) as *mut c_void;
                if symbol.is_null() {
                    return None;
                }
                let query: unsafe extern "C" fn(*mut c_void, c_ulong, c_int, *mut c_uint) =
                    std::mem::transmute(symbol);
                const GLX_WIDTH: c_int = 0x801D;
                const GLX_HEIGHT: c_int = 0x801E;
                query(display, drawable as c_ulong, GLX_WIDTH, &mut width);
                query(display, drawable as c_ulong, GLX_HEIGHT, &mut height);
            }
            Binding::Egl => {
                let symbol = real_address(c"eglQuerySurface", &[self.library()]) as *mut c_void;
                if symbol.is_null() {
                    return None;
                }
                let query: unsafe extern "C" fn(
                    *mut c_void,
                    *mut c_void,
                    c_int,
                    *mut c_int,
                ) -> c_uint = std::mem::transmute(symbol);
                const EGL_WIDTH: c_int = 0x3057;
                const EGL_HEIGHT: c_int = 0x3056;
                query(
                    display,
                    drawable as *mut c_void,
                    EGL_WIDTH,
                    &mut width as *mut u32 as *mut c_int,
                );
                query(
                    display,
                    drawable as *mut c_void,
                    EGL_HEIGHT,
                    &mut height as *mut u32 as *mut c_int,
                );
            }
        }
        (width > 0 && height > 0 && width < 32768 && height < 32768).then_some((width, height))
    }
}

/// How the program made a texture. It decides how the hook binds the texture, attaches it and measures it.
#[derive(Default, Clone, Copy, PartialEq, Debug)]
enum Shape {
    /// A `GL_TEXTURE_2D` texture.
    #[default]
    Flat,
    /// A `GL_TEXTURE_2D_ARRAY` texture; the picture is its layer 0. Dolphin makes every texture this way.
    Layered,
    /// Any other kind, such as a multisampled or a three-dimensional texture. It is never taken for a picture.
    Other,
}

impl Shape {
    fn of_target(target: c_uint) -> Shape {
        match target {
            glow::TEXTURE_2D => Shape::Flat,
            glow::TEXTURE_2D_ARRAY => Shape::Layered,
            _ => Shape::Other,
        }
    }

    fn target(self) -> u32 {
        match self {
            Shape::Layered => glow::TEXTURE_2D_ARRAY,
            _ => glow::TEXTURE_2D,
        }
    }

    fn binding(self) -> u32 {
        match self {
            Shape::Layered => glow::TEXTURE_BINDING_2D_ARRAY,
            _ => glow::TEXTURE_BINDING_2D,
        }
    }

    /// Makes `texture` colour attachment 0 of the framebuffer bound to `framebuffer_target`.
    unsafe fn attach(
        self,
        gl: &glow::Context,
        framebuffer_target: u32,
        texture: Option<glow::Texture>,
    ) {
        match self {
            Shape::Layered => gl.framebuffer_texture_layer(
                framebuffer_target,
                glow::COLOR_ATTACHMENT0,
                texture,
                0,
                0,
            ),
            _ => gl.framebuffer_texture_2d(
                framebuffer_target,
                glow::COLOR_ATTACHMENT0,
                glow::TEXTURE_2D,
                texture,
                0,
            ),
        }
    }

    /// Returns the size in texels of the texture of this shape that is bound to the active unit.
    unsafe fn bound_size(self, gl: &glow::Context) -> (u32, u32) {
        let target = self.target();
        (
            gl.get_tex_level_parameter_i32(target, 0, glow::TEXTURE_WIDTH) as u32,
            gl.get_tex_level_parameter_i32(target, 0, glow::TEXTURE_HEIGHT) as u32,
        )
    }
}

/// What the hook knows about one texture of the program.
#[derive(Default, Clone, Copy)]
struct TextureRecord {
    shape: Shape,
    /// The last frame in which the program uploaded pixels to the texture or drew into it.
    updated_frame: u64,
    /// In how many different frames that happened, counted up to `GAME_PICTURE_FRAMES`.
    updated_frames: u32,
    /// Tells this texture from an earlier one that had the same name and was deleted.
    generation: u64,
}

/// What the hook knows about the textures of the contexts that share them. A program may fill a texture in one
/// context and show it in another, each in its own thread (Azahar does), so this is not kept for each context.
#[derive(Default)]
struct SharedTextures {
    /// Counts the swaps of every context of the group.
    frame: u64,
    textures: HashMap<u32, TextureRecord>,
    generations: u64,
    /// The images that the program copies into the window, which may be done in another context than the one
    /// that draws into them (Azahar does).
    stand_ins: HashMap<Attached, StandIn>,
    /// What a context that never swaps has to report on the control socket.
    status: Option<String>,
}

/// What is colour attachment 0 of a framebuffer of the program. Contexts share both kinds.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)]
enum Attached {
    Texture(u32),
    Renderbuffer(u32),
}

/// A draw into an image with at most this many draws in a frame puts the window's picture together; more are the
/// game's own rendering. The Vulkan layer has the same rule and number.
const COMPOSITION_DRAWS: u32 = 8;
/// An image that was not copied into the window for this many frames no longer stands in for it.
const STAND_IN_FRAMES: u64 = 120;
/// A copy into the window follows the draws into its source by at most this many frames.
const COPY_FRAMES: u64 = 3;

/// An image that the program copies into the window. What the program draws into it is what the window shows, so
/// a draw into it that reads a game picture is treated as a draw into the window.
#[derive(Clone, Copy, Default)]
struct StandIn {
    copied_frame: u64,
    /// The frame that `draws` counts the draws of, and the count of the frame before.
    counted_frame: u64,
    draws: u32,
    draws_before: u32,
    /// The last frame in which a draw into the image got a preset's output; None before the first.
    shaded_frame: Option<u64>,
}

impl SharedTextures {
    /// Notes a copy of `image` into the window. Returns whether a draw into `image` lately got a preset's output,
    /// which the copy must then leave as it is.
    fn copied(&mut self, image: Attached) -> bool {
        let frame = self.frame;
        let stand_in = self.stand_ins.entry(image).or_default();
        stand_in.copied_frame = frame;
        stand_in
            .shaded_frame
            .is_some_and(|shaded| frame - shaded <= COPY_FRAMES)
    }

    /// Notes a draw into `image`. Returns whether that draw puts the window's picture together.
    fn drawn(&mut self, image: Attached) -> bool {
        let frame = self.frame;
        let Some(stand_in) = self.stand_ins.get_mut(&image) else {
            return false;
        };
        if frame - stand_in.copied_frame > STAND_IN_FRAMES {
            self.stand_ins.remove(&image);
            return false;
        }
        if stand_in.counted_frame != frame {
            stand_in.draws_before = stand_in.draws;
            stand_in.draws = 0;
            stand_in.counted_frame = frame;
        }
        stand_in.draws += 1;
        stand_in.draws.max(stand_in.draws_before) <= COMPOSITION_DRAWS
    }

    fn record(&mut self, name: u32) -> &mut TextureRecord {
        let generations = &mut self.generations;
        self.textures.entry(name).or_insert_with(|| {
            *generations += 1;
            TextureRecord {
                generation: *generations,
                ..TextureRecord::default()
            }
        })
    }
}

/// Which contexts share their textures: for each context the number of its group, and what is kept for each group.
#[derive(Default)]
struct ContextGroups {
    of_context: HashMap<usize, usize>,
    textures: HashMap<usize, Arc<Mutex<SharedTextures>>>,
    groups: usize,
}

static CONTEXT_GROUPS: Mutex<Option<ContextGroups>> = Mutex::new(None);

impl ContextGroups {
    fn with<R>(action: impl FnOnce(&mut ContextGroups) -> R) -> R {
        let mut groups = CONTEXT_GROUPS
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        action(groups.get_or_insert_with(ContextGroups::default))
    }

    fn group_of(&mut self, context: usize) -> usize {
        if let Some(&group) = self.of_context.get(&context) {
            return group;
        }
        self.groups += 1;
        self.of_context.insert(context, self.groups);
        self.groups
    }

    /// Notes that the program made `context`, sharing the textures of `share` unless `share` is 0.
    fn created(context: usize, share: usize) {
        if context == 0 {
            return;
        }
        ContextGroups::with(|groups| {
            // A context that was destroyed may have had the same address.
            groups.of_context.remove(&context);
            if share != 0 {
                let group = groups.group_of(share);
                groups.of_context.insert(context, group);
            } else {
                groups.group_of(context);
            }
        });
    }

    /// Returns what is kept for the group of `context`. A context that was made before this library was loaded
    /// is taken to share with no other.
    fn textures_of(context: usize) -> Arc<Mutex<SharedTextures>> {
        ContextGroups::with(|groups| {
            let group = groups.group_of(context);
            groups.textures.entry(group).or_default().clone()
        })
    }
}

/// A texture that changed in this many different frames is taken for a game's picture. A texture of the
/// program's menus or on-screen messages is filled once and then only drawn.
const GAME_PICTURE_FRAMES: u32 = 3;
/// A smaller texture is never taken for a game's picture.
const GAME_PICTURE_MINIMUM: u32 = 64;
/// How many game pictures get the pass at once. A system with two screens in two textures needs two.
const MAXIMUM_SOURCES: usize = 4;

/// Where and how the program shows one screen of a game picture.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Shown {
    /// Separate windows can show different screens of the same texture. Keep each preset's history with its screen.
    screen: usize,
    placement: Placement,
    /// The texels of the picture that the program shows. An emulator may show a part of a larger texture
    /// (DuckStation shows a part of the console's video memory).
    region: Area,
    /// For the picture's red, green and blue, the colour in which the program shows each.
    channels: [usize; 3],
}

/// A short line for the debugging report, because a test log may keep only the start of a line.
impl std::fmt::Display for Shown {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        let (size, turn, region) = (self.placement.size, self.placement.turn, self.region);
        write!(
            formatter,
            "{}x{} turn {:?} texels {}x{} at {},{} colours {:?}",
            size.0,
            size.1,
            turn.linear.map(|entry| entry as i8),
            region.width,
            region.height,
            region.x,
            region.y,
            self.channels
        )
    }
}

/// The matrix that puts a picture's stored colours into the colours that the program shows them in, or with
/// `back` the matrix that undoes that; nine numbers, a column at a time.
fn colour_matrix(channels: [usize; 3], back: bool) -> [f32; 9] {
    let mut matrix = [0.0; 9];
    for (stored, &shown) in channels.iter().enumerate() {
        let (column, row) = if back {
            (shown, stored)
        } else {
            (stored, shown)
        };
        matrix[column * 3 + row] = 1.0;
    }
    matrix
}

/// A measurement is repeated after this many frames, to follow a change of layout inside the program.
const PROBE_INTERVAL: u64 = 60;
/// No texture of the hook is made larger than this in either direction.
const MAXIMUM_TEXTURE_SIZE: u64 = 8192;

/// A measurement of where the program shows a game picture, which `gamer_shader_common::measure` reads.
#[derive(Default)]
struct Probe {
    /// The textures that stand in for the picture while the program's draws are repeated: a black one, then
    /// for each screen one that is white in the screen's area and one that holds the pattern there.
    stand_ins: Vec<glow::Texture>,
    /// For each of `stand_ins`, what the program's draws are repeated into. Both exist only during the frame
    /// of a measurement, because each target is as large as the window.
    targets: Vec<(glow::Framebuffer, glow::Texture)>,
    /// The picture size, the window size and the screens' areas of the picture that were last measured.
    made_for: ((u32, u32), (u32, u32)),
    areas: Vec<Area>,
    /// The frame in which the program's draws are repeated into `targets`.
    drawing_frame: u64,
    /// The frame in which the last measurement began.
    started_frame: u64,
    /// How many measurements in a row found what the one before had found.
    unchanged: u32,
    /// A measurement that the graphics card has not finished: one buffer of pixels for each target, the fence
    /// that tells when they are filled, and the size of the targets.
    pending: Option<(Vec<glow::Buffer>, glow::Fence, (u32, u32))>,
}

impl Probe {
    /// Returns the original indices of screens this window can see. `pixels` reads the black target followed by white, grey and pattern targets for each of `count` screens.
    fn visible_screens<'a>(
        count: usize,
        pixels: impl Fn(usize) -> &'a [u8] + 'a,
    ) -> impl Iterator<Item = usize> + 'a {
        // If changing just one screen from black to white changes no pixels, this window omits it.
        (0..count).filter(move |screen| count == 1 || pixels(0) != pixels(1 + 3 * screen))
    }

    /// The frames to wait before the next measurement: few while the layout is new, more once it holds.
    fn interval(&self) -> u64 {
        match self.unchanged {
            0 | 1 => PROBE_INTERVAL,
            _ => PROBE_INTERVAL * 5,
        }
    }

    unsafe fn free_textures(&mut self, gl: &glow::Context) {
        for stand_in in self.stand_ins.drain(..) {
            gl.delete_texture(stand_in);
        }
        for (framebuffer, target) in self.targets.drain(..) {
            gl.delete_framebuffer(framebuffer);
            gl.delete_texture(target);
        }
    }

    unsafe fn free(&mut self, gl: &glow::Context) {
        self.free_textures(gl);
        if let Some((buffers, fence, _)) = self.pending.take() {
            for buffer in buffers {
                gl.delete_buffer(buffer);
            }
            gl.delete_sync(fence);
        }
        self.made_for = ((0, 0), (0, 0));
        self.areas.clear();
        self.unchanged = 0;
    }
}

/// The presets as loaded for one screen of a game picture, and the textures they are drawn into.
#[derive(Default)]
struct Screen {
    chains: Vec<FilterChain>,
    /// `textures[0]` is the presets' input; `textures[n]` is preset n's output.
    textures: Vec<glow::Texture>,
}

#[test]
fn separate_windows_keep_the_original_screen_indices() {
    let black = &[0, 0, 0, 255][..];
    let white = &[255, 255, 255, 255][..];
    for (first, second, expected) in [
        (white, white, vec![0, 1]),
        (white, black, vec![0]),
        (black, white, vec![1]),
        (black, black, vec![]),
    ] {
        let targets = [black, first, black, black, second, black, black];
        let visible = Probe::visible_screens(2, |index| targets[index]);
        assert_eq!(visible.collect::<Vec<_>>(), expected);
    }
}

/// What the hook keeps for one game picture.
#[derive(Default)]
struct Source {
    screens: Vec<Screen>,
    /// How many screens the presets were last loaded for, also when loading failed.
    screens_wanted: usize,
    presets_version: u64,
    parameters_applied: usize,
    /// Holds the results of all screens, arranged as in the picture and with its rows in the picture's order.
    composed: Option<glow::Texture>,
    /// The picture size and the placements that the textures were made for.
    made_for: ((u32, u32), Vec<Shown>),
    /// Where the program shows each screen, from the last probe; empty before the first one.
    placements: Vec<Shown>,
    probe: Probe,
    /// The `generation` of the texture that all of this was made for.
    generation: u64,
    /// The frame for which `output` was drawn, so that two draws of one picture in a frame run the presets once.
    drawn_frame: u64,
    /// The texture to show in the picture's place, and its size.
    output: Option<(glow::Texture, (u32, u32))>,
}

impl Source {
    unsafe fn free_textures(&mut self, gl: &glow::Context) {
        for screen in &mut self.screens {
            for texture in screen.textures.drain(..) {
                gl.delete_texture(texture);
            }
        }
        if let Some(composed) = self.composed.take() {
            gl.delete_texture(composed);
        }
        self.made_for = ((0, 0), Vec::new());
        self.output = None;
    }

    /// Frees the textures and unloads the presets.
    unsafe fn free(&mut self, gl: &glow::Context) {
        self.free_textures(gl);
        self.screens.clear();
    }
}

/// One of the hook's own programs, for a plain or for a layered source texture.
struct CopyProgram {
    program: glow::Program,
    turn: Option<glow::UniformLocation>,
    offset: Option<glow::UniformLocation>,
    rectangle: Option<glow::UniformLocation>,
    colours: Option<glow::UniformLocation>,
    pattern: Option<glow::UniformLocation>,
}

/// The hook's own drawing: it copies a rectangle of one texture into a rectangle of another, turned or flipped on
/// the way, and it draws the measuring pattern. A copy between framebuffers cannot turn a picture.
struct Copier {
    /// The program for a plain source and the one for a layered source, each made when first used.
    programs: [Option<CopyProgram>; 2],
    vertex_array: glow::VertexArray,
    /// Samplers that read a source texel as it is stored, whatever sampling state the program gave its texture.
    nearest: glow::Sampler,
    smooth: glow::Sampler,
}

impl Copier {
    unsafe fn new(gl: &glow::Context) -> Result<Copier, String> {
        // With this extension a texture that holds sRGB values is read without conversion, as a copy between
        // framebuffers reads it.
        const TEXTURE_SRGB_DECODE: u32 = 0x8A48;
        const SKIP_DECODE: i32 = 0x8A4A;
        let skip_decode = gl
            .supported_extensions()
            .contains("GL_EXT_texture_sRGB_decode");
        let sampler = |filter: u32| -> Result<glow::Sampler, String> {
            let sampler = gl.create_sampler()?;
            for (parameter, value) in [
                (glow::TEXTURE_MIN_FILTER, filter),
                (glow::TEXTURE_MAG_FILTER, filter),
                (glow::TEXTURE_WRAP_S, glow::CLAMP_TO_EDGE),
                (glow::TEXTURE_WRAP_T, glow::CLAMP_TO_EDGE),
            ] {
                gl.sampler_parameter_i32(sampler, parameter, value as i32);
            }
            if skip_decode {
                gl.sampler_parameter_i32(sampler, TEXTURE_SRGB_DECODE, SKIP_DECODE);
            }
            Ok(sampler)
        };
        Ok(Copier {
            programs: [None, None],
            vertex_array: gl.create_vertex_array()?,
            nearest: sampler(glow::NEAREST)?,
            smooth: sampler(glow::LINEAR)?,
        })
    }

    unsafe fn program(
        gl: &glow::Context,
        embedded: bool,
        layered: bool,
    ) -> Result<CopyProgram, String> {
        let version = if embedded {
            "#version 300 es\nprecision highp float;\nprecision highp sampler2DArray;\n"
        } else {
            "#version 330 core\n"
        };
        // One triangle that covers the viewport; `position` runs from 0 to 1 across it.
        let vertex = format!(
            "{version}out vec2 position;
void main() {{
    position = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2));
    gl_Position = vec4(position * 2.0 - 1.0, 0.0, 1.0);
}}
"
        );
        let (sampler, coordinate) = if layered {
            ("sampler2DArray", "vec3(point, 0.0)")
        } else {
            ("sampler2D", "point")
        };
        // The pattern is the one that `gamer_shader_common::measure` reads.
        let fragment = format!(
            "{version}uniform {sampler} source;
uniform vec4 turn;
uniform vec2 offset;
uniform vec4 rectangle;
uniform mat3 colours;
uniform float pattern;
in vec2 position;
out vec4 colour;
void main() {{
    if (pattern > 0.5) {{
        colour = vec4(0.25 + 0.75 * position, 1.0, 1.0);
        return;
    }}
    vec2 point = rectangle.xy + (mat2(turn.xy, turn.zw) * position + offset) * rectangle.zw;
    colour = texture(source, {coordinate});
    colour.rgb = colours * colour.rgb;
}}
"
        );
        let program = gl.create_program()?;
        for (kind, source) in [
            (glow::VERTEX_SHADER, &vertex),
            (glow::FRAGMENT_SHADER, &fragment),
        ] {
            let shader = gl.create_shader(kind)?;
            gl.shader_source(shader, source);
            gl.compile_shader(shader);
            let compiled = gl.get_shader_compile_status(shader);
            let log = gl.get_shader_info_log(shader);
            gl.attach_shader(program, shader);
            gl.delete_shader(shader);
            if !compiled {
                gl.delete_program(program);
                return Err(format!("the hook's own shader does not compile: {log}"));
            }
        }
        gl.link_program(program);
        if !gl.get_program_link_status(program) {
            let log = gl.get_program_info_log(program);
            gl.delete_program(program);
            return Err(format!("the hook's own program does not link: {log}"));
        }
        gl.use_program(Some(program));
        gl.uniform_1_i32(gl.get_uniform_location(program, "source").as_ref(), 0);
        Ok(CopyProgram {
            program,
            turn: gl.get_uniform_location(program, "turn"),
            offset: gl.get_uniform_location(program, "offset"),
            rectangle: gl.get_uniform_location(program, "rectangle"),
            colours: gl.get_uniform_location(program, "colours"),
            pattern: gl.get_uniform_location(program, "pattern"),
        })
    }

    /// Draws into the rectangle `target` (x, y, width, height) of the framebuffer that is bound for drawing. A
    /// point of `target`, each coordinate from 0 to 1, shows the point `turn` takes it to in `rectangle` (x, y,
    /// width, height, each from 0 to 1) of `texture`; `smooth` blends neighbouring texels, and `colours` is a
    /// `colour_matrix` for the texel's colours. Without a source it draws the measuring pattern. It leaves its
    /// program, vertex array, texture and viewport set.
    unsafe fn draw(
        &mut self,
        gl: &glow::Context,
        embedded: bool,
        source: Option<(glow::Texture, Shape, [f32; 4], bool)>,
        colours: [f32; 9],
        turn: Turn,
        target: [i32; 4],
    ) -> Result<(), String> {
        let layered = matches!(source, Some((_, Shape::Layered, _, _)));
        let slot = &mut self.programs[layered as usize];
        if slot.is_none() {
            *slot = Some(Copier::program(gl, embedded, layered)?);
        }
        let Some(program) = slot.as_ref() else {
            return Err("the hook's own program is missing".to_string());
        };
        gl.use_program(Some(program.program));
        gl.bind_vertex_array(Some(self.vertex_array));
        gl.active_texture(glow::TEXTURE0);
        gl.uniform_4_f32_slice(program.turn.as_ref(), &turn.linear);
        gl.uniform_2_f32_slice(program.offset.as_ref(), &turn.offset);
        gl.uniform_matrix_3_f32_slice(program.colours.as_ref(), false, &colours);
        match source {
            Some((texture, shape, rectangle, smooth)) => {
                gl.bind_texture(shape.target(), Some(texture));
                gl.bind_sampler(0, Some(if smooth { self.smooth } else { self.nearest }));
                gl.uniform_4_f32_slice(program.rectangle.as_ref(), &rectangle);
                gl.uniform_1_f32(program.pattern.as_ref(), 0.0);
            }
            None => gl.uniform_1_f32(program.pattern.as_ref(), 1.0),
        }
        gl.viewport(target[0], target[1], target[2], target[3]);
        gl.draw_arrays(glow::TRIANGLES, 0, 3);
        gl.bind_sampler(0, None);
        Ok(())
    }
}

/// What a draw wrapper must put back after the program's own draw: the program's texture on `unit`.
struct Substituted {
    unit: u32,
    shape: Shape,
    original: Option<glow::Texture>,
}

/// A game picture that a draw of the program reads: its texture, its size and the texture units it is bound to.
struct Read {
    name: u32,
    record: TextureRecord,
    size: (u32, u32),
    units: Vec<u32>,
}

/// For a copy into the window: the presets' output and its shape, the game picture's size and the output's size.
type ShadedCopy = (glow::Texture, Shape, (u32, u32), (u32, u32));

/// The texture units that a program without a program object may read a picture from.
const UNITS_WITHOUT_PROGRAM: u32 = 8;

/// Everything the hook keeps for one OpenGL context.
struct Renderer {
    gl: Arc<glow::Context>,
    /// False when the context is one that librashader cannot draw in (OpenGL before 3.3, OpenGL ES before 3.0).
    usable: bool,
    /// True for an OpenGL ES context, which has no switch for sRGB conversion.
    embedded: bool,
    /// The size of one screen of the system from `GAMER_SHADER_SOURCE_RES`, such as 256x192. A game picture that is a
    /// whole multiple of it was drawn enlarged by the emulator, and is reduced by that multiple before the presets.
    native_size: Option<(u32, u32)>,
    settings: Settings,
    frame: u64,
    window_size: Option<(u32, u32)>,
    /// The framebuffers that the program has bound for drawing and for reading; 0 is the window.
    draw_framebuffer: u32,
    read_framebuffer: u32,
    /// The texture that is colour attachment 0 of each framebuffer of the program.
    attachments: HashMap<u32, Attached>,
    shared: Arc<Mutex<SharedTextures>>,
    /// The frame in which `free_deleted_sources` last ran.
    tidied_frame: u64,
    /// For each program object, the texture units that its samplers read and the frame in which that was asked.
    samplers: HashMap<u32, (u64, Vec<(u32, Shape)>)>,
    sources: HashMap<u32, Source>,
    /// Two framebuffers of the hook, for copying from one texture into another.
    framebuffers: Option<(glow::Framebuffer, glow::Framebuffer)>,
    copier: Option<Copier>,
    /// Set when a change of presets was loaded or failed; `before_swap` reports it on the control socket.
    status: Option<String>,
}

thread_local! {
    /// One `Renderer` for each OpenGL context that this thread has used.
    static RENDERERS: RefCell<HashMap<usize, Renderer>> = RefCell::new(HashMap::new());
}

/// Runs `action` with the `Renderer` of the context that is current in this thread. Returns None, without
/// running it, when there is no context or when the hook's own drawing is what called.
fn with_renderer<R>(action: impl FnOnce(&mut Renderer) -> R) -> Option<R> {
    let Some((context, binding)) = (unsafe { current_context() }) else {
        note("call without a current context");
        return None;
    };
    RENDERERS.with(|renderers| {
        let mut renderers = renderers.try_borrow_mut().ok()?;
        let renderer = renderers
            .entry(context)
            .or_insert_with(|| unsafe { Renderer::new(binding, context) });
        let result = catch_unwind(AssertUnwindSafe(|| action(renderer)));
        if result.is_err() {
            note("call that failed inside this library");
        }
        result.ok()
    })
}

/// True when `GAMER_OPENGL_SHADER_DEBUG` is set; the hook then describes what it sees on standard error.
fn debug() -> bool {
    static DEBUG: std::sync::OnceLock<bool> = std::sync::OnceLock::new();
    *DEBUG.get_or_init(|| std::env::var_os("GAMER_OPENGL_SHADER_DEBUG").is_some())
}

/// With debugging on: how often each replaced function was called since the last report, in every thread.
static CALLS: Mutex<BTreeMap<&'static str, u64>> = Mutex::new(BTreeMap::new());

/// With debugging on, counts a call of `what`; `before_swap` reports the counts.
fn note(what: &'static str) {
    if debug() {
        if let Ok(mut calls) = CALLS.lock() {
            *calls.entry(what).or_default() += 1;
        }
    }
}

/// For the debugging report: the file of the library that holds the function at `address`.
unsafe fn library_of(address: usize) -> String {
    let mut found: libc::Dl_info = std::mem::zeroed();
    if address == 0 || libc::dladdr(address as *const c_void, &mut found) == 0 {
        return "no library".to_string();
    }
    if found.dli_fname.is_null() {
        return "a library without a name".to_string();
    }
    CStr::from_ptr(found.dli_fname)
        .to_string_lossy()
        .into_owned()
}

fn texture_name(texture: Option<glow::Texture>) -> u32 {
    texture.map_or(0, |texture| texture.0.get())
}

fn texture_handle(name: u32) -> Option<glow::Texture> {
    std::num::NonZeroU32::new(name).map(glow::NativeTexture)
}

impl Renderer {
    unsafe fn new(binding: Binding, context: usize) -> Renderer {
        static START: Once = Once::new();
        START.call_once(|| control::start_control_socket("opengl"));
        let gl = Arc::new(glow::Context::from_loader_function(|name| {
            binding.function_address(name)
        }));
        let version = gl.version().clone();
        let needed = if version.is_embedded { (3, 0) } else { (3, 3) };
        let usable = (version.major, version.minor) >= needed;
        if debug() {
            eprintln!(
                "gamer-opengl-shader: context with {}, usable {usable}",
                gl.get_parameter_string(glow::VERSION)
            );
            // The program's calls and the hook's own must reach the same copy of the OpenGL library.
            for name in [c"glBindTexture", c"glTexImage2D", c"eglGetCurrentContext"] {
                eprintln!(
                    "gamer-opengl-shader: {name:?} is in {}",
                    library_of(real_address(name, &[]))
                );
            }
            eprintln!(
                "gamer-opengl-shader: the hook's glGetIntegerv is in {}",
                library_of(binding.function_address("glGetIntegerv") as usize)
            );
        }
        if !usable {
            wanted().status = format!(
                "unsupported OpenGL context: {}",
                gl.get_parameter_string(glow::VERSION)
            );
        }
        Renderer {
            gl,
            usable,
            embedded: version.is_embedded,
            native_size: control::native_size(),
            settings: current_settings(),
            frame: 1,
            window_size: None,
            draw_framebuffer: 0,
            read_framebuffer: 0,
            attachments: HashMap::new(),
            shared: ContextGroups::textures_of(context),
            tidied_frame: 0,
            samplers: HashMap::new(),
            sources: HashMap::new(),
            framebuffers: None,
            copier: None,
            status: None,
        }
    }

    fn shared(&self) -> std::sync::MutexGuard<'_, SharedTextures> {
        self.shared
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
    }

    /// Notes that the program changed the pixels of texture `name` in this frame.
    fn updated(&mut self, name: u32) {
        if name == 0 {
            return;
        }
        let mut shared = self.shared();
        let frame = shared.frame;
        let record = shared.record(name);
        if record.updated_frame != frame {
            record.updated_frame = frame;
            record.updated_frames = (record.updated_frames + 1).min(GAME_PICTURE_FRAMES);
        }
    }

    /// Notes the shape of texture `name`, which the program made or used in a way that tells it.
    fn shaped(&mut self, name: u32, shape: Shape) {
        if name != 0 {
            self.shared().record(name).shape = shape;
        }
    }

    /// Returns the record of texture `name` when it is a game picture: a texture of a shape that the hook can
    /// read, which the program changed in `GAME_PICTURE_FRAMES` different frames.
    fn game_picture(&self, name: u32) -> Option<TextureRecord> {
        self.shared().textures.get(&name).copied().filter(|record| {
            record.shape != Shape::Other && record.updated_frames >= GAME_PICTURE_FRAMES
        })
    }

    /// Returns the texture units that the program's current draw reads through a sampler of a shape that the hook
    /// can replace. The answer is kept for each program object and asked again after `PROBE_INTERVAL` frames,
    /// because a program may point a sampler at another unit.
    unsafe fn sampled_units(&mut self) -> Vec<(u32, Shape)> {
        let gl = self.gl.clone();
        let Some(program) = gl.get_parameter_program(glow::CURRENT_PROGRAM) else {
            return (0..UNITS_WITHOUT_PROGRAM)
                .flat_map(|unit| [(unit, Shape::Flat), (unit, Shape::Layered)])
                .collect();
        };
        if let Some((asked, units)) = self.samplers.get(&program.0.get()) {
            if self.frame - asked < PROBE_INTERVAL {
                return units.clone();
            }
        }
        let mut units = Vec::new();
        for index in 0..gl.get_active_uniforms(program) {
            let Some(uniform) = gl.get_active_uniform(program, index) else {
                continue;
            };
            let shape = match uniform.utype {
                glow::SAMPLER_2D => Shape::Flat,
                glow::SAMPLER_2D_ARRAY => Shape::Layered,
                _ => continue,
            };
            // An array of samplers is reported once, under the name of its first element.
            let array = uniform.name.trim_end_matches("[0]");
            for element in 0..uniform.size.max(1) {
                let name = if uniform.size > 1 {
                    format!("{array}[{element}]")
                } else {
                    uniform.name.clone()
                };
                let Some(location) = gl.get_uniform_location(program, &name) else {
                    continue;
                };
                let mut unit = [0];
                gl.get_uniform_i32(program, &location, &mut unit);
                units.push((unit[0] as u32, shape));
            }
        }
        if self.samplers.len() >= 256 {
            self.samplers.clear();
        }
        self.samplers
            .insert(program.0.get(), (self.frame, units.clone()));
        units
    }

    fn active(&self) -> bool {
        self.usable && self.settings.enabled && !self.settings.presets.is_empty()
    }

    /// Called before every draw of the program. A draw into a framebuffer marks its texture as changed. A draw into
    /// the window gets the presets' output bound in the place of every game picture that it reads (a program may
    /// read two, as SameBoy does to mix a frame with the one before). `repeat_draw` makes the program's draw once
    /// more; a probe uses it to measure where a picture is shown. Returns what `after_draw` must put back.
    unsafe fn before_draw(&mut self, repeat_draw: &dyn Fn()) -> Vec<Substituted> {
        // A draw into an image that the program copies into the window counts as a draw into the window.
        let stand_in = match self.draw_framebuffer {
            0 => None,
            framebuffer => {
                let Some(&image) = self.attachments.get(&framebuffer) else {
                    return Vec::new();
                };
                self.changed(image);
                if !self.shared().drawn(image) {
                    return Vec::new();
                }
                Some(image)
            }
        };
        self.new_frame();
        let window = match stand_in {
            None => self.window_size,
            Some(image) => self.size_of(image),
        };
        let Some(window) = window.filter(|_| self.active()) else {
            return Vec::new();
        };
        let gl = self.gl.clone();
        let active_unit = gl.get_parameter_i32(glow::ACTIVE_TEXTURE) as u32;
        let mut pictures: Vec<Read> = Vec::new();
        for (unit, shape) in self.sampled_units() {
            gl.active_texture(glow::TEXTURE0 + unit);
            let name = texture_name(gl.get_parameter_texture(shape.binding()));
            if name == 0 {
                continue;
            }
            // The texture is bound to this shape's target, which settles its shape.
            self.shaped(name, shape);
            let Some(record) = self.game_picture(name) else {
                continue;
            };
            if let Some(picture) = pictures.iter_mut().find(|picture| picture.name == name) {
                picture.units.push(unit);
                continue;
            }
            let size = shape.bound_size(&gl);
            if size.0 >= GAME_PICTURE_MINIMUM && size.1 >= GAME_PICTURE_MINIMUM {
                pictures.push(Read {
                    name,
                    record,
                    size,
                    units: vec![unit],
                });
            }
        }
        gl.active_texture(active_unit);
        pictures.retain(|picture| self.source_for(picture.name, picture.record));

        // Every picture is measured while the others are still the program's own textures.
        for picture in &pictures {
            let (_, areas) = screen_areas(picture.size, self.native_size);
            self.probe(picture, &areas, window, repeat_draw);
        }
        let mut substituted = Vec::new();
        for picture in &pictures {
            // Until the first probe has been read, nothing is known about where the picture is shown.
            let placements = match self.sources.get(&picture.name) {
                Some(source) if !source.placements.is_empty() => source.placements.clone(),
                _ => continue,
            };
            let shape = picture.record.shape;
            let Some((output, _)) = self.shade(picture.name, shape, picture.size, &placements)
            else {
                continue;
            };
            for &unit in &picture.units {
                gl.active_texture(glow::TEXTURE0 + unit);
                gl.bind_texture(shape.target(), Some(output));
                substituted.push(Substituted {
                    unit,
                    shape,
                    original: texture_handle(picture.name),
                });
            }
        }
        gl.active_texture(active_unit);
        if let (Some(image), false) = (stand_in, substituted.is_empty()) {
            let mut shared = self.shared();
            let frame = shared.frame;
            if let Some(stand_in) = shared.stand_ins.get_mut(&image) {
                stand_in.shaded_frame = Some(frame);
            }
        }
        self.pass_status_on();
        substituted
    }

    /// Notes that `image` became colour attachment 0 of `framebuffer`; the name 0 takes the attachment away.
    fn attach(&mut self, framebuffer: u32, image: Attached) {
        if framebuffer == 0 {
            return;
        }
        match image {
            Attached::Texture(0) | Attached::Renderbuffer(0) => {
                self.attachments.remove(&framebuffer)
            }
            image => self.attachments.insert(framebuffer, image),
        };
    }

    /// Notes that the program changed the pixels of `image`.
    fn changed(&mut self, image: Attached) {
        if let Attached::Texture(name) = image {
            self.updated(name);
        }
    }

    /// Returns the size in pixels of `image`, or None for a texture of a shape that the hook does not read.
    unsafe fn size_of(&self, image: Attached) -> Option<(u32, u32)> {
        let gl = &self.gl;
        match image {
            Attached::Texture(name) => {
                let shape = self.shared().textures.get(&name)?.shape;
                if shape == Shape::Other {
                    return None;
                }
                let previous = gl.get_parameter_texture(shape.binding());
                gl.bind_texture(shape.target(), texture_handle(name));
                let size = shape.bound_size(gl);
                gl.bind_texture(shape.target(), previous);
                Some(size)
            }
            Attached::Renderbuffer(name) => {
                let previous = gl.get_parameter_renderbuffer(glow::RENDERBUFFER_BINDING);
                let renderbuffer = std::num::NonZeroU32::new(name).map(glow::NativeRenderbuffer);
                gl.bind_renderbuffer(glow::RENDERBUFFER, renderbuffer);
                let side = |parameter: u32| {
                    gl.get_renderbuffer_parameter_i32(glow::RENDERBUFFER, parameter)
                        .max(0) as u32
                };
                let size = (
                    side(glow::RENDERBUFFER_WIDTH),
                    side(glow::RENDERBUFFER_HEIGHT),
                );
                gl.bind_renderbuffer(glow::RENDERBUFFER, previous);
                Some(size)
            }
        }
    }

    /// Takes this context into the frame that the swaps of its group have reached. A context that never swaps,
    /// because another one shows what it draws, gets its settings and its probes' results here.
    unsafe fn new_frame(&mut self) {
        let frame = self.shared().frame;
        if frame == self.frame {
            return;
        }
        self.read_probes();
        self.frame = frame;
        self.settings = current_settings();
        if frame - self.tidied_frame >= PROBE_INTERVAL {
            self.tidied_frame = frame;
            self.free_deleted_sources();
        }
        self.pass_status_on();
    }

    /// Hands what this context has to report to the context of its group that swaps next.
    fn pass_status_on(&mut self) {
        if let Some(status) = self.status.take() {
            self.shared().status = Some(status);
        }
    }

    unsafe fn after_draw(&mut self, substituted: Vec<Substituted>) {
        let gl = &self.gl;
        let active_unit = gl.get_parameter_i32(glow::ACTIVE_TEXTURE) as u32;
        for substituted in substituted {
            gl.active_texture(glow::TEXTURE0 + substituted.unit);
            gl.bind_texture(substituted.shape.target(), substituted.original);
        }
        gl.active_texture(active_unit);
    }

    /// Makes sure that `sources` has an entry for game picture `name`, whose record is `record`. What was made for
    /// an earlier texture of that name is freed first. Returns false when `MAXIMUM_SOURCES` others have one.
    unsafe fn source_for(&mut self, name: u32, record: TextureRecord) -> bool {
        if let Some(mut source) = self.sources.remove(&name) {
            if source.generation == record.generation {
                self.sources.insert(name, source);
                return true;
            }
            source.free(&self.gl);
            source.probe.free(&self.gl);
        }
        if self.sources.len() >= MAXIMUM_SOURCES {
            return false;
        }
        self.sources.entry(name).or_default().generation = record.generation;
        true
    }

    /// Frees what was made for the pictures whose texture the program has deleted, in whichever context.
    unsafe fn free_deleted_sources(&mut self) {
        let deleted: Vec<u32> = {
            let shared = self.shared();
            self.sources
                .iter()
                .filter(|(name, source)| {
                    shared.textures.get(name).map(|record| record.generation)
                        != Some(source.generation)
                })
                .map(|(&name, _)| name)
                .collect()
        };
        for name in deleted {
            if let Some(mut source) = self.sources.remove(&name) {
                source.free(&self.gl);
                source.probe.free(&self.gl);
            }
        }
    }

    /// Measures where the program's draws show each of the screens `areas` of game picture `picture`. When a
    /// measurement is due, the program's draw is made once more for each of the probe's stand-in textures, with
    /// that texture bound in the picture's place, into a texture of the hook's as large as the window.
    /// `read_probes` reads the result at a later swap.
    unsafe fn probe(
        &mut self,
        picture: &Read,
        areas: &[Area],
        window: (u32, u32),
        repeat_draw: &dyn Fn(),
    ) {
        let gl = self.gl.clone();
        let frame = self.frame;
        let embedded = self.embedded;
        let (size, shape) = (picture.size, picture.record.shape);
        let copier = &mut self.copier;
        let source = self.sources.entry(picture.name).or_default();
        let probe = &mut source.probe;
        let fits = probe.made_for == (size, window) && probe.areas == areas;
        if probe.drawing_frame != frame {
            let due = !fits || frame - probe.started_frame >= probe.interval();
            if probe.pending.is_some() || !due {
                return;
            }
            if !fits {
                probe.free(&gl);
            }
            let saved = SavedState::save(&gl, embedded);
            let made = (|| -> Result<(), String> {
                gl.color_mask(true, true, true, true);
                if copier.is_none() {
                    *copier = Some(Copier::new(&gl)?);
                }
                let framebuffer = gl.create_framebuffer()?;
                gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, Some(framebuffer));
                // The black texture first, then for each screen a white area, a grey area and the pattern. `None`
                // stands for the pattern and a number for a level of grey.
                let kinds = std::iter::once(None).chain(areas.iter().flat_map(|area| {
                    [
                        Some((area, Some(1.0))),
                        Some((area, Some(GREY))),
                        Some((area, None)),
                    ]
                }));
                for kind in kinds {
                    let stand_in = new_texture(&gl, size, shape)?;
                    probe.stand_ins.push(stand_in);
                    shape.attach(&gl, glow::DRAW_FRAMEBUFFER, Some(stand_in));
                    gl.disable(glow::SCISSOR_TEST);
                    gl.clear_buffer_f32_slice(glow::COLOR, 0, &[0.0, 0.0, 0.0, 1.0]);
                    let Some((area, level)) = kind else {
                        continue;
                    };
                    let rectangle =
                        [area.x, area.y, area.width, area.height].map(|side| side as i32);
                    if let Some(level) = level {
                        gl.enable(glow::SCISSOR_TEST);
                        gl.scissor(rectangle[0], rectangle[1], rectangle[2], rectangle[3]);
                        gl.clear_buffer_f32_slice(glow::COLOR, 0, &[level, level, level, 1.0]);
                    } else if let Some(copier) = copier.as_mut() {
                        let colours = colour_matrix(CHANNELS_AS_STORED, false);
                        copier.draw(&gl, embedded, None, colours, Turn::UPRIGHT, rectangle)?;
                    }
                }
                gl.disable(glow::SCISSOR_TEST);
                gl.delete_framebuffer(framebuffer);
                for _ in 0..probe.stand_ins.len() {
                    let target = new_texture(&gl, window, Shape::Flat)?;
                    let framebuffer = gl.create_framebuffer()?;
                    probe.targets.push((framebuffer, target));
                    gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, Some(framebuffer));
                    Shape::Flat.attach(&gl, glow::DRAW_FRAMEBUFFER, Some(target));
                    gl.clear_buffer_f32_slice(glow::COLOR, 0, &[0.0, 0.0, 0.0, 1.0]);
                }
                Ok(())
            })();
            saved.restore(&gl);
            if let Err(error) = made {
                probe.free(&gl);
                self.status = Some(format!("error measuring the picture: {error}"));
                return;
            }
            probe.made_for = (size, window);
            probe.areas = areas.to_vec();
            probe.drawing_frame = frame;
            probe.started_frame = frame;
        }

        // The program's own state stays as it is, except for what would keep a stand-in from being drawn plainly.
        // Every repeat starts from the same state, so that the stand-in is all that differs between them.
        let saved = SavedState::save(&gl, embedded);
        for (stand_in, (framebuffer, _)) in probe.stand_ins.iter().zip(&probe.targets) {
            for &unit in &picture.units {
                gl.active_texture(glow::TEXTURE0 + unit);
                gl.bind_texture(shape.target(), Some(*stand_in));
            }
            gl.active_texture(saved.active_texture);
            gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, Some(*framebuffer));
            gl.color_mask(true, true, true, true);
            for switch in [glow::BLEND, glow::DEPTH_TEST, glow::STENCIL_TEST] {
                gl.disable(switch);
            }
            repeat_draw();
        }
        for &unit in &picture.units {
            gl.active_texture(glow::TEXTURE0 + unit);
            gl.bind_texture(shape.target(), texture_handle(picture.name));
        }
        saved.restore(&gl);
    }

    /// Called at every swap. Starts reading the probes that were drawn in this frame, and takes the result of
    /// those started earlier once the graphics card has finished them, so that the program never waits for one.
    unsafe fn read_probes(&mut self) {
        let gl = self.gl.clone();
        let frame = self.frame;
        if !self
            .sources
            .values()
            .any(|source| source.probe.pending.is_some() || source.probe.drawing_frame == frame)
        {
            return;
        }
        let pack_buffer = gl.get_parameter_buffer(glow::PIXEL_PACK_BUFFER_BINDING);
        let read_framebuffer = gl.get_parameter_framebuffer(glow::READ_FRAMEBUFFER_BINDING);
        let pack_settings = [
            glow::PACK_ALIGNMENT,
            glow::PACK_ROW_LENGTH,
            glow::PACK_SKIP_ROWS,
            glow::PACK_SKIP_PIXELS,
        ]
        .map(|setting| (setting, gl.get_parameter_i32(setting)));
        gl.pixel_store_i32(glow::PACK_ALIGNMENT, 1);
        for setting in [
            glow::PACK_ROW_LENGTH,
            glow::PACK_SKIP_ROWS,
            glow::PACK_SKIP_PIXELS,
        ] {
            gl.pixel_store_i32(setting, 0);
        }

        for (&name, source) in &mut self.sources {
            let probe = &mut source.probe;
            if let Some((buffers, fence, window)) = probe.pending.take() {
                let state = gl.client_wait_sync(fence, 0, 0);
                if state != glow::ALREADY_SIGNALED && state != glow::CONDITION_SATISFIED {
                    probe.pending = Some((buffers, fence, window));
                    continue;
                }
                gl.delete_sync(fence);
                let length = (window.0 * window.1 * 4) as usize;
                let mapped: Vec<*mut u8> = buffers
                    .iter()
                    .map(|&buffer| {
                        gl.bind_buffer(glow::PIXEL_PACK_BUFFER, Some(buffer));
                        gl.map_buffer_range(
                            glow::PIXEL_PACK_BUFFER,
                            0,
                            length as i32,
                            glow::MAP_READ_BIT,
                        )
                    })
                    .collect();
                let mut placements = Vec::new();
                let mut failure = None;
                if mapped.iter().all(|pixels| !pixels.is_null())
                    && mapped.len() == 1 + 3 * probe.areas.len()
                {
                    let pixels = |index: usize| std::slice::from_raw_parts(mapped[index], length);
                    for screen in Probe::visible_screens(probe.areas.len(), pixels) {
                        let area = probe.areas[screen];
                        let reading = Reading {
                            pattern: pixels(3 + 3 * screen),
                            references: Some(References {
                                black: pixels(0),
                                white: pixels(1 + 3 * screen),
                                grey: pixels(2 + 3 * screen),
                            }),
                        };
                        match measure(&reading, window.0 as usize, window.1 as usize, true) {
                            Ok(measured) => placements.push(Shown {
                                screen,
                                placement: measured.placement,
                                region: part_of(area, measured.part),
                                channels: measured.channels,
                            }),
                            Err(reason) => failure = Some(reason),
                        }
                    }
                } else {
                    failure = Some("the reading could not be mapped");
                }
                for (buffer, pixels) in buffers.into_iter().zip(mapped) {
                    gl.bind_buffer(glow::PIXEL_PACK_BUFFER, Some(buffer));
                    if !pixels.is_null() {
                        gl.unmap_buffer(glow::PIXEL_PACK_BUFFER);
                    }
                    gl.delete_buffer(buffer);
                }
                if debug() {
                    if let Some(reason) = failure {
                        eprintln!(
                            "gamer-opengl-shader: frame {frame}, texture {name} not measured: {reason}"
                        );
                    } else if placements != source.placements {
                        let shown: Vec<String> = placements.iter().map(Shown::to_string).collect();
                        eprintln!(
                            "gamer-opengl-shader: frame {frame}, texture {name} shown {}",
                            shown.join("; ")
                        );
                    }
                }
                // A failed visible measurement or a window showing no screens leaves the last good result in place.
                if failure.is_none() && !placements.is_empty() {
                    probe.unchanged = match placements == source.placements {
                        true => probe.unchanged + 1,
                        false => 0,
                    };
                    source.placements = placements;
                } else {
                    probe.unchanged = 0;
                    if source.placements.is_empty() {
                        self.status = Some(
                            "could not find where the program shows the game's picture".into(),
                        );
                    }
                }
            } else if probe.drawing_frame == frame && !probe.targets.is_empty() {
                let window = probe.made_for.1;
                let mut buffers = Vec::new();
                for &(framebuffer, _) in &probe.targets {
                    let Ok(buffer) = gl.create_buffer() else {
                        break;
                    };
                    gl.bind_buffer(glow::PIXEL_PACK_BUFFER, Some(buffer));
                    gl.buffer_data_size(
                        glow::PIXEL_PACK_BUFFER,
                        (window.0 * window.1 * 4) as i32,
                        glow::STREAM_READ,
                    );
                    gl.bind_framebuffer(glow::READ_FRAMEBUFFER, Some(framebuffer));
                    gl.read_pixels(
                        0,
                        0,
                        window.0 as i32,
                        window.1 as i32,
                        glow::RGBA,
                        glow::UNSIGNED_BYTE,
                        glow::PixelPackData::BufferOffset(0),
                    );
                    buffers.push(buffer);
                }
                match gl.fence_sync(glow::SYNC_GPU_COMMANDS_COMPLETE, 0) {
                    Ok(fence) => probe.pending = Some((buffers, fence, window)),
                    Err(_) => {
                        for buffer in buffers {
                            gl.delete_buffer(buffer);
                        }
                    }
                }
                // The targets are read; the stand-ins and they are made again for the next measurement.
                gl.bind_framebuffer(glow::READ_FRAMEBUFFER, read_framebuffer);
                probe.free_textures(&gl);
            }
        }

        for (setting, value) in pack_settings {
            gl.pixel_store_i32(setting, value);
        }
        gl.bind_buffer(glow::PIXEL_PACK_BUFFER, pack_buffer);
        gl.bind_framebuffer(glow::READ_FRAMEBUFFER, read_framebuffer);
    }

    /// Called before a copy from framebuffer `read_framebuffer` into framebuffer `draw_framebuffer`. `source` is
    /// the rectangle of texels that the copy reads, `target` the rectangle of pixels that it writes, and
    /// `bottom_first` says that the copy shows the first row of `source` at the bottom. When the copy is from a
    /// game picture into the window, returns the presets' output and its size, for the copy to read in the
    /// picture's place.
    unsafe fn before_blit(
        &mut self,
        read_framebuffer: u32,
        draw_framebuffer: u32,
        source: Area,
        target: Area,
        bottom_first: bool,
    ) -> Option<ShadedCopy> {
        if draw_framebuffer != 0 {
            if let Some(&image) = self.attachments.get(&draw_framebuffer) {
                self.changed(image);
            }
            return None;
        }
        let image = *self.attachments.get(&read_framebuffer)?;
        // A copy that only moves a finished window makes its source stand in for the window. When a draw into
        // that source got a preset's output, the copy shows it. Any other copy shows a picture.
        let moves_window = match (self.size_of(image), self.window_size) {
            (Some(size), Some(window)) => moves_whole_window(source, size, target, window),
            _ => false,
        };
        let shaded_already = moves_window && self.shared().copied(image);
        self.new_frame();
        if shaded_already || !self.active() {
            return None;
        }
        let destination = (target.width, target.height);
        let Attached::Texture(name) = image else {
            return None;
        };
        let record = self.game_picture(name)?;
        let shape = record.shape;
        let gl = self.gl.clone();
        let previous = gl.get_parameter_texture(shape.binding());
        gl.bind_texture(shape.target(), texture_handle(name));
        let size = shape.bound_size(&gl);
        gl.bind_texture(shape.target(), previous);
        if size.0 < GAME_PICTURE_MINIMUM || size.1 < GAME_PICTURE_MINIMUM {
            return None;
        }
        if !self.source_for(name, record) {
            return None;
        }
        // The rectangle that the copy reads, kept inside the picture.
        let corner = (source.x.min(size.0 - 1), source.y.min(size.1 - 1));
        let source = Area {
            x: corner.0,
            y: corner.1,
            width: source.width.clamp(1, size.0 - corner.0),
            height: source.height.clamp(1, size.1 - corner.1),
        };
        // A copy says itself which part of the picture goes where, so nothing has to be measured.
        let turn = if bottom_first {
            Turn {
                linear: [1.0, 0.0, 0.0, -1.0],
                offset: [0.0, 1.0],
            }
        } else {
            Turn::UPRIGHT
        };
        let areas = screen_areas(size, self.native_size).1;
        let placements: Vec<Shown> = match areas.as_slice() {
            [_] => vec![Shown {
                screen: 0,
                placement: Placement {
                    size: destination,
                    turn,
                },
                region: source,
                channels: CHANNELS_AS_STORED,
            }],
            areas => areas
                .iter()
                .enumerate()
                .map(|(screen, area)| {
                    let shown = area.scaled(size, destination);
                    Shown {
                        screen,
                        placement: Placement {
                            size: (shown.width, shown.height),
                            turn,
                        },
                        region: *area,
                        channels: CHANNELS_AS_STORED,
                    }
                })
                .collect(),
        };
        let (output, output_size) = self.shade(name, shape, size, &placements)?;
        Some((output, shape, size, output_size))
    }

    /// Runs the presets over the game picture in texture `name`, which is `size` texels, with each of its screens
    /// shown as `placements` says. Returns the texture to show in the picture's place, and that texture's size.
    unsafe fn shade(
        &mut self,
        name: u32,
        shape: Shape,
        size: (u32, u32),
        placements: &[Shown],
    ) -> Option<(glow::Texture, (u32, u32))> {
        let frame = self.frame;
        if let Some(source) = self.sources.get(&name) {
            if source.drawn_frame == frame
                && source.presets_version == self.settings.presets_version
            {
                return source.output;
            }
        }
        let gl = self.gl.clone();
        let saved = SavedState::save(&gl, self.embedded);
        let result = self.shade_with_state_saved(name, shape, size, placements);
        saved.restore(&gl);
        let source = self.sources.get_mut(&name)?;
        source.drawn_frame = frame;
        source.output = match result {
            Ok(output) => Some(output),
            Err(error) => {
                source.free(&gl);
                self.status = Some(format!("error drawing: {error}"));
                None
            }
        };
        source.output
    }

    unsafe fn shade_with_state_saved(
        &mut self,
        name: u32,
        shape: Shape,
        size: (u32, u32),
        placements: &[Shown],
    ) -> Result<(glow::Texture, (u32, u32)), String> {
        let gl = self.gl.clone();
        let (_, draw_framebuffer) = match self.framebuffers {
            Some(framebuffers) => framebuffers,
            None => {
                let framebuffers = (gl.create_framebuffer()?, gl.create_framebuffer()?);
                self.framebuffers = Some(framebuffers);
                framebuffers
            }
        };
        let (reduction, areas) = screen_areas(size, self.native_size);
        if placements.is_empty() || placements.iter().any(|shown| shown.screen >= areas.len()) {
            return Err("the picture has no valid screen placement".to_string());
        }

        let settings = self.settings.clone();
        let frame = self.frame;
        let source = self.sources.entry(name).or_default();

        if source.presets_version != settings.presets_version
            || source.screens_wanted != areas.len()
        {
            source.free(&gl);
            source.presets_version = settings.presets_version;
            source.screens_wanted = areas.len();
            source.parameters_applied = 0;
            // 0 makes librashader take the shading language version from the context.
            let options = FilterChainOptions {
                glsl_version: 0,
                use_dsa: false,
                force_no_mipmaps: false,
                disable_cache: true,
            };
            let mut status = format!(
                "running {}",
                settings
                    .presets
                    .iter()
                    .map(|path| path.rsplit('/').next().unwrap_or(path))
                    .collect::<Vec<_>>()
                    .join(" + ")
            );
            // Each screen gets its own copy of the presets, because a preset keeps earlier frames of its input.
            'screens: for _ in &areas {
                let mut screen = Screen::default();
                for path in &settings.presets {
                    let chain = ShaderPreset::try_parse(path, ShaderFeatures::NONE)
                        .map_err(|error| error.to_string())
                        .and_then(|preset| {
                            FilterChain::load_from_preset(preset, gl.clone(), Some(&options))
                                .map_err(|error| error.to_string())
                        });
                    match chain {
                        Ok(chain) => screen.chains.push(chain),
                        Err(error) => {
                            source.screens.clear();
                            status = format!("error loading {path}: {error}");
                            break 'screens;
                        }
                    }
                }
                source.screens.push(screen);
            }
            self.status = Some(status);
        }
        if source.screens.is_empty() {
            return Err("no preset is loaded".to_string());
        }
        for (parameter, value) in
            &settings.parameters[source.parameters_applied.min(settings.parameters.len())..]
        {
            for chain in source.screens.iter().flat_map(|screen| &screen.chains) {
                chain.parameters().set_parameter_value(parameter, *value);
            }
        }
        source.parameters_applied = settings.parameters.len();

        gl.disable(glow::SCISSOR_TEST);
        if !self.embedded {
            gl.disable(glow::FRAMEBUFFER_SRGB);
        }
        gl.color_mask(true, true, true, true);
        // The program may be in the middle of drawing with blending or a depth test on, and a game picture's alpha
        // is often 0. The presets must draw plainly.
        for switch in [
            glow::BLEND,
            glow::DEPTH_TEST,
            glow::STENCIL_TEST,
            glow::CULL_FACE,
        ] {
            gl.disable(switch);
        }

        // The program samples the texture it is given with the coordinates it uses for the picture, so the result
        // must be arranged as the picture is. A plain picture that is shown whole and upright gets the presets'
        // output as it is. Anything else is put together in `composed`, which has the picture's shape and is the
        // picture enlarged so that the screen shown largest has one texel for each pixel it covers in the window.
        let whole = Area {
            x: 0,
            y: 0,
            width: size.0,
            height: size.1,
        };
        let compose = shape != Shape::Flat
            || placements.len() > 1
            || placements[0].region != whole
            || placements[0].placement.turn != Turn::UPRIGHT
            || placements[0].channels != CHANNELS_AS_STORED;
        // The size at which a screen is shown, along the picture's own columns and rows.
        let shown_size = |shown: &Shown| {
            let (width, height) = shown.placement.size;
            if shown.placement.turn.swaps() {
                (height, width)
            } else {
                (width, height)
            }
        };
        // The size of the presets' input: the shown texels, upright and at the system's own resolution.
        let input_size = |shown: &Shown| {
            let (width, height) = (
                (shown.region.width / reduction).max(1),
                (shown.region.height / reduction).max(1),
            );
            if shown.placement.turn.swaps() {
                (height, width)
            } else {
                (width, height)
            }
        };
        let composed_size = placements
            .iter()
            .max_by_key(|shown| shown.placement.size.0 as u64 * shown.placement.size.1 as u64)
            .map(|shown| {
                let enlarged = |picture: u32, shown: u32, region: u32| {
                    ((picture as u64 * shown as u64 + region as u64 / 2) / region.max(1) as u64)
                        .clamp(1, MAXIMUM_TEXTURE_SIZE) as u32
                };
                let (width, height) = shown_size(shown);
                (
                    enlarged(size.0, width, shown.region.width),
                    enlarged(size.1, height, shown.region.height),
                )
            })
            .unwrap_or(size);
        if source.made_for.0 != size || source.made_for.1 != placements {
            source.free_textures(&gl);
            for shown in placements {
                let screen = &mut source.screens[shown.screen];
                screen
                    .textures
                    .push(new_texture(&gl, input_size(shown), Shape::Flat)?);
                for _ in 0..screen.chains.len() {
                    screen
                        .textures
                        .push(new_texture(&gl, shown.placement.size, Shape::Flat)?);
                }
            }
            if compose {
                let composed = new_texture(&gl, composed_size, shape)?;
                // Black where no screen is, such as the gap between two screens.
                gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, Some(draw_framebuffer));
                shape.attach(&gl, glow::DRAW_FRAMEBUFFER, Some(composed));
                gl.clear_buffer_f32_slice(glow::COLOR, 0, &[0.0, 0.0, 0.0, 1.0]);
                source.composed = Some(composed);
            }
            source.made_for = (size, placements.to_vec());
        }

        if self.copier.is_none() {
            self.copier = Some(Copier::new(&gl)?);
        }
        let (Some(copier), Some(picture)) = (self.copier.as_mut(), texture_handle(name)) else {
            return Err("the picture has no texture".to_string());
        };
        let embedded = self.embedded;
        for shown in placements {
            let screen = &mut source.screens[shown.screen];
            let count = screen.chains.len();
            let (region, turn) = (shown.region, shown.placement.turn);
            // librashader takes row 0 of a texture as the top of the picture. So the shown part of each screen is
            // drawn upright into a texture of the hook's own first. That also reduces it, and it reads the
            // program's texture whatever format or sampling state the program gave it.
            let input = input_size(shown);
            gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, Some(draw_framebuffer));
            Shape::Flat.attach(&gl, glow::DRAW_FRAMEBUFFER, Some(screen.textures[0]));
            let rectangle = [
                region.x as f32 / size.0 as f32,
                region.y as f32 / size.1 as f32,
                region.width as f32 / size.0 as f32,
                region.height as f32 / size.1 as f32,
            ];
            copier.draw(
                &gl,
                embedded,
                Some((picture, shape, rectangle, reduction > 1)),
                colour_matrix(shown.channels, false),
                turn,
                [0, 0, input.0 as i32, input.1 as i32],
            )?;

            let output_size = Size::new(shown.placement.size.0, shown.placement.size.1);
            for (index, chain) in screen.chains.iter_mut().enumerate() {
                let input_image = GLImage {
                    handle: Some(screen.textures[index]),
                    format: glow::RGBA8,
                    size: if index == 0 {
                        Size::new(input.0, input.1)
                    } else {
                        output_size
                    },
                };
                let output_image = GLImage {
                    handle: Some(screen.textures[index + 1]),
                    format: glow::RGBA8,
                    size: output_size,
                };
                let viewport = Viewport {
                    x: 0.0,
                    y: 0.0,
                    mvp: None,
                    output: &output_image,
                    size: output_size,
                };
                chain
                    .frame(&input_image, &viewport, frame as usize, None)
                    .map_err(|error| error.to_string())?;
            }

            let Some(composed) = source.composed.filter(|_| compose) else {
                return Ok((screen.textures[count], shown.placement.size));
            };
            // The presets may have left any switch or framebuffer set.
            gl.disable(glow::SCISSOR_TEST);
            if !embedded {
                gl.disable(glow::FRAMEBUFFER_SRGB);
            }
            gl.color_mask(true, true, true, true);
            gl.disable(glow::BLEND);
            gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, Some(draw_framebuffer));
            shape.attach(&gl, glow::DRAW_FRAMEBUFFER, Some(composed));
            // The result goes where the shown part is in the picture, turned back as the picture is. A screen
            // that is shown smaller than the largest one is enlarged here and made smaller again by the program's
            // draw, which softens fine patterns on it.
            let place = region.scaled(size, composed_size);
            let exact = (place.width, place.height) == shown_size(shown);
            copier.draw(
                &gl,
                embedded,
                Some((
                    screen.textures[count],
                    Shape::Flat,
                    [0.0, 0.0, 1.0, 1.0],
                    !exact,
                )),
                colour_matrix(shown.channels, true),
                turn.inverse(),
                [
                    place.x as i32,
                    place.y as i32,
                    place.width as i32,
                    place.height as i32,
                ],
            )?;
        }
        source
            .composed
            .map(|composed| (composed, composed_size))
            .ok_or_else(|| "no screen was drawn".to_string())
    }

    /// Forgets texture `name`, which the program deleted, and frees what was made for it.
    unsafe fn forget(&mut self, name: u32) {
        self.shared().textures.remove(&name);
        self.attachments
            .retain(|_, attachment| *attachment != Attached::Texture(name));
        if let Some(mut source) = self.sources.remove(&name) {
            source.free(&self.gl);
            source.probe.free(&self.gl);
        }
    }
}

/// Makes a texture of `size` texels that a preset can draw into and read. With `Shape::Layered` it has one layer
/// and stands in for a layered texture of the program.
unsafe fn new_texture(
    gl: &glow::Context,
    size: (u32, u32),
    shape: Shape,
) -> Result<glow::Texture, String> {
    let texture = gl.create_texture()?;
    let target = shape.target();
    let (width, height) = (size.0.max(1) as i32, size.1.max(1) as i32);
    gl.bind_texture(target, Some(texture));
    if shape == Shape::Layered {
        gl.tex_storage_3d(target, 1, glow::RGBA8, width, height, 1);
    } else {
        gl.tex_storage_2d(target, 1, glow::RGBA8, width, height);
    }
    for (parameter, value) in [
        (glow::TEXTURE_MIN_FILTER, glow::LINEAR),
        (glow::TEXTURE_MAG_FILTER, glow::LINEAR),
        (glow::TEXTURE_WRAP_S, glow::CLAMP_TO_EDGE),
        (glow::TEXTURE_WRAP_T, glow::CLAMP_TO_EDGE),
    ] {
        gl.tex_parameter_i32(target, parameter, value as i32);
    }
    Ok(texture)
}

/// The OpenGL state of the program that drawing the presets changes. `restore` puts it back.
struct SavedState {
    draw_framebuffer: Option<glow::Framebuffer>,
    read_framebuffer: Option<glow::Framebuffer>,
    program: Option<glow::Program>,
    vertex_array: Option<glow::VertexArray>,
    array_buffer: Option<glow::Buffer>,
    uniform_buffer: Option<glow::Buffer>,
    /// For each numbered uniform buffer binding, the buffer and the start and size of its bound range. A preset
    /// binds its own buffer to the numbers its shaders name, and the program's next draw may read one of them.
    uniform_bindings: Vec<(Option<glow::Buffer>, i64, i64)>,
    clear_colour: [f32; 4],
    /// The settings for reading pixels from memory that loading a preset's images changes.
    unpack: [(u32, i32); 2],
    active_texture: u32,
    /// For each unit, the plain texture, the layered texture and the sampler that are bound to it.
    textures: Vec<(Option<glow::Texture>, Option<glow::Texture>, i32)>,
    viewport: [i32; 4],
    scissor: [i32; 4],
    color_mask: [bool; 4],
    switches: Vec<(u32, bool)>,
}

/// How many texture units are saved; a preset pass reads at most this many textures.
const SAVED_TEXTURE_UNITS: u32 = 16;
/// How many numbered uniform buffer bindings are saved. A preset's shaders number their buffer and their textures
/// together, so the buffer's number is below the number of texture units.
const SAVED_UNIFORM_BINDINGS: u32 = SAVED_TEXTURE_UNITS;

impl SavedState {
    /// `embedded` says that the context is OpenGL ES, which has no sRGB switch to save.
    unsafe fn save(gl: &glow::Context, embedded: bool) -> SavedState {
        let active_texture = gl.get_parameter_i32(glow::ACTIVE_TEXTURE) as u32;
        let mut textures = Vec::new();
        for unit in 0..SAVED_TEXTURE_UNITS {
            gl.active_texture(glow::TEXTURE0 + unit);
            textures.push((
                gl.get_parameter_texture(glow::TEXTURE_BINDING_2D),
                gl.get_parameter_texture(glow::TEXTURE_BINDING_2D_ARRAY),
                gl.get_parameter_i32(glow::SAMPLER_BINDING),
            ));
        }
        let mut viewport = [0; 4];
        gl.get_parameter_i32_slice(glow::VIEWPORT, &mut viewport);
        let mut scissor = [0; 4];
        gl.get_parameter_i32_slice(glow::SCISSOR_BOX, &mut scissor);
        let mut switches = vec![
            glow::SCISSOR_TEST,
            glow::BLEND,
            glow::DEPTH_TEST,
            glow::STENCIL_TEST,
            glow::CULL_FACE,
        ];
        if !embedded {
            switches.push(glow::FRAMEBUFFER_SRGB);
        }
        let numbered = gl
            .get_parameter_i32(glow::MAX_UNIFORM_BUFFER_BINDINGS)
            .max(0) as u32;
        let uniform_bindings = (0..numbered.min(SAVED_UNIFORM_BINDINGS))
            .map(|index| {
                let buffer = gl.get_parameter_indexed_i32(glow::UNIFORM_BUFFER_BINDING, index);
                (
                    std::num::NonZeroU32::new(buffer as u32).map(glow::NativeBuffer),
                    gl.get_parameter_indexed_i64(glow::UNIFORM_BUFFER_START, index),
                    gl.get_parameter_indexed_i64(glow::UNIFORM_BUFFER_SIZE, index),
                )
            })
            .collect();
        let mut clear_colour = [0.0; 4];
        gl.get_parameter_f32_slice(glow::COLOR_CLEAR_VALUE, &mut clear_colour);
        SavedState {
            draw_framebuffer: gl.get_parameter_framebuffer(glow::DRAW_FRAMEBUFFER_BINDING),
            read_framebuffer: gl.get_parameter_framebuffer(glow::READ_FRAMEBUFFER_BINDING),
            program: gl.get_parameter_program(glow::CURRENT_PROGRAM),
            vertex_array: gl.get_parameter_vertex_array(glow::VERTEX_ARRAY_BINDING),
            array_buffer: gl.get_parameter_buffer(glow::ARRAY_BUFFER_BINDING),
            uniform_buffer: gl.get_parameter_buffer(glow::UNIFORM_BUFFER_BINDING),
            uniform_bindings,
            clear_colour,
            unpack: [glow::UNPACK_ROW_LENGTH, glow::UNPACK_ALIGNMENT]
                .map(|setting| (setting, gl.get_parameter_i32(setting))),
            active_texture,
            textures,
            viewport,
            scissor,
            color_mask: gl.get_parameter_bool_array::<4>(glow::COLOR_WRITEMASK),
            switches: switches
                .iter()
                .map(|&switch| (switch, gl.is_enabled(switch)))
                .collect(),
        }
    }

    unsafe fn restore(&self, gl: &glow::Context) {
        for (unit, &(texture, layered, sampler)) in self.textures.iter().enumerate() {
            gl.active_texture(glow::TEXTURE0 + unit as u32);
            gl.bind_texture(glow::TEXTURE_2D, texture);
            gl.bind_texture(glow::TEXTURE_2D_ARRAY, layered);
            gl.bind_sampler(
                unit as u32,
                std::num::NonZeroU32::new(sampler as u32).map(glow::NativeSampler),
            );
        }
        gl.active_texture(self.active_texture);
        gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, self.draw_framebuffer);
        gl.bind_framebuffer(glow::READ_FRAMEBUFFER, self.read_framebuffer);
        gl.use_program(self.program);
        gl.bind_vertex_array(self.vertex_array);
        gl.bind_buffer(glow::ARRAY_BUFFER, self.array_buffer);
        for (index, &(buffer, start, size)) in self.uniform_bindings.iter().enumerate() {
            // A binding of a whole buffer reports no size.
            if size > 0 {
                let (start, size) = (start as i32, size as i32);
                gl.bind_buffer_range(glow::UNIFORM_BUFFER, index as u32, buffer, start, size);
            } else {
                gl.bind_buffer_base(glow::UNIFORM_BUFFER, index as u32, buffer);
            }
        }
        // Binding a numbered one also changes the unnumbered binding, so that comes last.
        gl.bind_buffer(glow::UNIFORM_BUFFER, self.uniform_buffer);
        let [red, green, blue, alpha] = self.clear_colour;
        gl.clear_color(red, green, blue, alpha);
        for (setting, value) in self.unpack {
            gl.pixel_store_i32(setting, value);
        }
        gl.viewport(
            self.viewport[0],
            self.viewport[1],
            self.viewport[2],
            self.viewport[3],
        );
        gl.color_mask(
            self.color_mask[0],
            self.color_mask[1],
            self.color_mask[2],
            self.color_mask[3],
        );
        gl.scissor(
            self.scissor[0],
            self.scissor[1],
            self.scissor[2],
            self.scissor[3],
        );
        for &(switch, enabled) in &self.switches {
            if enabled {
                gl.enable(switch)
            } else {
                gl.disable(switch)
            }
        }
    }
}

/// Called before every real swap: starts the next frame and takes over what the control socket asked for.
unsafe fn before_swap(binding: Binding, display: *mut c_void, drawable: usize) {
    with_renderer(|renderer| {
        // The status belongs to the frame being swapped, not the settings fetched by new_frame.
        let version = renderer.settings.version;
        renderer.shared().frame += 1;
        renderer.new_frame();
        if debug() && renderer.frame.is_multiple_of(120) {
            let calls = CALLS.lock().map(|mut calls| std::mem::take(&mut *calls));
            let shared = renderer.shared();
            let pictures: Vec<(u32, Shape)> = shared
                .textures
                .iter()
                .filter(|(_, record)| record.updated_frames >= GAME_PICTURE_FRAMES)
                .map(|(&name, record)| (name, record.shape))
                .collect();
            // Several short lines, because a test log may keep only the start of a line.
            let frame = renderer.frame;
            eprintln!(
                "gamer-opengl-shader: frame {frame} in thread {:?}, active {}, draw framebuffer {}, {} textures seen, shaded {:?}",
                std::thread::current().id(),
                renderer.active(),
                renderer.draw_framebuffer,
                shared.textures.len(),
                renderer.sources.keys().collect::<Vec<_>>()
            );
            eprintln!("gamer-opengl-shader: frame {frame}, changing textures {pictures:?}");
            eprintln!(
                "gamer-opengl-shader: frame {frame}, attachments {:?}",
                renderer.attachments
            );
            let stand_ins: Vec<String> = shared
                .stand_ins
                .iter()
                .map(|(image, stand_in)| {
                    let shaded = stand_in.shaded_frame.is_some();
                    format!(
                        "{image:?} with {} draws, shaded {shaded}",
                        stand_in.draws_before
                    )
                })
                .collect();
            eprintln!("gamer-opengl-shader: frame {frame}, copied into the window: {stand_ins:?}");
            eprintln!(
                "gamer-opengl-shader: frame {frame}, calls {:?}",
                calls.unwrap_or_default()
            );
        }
        renderer.window_size = binding.drawable_size(display, drawable);
        renderer.pass_status_on();
        let status = renderer.shared().status.take();
        if let (true, Some(status)) = (debug(), &status) {
            eprintln!("gamer-opengl-shader: status: {status}");
        }
        control::applied(version, status);
    });
}

/// Gives the real OpenGL function `$name` as a function of type `$kind`; see `real_address`.
macro_rules! real {
    ($name:literal, $kind:ty) => {{
        static ADDRESS: AtomicUsize = AtomicUsize::new(0);
        let mut address = ADDRESS.load(Ordering::Relaxed);
        if address == 0 {
            address = real_address($name, &OPENGL_LIBRARIES);
            ADDRESS.store(address, Ordering::Relaxed);
        }
        std::mem::transmute::<usize, Option<$kind>>(address)
    }};
}

/// Returns the OpenGL context that is current in this thread and the binding it was made with.
unsafe fn current_context() -> Option<(usize, Binding)> {
    static GLX: AtomicUsize = AtomicUsize::new(0);
    static EGL: AtomicUsize = AtomicUsize::new(0);
    for (cache, binding, name) in [
        (&GLX, Binding::Glx, c"glXGetCurrentContext"),
        (&EGL, Binding::Egl, c"eglGetCurrentContext"),
    ] {
        let mut address = cache.load(Ordering::Relaxed);
        if address == 0 {
            address = real_address(name, &[binding.library()]);
            cache.store(address, Ordering::Relaxed);
        }
        if address != 0 {
            let function: unsafe extern "C" fn() -> *mut c_void = std::mem::transmute(address);
            let context = function() as usize;
            if context != 0 {
                return Some((context, binding));
            }
        }
    }
    None
}

// Keep these entry points out of symbol lookup until the pair can be enabled together.
/*
// OUTLINED: glBegin
/// Starts a primitive of type `mode` and records its vertices only when the hook needs to measure a picture.
///
/// # Safety
/// The caller must satisfy the OpenGL requirements for glBegin.
#[no_mangle]
pub unsafe extern "C" fn glBegin(mode: c_uint) {
    // Use the current context's upload history for the default 2D texture because texture zero is not shared between contexts.

    // Pass through draws outside a compatibility context, draws into other framebuffers and draws that are not opaque textured window pictures.

    // Leave application display lists alone. If the picture needs measurement, reserve a temporary OpenGL display list to replay the original vertices without reading them back to the CPU.

    // If no recording is available, use only an existing valid measurement or pass through. Save any texture substitution for glEnd to restore.

    // Start the original primitive once. OpenGL forbids changing texture bindings between glBegin and glEnd.
}

// OUTLINED: glEnd
/// Finishes the primitive and restores the application texture before the next draw.
///
/// # Safety
/// The caller must satisfy the OpenGL requirements for glEnd.
#[no_mangle]
pub unsafe extern "C" fn glEnd() {
    // Finish the original primitive before inspecting OpenGL state. Return immediately for a draw the hook did not change.

    // End any temporary list and let the existing probe replay the draw into its own targets to locate each picture and its top row.

    // Execute a recorded draw exactly once on the window, using the original pixels if measurement or shading failed. Release the list and restore the original texture even when it was zero.
}
*/

/// Defines the replacement for one OpenGL draw function: the game picture's substitution around the real draw.
macro_rules! draw_function {
    ($function:ident, $name:literal, ($($argument:ident: $kind:ty),*)) => {
        /// # Safety
        /// Called by the program in place of the real function, with that function's arguments.
        #[no_mangle]
        pub unsafe extern "C" fn $function($($argument: $kind),*) {
            let Some(function) = real!($name, unsafe extern "C" fn($($kind),*)) else { return };
            note("draw");
            let substituted =
                with_renderer(|renderer| renderer.before_draw(&|| function($($argument),*))).unwrap_or_default();
            function($($argument),*);
            if !substituted.is_empty() {
                with_renderer(|renderer| renderer.after_draw(substituted));
            }
        }
    };
}

draw_function!(glDrawArrays, c"glDrawArrays", (mode: c_uint, first: c_int, count: c_int));
draw_function!(glDrawElements, c"glDrawElements", (mode: c_uint, count: c_int, kind: c_uint, indices: *const c_void));
draw_function!(glDrawElementsBaseVertex, c"glDrawElementsBaseVertex", (mode: c_uint, count: c_int, kind: c_uint, indices: *const c_void, base: c_int));
draw_function!(glDrawRangeElements, c"glDrawRangeElements", (mode: c_uint, start: c_uint, end: c_uint, count: c_int, kind: c_uint, indices: *const c_void));
draw_function!(
    glDrawRangeElementsBaseVertex,
    c"glDrawRangeElementsBaseVertex",
    (mode: c_uint, start: c_uint, end: c_uint, count: c_int, kind: c_uint, indices: *const c_void, base: c_int)
);
draw_function!(glDrawArraysInstanced, c"glDrawArraysInstanced", (mode: c_uint, first: c_int, count: c_int, instances: c_int));
draw_function!(
    glDrawElementsInstanced,
    c"glDrawElementsInstanced",
    (mode: c_uint, count: c_int, kind: c_uint, indices: *const c_void, instances: c_int)
);
draw_function!(
    glDrawArraysInstancedBaseInstance,
    c"glDrawArraysInstancedBaseInstance",
    (mode: c_uint, first: c_int, count: c_int, instances: c_int, base_instance: c_uint)
);
draw_function!(
    glDrawElementsInstancedBaseVertex,
    c"glDrawElementsInstancedBaseVertex",
    (mode: c_uint, count: c_int, kind: c_uint, indices: *const c_void, instances: c_int, base: c_int)
);
draw_function!(
    glDrawElementsInstancedBaseInstance,
    c"glDrawElementsInstancedBaseInstance",
    (mode: c_uint, count: c_int, kind: c_uint, indices: *const c_void, instances: c_int, base_instance: c_uint)
);
draw_function!(
    glDrawElementsInstancedBaseVertexBaseInstance,
    c"glDrawElementsInstancedBaseVertexBaseInstance",
    (mode: c_uint, count: c_int, kind: c_uint, indices: *const c_void, instances: c_int, base: c_int, base_instance: c_uint)
);
draw_function!(glMultiDrawArrays, c"glMultiDrawArrays", (mode: c_uint, first: *const c_int, count: *const c_int, draws: c_int));
draw_function!(
    glMultiDrawElements,
    c"glMultiDrawElements",
    (mode: c_uint, count: *const c_int, kind: c_uint, indices: *const *const c_void, draws: c_int)
);
draw_function!(
    glMultiDrawElementsBaseVertex,
    c"glMultiDrawElementsBaseVertex",
    (mode: c_uint, count: *const c_int, kind: c_uint, indices: *const *const c_void, draws: c_int, base: *const c_int)
);
draw_function!(glDrawArraysIndirect, c"glDrawArraysIndirect", (mode: c_uint, indirect: *const c_void));
draw_function!(glDrawElementsIndirect, c"glDrawElementsIndirect", (mode: c_uint, kind: c_uint, indirect: *const c_void));
draw_function!(
    glMultiDrawArraysIndirect,
    c"glMultiDrawArraysIndirect",
    (mode: c_uint, indirect: *const c_void, draws: c_int, stride: c_int)
);
draw_function!(
    glMultiDrawElementsIndirect,
    c"glMultiDrawElementsIndirect",
    (mode: c_uint, kind: c_uint, indirect: *const c_void, draws: c_int, stride: c_int)
);

const GL_TEXTURE_2D: c_uint = 0x0DE1;
const GL_READ_FRAMEBUFFER: c_uint = 0x8CA8;
const GL_DRAW_FRAMEBUFFER: c_uint = 0x8CA9;
const GL_COLOR_ATTACHMENT0: c_uint = 0x8CE0;

/// Notes that the program changed the pixels of the texture bound to `target` on the active unit, or only made
/// that texture when `changed` is false.
unsafe fn touched_bound(target: c_uint, changed: bool) {
    note("texture of the active unit");
    with_renderer(|renderer| {
        let binding = match target {
            glow::TEXTURE_2D => glow::TEXTURE_BINDING_2D,
            glow::TEXTURE_2D_ARRAY => glow::TEXTURE_BINDING_2D_ARRAY,
            glow::TEXTURE_3D => glow::TEXTURE_BINDING_3D,
            glow::TEXTURE_RECTANGLE => glow::TEXTURE_BINDING_RECTANGLE,
            glow::TEXTURE_2D_MULTISAMPLE => glow::TEXTURE_BINDING_2D_MULTISAMPLE,
            glow::TEXTURE_2D_MULTISAMPLE_ARRAY => glow::TEXTURE_BINDING_2D_MULTISAMPLE_ARRAY,
            _ => return,
        };
        let name = texture_name(renderer.gl.get_parameter_texture(binding));
        if name == 0 {
            note("texture of the active unit, none bound");
            static SHOWN: AtomicUsize = AtomicUsize::new(0);
            if debug() && SHOWN.fetch_add(1, Ordering::Relaxed) < 4 {
                eprintln!(
                    "gamer-opengl-shader: target {target:#x} filled with no texture bound, unit {:#x}, thread {:?}",
                    renderer.gl.get_parameter_i32(glow::ACTIVE_TEXTURE),
                    std::thread::current().id()
                );
            }
        }
        let shape = Shape::of_target(target);
        renderer.shaped(name, shape);
        if changed && shape != Shape::Other {
            renderer.updated(name);
        }
    });
}

/// Notes that the program changed the pixels of texture `name`, which it named in the call.
unsafe fn touched_named(name: c_uint) {
    note("texture by name");
    with_renderer(|renderer| renderer.updated(name));
}

/// Defines the replacement for an OpenGL function that returns nothing: the real call, then `$after`, which
/// may use the arguments.
macro_rules! traced_function {
    ($function:ident, $name:literal, ($($argument:ident: $kind:ty),*), $after:expr) => {
        /// # Safety
        /// Called by the program in place of the real function, with that function's arguments.
        #[no_mangle]
        #[allow(clippy::too_many_arguments)]
        pub unsafe extern "C" fn $function($($argument: $kind),*) {
            let Some(function) = real!($name, unsafe extern "C" fn($($kind),*)) else { return };
            function($($argument),*);
            $after
        }
    };
}

traced_function!(
    glTexImage3D,
    c"glTexImage3D",
    (target: c_uint, level: c_int, internal_format: c_int, width: c_int, height: c_int, depth: c_int, border: c_int, format: c_uint, kind: c_uint, pixels: *const c_void),
    if level == 0 {
        touched_bound(target, !pixels.is_null())
    }
);
traced_function!(
    glTexSubImage3D,
    c"glTexSubImage3D",
    (target: c_uint, level: c_int, x: c_int, y: c_int, layer: c_int, width: c_int, height: c_int, depth: c_int, format: c_uint, kind: c_uint, pixels: *const c_void),
    if level == 0 && layer == 0 {
        touched_bound(target, true)
    }
);
traced_function!(
    glTexStorage3D,
    c"glTexStorage3D",
    (target: c_uint, levels: c_int, internal_format: c_uint, width: c_int, height: c_int, depth: c_int),
    touched_bound(target, false)
);
traced_function!(
    glCopyTexSubImage2D,
    c"glCopyTexSubImage2D",
    (target: c_uint, level: c_int, x: c_int, y: c_int, source_x: c_int, source_y: c_int, width: c_int, height: c_int),
    if level == 0 {
        touched_bound(target, true)
    }
);
traced_function!(
    glTextureSubImage2D,
    c"glTextureSubImage2D",
    (texture: c_uint, level: c_int, x: c_int, y: c_int, width: c_int, height: c_int, format: c_uint, kind: c_uint, pixels: *const c_void),
    if level == 0 {
        touched_named(texture)
    }
);
traced_function!(
    glTextureSubImage3D,
    c"glTextureSubImage3D",
    (texture: c_uint, level: c_int, x: c_int, y: c_int, layer: c_int, width: c_int, height: c_int, depth: c_int, format: c_uint, kind: c_uint, pixels: *const c_void),
    if level == 0 && layer == 0 {
        touched_named(texture)
    }
);
traced_function!(
    glCopyTextureSubImage2D,
    c"glCopyTextureSubImage2D",
    (texture: c_uint, level: c_int, x: c_int, y: c_int, source_x: c_int, source_y: c_int, width: c_int, height: c_int),
    if level == 0 {
        touched_named(texture)
    }
);
traced_function!(
    glCopyImageSubData,
    c"glCopyImageSubData",
    (source: c_uint, source_target: c_uint, source_level: c_int, source_x: c_int, source_y: c_int, source_z: c_int, texture: c_uint, target: c_uint, level: c_int, x: c_int, y: c_int, layer: c_int, width: c_int, height: c_int, depth: c_int),
    if level == 0 && layer == 0 && Shape::of_target(target) != Shape::Other {
        note("glCopyImageSubData");
        with_renderer(|renderer| {
            renderer.shaped(texture, Shape::of_target(target));
            renderer.updated(texture);
        });
    }
);
traced_function!(
    glCreateTextures,
    c"glCreateTextures",
    (target: c_uint, count: c_int, names: *mut c_uint),
    if count > 0 && !names.is_null() {
        let names = std::slice::from_raw_parts(names, count as usize).to_vec();
        with_renderer(|renderer| {
            for name in names {
                renderer.shaped(name, Shape::of_target(target));
            }
        });
    }
);
// A multisampled texture is made with these. The hook must know it as one before the program attaches it to a
// framebuffer, because a copy from that framebuffer is not a copy from a texture that the presets can read.
traced_function!(
    glTexStorage2DMultisample,
    c"glTexStorage2DMultisample",
    (target: c_uint, samples: c_int, internal_format: c_uint, width: c_int, height: c_int, fixed: u8),
    touched_bound(target, false)
);
traced_function!(
    glTexImage2DMultisample,
    c"glTexImage2DMultisample",
    (target: c_uint, samples: c_int, internal_format: c_uint, width: c_int, height: c_int, fixed: u8),
    touched_bound(target, false)
);
traced_function!(
    glTexStorage3DMultisample,
    c"glTexStorage3DMultisample",
    (target: c_uint, samples: c_int, internal_format: c_uint, width: c_int, height: c_int, depth: c_int, fixed: u8),
    touched_bound(target, false)
);

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn glTexImage2D(
    target: c_uint,
    level: c_int,
    internal_format: c_int,
    width: c_int,
    height: c_int,
    border: c_int,
    format: c_uint,
    kind: c_uint,
    pixels: *const c_void,
) {
    let Some(function) = real!(
        c"glTexImage2D",
        unsafe extern "C" fn(
            c_uint,
            c_int,
            c_int,
            c_int,
            c_int,
            c_int,
            c_uint,
            c_uint,
            *const c_void,
        )
    ) else {
        return;
    };
    function(
        target,
        level,
        internal_format,
        width,
        height,
        border,
        format,
        kind,
        pixels,
    );
    if target == GL_TEXTURE_2D && level == 0 {
        touched_bound(target, !pixels.is_null());
    }
}

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn glTexSubImage2D(
    target: c_uint,
    level: c_int,
    x: c_int,
    y: c_int,
    width: c_int,
    height: c_int,
    format: c_uint,
    kind: c_uint,
    pixels: *const c_void,
) {
    let Some(function) = real!(
        c"glTexSubImage2D",
        unsafe extern "C" fn(
            c_uint,
            c_int,
            c_int,
            c_int,
            c_int,
            c_int,
            c_uint,
            c_uint,
            *const c_void,
        )
    ) else {
        return;
    };
    function(target, level, x, y, width, height, format, kind, pixels);
    if target == GL_TEXTURE_2D && level == 0 {
        touched_bound(target, true);
    }
}

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glBindFramebuffer(target: c_uint, framebuffer: c_uint) {
    let Some(function) = real!(c"glBindFramebuffer", unsafe extern "C" fn(c_uint, c_uint)) else {
        return;
    };
    function(target, framebuffer);
    with_renderer(|renderer| {
        if target != GL_READ_FRAMEBUFFER {
            renderer.draw_framebuffer = framebuffer;
        }
        if target != GL_DRAW_FRAMEBUFFER {
            renderer.read_framebuffer = framebuffer;
        }
    });
}

/// Notes that `image` became colour attachment 0 of the framebuffer bound to `target`.
unsafe fn attached(target: c_uint, attachment: c_uint, image: Attached) {
    if attachment != GL_COLOR_ATTACHMENT0 {
        return;
    }
    with_renderer(|renderer| {
        let framebuffer = if target == GL_READ_FRAMEBUFFER {
            renderer.read_framebuffer
        } else {
            renderer.draw_framebuffer
        };
        renderer.attach(framebuffer, image);
    });
}

/// Notes that `image` became colour attachment 0 of `framebuffer`, which the program named in the call.
unsafe fn attached_to(framebuffer: c_uint, attachment: c_uint, image: Attached) {
    if attachment == GL_COLOR_ATTACHMENT0 {
        with_renderer(|renderer| renderer.attach(framebuffer, image));
    }
}

traced_function!(
    glFramebufferRenderbuffer,
    c"glFramebufferRenderbuffer",
    (target: c_uint, attachment: c_uint, kind: c_uint, renderbuffer: c_uint),
    attached(target, attachment, Attached::Renderbuffer(renderbuffer))
);
traced_function!(
    glNamedFramebufferRenderbuffer,
    c"glNamedFramebufferRenderbuffer",
    (framebuffer: c_uint, attachment: c_uint, kind: c_uint, renderbuffer: c_uint),
    attached_to(framebuffer, attachment, Attached::Renderbuffer(renderbuffer))
);

// Layer 0 of a layered texture is where the hook reads its picture, so another layer is no attachment to it.
traced_function!(
    glFramebufferTextureLayer,
    c"glFramebufferTextureLayer",
    (target: c_uint, attachment: c_uint, texture: c_uint, level: c_int, layer: c_int),
    attached(target, attachment, Attached::Texture(if layer == 0 { texture } else { 0 }))
);
traced_function!(
    glNamedFramebufferTexture,
    c"glNamedFramebufferTexture",
    (framebuffer: c_uint, attachment: c_uint, texture: c_uint, level: c_int),
    attached_to(framebuffer, attachment, Attached::Texture(texture))
);
traced_function!(
    glNamedFramebufferTextureLayer,
    c"glNamedFramebufferTextureLayer",
    (framebuffer: c_uint, attachment: c_uint, texture: c_uint, level: c_int, layer: c_int),
    attached_to(framebuffer, attachment, Attached::Texture(if layer == 0 { texture } else { 0 }))
);

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glFramebufferTexture2D(
    target: c_uint,
    attachment: c_uint,
    texture_target: c_uint,
    texture: c_uint,
    level: c_int,
) {
    let Some(function) = real!(
        c"glFramebufferTexture2D",
        unsafe extern "C" fn(c_uint, c_uint, c_uint, c_uint, c_int)
    ) else {
        return;
    };
    function(target, attachment, texture_target, texture, level);
    attached(
        target,
        attachment,
        Attached::Texture(if texture_target == GL_TEXTURE_2D {
            texture
        } else {
            0
        }),
    );
}

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glFramebufferTexture(
    target: c_uint,
    attachment: c_uint,
    texture: c_uint,
    level: c_int,
) {
    let Some(function) = real!(
        c"glFramebufferTexture",
        unsafe extern "C" fn(c_uint, c_uint, c_uint, c_int)
    ) else {
        return;
    };
    function(target, attachment, texture, level);
    attached(target, attachment, Attached::Texture(texture));
}

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glDeleteTextures(count: c_int, names: *const c_uint) {
    let Some(function) = real!(
        c"glDeleteTextures",
        unsafe extern "C" fn(c_int, *const c_uint)
    ) else {
        return;
    };
    if count > 0 && !names.is_null() {
        let names = std::slice::from_raw_parts(names, count as usize).to_vec();
        with_renderer(|renderer| {
            for name in names {
                renderer.forget(name);
            }
        });
    }
    function(count, names);
}

/// The eight corner arguments of a copy between framebuffers: the source rectangle, then the destination.
type BlitCorners = [c_int; 8];

/// Prepares a copy from framebuffer `read_framebuffer` into framebuffer `draw_framebuffer`. For a copy of a game
/// picture into the window, returns the hook's framebuffer that holds the presets' output and the corners to copy
/// with; the hook's framebuffer is then bound for reading.
unsafe fn shaded_blit(
    read_framebuffer: c_uint,
    draw_framebuffer: c_uint,
    corners: BlitCorners,
) -> Option<(c_uint, BlitCorners)> {
    note("copy between framebuffers");
    let [source_x0, source_y0, source_x1, source_y1, x0, y0, x1, y1] = corners;
    let target = Area {
        x: x0.min(x1).max(0) as u32,
        y: y0.min(y1).max(0) as u32,
        width: (x1 - x0).unsigned_abs().max(1),
        height: (y1 - y0).unsigned_abs().max(1),
    };
    with_renderer(|renderer| {
        let bottom_first = (source_y1 > source_y0) == (y1 > y0);
        let source = Area {
            x: source_x0.min(source_x1).max(0) as u32,
            y: source_y0.min(source_y1).max(0) as u32,
            width: (source_x1 - source_x0).unsigned_abs().max(1),
            height: (source_y1 - source_y0).unsigned_abs().max(1),
        };
        let (output, shape, size, output_size) = renderer.before_blit(
            read_framebuffer,
            draw_framebuffer,
            source,
            target,
            bottom_first,
        )?;
        let framebuffer = renderer.framebuffers?.0;
        let gl = &renderer.gl;
        gl.bind_framebuffer(glow::READ_FRAMEBUFFER, Some(framebuffer));
        shape.attach(gl, glow::READ_FRAMEBUFFER, Some(output));
        // The copy's source rectangle is in the picture's texels; the output is larger by this much.
        let scale = |value: c_int, from: u32, to: u32| {
            (value as i64 * to as i64 / from.max(1) as i64) as c_int
        };
        Some((
            framebuffer.0.get(),
            [
                scale(source_x0, size.0, output_size.0),
                scale(source_y0, size.1, output_size.1),
                scale(source_x1, size.0, output_size.0),
                scale(source_y1, size.1, output_size.1),
                x0,
                y0,
                x1,
                y1,
            ],
        ))
    })
    .flatten()
}

/// Binds for reading the framebuffer that the program had bound for reading, after `shaded_blit` bound the hook's.
unsafe fn restore_read_framebuffer() {
    let framebuffer = with_renderer(|renderer| renderer.read_framebuffer);
    if let (Some(framebuffer), Some(bind)) = (
        framebuffer,
        real!(c"glBindFramebuffer", unsafe extern "C" fn(c_uint, c_uint)),
    ) {
        bind(GL_READ_FRAMEBUFFER, framebuffer);
    }
}

/// Replaces the copy between framebuffers. A copy of a game picture into the window reads the presets' output.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn glBlitFramebuffer(
    source_x0: c_int,
    source_y0: c_int,
    source_x1: c_int,
    source_y1: c_int,
    x0: c_int,
    y0: c_int,
    x1: c_int,
    y1: c_int,
    mask: c_uint,
    filter: c_uint,
) {
    type Blit = unsafe extern "C" fn(
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_uint,
        c_uint,
    );
    let Some(function) = real!(c"glBlitFramebuffer", Blit) else {
        return;
    };
    let corners = [source_x0, source_y0, source_x1, source_y1, x0, y0, x1, y1];
    let bound = with_renderer(|renderer| (renderer.read_framebuffer, renderer.draw_framebuffer));
    let shaded = bound.and_then(|(read, draw)| shaded_blit(read, draw, corners));
    let [a, b, c, d, e, f, g, h] = shaded.map_or(corners, |(_, corners)| corners);
    function(a, b, c, d, e, f, g, h, mask, filter);
    if shaded.is_some() {
        restore_read_framebuffer();
    }
}

/// Replaces the copy between framebuffers that names both of them.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
#[allow(clippy::too_many_arguments)]
pub unsafe extern "C" fn glBlitNamedFramebuffer(
    read_framebuffer: c_uint,
    draw_framebuffer: c_uint,
    source_x0: c_int,
    source_y0: c_int,
    source_x1: c_int,
    source_y1: c_int,
    x0: c_int,
    y0: c_int,
    x1: c_int,
    y1: c_int,
    mask: c_uint,
    filter: c_uint,
) {
    type Blit = unsafe extern "C" fn(
        c_uint,
        c_uint,
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_int,
        c_uint,
        c_uint,
    );
    let Some(function) = real!(c"glBlitNamedFramebuffer", Blit) else {
        return;
    };
    let corners = [source_x0, source_y0, source_x1, source_y1, x0, y0, x1, y1];
    let shaded = shaded_blit(read_framebuffer, draw_framebuffer, corners);
    let (read, [a, b, c, d, e, f, g, h]) = shaded.unwrap_or((read_framebuffer, corners));
    function(read, draw_framebuffer, a, b, c, d, e, f, g, h, mask, filter);
    if shaded.is_some() {
        restore_read_framebuffer();
    }
}

/// Replaces `glXSwapBuffers` for a program that links to the OpenGL library.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glXSwapBuffers(display: *mut c_void, drawable: c_ulong) {
    let Some(function) = real!(
        c"glXSwapBuffers",
        unsafe extern "C" fn(*mut c_void, c_ulong)
    ) else {
        return;
    };
    before_swap(Binding::Glx, display, drawable as usize);
    function(display, drawable)
}

/// Replaces `eglSwapBuffers` for a program that links to the EGL library.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn eglSwapBuffers(display: *mut c_void, surface: *mut c_void) -> c_uint {
    static ADDRESS: AtomicUsize = AtomicUsize::new(0);
    let mut address = ADDRESS.load(Ordering::Relaxed);
    if address == 0 {
        address = real_address(c"eglSwapBuffers", &[Binding::Egl.library()]);
        if address == 0 {
            return 0;
        }
        ADDRESS.store(address, Ordering::Relaxed);
    }
    before_swap(Binding::Egl, display, surface as usize);
    std::mem::transmute::<usize, unsafe extern "C" fn(*mut c_void, *mut c_void) -> c_uint>(address)(
        display, surface,
    )
}

/// Finds the real function `name` that makes a context, which the window system library may only give out through
/// its lookup function.
unsafe fn real_context_function(binding: Binding, name: &CStr) -> *const c_void {
    let symbol = real_function(binding, name);
    if symbol.is_null() {
        binding.function_address(&name.to_string_lossy())
    } else {
        symbol
    }
}

/// Defines the replacement for a function that makes a context: the real call, then a note of which context the
/// new one shares its textures with.
macro_rules! context_function {
    ($function:ident, $name:literal, $binding:expr, ($($argument:ident: $kind:ty),*), $share:ident) => {
        /// # Safety
        /// Called by the program in place of the real function, with that function's arguments.
        #[no_mangle]
        pub unsafe extern "C" fn $function($($argument: $kind),*) -> *mut c_void {
            let symbol = real_context_function($binding, $name);
            if symbol.is_null() {
                return std::ptr::null_mut();
            }
            let function: unsafe extern "C" fn($($kind),*) -> *mut c_void = std::mem::transmute(symbol);
            let context = function($($argument),*);
            ContextGroups::created(context as usize, $share as usize);
            context
        }
    };
}

context_function!(
    eglCreateContext,
    c"eglCreateContext",
    Binding::Egl,
    (display: *mut c_void, config: *mut c_void, share: *mut c_void, attributes: *const c_int),
    share
);
context_function!(
    glXCreateContext,
    c"glXCreateContext",
    Binding::Glx,
    (display: *mut c_void, visual: *mut c_void, share: *mut c_void, direct: c_int),
    share
);
context_function!(
    glXCreateNewContext,
    c"glXCreateNewContext",
    Binding::Glx,
    (display: *mut c_void, config: *mut c_void, render_type: c_int, share: *mut c_void, direct: c_int),
    share
);
context_function!(
    glXCreateContextAttribsARB,
    c"glXCreateContextAttribsARB",
    Binding::Glx,
    (display: *mut c_void, config: *mut c_void, share: *mut c_void, direct: c_int, attributes: *const c_int),
    share
);

/// Returns this library's function for the name of a function that it replaces, and `original` for any other name.
/// The lookup functions are in the list because a program may ask one lookup function for another (melonDS does).
fn replacement(name: &CStr, original: GenericFunction) -> GenericFunction {
    if original.is_null() {
        return original;
    }
    let replaced = replacement_for(name, original);
    // `original` is what the program would have called, so it is what this library must call. A lookup in the
    // whole program may find this library's own function, which is no real one; then nothing is replaced.
    let own = replaced == original && replacement_for(name, std::ptr::null()) == original;
    let opengl = [&b"gl"[..], b"egl"]
        .iter()
        .any(|start| name.to_bytes().starts_with(start));
    if opengl && !own {
        if let Ok(mut addresses) = LOOKED_UP.lock() {
            addresses.insert(name.to_bytes().to_vec(), original as usize);
        }
    }
    replaced
}

fn replacement_for(name: &CStr, original: GenericFunction) -> GenericFunction {
    match name.to_bytes() {
        b"glXSwapBuffers" => glXSwapBuffers as GenericFunction,
        b"eglSwapBuffers" => eglSwapBuffers as GenericFunction,
        b"glXGetProcAddress" => glXGetProcAddress as GenericFunction,
        b"glXGetProcAddressARB" => glXGetProcAddressARB as GenericFunction,
        b"eglGetProcAddress" => eglGetProcAddress as GenericFunction,
        b"glDrawArrays" => glDrawArrays as GenericFunction,
        b"glDrawElements" => glDrawElements as GenericFunction,
        b"glDrawElementsBaseVertex" => glDrawElementsBaseVertex as GenericFunction,
        b"glDrawRangeElements" => glDrawRangeElements as GenericFunction,
        b"glDrawRangeElementsBaseVertex" => glDrawRangeElementsBaseVertex as GenericFunction,
        b"glDrawArraysInstanced" => glDrawArraysInstanced as GenericFunction,
        b"glDrawElementsInstanced" => glDrawElementsInstanced as GenericFunction,
        b"glDrawArraysInstancedBaseInstance" => {
            glDrawArraysInstancedBaseInstance as GenericFunction
        }
        b"glDrawElementsInstancedBaseVertex" => {
            glDrawElementsInstancedBaseVertex as GenericFunction
        }
        b"glDrawElementsInstancedBaseInstance" => {
            glDrawElementsInstancedBaseInstance as GenericFunction
        }
        b"glDrawElementsInstancedBaseVertexBaseInstance" => {
            glDrawElementsInstancedBaseVertexBaseInstance as GenericFunction
        }
        b"glMultiDrawArrays" => glMultiDrawArrays as GenericFunction,
        b"glMultiDrawElements" => glMultiDrawElements as GenericFunction,
        b"glMultiDrawElementsBaseVertex" => glMultiDrawElementsBaseVertex as GenericFunction,
        b"glDrawArraysIndirect" => glDrawArraysIndirect as GenericFunction,
        b"glDrawElementsIndirect" => glDrawElementsIndirect as GenericFunction,
        b"glMultiDrawArraysIndirect" => glMultiDrawArraysIndirect as GenericFunction,
        b"glMultiDrawElementsIndirect" => glMultiDrawElementsIndirect as GenericFunction,
        b"glTexImage2D" => glTexImage2D as GenericFunction,
        b"glTexSubImage2D" => glTexSubImage2D as GenericFunction,
        b"glTexImage3D" => glTexImage3D as GenericFunction,
        b"glTexSubImage3D" => glTexSubImage3D as GenericFunction,
        b"glTexStorage3D" => glTexStorage3D as GenericFunction,
        b"glTexStorage2DMultisample" => glTexStorage2DMultisample as GenericFunction,
        b"glTexImage2DMultisample" => glTexImage2DMultisample as GenericFunction,
        b"glTexStorage3DMultisample" => glTexStorage3DMultisample as GenericFunction,
        b"glCopyTexSubImage2D" => glCopyTexSubImage2D as GenericFunction,
        b"glTextureSubImage2D" => glTextureSubImage2D as GenericFunction,
        b"glTextureSubImage3D" => glTextureSubImage3D as GenericFunction,
        b"glCopyTextureSubImage2D" => glCopyTextureSubImage2D as GenericFunction,
        b"glCopyImageSubData" => glCopyImageSubData as GenericFunction,
        b"glCreateTextures" => glCreateTextures as GenericFunction,
        b"glBindFramebuffer" => glBindFramebuffer as GenericFunction,
        b"glFramebufferRenderbuffer" => glFramebufferRenderbuffer as GenericFunction,
        b"glNamedFramebufferRenderbuffer" => glNamedFramebufferRenderbuffer as GenericFunction,
        b"glFramebufferTexture2D" => glFramebufferTexture2D as GenericFunction,
        b"glFramebufferTexture" => glFramebufferTexture as GenericFunction,
        b"glFramebufferTextureLayer" => glFramebufferTextureLayer as GenericFunction,
        b"glNamedFramebufferTexture" => glNamedFramebufferTexture as GenericFunction,
        b"glNamedFramebufferTextureLayer" => glNamedFramebufferTextureLayer as GenericFunction,
        b"glDeleteTextures" => glDeleteTextures as GenericFunction,
        b"glBlitFramebuffer" => glBlitFramebuffer as GenericFunction,
        b"glBlitNamedFramebuffer" => glBlitNamedFramebuffer as GenericFunction,
        b"eglCreateContext" => eglCreateContext as GenericFunction,
        b"glXCreateContext" => glXCreateContext as GenericFunction,
        b"glXCreateNewContext" => glXCreateNewContext as GenericFunction,
        b"glXCreateContextAttribsARB" => glXCreateContextAttribsARB as GenericFunction,
        _ => original,
    }
}

/// Finds the real function `name` of `binding`'s library; see `real_address`.
unsafe fn real_function(binding: Binding, name: &CStr) -> *mut c_void {
    real_address(name, &[binding.library()]) as *mut c_void
}

/// Calls the real function named `lookup_name`, which looks up an OpenGL function by name, and replaces a swap function in its answer.
unsafe fn looked_up(binding: Binding, lookup_name: &CStr, name: *const c_char) -> GenericFunction {
    let lookup = real_function(binding, lookup_name);
    if lookup.is_null() || name.is_null() {
        return std::ptr::null();
    }
    let lookup: unsafe extern "C" fn(*const c_char) -> GenericFunction =
        std::mem::transmute(lookup);
    replacement(CStr::from_ptr(name), lookup(name))
}

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glXGetProcAddress(name: *const c_char) -> GenericFunction {
    looked_up(Binding::Glx, c"glXGetProcAddress", name)
}

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glXGetProcAddressARB(name: *const c_char) -> GenericFunction {
    looked_up(Binding::Glx, c"glXGetProcAddressARB", name)
}

/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn eglGetProcAddress(name: *const c_char) -> GenericFunction {
    looked_up(Binding::Egl, c"eglGetProcAddress", name)
}

/// Replaces `dlsym`, because a program that loads OpenGL with `dlopen` (melonDS does) asks `dlsym` for the
/// swap function and so never reaches the functions above.
///
/// A request with `RTLD_NEXT` is answered by the real `dlsym` relative to the library that called it. So
/// such a request is passed on with a jump, which leaves the program's return address in place; a call
/// from here would make this library the caller, and a library that looks up its own name would get itself.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[cfg(target_arch = "aarch64")]
#[unsafe(naked)]
#[no_mangle]
pub unsafe extern "C" fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void {
    core::arch::naked_asm!(
        "cmn x0, #1",
        "b.ne {replace}",
        "stp x29, x30, [sp, #-32]!",
        "stp x0, x1, [sp, #16]",
        "bl {address}",
        "mov x16, x0",
        "ldp x0, x1, [sp, #16]",
        "ldp x29, x30, [sp], #32",
        "cbz x16, 2f",
        "br x16",
        "2:",
        "mov x0, #0",
        "ret",
        replace = sym dlsym_with_replacements,
        address = sym real_dlsym_address,
    )
}

/// The same as above for x86-64.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[cfg(target_arch = "x86_64")]
#[unsafe(naked)]
#[no_mangle]
pub unsafe extern "C" fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void {
    core::arch::naked_asm!(
        "cmp rdi, -1",
        "jne {replace}",
        "push rdi",
        "push rsi",
        "sub rsp, 8",
        "call {address}",
        "add rsp, 8",
        "pop rsi",
        "pop rdi",
        "test rax, rax",
        "jz 2f",
        "jmp rax",
        "2:",
        "ret",
        replace = sym dlsym_with_replacements,
        address = sym real_dlsym_address,
    )
}

/// Answers a `dlsym` request whose `handle` is not `RTLD_NEXT`: the real answer, or this library's
/// replacement when `name` is a function that this library replaces.
unsafe extern "C" fn dlsym_with_replacements(
    handle: *mut c_void,
    name: *const c_char,
) -> *mut c_void {
    if name.is_null() {
        return std::ptr::null_mut();
    }
    let name = CStr::from_ptr(name);
    let symbol = real_dlsym(handle, name);
    replacement(name, symbol) as *mut c_void
}
