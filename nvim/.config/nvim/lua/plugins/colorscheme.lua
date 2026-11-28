-- Colorscheme gallery for the `<leader>cs` Telescope picker.
--
-- The active theme is `kraihnight` (local, in colors/) and is applied by
-- lua/config/colorschemes.lua AFTER plugins load — so nothing here may
-- apply a theme at startup. Every remote theme below is deferred to
-- VeryLazy: zero blocking startup cost, but installed and ready by the
-- time you open the picker. No per-theme setup() calls: themes fall back
-- to their defaults on preview; add a config block back only for the
-- theme you promote to daily driver.
local Later = { event = "VeryLazy" }
local function T(spec)
  return vim.tbl_extend("force", { event = Later.event }, spec)
end

return {
  -- Minimal / monochrome
  T({ "vague-theme/vague.nvim", name = "vague" }),
  T({ "webhooked/kanso.nvim" }),
  T({ "metalelf0/black-metal-theme-neovim" }),
  T({ "idr4n/github-monochrome.nvim", name = "github-monochrome" }),
  T({ "kdheepak/monochrome.nvim", name = "monochrome" }),
  T({ "nvim-mini/mini.hues", name = "miniwinter", version = false }),
  T({ "CosecSecCot/cosec-twilight.nvim", name = "cosec-twilight", dependencies = { "rktjmp/lush.nvim" } }),

  -- Blue / cool-toned
  T({ "Mofiqul/adwaita.nvim", name = "adwaita" }),
  T({ "catppuccin/nvim", name = "catppuccin" }),
  T({ "folke/tokyonight.nvim", name = "tokyonight" }),
  T({ "uloco/bluloco.nvim", dependencies = { "rktjmp/lush.nvim" } }),
  T({ "EdenEast/nightfox.nvim", name = "nightfox" }),
  T({ "bluz71/vim-moonfly-colors", name = "moonfly" }),
  T({ "bluz71/vim-nightfly-guicolors", name = "nightfly" }),
  T({
    "AlexvZyl/nordic.nvim",
    name = "nordic",
    config = function()
      require("nordic").setup({
        -- Darker editor background than the default gray0 (#242933).
        on_palette = function(palette)
          palette.gray0 = "#1B1F27"
          -- Lift comments/line-number grays a little for readability.
          palette.gray4 = "#5E708A"
        end,
        -- Brighter borders around floating windows.
        bright_border = true,
      })
    end,
  }),

  -- Nordic / cool-contrast (startup apply removed; kraihnight is active)
  T({
    "shaunsingh/nord.nvim",
    name = "nord",
    config = function()
      vim.g.nord_contrast = false
      vim.g.nord_borders = true
      vim.g.nord_bold = false

      -- nord.nvim hard-codes nord0 (#2E3440). Darken the base surfaces after
      -- the theme loads while keeping the palette's relative ordering.
      vim.api.nvim_create_autocmd("ColorScheme", {
        pattern = "nord",
        callback = function()
          if vim.o.background == "dark" then
            local colors = require("nord.colors")
            local function rgb(hex)
              return tonumber(hex:sub(2), 16)
            end

            local remap = {
              [rgb(colors.nord0_gui)] = rgb("#1B1F27"),
              [rgb(colors.nord1_gui)] = rgb("#242933"),
              [rgb(colors.nord2_gui)] = rgb("#2E3440"),
              [rgb(colors.nord3_gui)] = rgb("#3B4252"),
            }

            for name, hl in pairs(vim.api.nvim_get_hl(0, {})) do
              if not hl.link and hl.bg and remap[hl.bg] then
                hl.bg = remap[hl.bg]
                vim.api.nvim_set_hl(0, name, hl)
              end
            end
          end
        end,
      })
    end,
  }),
  T({ "navarasu/onedark.nvim", name = "onedark" }),
  T({ "doums/darcula", name = "darcula" }),

  -- Purple / moody / twilight
  T({ "dracula/vim", name = "dracula" }),
  T({ "rebelot/kanagawa.nvim", name = "kanagawa" }),
  T({ "GustavoPrietoP/doom-themes.nvim" }),

  -- Warm / floral / twilight
  T({ "rose-pine/neovim", name = "rose-pine" }),
  T({ "jsit/toast.vim", name = "toast" }),
  {
    -- Local port of Ryan Fleury's 4coder theme (colors/fleury.lua)
    -- Activate with: :colorscheme fleury
    "fleury",
    dir = vim.fn.stdpath("config") .. "/colors",
    event = "VeryLazy",
  },
  {
    -- Local theme (colors/kraihnight.lua) -- the ACTIVE theme,
    -- applied by lua/config/colorschemes.lua
    "kraihnight",
    dir = vim.fn.stdpath("config") .. "/colors",
    event = "VeryLazy",
  },

  -- Earthy / retro / forest
  T({ "ellisonleao/gruvbox.nvim", name = "gruvbox" }),
  T({ "sainnhe/gruvbox-material" }),
  T({ "kamwitsta/vinyl.nvim" }),
  T({ "xero/miasma.nvim", name = "miasma" }),
  T({ "ptdewey/darkearth-nvim", name = "darkearth" }),

  T({ "ribru17/bamboo.nvim" }),
  T({ "savq/melange-nvim", name = "melange" }),

  -- Red / crimson
  {
    -- Local port of the VS Code built-in "Red" theme (colors/vscode-red.lua)
    -- Activate with: :colorscheme vscode-red
    "vscode-red",
    dir = vim.fn.stdpath("config") .. "/colors",
    event = "VeryLazy",
  },
  T({ "diegoulloao/neofusion.nvim", name = "neofusion" }),
  T({ "AlessandroYorba/Alduin", name = "alduin" }),
  T({ "AlessandroYorba/Sierra", name = "sierra" }),
  T({ "srcery-colors/srcery-vim", name = "srcery" }),

  -- Lush-based / custom handcrafted
  T({ "zenbones-theme/zenbones.nvim", dependencies = "rktjmp/lush.nvim" }),
  T({ "jnurmine/Zenburn", name = "zenburn" }),
  T({ "ViViDboarder/wombat.nvim" }),

  -- Green / ambient / eye-friendly
  T({ "sainnhe/everforest", name = "everforest" }),
  T({ "Mangeshrex/uwu.vim", name = "everblush" }),
  T({ "blazkowolf/gruber-darker.nvim", name = "gruber-darker" }),
  T({ "ayu-theme/ayu-vim", name = "ayu" }),
  T({ "qaptoR-nvim/chocolatier.nvim", name = "chocolatier" }),
  T({ "lmburns/kimbox", name = "kimbox" }),
  T({ "piyush-ppradhan/naysayer.vim", name = "naysayer" }),

  -- NvChad base46 themes (standalone fork, no NvChad/nvconfig needed).
  -- Every theme is prefixed: `:colorscheme base46-<name>` (98 of them).
  -- opts = {} pulls in the plugin's defaults, i.e. all integrations enabled
  -- (treesitter, lsp, cmp, telescope, which-key, ...). Themes set 'background'
  -- themselves, which lua/config/colorschemes.lua treats as a manual override.
  T({ "duxlabs-dev/base46", name = "base46", opts = {} }),

  -- Solarized (upstream plugins)
  -- craftzdog/solarized-osaka.nvim: solarized-osaka, -light, -vivid
  -- ishan9299/nvim-solarized-lua: solarized-high (follows 'background'),
  -- plus solarized, solarized-flat, solarized-low
  T({ "craftzdog/solarized-osaka.nvim" }),
  T({ "ishan9299/nvim-solarized-lua" }),

  -- Accessible / light-capable (ship light variants or high-legibility palettes)
  -- GitHub Dark / Github Light and the Primer variants.
  T({ "projekt0n/github-nvim-theme", name = "github-theme" }),
  -- Neovim port of Protesilaos' Modus themes (modus_operandi / modus_vivendi).
  T({ "miikanissi/modus-themes.nvim", name = "modus-themes.nvim" }),
  T({ "NLKNguyen/papercolor-theme", name = "PaperColor" }),
}