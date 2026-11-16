# Wowish - notes for coding agents (T3 Code etc.)
- WoW Forever addon (client 1.60.1, TOC 16001). Advisor outside combat only; passive; no input automation; GPL-3.0 (see LICENSE).
- Layout: `addon/Wowish/` (Lua), `wowish_engine.py` (rules -> data/suggestions.json), `gen_data.py` (-> Wowish_Data.lua), `questie_local.py` (read-only QuestieDB reader), `test/`.
- Needs local player data: set `WOWISH_DATA_DIR` (default `~/.hermes/workspace/wow`) with `char.json`/`char_msi.json`, `items_20-30_forever.md`, `lua_sv.py`, `test/lua_check.py`.
- Run: `python3 test/test_wowish.py` (Python prototype). Lua: `PATH=~/.local/share/lua51-dev/bin:$PATH; busted && luacheck addon spec` (Lua 5.1 via hererocks, no sudo). `spec/wow_mock.lua` mocks the Mainline-family API (Forever is Mainline, not Classic); extend it per call used. In-game behaviour is UNTESTED until verified by the player.
- Never commit data/ or Wowish_Data.lua (QuestieDB-derived, license ambiguous). Do not copy text from Icy Veins/Wowhead/Maxroll/Guidelime. No scraping.
- No push, no publish, no copying into game folders without the owner's explicit GO.
