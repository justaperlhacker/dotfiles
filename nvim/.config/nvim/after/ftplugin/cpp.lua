vim.bo.includeexpr = "v:lua.require'config.gf'.c(v:fname)"
vim.bo.suffixesadd = ".h,.hpp,.hxx,.h++,.hh,.cc,.cpp,.cxx"

-- C++: spaces, 4-wide, matching C and .clang-format's IndentWidth (deviates
-- from Google's 2-wide convention). A project .editorconfig still wins when
-- present (editorconfig.nvim applies after FileType).
vim.bo.expandtab = true
vim.bo.tabstop = 4
vim.bo.shiftwidth = 4
vim.bo.softtabstop = 4
