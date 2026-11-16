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

  -- Player state the rules read. Tests overwrite these fields.
  mock.level, mock.xp, mock.xpMax = 21, 500, 1000
  mock.questLog = {}      -- entries as C_QuestLog.GetInfo returns them; set .complete / .tagID for tests
  mock.talents = { false, 0, 0 }
  mock.bags = {}          -- [bag] = { slots = n, free = n, family = n }
  _G.UnitLevel = function() return mock.level end
  _G.UnitXP = function() return mock.xp end
  _G.UnitXPMax = function() return mock.xpMax end
  local function byQuestID(id)
    for _, e in ipairs(mock.questLog) do if e.questID == id then return e end end
  end
  _G.C_QuestLog = {
    GetNumQuestLogEntries = function() return #mock.questLog end,
    GetInfo = function(i) return mock.questLog[i] end,
    IsComplete = function(id) return (byQuestID(id) or {}).complete == true end,
    GetQuestTagInfo = function(id)
      local e = byQuestID(id)
      if e and e.tagID then return { tagID = e.tagID, tradeskillLineID = e.tradeskillLineID } end
    end,
  }
  _G.C_ClassTalents = { HasUnspentTalentPoints = function() return unpack(mock.talents) end }
  _G.C_Container = {
    GetContainerNumSlots = function(bag) return (mock.bags[bag] or {}).slots or 0 end,
    GetContainerNumFreeSlots = function(bag)
      local b = mock.bags[bag] or {}
      return b.free or 0, b.family or 0
    end,
  }
end

-- Quest log helpers: header("Zone"), quest(id, title, level, opts)
function mock.header(title) return { title = title, isHeader = true } end
function mock.quest(id, title, level, opts)
  local e = { questID = id, title = title, level = level }
  for k, v in pairs(opts or {}) do e[k] = v end
  return e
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
