-- Gamer guest compositor config. Punktfunk adds one headless output per client; this only
-- sets the default for any output and leaves everything else at Hyprland's defaults.
hl.monitor({
    output   = "",
    mode     = "preferred",
    position = "auto",
    scale    = "auto",
})

-- Hyprland opens a donation window each December and a news window after an update. A streamed
-- game session has no place for either.
hl.config({
    ecosystem = {
        no_donation_nag = true,
        no_update_news  = true,
    },
})
