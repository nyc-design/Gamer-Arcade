-- Gamer guest compositor config. Punktfunk adds one headless output per client; this only
-- sets the default for any output and leaves everything else at Hyprland's defaults.
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = "auto",
})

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
    ecosystem = {
        no_donation_nag = true,
        no_update_news  = true,
    },
})
