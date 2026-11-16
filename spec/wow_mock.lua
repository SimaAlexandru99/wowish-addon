-- Minimal Mainline-family WoW API mock for busted. Only what the addon calls.
-- Reset with mock.reset() before each test; load the addon with mock.load(files).
local mock = {}

function mock.reset()
  mock.frames, mock.timers, mock.combat = {}, {}, false
  _G.WowishDB = nil

  _G.CreateFrame = function()
    local f = { events = {}, scripts = {} }
    function f:RegisterEvent(ev) self.events[ev] = true end
    function f:UnregisterEvent(ev) self.events[ev] = nil end
    function f:SetScript(name, fn) self.scripts[name] = fn end
    mock.frames[#mock.frames + 1] = f
    return f
  end
  _G.C_Timer = { After = function(_, fn) mock.timers[#mock.timers + 1] = fn end }
  _G.InCombatLockdown = function() return mock.combat end
  _G.UnitAffectingCombat = function() return mock.combat end
end

-- Fire an event on every frame registered for it (as the client does).
function mock.fire(event, ...)
  for _, f in ipairs(mock.frames) do
    if f.events[event] and f.scripts.OnEvent then f.scripts.OnEvent(f, event, ...) end
  end
end

-- Run pending C_Timer callbacks (one "tick"); returns how many ran.
function mock.flush()
  local due = mock.timers
  mock.timers = {}
  for _, fn in ipairs(due) do fn() end
  return #due
end

-- Load addon files in TOC order with the (addonName, ns) varargs the client passes.
function mock.load(files, addonName)
  local ns = {}
  for _, path in ipairs(files) do
    local chunk = assert(loadfile(path))
    chunk(addonName or "Wowish", ns)
  end
  return ns
end

return mock
