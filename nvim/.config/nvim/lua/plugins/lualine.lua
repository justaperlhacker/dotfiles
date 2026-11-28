return {
  'nvim-lualine/lualine.nvim',
  dependencies = { 'nvim-tree/nvim-web-devicons' },
  config = function()
    local function max_width(ratio)
      return function()
        return math.floor(vim.o.columns * ratio)
      end
    end

    -- Keep the statusline's neutral sections on the editor background.
    -- Without this, lualine's Nord theme uses nord1/nord3, and the
    -- powerline separators (`>` / `<`) end on a different color.
    local function nord_theme()
      local theme = require("lualine.utils.loader").load_theme("auto")
      local normal = vim.api.nvim_get_hl(0, { name = "Normal", link = false })
      if not normal.bg then
        return theme
      end

      local bg = string.format("#%06x", normal.bg)
      for _, mode in pairs(theme) do
        if mode.b then
          mode.b.bg = bg
        end
        if mode.c then
          mode.c.bg = bg
        end
      end
      return theme
    end

    local function match_statusline_bg()
      local normal = vim.api.nvim_get_hl(0, { name = "Normal", link = false })
      if not normal.bg then
        return
      end

      for _, name in ipairs({ "StatusLine", "StatusLineNC" }) do
        local hl = vim.api.nvim_get_hl(0, { name = name, link = false })
        hl.bg = normal.bg
        vim.api.nvim_set_hl(0, name, hl)
      end
    end

    require('lualine').setup({
      options = {
        theme = nord_theme,
      },
      sections = {
        lualine_a = { 'mode' },
        lualine_c = {
          {
            function()
              local navic = require('nvim-navic')
              if navic.is_available() then
                return navic.get_location()
              end
              return ''
            end,
            cond = function()
              return pcall(function() return require('nvim-navic').is_available() end)
            end,
          }
        },
      },
      -- Top bar: tab pages on the left, open buffers on the right.
      tabline = {
        lualine_a = {
          { 'tabs', mode = 2, path = 0, max_length = max_width(0.35) },
        },
        lualine_z = {
          { 'buffers', mode = 0, show_modified_status = true, max_length = max_width(0.55) },
        },
      },
    })

    match_statusline_bg()

    -- Powerline separators normally paint their whole cell with the section
    -- colour. Draw the arrow itself in the section colour on the editor
    -- background instead, so the block keeps an angled tip without the
    -- extra coloured cell.
    local highlight = require("lualine.highlight")
    local base_transitional = highlight.get_transitional_highlights
    highlight.get_transitional_highlights = function(left_hl, right_hl)
      local result = base_transitional(left_hl, right_hl)
      if not result then
        return result
      end

      local normal = vim.api.nvim_get_hl(0, { name = "Normal", link = false })
      if not normal.bg then
        return result
      end

      local function bg_of(name)
        local hl = highlight.get_lualine_hl(name)
        local bg = hl and hl.bg
        if type(bg) == "number" then
          return string.format("#%06x", bg)
        end
        if type(bg) == "string" and bg ~= "NONE" then
          return bg:lower()
        end
      end

      local normal_bg = string.format("#%06x", normal.bg)
      local left = bg_of(left_hl)
      local right = bg_of(right_hl)
      local fg = (left and left ~= normal_bg and left) or (right and right ~= normal_bg and right)
      if not fg then
        return result
      end

      local name = result:match("^%%#(.-)#$")
      if name then
        highlight.highlight(name, fg, normal_bg, nil, nil)
      end
      return result
    end

    vim.api.nvim_create_autocmd("ColorScheme", {
      callback = match_statusline_bg,
    })
  end
}
