-- ANDOR — Hardware Profile: Laptop Development (1 physical screen)
-- Host: Acer Aspire A315-56 (eDP-1 1366x768)

hl.monitor({
    output = "eDP-1",
    mode = "preferred",
    position = "0x0",
    scale = 1,
})

-- Fallback for any extra/headless output created during tests
hl.monitor({
    output = "",
    mode = "preferred",
    position = "auto",
    scale = 1,
})
