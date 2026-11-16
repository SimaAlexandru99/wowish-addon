# Wowish — DESIGN (faza 0, prototip privat)

**Scop:** addon pasiv pentru WoW Forever (1.60.1, TOC 16001) care, în afara luptei, spune „ce fac acum”
pe baza stării personajului (nu ghid liniar) și poate pune un waypoint în TomTom la cerere.

## Arhitectură
```
joc ──SavedVariables──► wow/wow_export.py ──► char.json
                                              │
QuestieDB (local, doar citit) ──► questie_local.py
items_20-30_forever.md ─────────────────────► wowish_engine.py ──► data/suggestions.json
                                                                       │
                                                         gen_data.py ──► addon/Wowish/Wowish_Data.lua
                                                                       │
                                     în joc: Wowish.lua ─ /wowish, /wowish go N ─► TomTom:AddWaypoint
```
- **Faza 0:** motorul de reguli e în Python; addonul doar afișează datele generate (vechimea lor e vizibilă).
- **Țintă:** aceleași reguli ca tabele Lua în addon, evaluate pe API-ul clientului (C_QuestLog, C_Traits,
  C_SkillInfo, bags) la evenimente în afara luptei. Python rămâne pentru date statice (iteme, plan talente).

## Schema unei reguli
| câmp | sens |
|---|---|
| `id` | stabil, ex. `a_turnin`, `d_ammo` |
| `when` | condiție pe starea personajului (câmpuri char.json: `character.level`, `quest_log.current.quests[].complete`, `talents.unspent_points`, `bags[]`, `skills[]`, `equipment.ranged`) |
| `priority` | 0–100; ordonare descrescătoare; max 2 sfaturi „predă quest” în top 5 |
| `what` / `why` | text scris de noi: ce faci + de ce contează |
| `waypoint` | opțional `{map (uiMapId), x, y (0..1), title}`; **doar** din date locale verificabile, altfel `null` + `waypoint_status = "lipsește coordonate: …"` |
| `sources` | de unde vine fiecare fapt (câmp char.json, fișier local) |

Reguli faza 0 (Hunter 20–30): a) quest-uri gata de predat, grupate pe hartă; b) puncte de talent
necheltuite / următorul punct din planul 22–30; c) upgrade ranged (quest > vendor > drop cu rată mare,
exclude quest-uri deja făcute); d) muniție nouă la 25; e) Fishing doar dacă trainerul e în drum;
f) zona cu cele mai multe quest-uri deschise la nivelul tău; g) bagaje pline / bancă necitită.

## Coordonate
QuestieDB Forever („baked”): fiecare entitate e în TOC ca `## X-<Npc|Quest|Item|Object>-<id>-<câmp>: base64(CBOR)`;
NPC câmp 7 = spawns `{areaId: [[x,y],…]}` în procente; `areaIdToUiMapId.lua` dă uiMapId pentru TomTom.
Folosim un punct doar dacă entitatea are **un singur** spawn. Corecțiile statice sunt deja incluse în TOC.
Datele QuestieDB nu se copiază în repo (licență ambiguă); în faza 0 doar punctele folosite ajung în fișierele generate (private).

## Ce NU face
- Nimic în luptă: fereastra se ascunde la `PLAYER_REGEN_DISABLED`, comenzile refuză dacă
  `InCombatLockdown()`/`UnitAffectingCombat("player")`. Fără „next best action”, fără rotație.
- Fără automatizare de input (fără CastSpell/UseAction/secure buttons), fără rețea, fără scriere în alte addonuri.
- Waypoint doar la comanda explicită `/wowish go N`, ne-persistent.
- Text propriu; nu copiem ghiduri (Icy Veins, Wowhead, Maxroll, Guidelime).

Licență cod: GPL-3.0-or-later.
