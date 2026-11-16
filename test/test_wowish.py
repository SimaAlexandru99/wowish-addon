#!/usr/bin/env python3
"""Wowish phase-0 tests. Run: python3 -m unittest discover -s test -v (from wowish/)."""
from __future__ import annotations

import copy
import json
from pathlib import Path
import os
import py_compile
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
WOW = os.environ.get("WOWISH_DATA_DIR", os.path.expanduser("~/.hermes/workspace/wow"))
sys.path.insert(0, ROOT)
sys.path.insert(0, WOW)

import gen_data  # noqa: E402
import questie_local as qdb  # noqa: E402
import wowish_engine as eng  # noqa: E402
from lua_sv import parse_saved_variables  # noqa: E402



LUA_CHECK = os.path.join(WOW, "test", "lua_check.py")
ITEMS = os.path.join(WOW, "items_20-30_forever.md")
REAL = eng.pick_char(None)


def fake_char(tmp: str) -> str:
    """Level 25, still on Sharp Arrow, 1 unspent talent point, bags almost full."""
    d = json.loads(Path(REAL).read_text(encoding="utf-8"))
    d = copy.deepcopy(d)
    d["character"]["level"] = 25
    d["talents"]["unspent_points"] = 1
    for b in d["bags"]:
        b["used"] = b["slots"]
    d["bags"][0]["used"] -= 2
    for q in d["quest_log"]["current"]["quests"]:
        q["complete"] = False
    p = os.path.join(tmp, "char_fake25.json")
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(d, fh)
    return p


def check_wp(tc: unittest.TestCase, s: dict) -> None:
    w = s["waypoint"]
    if w is None:
        tc.assertTrue(s["waypoint_status"].startswith(("lipsește", "n/a")), s)
        return
    tc.assertIsInstance(w["map"], int)
    tc.assertTrue(0 < w["x"] < 1 and 0 < w["y"] < 1, w)
    tc.assertIn("QuestieDB", w["source"])
    tc.assertTrue(s["waypoint_status"].startswith("ok"))


class TestCompile(unittest.TestCase):
    def test_py_compile(self) -> None:
        for f in ("wowish_engine.py", "gen_data.py", "questie_local.py", "test/test_wowish.py"):
            py_compile.compile(os.path.join(ROOT, f), doraise=True)


class TestQuestie(unittest.TestCase):
    @unittest.skipUnless(qdb.available(), "QuestieDB not installed")
    def test_known_decodes(self) -> None:
        q = qdb.quest_info(874)
        self.assertEqual(q["name"], "Mahren Skyseer")
        # sanity: Crossroads NPC must sit next to the exported player position (map 1413 ~51.9,30.4)
        w = qdb.npc_waypoint(3429)  # Thork, Crossroads
        self.assertEqual(w["map"], 1413)
        self.assertLess(abs(w["x"] - 0.519) + abs(w["y"] - 0.304), 0.03)
        self.assertEqual(qdb._field("Item", 3030, 1), "Razor Arrow")
        self.assertEqual(qdb._field("Item", 3030, 10), 25)


class TestEngineReal(unittest.TestCase):
    def test_real_char(self) -> None:
        res = eng.run(REAL, ITEMS)
        self.assertEqual(len(res["top"]), 5)
        prios = [s["priority"] for s in res["top"]]
        self.assertEqual(prios, sorted(prios, reverse=True))
        for s in res["all"]:
            self.assertTrue(s["what"] and s["why"] and s["sources"], s)
            check_wp(self, s)
        rules = {s["rule"] for s in res["all"]}
        self.assertTrue({"a_turnin", "b_talent", "c_ranged", "f_zone"} <= rules, rules)
        self.assertNotIn("d_ammo", rules)  # level 21: no ammo advice yet
        self.assertLessEqual(sum(s["rule"] == "a_turnin" for s in res["top"]), 2)

    def test_no_questie_never_invents_coords(self) -> None:
        res = eng.run(REAL, ITEMS, use_questie=False)
        for s in res["all"]:
            self.assertIsNone(s["waypoint"])
            check_wp(self, s)


