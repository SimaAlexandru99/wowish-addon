-- Wowish: out-of-combat advisor (phase 0 private prototype).
-- Copyright (C) 2026 Sima. License: GPL-3.0-or-later (see LICENSE in the repo root).
-- Passive: reads Wowish_Data (generated outside the game), shows text, optionally sets a
-- TomTom waypoint on explicit command. No input automation, nothing runs in combat.

local ADDON = ...
local PREFIX = "|cff33ff99Wowish|r: "
local frame, textFS
local currentUid -- TomTom waypoint table returned by TomTom:AddWaypoint

local function say(msg)
  if DEFAULT_CHAT_FRAME then DEFAULT_CHAT_FRAME:AddMessage(PREFIX .. tostring(msg)) end
end

local function safe(fn, ...)
  local ok, err = pcall(fn, ...)
  if not ok then say("eroare: " .. tostring(err)) end
  return ok
end

local function inCombat()
  if InCombatLockdown and InCombatLockdown() then return true end
  if UnitAffectingCombat and UnitAffectingCombat("player") then return true end
  return false
end

local function data()
  local d = Wowish_Data
  if type(d) ~= "table" or type(d.suggestions) ~= "table" then return nil end
  return d
end

local function ageText(epoch)
  if type(epoch) ~= "number" or not time then return "vechime necunoscuta" end
  local s = time() - epoch
  if s < 0 then return "din viitor (ceas?)" end
  if s < 3600 then return string.format("acum %d min", math.floor(s / 60)) end
  if s < 86400 then return string.format("acum %.1f h", s / 3600) end
  return string.format("acum %.1f zile", s / 86400)
end

local function charMismatch(d)
  local name = UnitName and UnitName("player")
  local want = d.character and d.character.name
  if not name or not want then return false end
  -- export name may carry a suffix ("Name Suffix"); a bare prefix ("Chi" vs "Chimix") is another character
  return not (want == name or want:sub(1, #name + 1) == name .. " ")
end

local function render()
  local d = data()
  if not d then return "Lipseste Wowish_Data (ruleaza wowish_engine.py + gen_data.py)." end
  local lines = {}
  local c = d.character or {}
  lines[#lines + 1] = string.format("%s, nivel %s. Date generate %s; export personaj %s.",
    tostring(c.name), tostring(c.level), ageText(d.generated_epoch), ageText(d.char_exported_epoch))
  if charMismatch(d) then
    lines[#lines + 1] = "|cffff6060Atentie: datele sunt pentru alt personaj.|r"
  end
  for i, s in ipairs(d.suggestions) do
    local wp = s.waypoint and string.format(" |cff80c0ff[/wowish go %d: %s %.1f,%.1f]|r", i,
      tostring(s.waypoint.zone or s.waypoint.map), s.waypoint.x * 100, s.waypoint.y * 100)
      or " |cff808080[fara waypoint]|r"
    lines[#lines + 1] = string.format("\n|cffffd100%d.|r %s%s\n|cffaaaaaaDe ce:|r %s",
      i, tostring(s.what), wp, tostring(s.why))
  end
  return table.concat(lines, "\n")
end

local function buildFrame()
  if frame then return frame end
  frame = CreateFrame("Frame", "WowishFrame", UIParent, "BasicFrameTemplateWithInset")
  frame:SetSize(480, 420)
  frame:SetPoint("CENTER")
  frame:SetFrameStrata("DIALOG")
  frame:SetMovable(true)
  frame:EnableMouse(true)
  frame:RegisterForDrag("LeftButton")
  frame:SetScript("OnDragStart", frame.StartMoving)
  frame:SetScript("OnDragStop", frame.StopMovingOrSizing)
  frame:SetClampedToScreen(true)
  if frame.TitleText then frame.TitleText:SetText("Wowish - ce fac acum") end
  textFS = frame:CreateFontString(nil, "OVERLAY", "GameFontHighlightSmall")
  textFS:SetPoint("TOPLEFT", 14, -32)
  textFS:SetWidth(452)
  textFS:SetJustifyH("LEFT")
  textFS:SetJustifyV("TOP")
  if UISpecialFrames then table.insert(UISpecialFrames, "WowishFrame") end -- ESC closes
  frame:Hide()
  return frame
end

local function show()
  if inCombat() then say("in lupta: sfaturile sunt oprite. Incearca dupa lupta.") return end
  buildFrame()
  textFS:SetText(render())
  frame:Show()
end

local function clearWaypoint(quiet)
  if currentUid and TomTom and TomTom.RemoveWaypoint then
    TomTom:RemoveWaypoint(currentUid)
    if not quiet then say("waypoint sters.") end
  elseif not quiet then
    say("niciun waypoint Wowish activ.")
  end
  currentUid = nil
end

local function go(n)
  if inCombat() then say("in lupta: comanda e oprita.") return end
  local d = data()
  local s = d and d.suggestions[n]
  if not s then say("nu exista sfatul " .. tostring(n) .. ".") return end
  local w = s.waypoint
  if not w then say("sfatul " .. n .. " nu are coordonate (" .. tostring(s.waypoint_status) .. ").") return end
  if not (TomTom and TomTom.AddWaypoint) then
    say(string.format("TomTom nu e incarcat. Coordonate: %s %.1f, %.1f", tostring(w.zone or w.map), w.x * 100, w.y * 100))
    return
  end
  clearWaypoint(true)
  currentUid = TomTom:AddWaypoint(w.map, w.x, w.y, {
    title = w.title, from = "Wowish", persistent = false,
    minimap = true, world = true, crazy = true,
  })
  say(string.format("waypoint %d: %s (%s %.1f, %.1f)", n, tostring(w.title), tostring(w.zone or w.map), w.x * 100, w.y * 100))
end

local function onSlash(msg)
  msg = (msg or ""):lower():gsub("^%s+", ""):gsub("%s+$", "")
  local n = msg:match("^go%s+(%d+)$")
  if msg == "" or msg == "show" then
    show()
  elseif n then
    go(tonumber(n))
  elseif msg == "clear" then
    clearWaypoint(false)
  else
    say("/wowish (fereastra), /wowish go N (waypoint TomTom), /wowish clear")
  end
end

local function loginSummary()
  local d = data()
  if not d then say("lipsesc datele generate (Wowish_Data).") return end
  local first = d.suggestions[1]
  local head = first and tostring(first.what) or "niciun sfat"
  if #head > 90 then head = head:sub(1, 87) .. "..." end
  say(string.format("%d sfaturi, date %s. #1: %s  (/wowish)", #d.suggestions, ageText(d.generated_epoch), head))
  if charMismatch(d) then say("atentie: datele sunt pentru " .. tostring(d.character.name) .. ".") end
end

SLASH_WOWISH1 = "/wowish"
SlashCmdList.WOWISH = function(msg) safe(onSlash, msg) end

local ev = CreateFrame("Frame")
ev:RegisterEvent("PLAYER_LOGIN")
ev:RegisterEvent("PLAYER_REGEN_DISABLED")
ev:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" then
    safe(loginSummary)
  elseif event == "PLAYER_REGEN_DISABLED" then
    safe(function() if frame and frame:IsShown() then frame:Hide() end end)
  end
end)
