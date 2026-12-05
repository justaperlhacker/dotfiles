vim.bo.includeexpr = "v:lua.require'config.gf'.c(v:fname)"
vim.bo.suffixesadd = ".h"

-- C: spaces, 4-wide, matching .clang-format's IndentWidth so the editor and the
-- formatter agree. A project .editorconfig still wins when present
-- (editorconfig.nvim applies after FileType).
vim.bo.expandtab = true
vim.bo.tabstop = 4
vim.bo.shiftwidth = 4
vim.bo.softtabstop = 4
