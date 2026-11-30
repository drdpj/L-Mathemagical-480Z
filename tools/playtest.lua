-- MAME autoboot script: play L from a command script, typing each command when the game is idle.
-- Needs a TEST=1 build, whose input loops read the string "@@IDLE@@" while waiting for a key.
-- Environment:
--   L_BOOT    command typed at the CP/M prompt (e.g. "BASICSG2 LGAME")
--   L_SCRIPT  file of commands, one per line ('#' lines are ignored)
--   L_LOG     transcript file: the text screen each time the game waits for a command
--   L_SNAP    if set, also take a snapshot at each prompt
local machine = manager.machine
local cpu = machine.devices[":maincpu"]
local prog, iosp = cpu.spaces["program"], cpu.spaces["io"]
local function now() return machine.time:as_double() end

local fields = {}
for _, port in pairs(machine.ioport.ports) do
  for name, f in pairs(port.fields) do fields[name] = f end
end
local KEY = {}
for _, f in ipairs({": *", "[ {", "] }", "/ ?", "@ `", "^ ~", "; +", ", <", "- =", ". >", "0 _", "1 !",
                    '2 "', "3 #", "4 $", "5 %", "6 &", "7 '", "8 (", "9 )"}) do
  KEY[f:sub(1, 1)] = { f, false }
  KEY[f:sub(3, 3)] = { f, true }
end
for c in ("abcdefghijklmnopqrstuvwxyz"):gmatch(".") do
  KEY[c] = { c .. " " .. c:upper(), false }
  KEY[c:upper()] = KEY[c]
end
KEY[" "] = { "Space", false }
KEY["\n"] = { "Carriage Return", false }

