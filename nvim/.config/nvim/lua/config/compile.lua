local M = {}

local swift = require("config.swift")

local c_exts = { c = true }
local cpp_exts = { cpp = true, cc = true, cxx = true, ["c++"] = true }
local zig_exts = { zig = true }
local c3_exts = { c3 = true }
local swift_exts = { swift = true }
local raku_exts = { raku = true, rakumod = true, rakutest = true, p6 = true, pm6 = true }

local term

local function notify(msg, level)
  vim.notify(msg, level or vim.log.levels.WARN)
end

local function file()
  local name = vim.api.nvim_buf_get_name(0)
  if name == "" or vim.bo.buftype ~= "" then
    return nil
  end
  return name
end

-- `.t` is shared with Perl, so only claim it for Raku when the buffer's own
-- filetype says so, or the content looks like Raku (`use v6`, `use Test;`).
-- `use Test::More;` is Perl and does not match because of the `::`.
local function is_raku_test(name)
  if vim.bo.filetype == "raku" then
    return true
  end
  local ok, lines = pcall(vim.fn.readfile, name, "", 20)
  if not ok then
    return false
  end
  for _, line in ipairs(lines) do
    if line:match("^%s*use%s+v6") or line:match("^%s*use%s+Test%s*;") then
      return true
    end
  end
  return false
end

local function lang()
  local name = file()
  if not name then
    return nil
  end
  local ext = vim.fn.fnamemodify(name, ":e"):lower()
  if raku_exts[ext] then
    return "raku"
  elseif ext == "t" then
    return is_raku_test(name) and "raku" or "perl"
  elseif ext == "pl" or ext == "pm" then
    return "perl"
  elseif c_exts[ext] then
    return "c"
  elseif cpp_exts[ext] then
    return "cpp"
  elseif zig_exts[ext] then
    return "zig"
  elseif c3_exts[ext] then
    return "c3"
  elseif swift_exts[ext] then
    return "swift"
  end
  return nil
end

local function root()
  return vim.fs.root(0, {
    "Makefile.PL",
    "Build.PL",
    "cpanfile",
    "dist.ini",
    "Makefile",
    "CMakeLists.txt",
    "meson.build",
    "build.zig",
    "build.sh",
    "Package.swift",
    "project.json",
    "META6.json",
    ".git",
  }) or vim.fn.getcwd()
end

local function c3_project()
  return vim.fn.filereadable(root() .. "/project.json") == 1
end

local function perl_project(r)
  r = r or root()
  return vim.fn.filereadable(r .. "/Makefile.PL") == 1
    or vim.fn.filereadable(r .. "/Build.PL") == 1
    or vim.fn.filereadable(r .. "/cpanfile") == 1
    or vim.fn.filereadable(r .. "/dist.ini") == 1
end

local function in_dir(dir, cmd)
  return "cd " .. vim.fn.shellescape(dir) .. " && " .. cmd
end

local function run(cmd)
  if term then
    if term:win_valid() then
      pcall(function() term:close() end)
    end
    if term:buf_valid() then
      pcall(vim.api.nvim_buf_delete, term.buf, { force = true })
    end
    term = nil
  end
  term = require("snacks").terminal.open(cmd, {
    count = 1,
    auto_close = false,
    win = { position = "bottom" },
  })
end

-- C++ driver derived from a C driver: clang -> clang++, gcc -> g++, and the
-- versioned spellings (clang-18 -> clang++-18, gcc-16 -> g++-16).
local function cxx_from_cc(cc)
  if cc:find("clang$") then
    return (cc:gsub("clang$", "clang++"))
  elseif cc:find("clang%-[%d.]+$") then
    return (cc:gsub("clang%-([%d.]+)$", "clang++-%1"))
  elseif cc:find("gcc$") then
    return (cc:gsub("gcc$", "g++"))
  elseif cc:find("gcc%-[%d.]+$") then
    return (cc:gsub("gcc%-([%d.]+)$", "g++-%1"))
  end
  return nil
end

-- Compiler selection: $CC / $CXX win, then the C++ driver is derived from
-- $CC, then the system cc/c++. gcc and clang accept the same flags below, so
-- either works via `CC=clang CXX=clang++ nvim` or `CC=clang nvim` (C++ derived).
local function compiler_for(l)
  local cc, cxx = vim.env.CC, vim.env.CXX
  if l == "c" then
    if cc then
      return cc
    end
    if cxx then
      return (cxx:gsub("%+%+$", ""))
    end
    return "cc"
  end
  if cxx then
    return cxx
  end
  if cc then
    return cxx_from_cc(cc) or "c++"
  end
  return "c++"
end

-- Match the project Makefile: C23/C++23, with NDEBUG as the only build-mode
-- macro (debug = no -DNDEBUG, the same switch assert() uses). -lm keeps
-- math.h callers from hitting link errors.
local std_flag = { c = "-std=c23", cpp = "-std=c++23" }

