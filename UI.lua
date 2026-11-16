-- Wowish main window, slash command, Addon Compartment entry and login line.
-- Copyright (C) 2026 Wowish authors. License: GPL-3.0-or-later (see LICENSE).
-- Native Blizzard templates only (ButtonFrameTemplate etc., used the same way by Forever addons).
-- Nothing opens on its own except the optional one-line chat summary at login.
local _, ns = ...
local L = ns.L

local WIDTH, GAP = 460, 6
local MIN_HEIGHT, MAX_HEIGHT, CHROME = 230, 560, 92 -- the window grows with its cards; title+footer = CHROME
local ICONS = {
  quest = "Interface\\GossipFrame\\ActiveQuestIcon",
  talent = "Interface\\Icons\\INV_Misc_Book_11",
  bags = "Interface\\Icons\\INV_Misc_Bag_08",
  ammo = "Interface\\Icons\\INV_Ammo_Arrow_02",
  zone = "Interface\\Icons\\INV_Misc_Map_01",
  trainer = "Interface\\Icons\\INV_Misc_Book_09",
}

ns.dismissed = {} -- [suggestion id] = text when hidden; the tip returns once its text changes

function ns.Say(msg)
  if DEFAULT_CHAT_FRAME then DEFAULT_CHAT_FRAME:AddMessage("|cff33ff99Wowish|r: " .. tostring(msg)) end
end

