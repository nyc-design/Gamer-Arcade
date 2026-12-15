//! Draws the session's RetroArch shader presets in a program that presents its picture with OpenGL.
//!
//! The library is loaded with `LD_PRELOAD`. It replaces `glXSwapBuffers` and `eglSwapBuffers`: before
//! each real swap it copies the window's back buffer into a texture, runs the presets over that
//! texture with librashader, and copies the result back. The picture is changed in the frame that
//! the program was about to show, so no frame of delay is added.
//!
//! It answers the same requests as vkSlang on a socket in `$XDG_RUNTIME_DIR/vkslang/`, so the
//! `apply` procedure changes the appearance of an OpenGL program and a Vulkan program the same way.
//! See docs/opengl-shader.md.

use std::cell::RefCell;
use std::collections::HashMap;
use std::ffi::{c_char, c_int, c_uint, c_ulong, c_void, CStr, CString};
use std::io::{BufRead, BufReader, Write};
use std::os::unix::net::UnixListener;
use std::panic::{catch_unwind, AssertUnwindSafe};
use std::path::PathBuf;
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex, Once};
use std::time::{Duration, Instant};

use glow::HasContext;
use librashader::presets::{ShaderFeatures, ShaderPreset};
use librashader::runtime::gl::{FilterChain, FilterChainOptions, GLImage};
use librashader::runtime::{FilterChainParameters, Size, Viewport};

type GenericFunction = *const c_void;
type GlxSwapBuffers = unsafe extern "C" fn(*mut c_void, c_ulong);
type EglSwapBuffers = unsafe extern "C" fn(*mut c_void, *mut c_void) -> c_uint;

static REAL_GLX_SWAP_BUFFERS: AtomicUsize = AtomicUsize::new(0);
static REAL_EGL_SWAP_BUFFERS: AtomicUsize = AtomicUsize::new(0);

/// What the control socket asks for, and what the drawing thread last did about it.
struct Wanted {
    presets: Vec<String>,
    parameters: Vec<(String, f32)>,
    enabled: bool,
    /// Raised by every change to `presets`; a `Renderer` reloads its presets when its copy differs.
    presets_version: u64,
    /// Raised by every change at all; `applied_version` follows it once a frame has been drawn with the change.
    version: u64,
    applied_version: u64,
    status: String,
}

static WANTED: Mutex<Wanted> = Mutex::new(Wanted {
    presets: Vec::new(),
    parameters: Vec::new(),
    enabled: true,
    presets_version: 0,
    version: 0,
    applied_version: 0,
    status: String::new(),
});

fn wanted() -> std::sync::MutexGuard<'static, Wanted> {
    WANTED
        .lock()
        .unwrap_or_else(|poisoned| poisoned.into_inner())
}