local function cc_cmd(with_debug)
  local l = lang()
  local src = vim.fn.shellescape(file())
  local out = vim.fn.fnamemodify(file(), ":r") .. (with_debug and "_debug" or "")
  local flags = with_debug and "-g -O0" or "-O2 -DNDEBUG"
  local cmd = ("%s %s %s -Wall -Wextra -o %s %s -lm"):format(
    compiler_for(l),
    flags,
    std_flag[l] or "",
    vim.fn.shellescape(out),
    src
  )
  return cmd, out
end

-- zig build-exe type-checks the whole file (including @imports) without
-- leaving a binary behind; debug builds emit one next to the source.
local function zig_cmd(with_debug)
  local src = vim.fn.shellescape(file())
  local out = vim.fn.fnamemodify(file(), ":r") .. (with_debug and "_debug" or "")
  if with_debug then
    return ("zig build-exe -O Debug -femit-bin=%s %s"):format(vim.fn.shellescape(out), src), out
  end
  return ("zig build-exe -fno-emit-bin %s"):format(src), out
end

local function c3_cmd(with_debug)
  local opt = with_debug and "-O0" or "-O2"
  if c3_project() then
    return in_dir(root(), ("c3c %s build"):format(opt))
  end
  local src = vim.fn.shellescape(file())
  local out = vim.fn.fnamemodify(file(), ":r") .. (with_debug and "_debug" or "")
  return ("c3c %s compile %s -o %s"):format(opt, src, vim.fn.shellescape(out))
end

-- Swift: single-file builds mirror the C/Zig convention (binary next to the
-- source, `_debug` suffix for <leader>cd). The Swift DAP config launches the
-- `_debug` binary, so keep that suffix in sync with plugins/dap.lua.
local function swift_cmd(with_debug)
  local src = vim.fn.shellescape(file())
  local out = vim.fn.fnamemodify(file(), ":r") .. (with_debug and "_debug" or "")
  local flags = with_debug and "-g -Onone" or "-O"
  return ("%s %s -o %s %s"):format(
    vim.fn.shellescape(swift.tool("swiftc")),
    flags,
    vim.fn.shellescape(out),
    src
  ), out
end

local function perl_cmd(check)
  local r = root()
  local flags = "-Ilib"
  if vim.fn.isdirectory(r .. "/t/lib") == 1 then
    flags = flags .. " -It/lib"
  end
  if vim.fn.isdirectory(r .. "/local/lib/perl5") == 1 then
    flags = flags .. " -Ilocal/lib/perl5"
  end
  if check then
    flags = "-c " .. flags
  end
  return ("perl %s %s"):format(flags, vim.fn.shellescape(file()))
end

local function perl_prove_opts(r, verbose)
  local opts = verbose and "-lv" or "-l"
  if vim.fn.isdirectory(r .. "/t/lib") == 1 then
    opts = opts .. " -It/lib"
  end
  if vim.fn.isdirectory(r .. "/local/lib/perl5") == 1 then
    opts = opts .. " -Ilocal/lib/perl5"
  end
  return opts
end

