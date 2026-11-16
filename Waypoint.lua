-- Wowish waypoints, only on an explicit player command: TomTom if loaded, else the client's own
-- user waypoint, else coordinates in chat. Never persistent, never in combat.
-- Copyright (C) 2026 Wowish authors. License: GPL-3.0-or-later (see LICENSE).
local _, ns = ...

local tomtomUid, nativeSet

function ns.FormatPlace(place)
  return string.format("%s %.1f, %.1f", ns.MapName(place.map), place.x * 100, place.y * 100)
end

function ns.ClearWaypoint()
  local cleared = false
  if tomtomUid and TomTom and TomTom.RemoveWaypoint then
    TomTom:RemoveWaypoint(tomtomUid)
    cleared = true
  end
  if nativeSet and C_Map and C_Map.ClearUserWaypoint then
    C_Map.ClearUserWaypoint() -- only the one we set; never touch a waypoint the player placed
    cleared = true
  end
  tomtomUid, nativeSet = nil, false
  return cleared
end

-- place = { map = uiMapId, x, y (0..1) }. Returns "tomtom", "native", "chat" or "combat".
function ns.SetWaypoint(place, title)
  if ns.inCombat() then return "combat" end
  ns.ClearWaypoint()
  if TomTom and TomTom.AddWaypoint then
    tomtomUid = TomTom:AddWaypoint(place.map, place.x, place.y, {
      title = title, from = "Wowish", persistent = false, minimap = true, world = true, crazy = true,
    })
    return "tomtom"
  end
  local M = C_Map
  if M and M.SetUserWaypoint and UiMapPoint and UiMapPoint.CreateFromCoordinates
      and (not M.CanSetUserWaypointOnMap or M.CanSetUserWaypointOnMap(place.map)) then
    local ok = pcall(M.SetUserWaypoint, UiMapPoint.CreateFromCoordinates(place.map, place.x, place.y))
    if ok then
      nativeSet = true
      if C_SuperTrack and C_SuperTrack.SetSuperTrackedUserWaypoint then
        pcall(C_SuperTrack.SetSuperTrackedUserWaypoint, true)
      end
      return "native"
    end
  end
  return "chat"
end
