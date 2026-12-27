return {
  "folke/snacks.nvim",
  priority = 1000,
  lazy = false,
  opts = {
    indent = { enabled = true },
    terminal = { enabled = true },
    lazygit = { enabled = true },
    zen = { enabled = true }
  },
  keys = {
    -- Terminal toggles live in lua/plugins/toggleterm.lua
    -- Lazygit
    { "<leader>gL", function() require("snacks").lazygit() end, desc = "Lazygit" },
    { "<F11>", function() require("snacks").lazygit() end, mode = { "n", "t" }, desc = "Lazygit" },
    -- Window zoom (vim-maximizer style)
    { "<F3>", function() require("snacks").zen.zoom() end, mode = { "n", "v", "i", "t" }, desc = "Toggle maximize window" },
    { "<leader>sm", function() require("snacks").zen.zoom() end, desc = "Toggle maximize window" },
  },
}