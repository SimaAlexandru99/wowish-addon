std = "lua51"
max_line_length = 120
exclude_files = { "addon/Wowish/Wowish_Data.lua", ".luarocks", "lua_modules" }

-- Globals the addon defines (SavedVariables, slash command glue).
globals = { "WowishDB", "SLASH_WOWISH1", "SlashCmdList", "UISpecialFrames", "Wowish_OnAddonCompartmentClick" }

-- WoW client API (Mainline family / Forever) the addon reads. Extend when a new call is added.
read_globals = {
  "CreateFrame", "C_Timer", "InCombatLockdown", "UnitAffectingCombat", "UnitName",
  "UnitLevel", "UnitXP", "UnitXPMax", "C_QuestLog", "C_ClassTalents", "C_Container",
  "C_Map", "C_SuperTrack", "UiMapPoint",
  "UnitClass", "UnitFactionGroup", "GetInventoryItemID", "INVSLOT_RANGED", "C_Item", "Enum",
  "DEFAULT_CHAT_FRAME", "UIParent", "TomTom", "time", "strtrim",
  "ButtonFrameTemplate_HidePortrait", "ButtonFrameTemplate_HideButtonBar",
}

files["spec/**/*.lua"] = { std = "+busted", globals = { "_G" } }
