-- Makefile recipes require literal tabs.
vim.bo.expandtab = false

-- options.lua marks tabs with "→" via 'listchars', but snacks.indent draws its
-- guide character over the first cell of every indent level -- exactly where
-- that marker is rendered -- so with guides on a tab is indistinguishable from
-- spaces. Guides are also misleading in this filetype: a recipe's indent is one
-- hard tab, not a nesting level. Disable them per-buffer so `set list` shows the
-- tab marker.
vim.b.snacks_indent = false
