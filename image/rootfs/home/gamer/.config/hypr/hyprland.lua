-- Punktfunk adds one headless output per client.
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = "auto",
})

-- A mode change on an existing output sends no monitor event on Hyprland's IPC socket.
hl.on("monitor.layout_changed", function()
    hl.dispatch(hl.dsp.event("gamer-resize"))
end)

-- With OpenGL on Zink the compositor's buffers come from Vulkan, and the host cannot put such a
-- buffer on the virtual machine's own screen, so every page flip there fails. Nobody looks at
-- that screen: a device sees the screen Punktfunk adds for it.
local driver_file = io.open("/run/gamer/opengl-driver")
local opengl_driver = driver_file and driver_file:read("l")
if driver_file then
    driver_file:close()
end
if opengl_driver == "zink" then
    hl.monitor({ output = "Virtual-1", disabled = true })
end

-- Hyprland opens a donation window each December and a news window after an update. A streamed
-- game session has no place for either.
hl.config({
    -- Tiled games share the whole output after a disconnect. Desktop borders and gaps shrink both pictures.
    general = { gaps_in = 0, gaps_out = 0, border_size = 0 },
    ecosystem = {
        no_donation_nag = true,
        no_update_news  = true,
    },
})