local function perl_tool(name)
  if vim.fn.executable(name) == 1 then
    return name
  end
  local home = vim.env.HOME or vim.fn.expand("~")
  local perl_bin = vim.fn.fnamemodify(vim.fn.exepath("perl"), ":h")
  local candidates = { name }
  if name == "cpanm" then
    candidates[#candidates + 1] = "cpanm_"
  end
  for _, candidate in ipairs(candidates) do
    for _, dir in ipairs({ home .. "/perl5/perlbrew/bin", perl_bin }) do
      local path = dir .. "/" .. candidate
      if vim.fn.executable(path) == 1 then
        return vim.fn.shellescape(path)
      end
    end
  end
  return nil
end

local function perl_build_cmd(r)
  if vim.fn.filereadable(r .. "/dist.ini") == 1 then
    local dzil = perl_tool("dzil")
    if dzil then
      return dzil .. " build"
    end
  end
  if vim.fn.filereadable(r .. "/cpanfile") == 1 then
    local cpanm = perl_tool("cpanm")
    if cpanm then
      return cpanm .. " --installdeps ."
    end
    local carton = perl_tool("carton")
    if carton then
      return carton .. " install"
    end
  end
  return nil
end

-- rakubrew in MODE=env only exports its bin dirs in interactive shells, so
-- resolve tools by hand: the compiler lives in install/bin, while Raku-module
-- tools (zef, prove6, installed scripts) land in share/perl6/{site,vendor}/bin.
-- ~/.raku/bin is the default home for raku-level user installs.
local function raku_tool(name)
  if vim.fn.executable(name) == 1 then
    return name
  end
  local home = vim.env.HOME or vim.fn.expand("~")
  local layouts = {
    "/.rakubrew/versions/%s/install/bin/" .. name,
    "/.rakubrew/versions/%s/install/share/perl6/site/bin/" .. name,
    "/.rakubrew/versions/%s/install/share/perl6/vendor/bin/" .. name,
  }
  local versions = {}
  local ok, current = pcall(vim.fn.readfile, home .. "/.rakubrew/CURRENT")
  if ok and current[1] and current[1] ~= "" then
    versions[1] = current[1]
  end
  -- Newest first as the fallback, after CURRENT. table.sort is ascending, so
  -- walk the directory list backwards (vim.fn.sort's 2nd arg is a comparator
  -- function name, not a flag string).
  local dirs = vim.fn.glob(home .. "/.rakubrew/versions/*", false, true)
  table.sort(dirs)
  for i = #dirs, 1, -1 do
    versions[#versions + 1] = vim.fn.fnamemodify(dirs[i], ":t")
  end
  for _, version in ipairs(versions) do
    for _, layout in ipairs(layouts) do
      local path = home .. layout:format(version)
      if vim.fn.executable(path) == 1 then
        return path
      end
    end
  end
  local user_bin = home .. "/.raku/bin/" .. name
  if vim.fn.executable(user_bin) == 1 then
    return user_bin
  end
  return nil
end

local function raku_bin()
  return vim.env.RAKU or raku_tool("raku")
end

local function zef_bin()
  return vim.env.ZEF or raku_tool("zef")
end

local function raku_cmd(check)
  local bin = raku_bin()
  if not bin then
    return nil
  end
  local flags = "-Ilib"
  local r = root()
  if vim.fn.isdirectory(r .. "/t/lib") == 1 then
    flags = flags .. " -It/lib"
  end
  if check then
    flags = flags .. " -c"
  end
  return ("%s %s %s"):format(vim.fn.shellescape(bin), flags, vim.fn.shellescape(file()))
end

local function compile()
  local l = lang()
  if l == "perl" then
    run(in_dir(root(), perl_cmd(true)))
  elseif l == "raku" then
    local cmd = raku_cmd(true)
    if cmd then
      run(cmd)
    else
      notify("raku not found: install rakudo or set $RAKU")
    end
  elseif l == "zig" then
    run((zig_cmd(false)))
  elseif l == "c3" then
    run(c3_cmd(false))
  elseif l == "swift" then
    run((swift_cmd(false)))
  elseif l then
    run((cc_cmd(false)))
  else
    notify("No compiler for this file type")
  end
end

local function compile_debug()
  local l = lang()
  if l == "perl" or l == "raku" then
    notify("Debug builds are only available for C/C++, Zig, C3 and Swift")
  elseif l == "zig" then
    run((zig_cmd(true)))
  elseif l == "c3" then
    run(c3_cmd(true))
  elseif l == "swift" then
    run((swift_cmd(true)))
  elseif l then
    run((cc_cmd(true)))
  else
    notify("No compiler for this file type")
  end
end

local function run_current()
  local l = lang()
  if l == "perl" then
    local r = root()
    if vim.fn.fnamemodify(file(), ":e") == "t" then
      run(in_dir(r, "prove " .. perl_prove_opts(r, true) .. " " .. vim.fn.shellescape(file())))
    else
      run(in_dir(r, perl_cmd()))
    end
  elseif l == "raku" then
    local cmd = raku_cmd(false)
    if cmd then
      run(cmd)
    else
      notify("raku not found: install rakudo or set $RAKU")
    end
  elseif l == "zig" then
    run("zig run " .. vim.fn.shellescape(file()))
  elseif l == "c3" then
    if c3_project() then
      run(in_dir(root(), "c3c run"))
    else
      run("c3c -O2 compile-run " .. vim.fn.shellescape(file()))
    end
  elseif l == "swift" then
    local cmd, out = swift_cmd(false)
    run(cmd .. " && " .. vim.fn.shellescape(out))
  elseif l then
    local cmd, out = cc_cmd(false)
    run(cmd .. " && " .. vim.fn.shellescape(out))
  else
    notify("Nothing to run for this file type")
  end
end

local function build()
  local r = root()
  local cmd
  if vim.fn.filereadable(r .. "/Makefile.PL") == 1 then
    cmd = "perl Makefile.PL && make"
  elseif vim.fn.filereadable(r .. "/Build.PL") == 1 then
    cmd = "perl Build.PL && ./Build"
  elseif vim.fn.filereadable(r .. "/build.sh") == 1 then
    cmd = "./build.sh"
  elseif vim.fn.filereadable(r .. "/build.zig") == 1 then
    cmd = "zig build"
  elseif vim.fn.filereadable(r .. "/Package.swift") == 1 then
    cmd = vim.fn.shellescape(swift.tool("swift")) .. " build"
  elseif vim.fn.filereadable(r .. "/project.json") == 1 then
    cmd = "c3c build"
  elseif vim.fn.filereadable(r .. "/Makefile") == 1 then
    cmd = "make"
  elseif vim.fn.filereadable(r .. "/CMakeLists.txt") == 1 then
    cmd = "cmake -S . -B build && cmake --build build"
  elseif vim.fn.filereadable(r .. "/meson.build") == 1 then
    cmd = "meson setup build && meson compile -C build"
  elseif vim.fn.filereadable(r .. "/dist.ini") == 1 or vim.fn.filereadable(r .. "/cpanfile") == 1 then
    cmd = perl_build_cmd(r)
    if not cmd then
      notify("Perl build tool not found: install Dist::Zilla, cpanminus or Carton")
      return
    end
  elseif vim.fn.filereadable(r .. "/META6.json") == 1 then
    local zef = zef_bin()
    if not zef then
      notify("zef not found: install zef or set $ZEF")
      return
    end
    cmd = ("%s build ."):format(vim.fn.shellescape(zef))
  end
  if not cmd then
    notify("No build system found")
    return
  end
  run(in_dir(r, cmd))
end

local function test()
  local l = lang()
  local r = root()
  if vim.fn.filereadable(r .. "/build.zig") == 1 then
    run(in_dir(r, "zig build test"))
    return
  end
  if l == "zig" then
    run("zig test " .. vim.fn.shellescape(file()))
    return
  end
  if vim.fn.filereadable(r .. "/Package.swift") == 1 then
    run(in_dir(r, vim.fn.shellescape(swift.tool("swift")) .. " test"))
    return
  end
  if l == "swift" then
    notify("No Swift package found (missing Package.swift)")
    return
  end
  if l == "c3" or vim.fn.filereadable(r .. "/project.json") == 1 then
    if c3_project() then
      run(in_dir(r, "c3c test"))
    else
      run("c3c compile-test " .. vim.fn.shellescape(file()))
    end
    return
  end
  if l == "raku" or vim.fn.filereadable(r .. "/META6.json") == 1 then
    local bin = raku_bin()
    if not bin then
      notify("raku not found: install rakudo or set $RAKU")
      return
    end
    local p6 = vim.fn.executable("prove6") == 1 and "prove6" or raku_tool("prove6")
    local ext = file() and vim.fn.fnamemodify(file(), ":e"):lower()
    if ext == "rakutest" or (ext == "t" and l == "raku") then
      run(in_dir(r, ("%s -Ilib %s"):format(vim.fn.shellescape(bin), vim.fn.shellescape(file()))))
    elseif p6 then
      run(in_dir(r, ("%s -Ilib t"):format(vim.fn.shellescape(p6))))
    elseif vim.fn.isdirectory(r .. "/t") == 1 then
      -- Without prove6, run each test file; Raku tests print TAP and
      -- `done-testing` sets a non-zero exit on failure.
      run(
        in_dir(
          r,
          ('for f in t/*.rakutest; do %s -Ilib "$f" || exit 1; done'):format(vim.fn.shellescape(bin))
        )
      )
    else
      notify("No Raku tests found (no t/*.rakutest and no prove6)")
    end
    return
  end
  if l == "perl" or perl_project(r) then
    local ext = file() and vim.fn.fnamemodify(file(), ":e"):lower()
    local dzil
    if vim.fn.filereadable(r .. "/dist.ini") == 1 then
      dzil = perl_tool("dzil")
    end
    if ext == "t" then
      run(in_dir(r, "prove " .. perl_prove_opts(r, true) .. " " .. vim.fn.shellescape(file())))
    elseif dzil then
      run(in_dir(r, dzil .. " test"))
    elseif vim.fn.isdirectory(r .. "/t") == 1 then
      run(in_dir(r, "prove " .. perl_prove_opts(r, false) .. " t"))
    else
      run(in_dir(r, "prove " .. perl_prove_opts(r, false)))
    end
    return
  end
  if vim.fn.filereadable(r .. "/CMakeLists.txt") == 1 then
    run(in_dir(r, "([ -d build ] || cmake -S . -B build) && cmake --build build && ctest --test-dir build --output-on-failure"))
  elseif vim.fn.filereadable(r .. "/Makefile") == 1 then
    run(in_dir(r, "make test"))
  else
    notify("No test runner found")
  end
end

vim.keymap.set("n", "<leader>cc", compile, { desc = "Compile / syntax check" })
vim.keymap.set("n", "<leader>cb", build, { desc = "Build project" })
vim.keymap.set("n", "<leader>cd", compile_debug, { desc = "Compile with debug symbols" })
vim.keymap.set("n", "<leader>cr", run_current, { desc = "Run" })
vim.keymap.set("n", "<leader>ct", test, { desc = "Run tests" })

return M
