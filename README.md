# Wowish (faza 0 — prototip privat)

Addon-consilier pentru WoW Forever: în afara luptei îți arată top 5 sfaturi bazate pe personaj și poate
pune waypoint în TomTom. Design: `DESIGN.md`.

## Rulare
```bash
cd ~/.hermes/workspace/wowish
python3 ../wow/wow_export.py            # opțional: char.json proaspăt din SavedVariables
python3 wowish_engine.py                # -> data/suggestions.json (top 5 + toate sfaturile)
python3 gen_data.py                     # -> addon/Wowish/Wowish_Data.lua
python3 -m unittest discover -s test -v # teste
```
Opțiuni engine: `--char PATH` (implicit: cel mai nou dintre `wow/char.json` și `wow/char_msi.json`
după `agent_export.timestamp`), `--items PATH`, `--out PATH`, `--no-questie` (fără coordonate).
`python3 questie_local.py quest=874 npc=3388` = lookup manual în QuestieDB local.

În joc (după copiere manuală a `addon/Wowish/` în AddOns, **doar cu GO**):
- `/wowish` — fereastra (mutabilă, ESC/X închide) cu top 5 și vechimea datelor
- `/wowish go N` — waypoint TomTom pentru sfatul N (dacă are coordonate și TomTom e încărcat)
- `/wowish clear` — șterge waypoint-ul Wowish
- la login: un rezumat de o linie în chat (local)

## Fișiere
| fișier | rol |
|---|---|
| `wowish_engine.py` | reguli Hunter 20–30 → `data/suggestions.json` |
| `questie_local.py` | cititor read-only pentru QuestieDB Forever (TOC baked, CBOR) + areaId→uiMapId |
| `gen_data.py` | `suggestions.json` → `Wowish_Data.lua` (tabel Lua, text ASCII) |
| `addon/Wowish/` | `Wowish.toc` (16001, OptionalDeps TomTom), `Wowish.lua`, `Wowish_Data.lua` (generat) |
| `test/test_wowish.py` | py_compile, personaj real, personaj fals lvl 25, roundtrip Lua, lua_check, gărzi addon |

## Limitări
- Prototip. Datele sunt generate în afara jocului; sfaturile sunt cât de vechi e ultimul export (`/reload`/logout).
- **Addonul nu a rulat în joc.** Nu există interpretor Lua instalat: Lua e verificat doar structural
  (`wow/test/lua_check.py`) și prin parsarea datelor generate cu `wow/lua_sv.py`.
- Template-urile UI (`BasicFrameTemplateWithInset`, `UIParent`) sunt cele folosite de HuntersHandbook pe Forever;
  API TomTom verificat în sursa TomTom v4.4.1 instalată (`core/waypoints.lua`), nu în joc.
- Coordonatele vin din QuestieDB local; nu sunt verificate în joc. Sanity check: NPC-urile din Crossroads
  cad lângă poziția exportată a jucătorului (1413: 51.9, 30.4).
- Planul de talente e regula dată de Sima; nodurile neînvățate nu apar în export, deci numele lor nu sunt verificate.
- Textul în joc e fără diacritice (fontul implicit poate să nu aibă ș/ț — netestat).
- `Wowish_Data.lua` și `data/` conțin date private (nume personaj, coordonate din QuestieDB): nu se publică.
- Licență: GPL-3.0-or-later (`LICENSE`).
