-- Wowish locale table. Keys are the English text; a missing translation falls back to the key.
-- Translations (roRO, chosen in settings) arrive in slice 5c.
local _, ns = ...

ns.L = setmetatable({}, { __index = function(_, key) return key end })
