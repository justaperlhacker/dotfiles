return {
  "nvim-neo-tree/neo-tree.nvim",
  branch = "v3.x",
  dependencies = {
    "nvim-lua/plenary.nvim",
    "nvim-tree/nvim-web-devicons",
    "MunifTanjim/nui.nvim",
    {
      "s1n7ax/nvim-window-picker",
      version = "2.*",
      config = function()
        require("window-picker").setup()
      end,
    },
  },
  keys = {
    { "<leader>e", "<cmd>Neotree toggle<cr>", desc = "File Explorer" },
    { "<leader>E", "<cmd>Neotree toggle<cr>", desc = "File Explorer" },
    { "<leader>o", "<cmd>Neotree toggle position=right document_symbols<cr>", desc = "Outline (Tagbar)" },
    { "<leader>O", "<cmd>Neotree toggle float document_symbols<cr>", desc = "Outline (float)" },
    { "<F8>", "<cmd>Neotree toggle position=right document_symbols<cr>", desc = "Outline (Tagbar)" },
    { "<F9>", "<cmd>Neotree toggle float document_symbols<cr>", desc = "Outline (float)" },
  },
  config = function()
    local function open_in_secondary(state)
      local node = state.tree:get_node()
      if not node or node.type ~= "file" then
        require("neo-tree.sources.filesystem.commands").open(state)
        return
      end

      -- Visible, non-neo-tree editing windows, ordered left to right.
      local editors = {}
      for _, win in ipairs(vim.api.nvim_tabpage_list_wins(0)) do
        local buf = vim.api.nvim_win_get_buf(win)
        if
          vim.api.nvim_win_get_config(win).relative == ""
          and vim.bo[buf].buftype == ""
          and vim.bo[buf].filetype ~= "neo-tree"
        then
          editors[#editors + 1] = win
        end
      end
      table.sort(editors, function(a, b)
        return vim.api.nvim_win_get_position(a)[2] < vim.api.nvim_win_get_position(b)[2]
      end)

      local target = editors[#editors]
      if #editors < 2 and editors[1] then
        -- First file for the second column: split the existing editor.
        vim.api.nvim_set_current_win(editors[1])
        vim.cmd("vsplit")
        target = vim.api.nvim_get_current_win()
      end

      if not target then
        vim.cmd("vsplit " .. vim.fn.fnameescape(node.path))
        return
      end

      vim.api.nvim_set_current_win(target)
      vim.cmd("edit " .. vim.fn.fnameescape(node.path))
    end

    require("neo-tree").setup({
      close_if_last_window = true,
      window = {
        width = 35,
      },
      sources = { "filesystem", "buffers", "git_status", "document_symbols" },
      default_source = "filesystem",
      filesystem = {
        window = {
          mappings = {
            ["s"] = {
              open_in_secondary,
              desc = "Open in secondary column",
            },
          },
        },
        follow_current_file = { enabled = true },
        hijack_netrw_behavior = "open_current",
      },
      document_symbols = {
        window = {
          mappings = {
            ["<cr>"] = "jump_to_symbol",
            ["o"] = "jump_to_symbol",
            ["<C-r>"] = false,
          },
        },
      },
    })
  end,
}