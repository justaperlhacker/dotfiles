local M = {}

-- Resolve the active Swiftly toolchain binary directory. Swiftly's env.sh sets
-- SWIFTLY_BIN_DIR; otherwise follow Swiftly's default (~/.local/share/swiftly/bin),
-- respecting XDG_DATA_HOME and SWIFTLY_HOME_DIR.
function M.bin_dir()
  local bin_dir = vim.env.SWIFTLY_BIN_DIR
  if bin_dir and bin_dir ~= "" then
    return bin_dir
  end
  local home = vim.env.SWIFTLY_HOME_DIR
  if not home or home == "" then
    local data = vim.env.XDG_DATA_HOME
    if not data or data == "" then
      data = vim.fn.expand("~/.local/share")
    end
    home = data .. "/swiftly"
  end
  return home .. "/bin"
end

-- Prefer the Swiftly shim over PATH so a distro Swift package (or another
-- toolchain) cannot shadow the actively managed one. Falls back to PATH, then
-- to the expected Swiftly shim path.
function M.tool(name)
  local candidate = M.bin_dir() .. "/" .. name
  if vim.fn.executable(candidate) == 1 then
    return candidate
  end
  local exe = vim.fn.exepath(name)
  if exe ~= "" then
    return exe
  end
  return candidate
end

return M