local cmds = {}
for line in io.lines(os.getenv("L_SCRIPT")) do
  if not line:match("^%s*#") and line:match("%S") then cmds[#cmds + 1] = line end
end
local log = assert(io.open(os.getenv("L_LOG"), "w"))

local function screen()
  local rows = {}
  for r = 0, 23 do
    local s = {}
    for c = 0, 39 do
      local ch = iosp:read_u8((c << 8) | r) & 0x7f
      s[#s + 1] = (ch >= 32 and ch < 127) and string.char(ch) or " "
    end
    rows[#rows + 1] = (table.concat(s):gsub("%s+$", ""))
  end
  return rows
end

-- boot: press B for the boot menu, then type the command at the CP/M prompt
local queue, boot_at = {}, 11.0
local function enqueue(text, t0, step)
  local t = t0
  for ch in text:gmatch(".") do
    queue[#queue + 1] = { t, ch }
    t = t + step
  end
  return t
end
queue[1] = { 2.0, "b" }
enqueue(os.getenv("L_BOOT") .. "\n", boot_at, 0.3)

local stall_next, last_prompt = 0, 0
local mark, last_idle, idle_since, ci, wait_until = nil, -1, nil, 1, 0
local held, release_at, shift_held, pending, press_at = nil, 0, false, nil, 0
local function press(ch)
  local k = KEY[ch]
  if not k then print("playtest: no key for " .. ch); return end
  if k[2] then
    -- Shift goes down first: pressed together, the keyboard scan can see the key unshifted
    fields["Shift"]:set_value(1); shift_held = true
    pending, press_at = fields[k[1]], now() + 0.05
    held, release_at = pending, now() + 0.13
  else
    fields[k[1]]:set_value(1)
    held, release_at = fields[k[1]], now() + 0.06
  end
end

-- L_MARKS="lo-hi" (hex): only use marker copies in that range. BBC BASIC copies strings through its
-- string accumulator (ACCS), so a copy found there is read by every string operation, not just the
-- input loop; give the program's address range (PAGE to TOP) instead.
local mark_lo, mark_hi = 0x0100, 0xF000
do
  local lo, hi = string.match(os.getenv("L_MARKS") or "", "(%x+)-(%x+)")
  if lo then mark_lo, mark_hi = tonumber(lo, 16), tonumber(hi, 16) end
end
local function find_marks()
  local pat, found = "@@IDLE@@", {}
  for a = mark_lo, mark_hi do
    if prog:read_u8(a) == 64 and prog:read_u8(a + 1) == 64 and prog:read_u8(a + 2) == 73 then
      local ok = true
      for i = 1, #pat do
        if prog:read_u8(a + i - 1) ~= pat:byte(i) then ok = false; break end
      end
      if ok then found[#found + 1] = a end
    end
  end
  return found
end
pt_taps, tapped = {}, {}

local scan_at, done = 30, false
pt_frame = emu.add_machine_frame_notifier(function()
  local t = now()
  if pending and t > press_at then pending:set_value(1); pending = nil end
  if held and t > release_at then
    held:set_value(0); held = nil
    if shift_held then fields["Shift"]:set_value(0); shift_held = false end
    return
  end
  if held then return end
  -- after the last command the game may end without another prompt: dump the screen and stop
  if final_at and t > final_at and not done then
    done = true
    log:write(string.format("==== %.1f s, after the last command\n", t))
    log:write(table.concat(screen(), "\n") .. "\n"); log:close()
    if os.getenv("L_SNAP") then machine.video:snapshot() end
    print("playtest: script finished"); machine:exit()
    return
  end
  if #queue > 0 then
    if t > queue[1][1] then press(table.remove(queue, 1)[2]) end
    return
  end
  -- keep looking for marker copies: the program may still be loading when the first one turns up
  if t > scan_at then
    scan_at = t + 5
    for _, a in ipairs(find_marks()) do
      if not tapped[a] then
        tapped[a] = true
        print(string.format("playtest: marker at %04X", a))
        pt_taps[#pt_taps + 1] = prog:install_read_tap(a + 3, a + 3, "idle" .. a, function() last_idle = now() end)
        mark = a
      end
    end
  end
  if not mark then return end
  -- idle = the input loop has read the marker within the last 0.25 s, continuously for 0.6 s
  -- no prompt for a long time: dump the screen every 5 minutes so a crash or hang can be seen
  if last_prompt > 0 and t - last_prompt > 120 and t > stall_next then
    stall_next = t + 300
    log:write(string.format("==== %.1f s, STALLED before command %d\n", t, ci))
    log:write(table.concat(screen(), "\n") .. "\n")
    log:flush()
  end
  local idle = (t - last_idle) < 0.25
  if not idle then idle_since = nil; return end
  idle_since = idle_since or t
  if t < wait_until or t - idle_since < 0.6 then return end
  local rows = screen()
  last_prompt = t
  log:write(string.format("==== %.1f s, before command %d: %s\n", t, ci, cmds[ci] or "(end)"))
  log:write(table.concat(rows, "\n") .. "\n")
  log:flush()
  if os.getenv("L_SNAP") then machine.video:snapshot() end
  -- random events: a Drogo guard or the captain shows "the number N." (a square); answer its root
  -- (the challenge ends "...the number N.", then a blank line and the ">>" prompt)
  local last = 24
  while last > 1 and rows[last] == "" do last = last - 1 end
  local sq = last > 2 and rows[last]:match("^%s*>>%s*$") and rows[last - 2]:match("the number (%d+)%.$")
  if sq then
    local r = math.floor(math.sqrt(tonumber(sq)) + 0.5)
    if r * r == tonumber(sq) and last_sq_t ~= t then
      log:write(string.format("==== (answering the square root %d)\n", r))
      enqueue(tostring(r) .. "\n", t, 0.12)
      wait_until, idle_since, last_sq_t = t + 1.5, nil, t
      return
    end
  end
  if ci > #cmds then
    if not done then done = true; print("playtest: script finished"); machine:exit() end
    return
  end
  enqueue(cmds[ci] .. "\n", t, 0.12)
  ci = ci + 1
  if ci > #cmds then final_at = t + 90 end
  wait_until = t + #cmds[ci - 1] * 0.12 + 1.0
  idle_since = nil
end)