class TestEngineFake(unittest.TestCase):
    def test_pick_char_compares_instants_not_text(self) -> None:
        """13:00+03:00 is 10:00 UTC, older than 12:30+02:00 (10:30 UTC), though it sorts higher as text."""
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(eng, "WOW", tmp):
            for f, t in (("char.json", "2026-11-16T13:00:00+03:00"), ("char_msi.json", "2026-11-16T12:30:00+02:00")):
                Path(tmp, f).write_text(json.dumps({"agent_export": {"timestamp": t}}), encoding="utf-8")
            self.assertTrue(eng.pick_char(None).endswith("char_msi.json"))

    def test_pick_char_missing_exits_clearly(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(eng, "WOW", tmp):
            with self.assertRaises(SystemExit) as cm:
                eng.pick_char(None)
        self.assertIn("WOWISH_DATA_DIR", str(cm.exception.code))

    def test_level25_old_ammo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            res = eng.run(fake_char(tmp), ITEMS)
        ids = [s["id"] for s in res["all"]]
        self.assertIn("ammo-3030", ids)
        self.assertIn("talent-unspent", ids)
        self.assertIn("bags-full", ids)
        self.assertFalse(any(i.startswith("turnin-") for i in ids))
        talent = next(s for s in res["all"] if s["id"] == "talent-unspent")
        self.assertIn("Summon Hawk", talent["what"])
        ammo = next(s for s in res["all"] if s["id"] == "ammo-3030")
        self.assertIsNotNone(ammo["waypoint"])  # vendor found in a zone of an open quest
        self.assertEqual(res["top"][0]["id"], "talent-unspent")
        for s in res["all"]:
            check_wp(self, s)

    def _run_modified(self, edit) -> dict:
        with tempfile.TemporaryDirectory() as tmp:
            p = fake_char(tmp)
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            edit(d)
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            return eng.run(p, ITEMS)

    def test_unspent_outside_plan_has_no_question_mark(self) -> None:
        def edit(d):
            d["character"]["level"] = 22
            d["talents"]["unspent_points"] = 2
        t = next(s for s in self._run_modified(edit)["all"] if s["id"] == "talent-unspent")
        self.assertNotIn("?", t["what"])
        self.assertIn("nivel 21: în afara planului", t["what"])
        self.assertIn("Pathfinding", t["what"])

    def test_zone_never_suggests_dungeon(self) -> None:
        """Leave one open quest outside dungeons: a dungeon with more quests must still not win."""
        dungeons = {"Ragefire Chasm", "Wailing Caverns", "Shadowfang Keep", "Blackfathom Deeps", "Razorfen Kraul"}

        def edit(d):
            d["character"]["level"] = 21
            kept = False
            for q in d["quest_log"]["current"]["quests"]:
                q["level"] = 21
                if q.get("header") not in dungeons:
                    q["complete"] = kept
                    kept = True
            if not any(q.get("header") in dungeons for q in d["quest_log"]["current"]["quests"]):
                self.skipTest("export has no dungeon quests")
        zone = [s for s in self._run_modified(edit)["all"] if s["rule"] == "f_zone"]
        self.assertTrue(zone)
        self.assertFalse(any(z in zone[0]["what"] for z in dungeons), zone[0]["what"])

    def test_alliance_never_gets_horde_only_vendor(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = fake_char(tmp)
            horde = next(s for s in eng.run(p, ITEMS)["all"] if s["rule"] == "d_ammo")
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            d["character"]["faction"] = "Alliance"
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            ammo = next(s for s in eng.run(p, ITEMS)["all"] if s["rule"] == "d_ammo")
        self.assertNotIn("Horde", ammo["waypoint_status"])
        if ammo["waypoint"]:
            self.assertIn("A", qdb.npc_info(ammo["waypoint"]["npc_id"])["friendly"])
        self.assertNotEqual(ammo["waypoint"], horde["waypoint"])  # the filter changed the pick

    def test_level25_gun_picks_bullets(self) -> None:
        """Gun equipped + old arrows listed first in bags: advice must be Solid Shot, not Razor Arrow."""
        with tempfile.TemporaryDirectory() as tmp:
            p = fake_char(tmp)
            d = json.loads(Path(p).read_text(encoding="utf-8"))
            d["equipment"]["ranged"]["name"] = "Hunting Rifle"
            items = d["bags"][0].setdefault("items", [])
            items[:] = [i for i in items if i["id"] not in (3030, 3033)]
            items.insert(0, {"id": 2512, "name": "Rough Arrow", "count": 200})
            items.append({"id": 2519, "name": "Heavy Shot", "count": 100})
            with open(p, "w", encoding="utf-8") as fh:
                json.dump(d, fh)
            res = eng.run(p, ITEMS)
        ids = [s["id"] for s in res["all"]]
        self.assertIn("ammo-3033", ids)
        self.assertNotIn("ammo-3030", ids)
        ammo = next(s for s in res["all"] if s["id"] == "ammo-3033")
        self.assertIn("Heavy Shot", ammo["what"])
        self.assertNotIn("Arrow", ammo["what"])


class TestGenAndLua(unittest.TestCase):
    def test_roundtrip_and_structure(self) -> None:
        res = eng.run(REAL, ITEMS)
        lua = gen_data.render(res)
        parsed = parse_saved_variables(lua)["Wowish_Data"]
        want = json.loads(json.dumps(gen_data.build(res)))

        def fold(v):  # same transformation the generator applies to strings
            if isinstance(v, str):
                return gen_data.ascii_fold(v)
            if isinstance(v, list):
                return [fold(x) for x in v]
            if isinstance(v, dict):
                return {k: fold(x) for k, x in v.items() if x is not None}
            return v
        self.assertEqual(parsed, fold(want))
        self.assertTrue(all(ord(c) < 128 for c in lua))
        with tempfile.NamedTemporaryFile("w", suffix=".lua", delete=False) as fh:
            fh.write(lua)
        files = [fh.name] + [os.path.join(ROOT, "addon", "Wowish", f) for f in ("Wowish.lua",)]
        out = subprocess.run([sys.executable, LUA_CHECK, *files], capture_output=True, text=True)
        os.unlink(fh.name)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)

    def test_toc(self) -> None:
        toc = Path(os.path.join(ROOT, "addon", "Wowish", "Wowish.toc")).read_text(encoding="utf-8")
        self.assertIn("## Interface: 16001", toc)
        self.assertIn("## OptionalDeps: TomTom", toc)
        files = [l for l in toc.splitlines() if l and not l.startswith("#")]
        self.assertEqual(files, ["Core.lua", "Locale.lua", "Questie.lua", "Waypoint.lua", "RulesCommon.lua", "RulesHunter.lua", "Wowish_Data.lua", "Wowish.lua"])
        self.assertIn("## SavedVariables: WowishDB", toc)

    def test_addon_guards(self) -> None:
        src = Path(os.path.join(ROOT, "addon", "Wowish", "Wowish.lua")).read_text(encoding="utf-8")
        for needle in ("InCombatLockdown", "UnitAffectingCombat", "pcall", "PLAYER_LOGIN",
                       "TomTom:AddWaypoint", "TomTom:RemoveWaypoint", 'from = "Wowish"', "persistent = false"):
            self.assertIn(needle, src)
        # every user-facing entry point goes through safe(): slash + events
        self.assertRegex(src, r"SlashCmdList\.WOWISH = function\(msg\) safe\(onSlash, msg\) end")
        # go/show refuse in combat
        for fn in ("local function show", "local function go"):
            body = src.split(fn, 1)[1][:200]
            self.assertIn("inCombat()", body)
        # no input automation APIs
        self.assertFalse(re.search(r"\b(CastSpell|UseAction|RunMacro|TargetUnit|SecureActionButton)", src))


if __name__ == "__main__":
    unittest.main(verbosity=2)
