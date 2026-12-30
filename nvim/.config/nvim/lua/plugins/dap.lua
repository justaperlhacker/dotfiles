return {
  {
    "mfussenegger/nvim-dap",
    dependencies = {
      "rcarriga/nvim-dap-ui",
      "nvim-neotest/nvim-nio",
    },
    config = function()
      local dap = require("dap")
      local dapui = require("dapui")

      dapui.setup()

      -- auto open/close UI
      dap.listeners.after.event_initialized["dapui_config"] = function()
        dapui.open()
      end
      dap.listeners.before.event_terminated["dapui_config"] = function()
        dapui.close()
      end
      dap.listeners.before.event_exited["dapui_config"] = function()
        dapui.close()
      end

      -- keymaps
      local map = function(keys, func, desc)
        vim.keymap.set("n", keys, func, { desc = "Debug: " .. desc })
      end
      map("<leader>db", dap.toggle_breakpoint, "Toggle Breakpoint")
      map("<leader>dB", function() dap.set_breakpoint(vim.fn.input("Breakpoint condition: ")) end, "Conditional Breakpoint")
      map("<leader>dc", dap.continue, "Continue")
      map("<leader>do", dap.step_over, "Step Over")
      map("<leader>di", dap.step_into, "Step Into")
      map("<leader>dO", dap.step_out, "Step Out")
      map("<leader>dr", dap.repl.toggle, "Toggle REPL")
      map("<leader>dl", dap.run_last, "Run Last")
      map("<leader>dt", dapui.toggle, "Toggle UI")
      map("<leader>dx", dap.terminate, "Terminate")

      ------------------------------------------------------------------
      -- Perl Debugging via native `perl-lsp` / `perllsp` DAP engine
      ------------------------------------------------------------------
      dap.adapters.perl = {
        type = "executable",
        command = "perl-dap",
        args = { "--stdio" },
      }

      dap.configurations.perl = {
        {
          type = "perl",
          name = "Debug current file",
          request = "launch",
          program = "${file}",
          cwd = "${workspaceFolder}",
          execArgs = { "-Ilib" },
          stopOnEntry = false,
        },
        {
          type = "perl",
          name = "Debug test file (prove)",
          request = "launch",
          program = "${file}",
          cwd = "${workspaceFolder}",
          execArgs = { "-Ilib", "-It/lib" },
        },
      }

      ------------------------------------------------------------------
      -- Swift Debugging via the active Swiftly toolchain's lldb-dap
      -- Only Swift files use this adapter; other languages keep their own.
      -- Build with <leader>cd first: it produces <file>_debug, the binary
      -- launched below.
      ------------------------------------------------------------------
      dap.adapters.swift = {
        type = "executable",
        command = require("config.swift").tool("lldb-dap"),
        args = {},
      }
      dap.configurations.swift = {
        {
          type = "swift",
          name = "Debug current file (debug build)",
          request = "launch",
          program = "${fileDirname}/${fileBasenameNoExtension}_debug",
          cwd = "${workspaceFolder}",
          stopOnEntry = false,
        },
      }
    end,
  },
  {
    "mfussenegger/nvim-dap-python",
    config = function()
      require("dap-python").setup("python3")

      -- Bython (.by): debugpy via the shared adapter wrapper (uses system
      -- debugpy or falls back to VS Code's bundled debugpy). The runner
      -- translates line-preservingly, so breakpoints bind to .by lines.
      local dap = require("dap")
      local bython_dir = vim.fn.expand("~/shared/dev/bython-lsp")
      dap.adapters.bython = function(cb, _)
        cb({
          type = "executable",
          command = "python3",
          args = { bython_dir .. "/bython_debug_adapter.py" },
          options = { source_filetype = "bython" },
        })
      end
      dap.configurations.bython = {
        {
          type = "bython",
          request = "launch",
          name = "Debug current Bython file",
          program = bython_dir .. "/bython_run.py",
          args = { "${file}" },
          cwd = "${workspaceFolder}",
          console = "integratedTerminal",
          justMyCode = true,
        },
      }
    end,
  },
}