-- Suggestions the player has not hidden this session.
function ns.Visible()
  local out = {}
  for _, s in ipairs(ns.suggestions) do
    if ns.dismissed[s.id] ~= s.what then out[#out + 1] = s end
  end
  return out
end

function ns.AgeText(t)
  if not t then return L["not updated yet"] end
  local s = math.max(0, time() - t)
  if s < 60 then return L["updated just now"] end
  return string.format(L["updated %d min ago"], math.floor(s / 60))
end

local frame, content, sub, empty, hint, settingsButton
local cards = {}

local function savePosition()
  local point, _, relPoint, x, y = frame:GetPoint()
  ns.db.pos = { point, relPoint, x, y }
end

function ns.ApplyLayout()
  if not frame then return end
  frame:SetScale(ns.db.scale or 1)
  frame:ClearAllPoints()
  local p = ns.db.pos
  if p then frame:SetPoint(p[1], UIParent, p[2], p[3], p[4]) else frame:SetPoint("CENTER") end
end

local function newCard(i)
  local c = CreateFrame("Frame", nil, content, "BackdropTemplate")
  c:SetBackdrop({ bgFile = "Interface\\Tooltips\\UI-Tooltip-Background",
    edgeFile = "Interface\\Tooltips\\UI-Tooltip-Border", edgeSize = 12,
    insets = { left = 3, right = 3, top = 3, bottom = 3 } })
  c:SetBackdropColor(0, 0, 0, 0.45)
  c:SetBackdropBorderColor(0.4, 0.4, 0.4)
  c:SetWidth(WIDTH - 50)
  c.icon = c:CreateTexture(nil, "ARTWORK")
  c.icon:SetSize(28, 28)
  c.icon:SetPoint("TOPLEFT", 8, -8)
  c.hide = CreateFrame("Button", nil, c, "UIPanelCloseButton")
  c.hide:SetSize(22, 22)
  c.hide:SetPoint("TOPRIGHT", -2, -2)
  c.go = CreateFrame("Button", nil, c, "UIPanelButtonTemplate")
  c.go:SetSize(84, 20)
  c.go:SetPoint("TOPRIGHT", c.hide, "TOPLEFT", -2, -1)
  c.what = c:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  c.what:SetJustifyH("LEFT")
  c.what:SetPoint("TOPLEFT", c.icon, "TOPRIGHT", 8, 0)
  c.why = c:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  c.why:SetJustifyH("LEFT")
  c.why:SetPoint("TOPLEFT", c.what, "BOTTOMLEFT", 0, -3)
  c:EnableMouse(true)
  c:SetScript("OnLeave", function() GameTooltip:Hide() end)
  cards[i] = c
  return c
end

local function fillCard(c, i, s)
  c.icon:SetTexture(ICONS[s.kind] or ICONS.quest)
  local textWidth = (WIDTH - 50) - 52 - (s.waypoint and 112 or 26)
  c.what:SetWidth(textWidth)
  c.why:SetWidth(textWidth)
  c.go:SetText(L["Waypoint"])
  c.what:SetText(string.format("|cffffd100%d.|r %s", i, s.what)) -- same number as /wowish go N
  c.why:SetText(s.why or "")
  if i == 1 then c:SetBackdropBorderColor(1, 0.82, 0) else c:SetBackdropBorderColor(0.4, 0.4, 0.4) end
  c:SetScript("OnEnter", function(self) -- full text: the card shortens long lists
    GameTooltip:SetOwner(self, "ANCHOR_RIGHT")
    GameTooltip:AddLine(s.what, 1, 1, 1, true)
    for _, line in ipairs(s.details or {}) do GameTooltip:AddLine(line, 0.8, 0.8, 0.8, true) end
    GameTooltip:Show()
  end)
  c.go:SetShown(s.waypoint ~= nil)
  c.go:SetScript("OnClick", function() ns.Go(i) end)
  c.hide:SetScript("OnClick", function()
    ns.dismissed[s.id] = s.what
    ns.NotifyChanged() -- window, minimap badge and next-tip bar follow
  end)
  local h = math.max(44, c.what:GetStringHeight() + c.why:GetStringHeight() + 22)
  c:SetHeight(h)
  return h
end

local function build()
  if frame then return frame end
  frame = CreateFrame("Frame", "WowishFrame", UIParent, "ButtonFrameTemplate")
  if ButtonFrameTemplate_HidePortrait then ButtonFrameTemplate_HidePortrait(frame) end
  if ButtonFrameTemplate_HideButtonBar then ButtonFrameTemplate_HideButtonBar(frame) end
  frame:SetSize(WIDTH, MIN_HEIGHT)
  frame:SetFrameStrata("DIALOG")
  frame:SetClampedToScreen(true)
  frame:SetMovable(true)
  frame:EnableMouse(true)
  frame:RegisterForDrag("LeftButton")
  frame:SetScript("OnDragStart", frame.StartMoving)
  frame:SetScript("OnDragStop", function(f)
    f:StopMovingOrSizing()
    savePosition()
  end)
  table.insert(UISpecialFrames, "WowishFrame") -- Escape closes it

  sub = frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  sub:SetPoint("TOPLEFT", 16, -30)
  local scroll = CreateFrame("ScrollFrame", nil, frame, "UIPanelScrollFrameTemplate")
  scroll:SetPoint("TOPLEFT", 10, -48)
  scroll:SetPoint("BOTTOMRIGHT", -30, 36)
  content = CreateFrame("Frame", nil, scroll)
  content:SetSize(WIDTH - 50, 1)
  scroll:SetScrollChild(content)

  empty = content:CreateFontString(nil, "OVERLAY", "GameFontHighlight")
  empty:SetPoint("TOP", 0, -40)
  empty:SetWidth(WIDTH - 80)

  hint = frame:CreateFontString(nil, "OVERLAY", "GameFontDisableSmall")
  hint:SetPoint("BOTTOMLEFT", 16, 14)
  if ns.OpenSettings then
    settingsButton = CreateFrame("Button", nil, frame, "UIPanelButtonTemplate")
    settingsButton:SetSize(90, 22)
    settingsButton:SetPoint("BOTTOMRIGHT", -12, 8)
    settingsButton:SetScript("OnClick", function() ns.OpenSettings() end)
  end
  ns.RefreshTexts()
  ns.ApplyLayout()
  frame:Hide()
  return frame
end

-- Static labels; called again when the language changes.
function ns.RefreshTexts()
  if not frame then return end
  if frame.SetTitle then frame:SetTitle(L["Wowish - what to do now"]) end
  empty:SetText(L["Nothing urgent right now."] .. "\n\n|cffaaaaaa" ..
    L["Tips appear here when something needs your attention."] .. "|r")
  hint:SetText(L["Hidden tips come back when things change."])
  if settingsButton then settingsButton:SetText(L["Settings"]) end
  ns.Render()
end

function ns.Render()
  if not (frame and frame:IsShown()) then return end
  local list = ns.Visible()
  local name, level = UnitName("player"), UnitLevel("player")
  sub:SetText(string.format(L["%s, level %d - %s"], tostring(name), level or 0, ns.AgeText(ns.updatedAt)))
  local y = 0
  for i, s in ipairs(list) do
    local c = cards[i] or newCard(i)
    c:ClearAllPoints()
    c:SetPoint("TOPLEFT", 0, -y)
    y = y + fillCard(c, i, s) + GAP
    c:Show()
  end
  for i = #list + 1, #cards do cards[i]:Hide() end
  empty:SetShown(#list == 0)
  content:SetHeight(math.max(y, 1))
  frame:SetHeight(math.min(MAX_HEIGHT, math.max(MIN_HEIGHT, y + CHROME))) -- scrolls only past MAX_HEIGHT
end
ns.OnSuggestionsUpdated(function() ns.Render() end)

function ns.Show()
  if ns.inCombat() then
    ns.Say(L["in combat: advice is paused. Try again after the fight."])
    return
  end
  build():Show()
  ns.Render()
  ns.RequestUpdate() -- show what we have now, refresh within a second (map may have changed)
end

function ns.Toggle()
  if frame and frame:IsShown() then frame:Hide() else ns.Show() end
end

function ns.IsShown()
  return frame ~= nil and frame:IsShown()
end

-- Waypoint for visible tip n (the number shown in the window and in /wowish go N).
function ns.Go(n)
  local s = ns.Visible()[n]
  if not s then return ns.Say(string.format(L["there is no tip %s."], tostring(n))) end
  local w = s.waypoint
  if not w then return ns.Say(string.format(L["tip %d has no known place."], n)) end
  local how = ns.SetWaypoint(w, w.title)
  if how == "combat" then
    ns.Say(L["in combat: waypoints are paused."])
  elseif how == "chat" then
    ns.Say(string.format(L["no waypoint addon or map pin available. Go to %s."], ns.FormatPlace(w)))
  else
    ns.Say(string.format(L["waypoint set: %s (%s)."], w.title, ns.FormatPlace(w)))
  end
end

local function onSlash(msg)
  msg = strtrim((msg or ""):lower())
  local n = msg:match("^go%s+(%d+)$")
  if msg == "" or msg == "show" then
    ns.Toggle()
  elseif n then
    ns.Go(tonumber(n))
  elseif msg == "clear" then
    ns.Say(ns.ClearWaypoint() and L["waypoint removed."] or L["no Wowish waypoint is set."])
  elseif msg == "welcome" and ns.ShowWelcome then
    ns.ShowWelcome()
  else
    ns.Say(L["/wowish (window), /wowish go N (waypoint), /wowish clear, /wowish welcome"])
  end
end

SLASH_WOWISH1 = "/wowish"
SlashCmdList.WOWISH = function(msg)
  local ok, err = xpcall(function() onSlash(msg) end, ns.report)
  if not ok then ns.Say("error: " .. tostring(err)) end
end

-- Addon Compartment (TOC: ## AddonCompartmentFunc) and the key binding (Bindings.xml) call this global.
function Wowish_OnAddonCompartmentClick()
  ns.Toggle()
end
BINDING_HEADER_WOWISH = "Wowish"
BINDING_NAME_WOWISH_TOGGLE = L["Open or close Wowish"]

-- Login line: once, after the first evaluation that follows login.
local loginPending = false
ns.OnSuggestionsUpdated(function(top)
  if not loginPending then return end
  loginPending = false
  if not ns.db.loginLine then return end
  if #top == 0 then
    ns.Say(L["nothing urgent right now. (/wowish)"])
  else
    ns.Say(string.format(L["%s. #1: %s (/wowish)"], ns.Count(#top, "tip"), top[1].what))
  end
end)

local events = CreateFrame("Frame")
events:RegisterEvent("PLAYER_LOGIN")
events:RegisterEvent("PLAYER_REGEN_DISABLED")
events:SetScript("OnEvent", function(_, event)
  if event == "PLAYER_LOGIN" then
    loginPending = true
  elseif frame and frame:IsShown() then -- combat started: get out of the way
    frame:Hide()
  end
end)