/// Calls the C library's own `dlsym`. This library defines `dlsym`, so the original is found by its symbol version.
unsafe fn real_dlsym(handle: *mut c_void, name: &CStr) -> *mut c_void {
    static ORIGINAL: AtomicUsize = AtomicUsize::new(0);
    let mut original = ORIGINAL.load(Ordering::Relaxed);
    if original == 0 {
        for version in [c"GLIBC_2.34", c"GLIBC_2.17", c"GLIBC_2.2.5"] {
            original = libc::dlvsym(libc::RTLD_NEXT, c"dlsym".as_ptr(), version.as_ptr()) as usize;
            if original != 0 {
                break;
            }
        }
        if original == 0 {
            return std::ptr::null_mut();
        }
        ORIGINAL.store(original, Ordering::Relaxed);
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

    /// Returns the OpenGL context that is current in this thread, as a number, or 0 when there is none.
    unsafe fn current_context(self) -> usize {
        let name = if self == Binding::Glx {
            c"glXGetCurrentContext"
        } else {
            c"eglGetCurrentContext"
        };
        let symbol = library_symbol(self.library(), name);
        if symbol.is_null() {
            return 0;
        }
        let function: unsafe extern "C" fn() -> *mut c_void = std::mem::transmute(symbol);
        function() as usize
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
        let lookup = library_symbol(self.library(), lookup_name);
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
                let symbol = library_symbol(self.library(), c"glXQueryDrawable");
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
                let symbol = library_symbol(self.library(), c"eglQuerySurface");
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

/// The OpenGL objects that draw the presets in one OpenGL context.
struct Renderer {
    gl: Arc<glow::Context>,
    /// False when the context is one that librashader cannot draw in (OpenGL before 3.3, OpenGL ES before 3.0).
    usable: bool,
    /// True for an OpenGL ES context, which has no switch for sRGB conversion.
    embedded: bool,
    /// The size of the game's own picture from `VKSLANG_SOURCE_RES`, such as 240x160. The presets then get the
    /// window's picture reduced to this size, as they would inside the emulator, and draw at the window's size.
    source_size: Option<(u32, u32)>,
    chains: Vec<FilterChain>,
    presets_version: u64,
    parameters_applied: usize,
    /// `textures[0]` holds the program's picture; `textures[n]` holds the output of preset n.
    textures: Vec<glow::Texture>,
    framebuffer: Option<glow::Framebuffer>,
    size: (u32, u32),
    frame_count: usize,
}

thread_local! {
    /// One `Renderer` for each OpenGL context that this thread has swapped with.
    static RENDERERS: RefCell<HashMap<usize, Renderer>> = RefCell::new(HashMap::new());
}

impl Renderer {
    unsafe fn new(binding: Binding) -> Renderer {
        let gl = Arc::new(glow::Context::from_loader_function(|name| {
            binding.function_address(name)
        }));
        let version = gl.version().clone();
        let needed = if version.is_embedded { (3, 0) } else { (3, 3) };
        let usable = (version.major, version.minor) >= needed;
        let source_size = std::env::var("VKSLANG_SOURCE_RES").ok().and_then(|text| {
            let (width, height) = text.split_once('x')?;
            Some((width.trim().parse().ok()?, height.trim().parse().ok()?))
                .filter(|&(width, height)| width > 0 && height > 0)
        });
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
            source_size,
            chains: Vec::new(),
            presets_version: 0,
            parameters_applied: 0,
            textures: Vec::new(),
            framebuffer: None,
            size: (0, 0),
            frame_count: 0,
        }
    }

    /// Loads `presets` in place of the loaded ones. Returns the status line that the control socket reports.
    unsafe fn load_presets(&mut self, presets: &[String]) -> String {
        self.chains.clear();
        self.parameters_applied = 0;
        let options = FilterChainOptions {
            // 0 makes librashader take the shading language version from the context.
            glsl_version: 0,
            use_dsa: false,
            force_no_mipmaps: false,
            disable_cache: true,
        };
        for path in presets {
            let chain = ShaderPreset::try_parse(path, ShaderFeatures::NONE)
                .map_err(|error| error.to_string())
                .and_then(|preset| {
                    FilterChain::load_from_preset(preset, self.gl.clone(), Some(&options))
                        .map_err(|error| error.to_string())
                });
            match chain {
                Ok(chain) => self.chains.push(chain),
                Err(error) => {
                    self.chains.clear();
                    return format!("error loading {path}: {error}");
                }
            }
        }
        // The textures are made again, because there is one for each preset.
        self.size = (0, 0);
        let names: Vec<&str> = presets
            .iter()
            .map(|path| path.rsplit('/').next().unwrap_or(path))
            .collect();
        if names.is_empty() {
            "no preset".to_string()
        } else {
            format!("running {}", names.join(" + "))
        }
    }

    /// Makes one texture for the program's picture and one of `size` for each preset's output.
    unsafe fn make_textures(&mut self, size: (u32, u32)) -> Result<(), String> {
        let gl = &self.gl;
        for texture in self.textures.drain(..) {
            gl.delete_texture(texture);
        }
        if self.framebuffer.is_none() {
            self.framebuffer = Some(gl.create_framebuffer()?);
        }
        let input_size = self.source_size.unwrap_or(size);
        for index in 0..=self.chains.len() {
            let size = if index == 0 { input_size } else { size };
            let texture = gl.create_texture()?;
            gl.bind_texture(glow::TEXTURE_2D, Some(texture));
            gl.tex_storage_2d(
                glow::TEXTURE_2D,
                1,
                glow::RGBA8,
                size.0 as i32,
                size.1 as i32,
            );
            gl.tex_parameter_i32(
                glow::TEXTURE_2D,
                glow::TEXTURE_MIN_FILTER,
                glow::NEAREST as i32,
            );
            gl.tex_parameter_i32(
                glow::TEXTURE_2D,
                glow::TEXTURE_MAG_FILTER,
                glow::NEAREST as i32,
            );
            self.textures.push(texture);
        }
        self.size = size;
        Ok(())
    }

    /// Runs the presets over the back buffer of the window, which is `size` pixels.
    unsafe fn draw(&mut self, size: (u32, u32)) -> Result<(), String> {
        if size != self.size {
            self.make_textures(size)?;
        }
        let gl = self.gl.clone();
        let (width, height) = (size.0 as i32, size.1 as i32);
        gl.disable(glow::SCISSOR_TEST);
        if !self.embedded {
            gl.disable(glow::FRAMEBUFFER_SRGB);
        }
        gl.color_mask(true, true, true, true);

        // librashader takes row 0 of a texture as the top of the picture, and OpenGL keeps the bottom
        // row of a window first, so the picture is turned over on the way in and again on the way out.
        gl.bind_framebuffer(glow::READ_FRAMEBUFFER, None);
        gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, self.framebuffer);
        gl.framebuffer_texture_2d(
            glow::DRAW_FRAMEBUFFER,
            glow::COLOR_ATTACHMENT0,
            glow::TEXTURE_2D,
            Some(self.textures[0]),
            0,
        );
        let input_size = self.source_size.unwrap_or(size);
        let (input_width, input_height) = (input_size.0 as i32, input_size.1 as i32);
        gl.blit_framebuffer(
            0,
            0,
            width,
            height,
            0,
            input_height,
            input_width,
            0,
            glow::COLOR_BUFFER_BIT,
            glow::NEAREST,
        );

        let image_size = Size::new(size.0, size.1);
        for (index, chain) in self.chains.iter_mut().enumerate() {
            let input = GLImage {
                handle: Some(self.textures[index]),
                format: glow::RGBA8,
                size: if index == 0 {
                    Size::new(input_size.0, input_size.1)
                } else {
                    image_size
                },
            };
            let output = GLImage {
                handle: Some(self.textures[index + 1]),
                format: glow::RGBA8,
                size: image_size,
            };
            let viewport = Viewport {
                x: 0.0,
                y: 0.0,
                mvp: None,
                output: &output,
                size: image_size,
            };
            chain
                .frame(&input, &viewport, self.frame_count, None)
                .map_err(|error| error.to_string())?;
        }
        self.frame_count += 1;

        gl.disable(glow::SCISSOR_TEST);
        if !self.embedded {
            gl.disable(glow::FRAMEBUFFER_SRGB);
        }
        gl.bind_framebuffer(glow::READ_FRAMEBUFFER, self.framebuffer);
        gl.framebuffer_texture_2d(
            glow::READ_FRAMEBUFFER,
            glow::COLOR_ATTACHMENT0,
            glow::TEXTURE_2D,
            Some(self.textures[self.chains.len()]),
            0,
        );
        gl.bind_framebuffer(glow::DRAW_FRAMEBUFFER, None);
        gl.blit_framebuffer(
            0,
            0,
            width,
            height,
            0,
            height,
            width,
            0,
            glow::COLOR_BUFFER_BIT,
            glow::NEAREST,
        );
        Ok(())
    }
}

/// The OpenGL state of the program that drawing the presets changes. `restore` puts it back.
struct SavedState {
    draw_framebuffer: Option<glow::Framebuffer>,
    read_framebuffer: Option<glow::Framebuffer>,
    program: Option<glow::Program>,
    vertex_array: Option<glow::VertexArray>,
    array_buffer: Option<glow::Buffer>,
    uniform_buffer: Option<glow::Buffer>,
    active_texture: u32,
    textures: Vec<(Option<glow::Texture>, i32)>,
    viewport: [i32; 4],
    color_mask: [bool; 4],
    switches: Vec<(u32, bool)>,
}

/// How many texture units are saved; a preset pass reads at most this many textures.
const SAVED_TEXTURE_UNITS: u32 = 16;

impl SavedState {
    /// `embedded` says that the context is OpenGL ES, which has no sRGB switch to save.
    unsafe fn save(gl: &glow::Context, embedded: bool) -> SavedState {
        let active_texture = gl.get_parameter_i32(glow::ACTIVE_TEXTURE) as u32;
        let mut textures = Vec::new();
        for unit in 0..SAVED_TEXTURE_UNITS {
            gl.active_texture(glow::TEXTURE0 + unit);
            textures.push((
                gl.get_parameter_texture(glow::TEXTURE_BINDING_2D),
                gl.get_parameter_i32(glow::SAMPLER_BINDING),
            ));
        }
        let mut viewport = [0; 4];
        gl.get_parameter_i32_slice(glow::VIEWPORT, &mut viewport);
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
        SavedState {
            draw_framebuffer: gl.get_parameter_framebuffer(glow::DRAW_FRAMEBUFFER_BINDING),
            read_framebuffer: gl.get_parameter_framebuffer(glow::READ_FRAMEBUFFER_BINDING),
            program: gl.get_parameter_program(glow::CURRENT_PROGRAM),
            vertex_array: gl.get_parameter_vertex_array(glow::VERTEX_ARRAY_BINDING),
            array_buffer: gl.get_parameter_buffer(glow::ARRAY_BUFFER_BINDING),
            uniform_buffer: gl.get_parameter_buffer(glow::UNIFORM_BUFFER_BINDING),
            active_texture,
            textures,
            viewport,
            color_mask: gl.get_parameter_bool_array::<4>(glow::COLOR_WRITEMASK),
            switches: switches
                .iter()
                .map(|&switch| (switch, gl.is_enabled(switch)))
                .collect(),
        }
    }

    unsafe fn restore(self, gl: &glow::Context) {
        for (unit, (texture, sampler)) in self.textures.into_iter().enumerate() {
            gl.active_texture(glow::TEXTURE0 + unit as u32);
            gl.bind_texture(glow::TEXTURE_2D, texture);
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
        gl.bind_buffer(glow::UNIFORM_BUFFER, self.uniform_buffer);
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
        for (switch, enabled) in self.switches {
            if enabled {
                gl.enable(switch)
            } else {
                gl.disable(switch)
            }
        }
    }
}

/// Draws the presets into the back buffer of the window that is about to be swapped. Called before every real swap.
unsafe fn before_swap(binding: Binding, display: *mut c_void, drawable: usize) {
    static START: Once = Once::new();
    START.call_once(start_control_socket);

    let (enabled, presets, presets_version, parameters, version) = {
        let wanted = wanted();
        (
            wanted.enabled,
            wanted.presets.clone(),
            wanted.presets_version,
            wanted.parameters.clone(),
            wanted.version,
        )
    };
    let context = binding.current_context();
    if context == 0 {
        return;
    }
    let status = RENDERERS.with(|renderers| {
        let mut renderers = renderers.borrow_mut();
        let renderer = renderers
            .entry(context)
            .or_insert_with(|| Renderer::new(binding));
        if !renderer.usable {
            return None;
        }
        let saved = SavedState::save(&renderer.gl, renderer.embedded);
        let mut status = None;
        if renderer.presets_version != presets_version {
            renderer.presets_version = presets_version;
            status = Some(renderer.load_presets(&presets));
        }
        for (name, value) in &parameters[renderer.parameters_applied.min(parameters.len())..] {
            for chain in &renderer.chains {
                chain.parameters().set_parameter_value(name, *value);
            }
        }
        renderer.parameters_applied = parameters.len();
        if enabled && !renderer.chains.is_empty() {
            if let Some(size) = binding.drawable_size(display, drawable) {
                if let Err(error) = renderer.draw(size) {
                    renderer.chains.clear();
                    status = Some(format!("error drawing: {error}"));
                }
            }
        }
        saved.restore(&renderer.gl);
        status
    });
    let mut wanted = wanted();
    if let Some(status) = status {
        wanted.status = status;
    }
    wanted.applied_version = wanted.applied_version.max(version);
}

/// Runs `before_swap` and keeps a panic inside it from reaching the program.
unsafe fn guarded_before_swap(binding: Binding, display: *mut c_void, drawable: usize) {
    if catch_unwind(AssertUnwindSafe(|| before_swap(binding, display, drawable))).is_err() {
        let mut wanted = wanted();
        wanted.enabled = false;
        wanted.status = "error: the shader pass failed and was switched off".to_string();
    }
}

/// Opens the control socket and answers it from a thread of its own. The first preset comes from `VKSLANG_PRESET`.
fn start_control_socket() {
    if let Ok(preset) = std::env::var("VKSLANG_PRESET") {
        let mut wanted = wanted();
        wanted.presets = vec![preset];
        wanted.presets_version = 1;
        wanted.version = 1;
    }
    let Some(runtime_directory) = std::env::var_os("XDG_RUNTIME_DIR") else {
        return;
    };
    let directory = PathBuf::from(runtime_directory).join("vkslang");
    let path = directory.join(format!("opengl-{}.sock", std::process::id()));
    let _ = std::fs::create_dir_all(&directory);
    let _ = std::fs::remove_file(&path);
    let Ok(listener) = UnixListener::bind(&path) else {
        return;
    };
    std::thread::spawn(move || {
        for connection in listener.incoming().flatten() {
            let mut line = String::new();
            if BufReader::new(&connection).read_line(&mut line).is_err() {
                continue;
            }
            let answer = answer_request(&line);
            let _ = (&connection).write_all(format!("{answer}\n").as_bytes());
        }
    });
}

/// Carries out one request from the control socket and returns the answer, which holds the whole state.
///
/// The requests are vkSlang's: `load_presets` with `paths`, `set_param` with `name` and `value`,
/// `set_enabled` with `enabled`. Any other request only reports the state.
fn answer_request(line: &str) -> serde_json::Value {
    let request: serde_json::Value = serde_json::from_str(line).unwrap_or_default();
    let mut error = None;
    let version = {
        let mut wanted = wanted();
        match request["cmd"].as_str().unwrap_or("") {
            "load_presets" => match request["paths"].as_array() {
                Some(paths) => {
                    wanted.presets = paths
                        .iter()
                        .filter_map(|path| path.as_str().map(str::to_string))
                        .collect();
                    wanted.parameters.clear();
                    wanted.presets_version += 1;
                    wanted.version += 1;
                }
                None => error = Some("load_presets needs paths"),
            },
            "set_param" => match (request["name"].as_str(), request["value"].as_f64()) {
                (Some(name), Some(value)) => {
                    wanted.parameters.push((name.to_string(), value as f32));
                    wanted.version += 1;
                }
                _ => error = Some("set_param needs name and value"),
            },
            "set_enabled" => match request["enabled"].as_bool() {
                Some(enabled) => {
                    wanted.enabled = enabled;
                    wanted.version += 1;
                }
                None => error = Some("set_enabled needs enabled"),
            },
            _ => {}
        }
        wanted.version
    };
    // The change is drawn by the program's own thread at its next swap, so the answer waits for that.
    let deadline = Instant::now() + Duration::from_secs(2);
    while wanted().applied_version < version && Instant::now() < deadline {
        std::thread::sleep(Duration::from_millis(5));
    }
    let wanted = wanted();
    serde_json::json!({
        "ok": error.is_none() && !wanted.status.starts_with("error"),
        "error": error,
        "renderer": "opengl",
        "enabled": wanted.enabled,
        "presets": wanted.presets,
        "parameters": wanted.parameters.iter().map(|(name, value)| (name.clone(), serde_json::json!(value))).collect::<serde_json::Map<_, _>>(),
        "applied": wanted.applied_version >= version,
        "status": wanted.status,
    })
}

/// Replaces `glXSwapBuffers` for a program that links to the OpenGL library.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn glXSwapBuffers(display: *mut c_void, drawable: c_ulong) {
    let mut real = REAL_GLX_SWAP_BUFFERS.load(Ordering::Relaxed);
    if real == 0 {
        real = real_function(Binding::Glx, c"glXSwapBuffers") as usize;
        if real == 0 {
            return;
        }
        REAL_GLX_SWAP_BUFFERS.store(real, Ordering::Relaxed);
    }
    guarded_before_swap(Binding::Glx, display, drawable as usize);
    std::mem::transmute::<usize, GlxSwapBuffers>(real)(display, drawable)
}

/// Replaces `eglSwapBuffers` for a program that links to the EGL library.
///
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn eglSwapBuffers(display: *mut c_void, surface: *mut c_void) -> c_uint {
    let mut real = REAL_EGL_SWAP_BUFFERS.load(Ordering::Relaxed);
    if real == 0 {
        real = real_function(Binding::Egl, c"eglSwapBuffers") as usize;
        if real == 0 {
            return 0;
        }
        REAL_EGL_SWAP_BUFFERS.store(real, Ordering::Relaxed);
    }
    guarded_before_swap(Binding::Egl, display, surface as usize);
    std::mem::transmute::<usize, EglSwapBuffers>(real)(display, surface)
}

/// Returns this library's function for a swap function's name, and `original` for any other name.
fn replacement(name: &CStr, original: GenericFunction) -> GenericFunction {
    match name.to_bytes() {
        b"glXSwapBuffers" => glXSwapBuffers as GenericFunction,
        b"eglSwapBuffers" => eglSwapBuffers as GenericFunction,
        _ => original,
    }
}

/// Finds the real function `name` of `binding`'s library. A program that loaded the library through a plug-in
/// (Qt does) keeps it out of the order that `RTLD_NEXT` searches, so the library is then asked by its own name.
unsafe fn real_function(binding: Binding, name: &CStr) -> *mut c_void {
    let symbol = real_dlsym(libc::RTLD_NEXT, name);
    if symbol.is_null() {
        library_symbol(binding.library(), name)
    } else {
        symbol
    }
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
/// # Safety
/// Called by the program in place of the real function, with that function's arguments.
#[no_mangle]
pub unsafe extern "C" fn dlsym(handle: *mut c_void, name: *const c_char) -> *mut c_void {
    if name.is_null() {
        return std::ptr::null_mut();
    }
    let name = CStr::from_ptr(name);
    let symbol = real_dlsym(handle, name);
    if symbol.is_null() || handle == libc::RTLD_NEXT {
        return symbol;
    }
    match name.to_bytes() {
        b"glXSwapBuffers" => {
            REAL_GLX_SWAP_BUFFERS.store(symbol as usize, Ordering::Relaxed);
            glXSwapBuffers as *mut c_void
        }
        b"eglSwapBuffers" => {
            REAL_EGL_SWAP_BUFFERS.store(symbol as usize, Ordering::Relaxed);
            eglSwapBuffers as *mut c_void
        }
        b"glXGetProcAddress" => glXGetProcAddress as *mut c_void,
        b"glXGetProcAddressARB" => glXGetProcAddressARB as *mut c_void,
        b"eglGetProcAddress" => eglGetProcAddress as *mut c_void,
        _ => symbol,
    }
}
