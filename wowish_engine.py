#!/usr/bin/env python3
"""Wowish engine (phase 0, private prototype).

Reads an exported char.json, applies Hunter 20-30 rules, writes suggestions.json
(all suggestions + top 5). Advice text is our own wording. Waypoints come ONLY from
local data (installed QuestieDB, read at run time); when no verified single point
exists the waypoint is null and `waypoint_status` says why.

Usage: python3 wowish_engine.py [--char PATH] [--items PATH] [--out PATH] [--no-questie]
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import math
import os
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

HERE = os.path.dirname(os.path.abspath(__file__))
WOW = os.environ.get("WOWISH_DATA_DIR", os.path.expanduser("~/.hermes/workspace/wow"))
sys.path.insert(0, HERE)
import questie_local as qdb  # noqa: E402



# --- rule data (would become Lua tables in the addon) -----------------------------
# Talent plan for levels 22-30: Sima's rule (Maxroll order), see DESIGN.md.
TALENT_PLAN: dict[int, str] = {
    22: "Pathfinding (2/2)",
    23: "Unleashed Fury", 24: "Unleashed Fury",
    25: "Summon Hawk",
    26: "Unleashed Fury", 27: "Unleashed Fury", 28: "Unleashed Fury",
    29: "Ferocity",
    30: "Intimidation",
}
TALENT_SOURCE = "regula Sima (ordine Maxroll 21-30) din brief"
# Ammo: item ids verified in local QuestieDB (name + requiredLevel field 10 = 25).
AMMO_UPGRADE = {"arrow": (3030, "Razor Arrow", 25), "bullet": (3033, "Solid Shot", 25)}
OLD_AMMO = {2515: ("Sharp Arrow", "arrow"), 2519: ("Heavy Shot", "bullet"),
            2512: ("Rough Arrow", "arrow"), 2516: ("Light Shot", "bullet")}
BOW_WORDS = ("Bow", "Longbow", "Shortbow", "Crossbow", "Aim", "Heartpiercer")
ACCESS_ORDER = {"quest": 0, "vendor": 1, "drop": 2, "unknown": 3, "craft": 4}


@dataclass
class Suggestion:
    id: str
    rule: str
    priority: int
    what: str
    why: str
    sources: list[str]
    waypoint: dict[str, Any] | None = None
    waypoint_status: str = "n/a"
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class Ctx:
    char: dict[str, Any]
    char_path: str
    items_path: str
    items: list[dict[str, Any]]
    questie: bool

    @property
    def faction(self) -> str:
        """QuestieDB `friendly` letter: "A" or "H". Exports without a faction keep the old Horde default."""
        return self.faction_name[0].upper()

    @property
    def faction_name(self) -> str:
        return self.char["character"].get("faction") or "Horde"

    @property
    def level(self) -> int:
        return int(self.char["character"]["level"])

    @property
    def completed(self) -> set[int]:
        return set(self.char.get("quest_log", {}).get("questie_completed_ids") or [])

    @property
    def log(self) -> list[dict[str, Any]]:
        return self.char.get("quest_log", {}).get("current", {}).get("quests") or []

    @property
    def pos(self) -> tuple[int | None, float | None, float | None]:
        p = self.char.get("position") or {}
        return p.get("map_id"), p.get("x"), p.get("y")


# --- helpers ------------------------------------------------------------------------
def wp(ctx: Ctx, kind: str, eid: int, title: str) -> tuple[dict[str, Any] | None, str]:
    if not ctx.questie:
        return None, "lipsește coordonate: QuestieDB dezactivat/indisponibil"
    w = qdb.npc_waypoint(eid, kind)
    if not w:
        info = qdb.npc_info(eid) if kind == "npc" else qdb.object_info(eid)
        n = sum(len(v) for v in (info or {}).get("spawns", {}).values())
        why = "fără spawn în QuestieDB" if n == 0 else f"{n} spawn-uri (ambiguu, nu ghicim)"
        return None, f"lipsește coordonate: {kind} {eid} {why}"
    w["title"] = title
    return w, "ok (QuestieDB local; neverificat în joc)"


def dist(ctx: Ctx, w: dict[str, Any] | None) -> float:
    m, x, y = ctx.pos
    if not w or m is None or x is None or w["map"] != m:
        return math.inf
    return math.hypot(w["x"] - x, w["y"] - y)


def all_items(ctx: Ctx) -> list[dict[str, Any]]:
    return [i for b in ctx.char.get("bags") or [] for i in b.get("items") or []]


def load_items(path: str) -> list[dict[str, Any]]:
    rows = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        cols = line.rstrip("\n").split("|")
        if len(cols) < 10 or not cols[2].strip().isdigit():
            continue
        slot, name, iid, lvl, stats, src, rate, link, date, status = (c.strip() for c in cols[:10])
        m = re.search(r"([\d.]+) DPS", stats)
        qm = re.search(r"quest=(\d+)", link)
        access = rate if rate in ("quest", "vendor", "craft") else "drop" if rate.endswith("%") else "unknown"
        rows.append({
            "slot": slot, "name": re.sub(r"\s*\(.*?\)$", "", name), "id": int(iid),
            "level": int(lvl) if lvl.isdigit() else 99, "dps": float(m.group(1)) if m else None,
            "stats": stats, "source": src, "rate": rate, "access": access,
            "drop_pct": float(rate[:-1]) if rate.endswith("%") else None,
            "quest_id": int(qm.group(1)) if qm else None, "link": link.split(" ;")[0],
            "status": status,
        })
    return rows


# --- rules --------------------------------------------------------------------------
def r_turnin(ctx: Ctx) -> list[Suggestion]:
    """a) complete quests: group by turn-in map, nearest first."""
    done = [q for q in ctx.log if q.get("complete")]
    groups: dict[Any, list[tuple[dict[str, Any], dict[str, Any] | None, str, str]]] = {}
    for q in done:
        w, status, target = None, "lipsește coordonate: QuestieDB indisponibil", "?"
        if ctx.questie:
            info = qdb.quest_info(q["quest_id"]) or {}
            if info.get("finished_by_npcs"):
                nid = info["finished_by_npcs"][0]
                target = (qdb.npc_info(nid) or {}).get("name") or f"NPC {nid}"
                w, status = wp(ctx, "npc", nid, f"Wowish: predă {q['title']}")
            elif info.get("finished_by_objects"):
                oid = info["finished_by_objects"][0]
                target = (qdb.object_info(oid) or {}).get("name") or f"obiect {oid}"
                w, status = wp(ctx, "object", oid, f"Wowish: predă {q['title']}")
            else:
                status = "lipsește coordonate: quest negăsit în QuestieDB"
        groups.setdefault(w["map"] if w else ("nomap", q["quest_id"]), []).append((q, w, status, target))
    out = []
    pmap = ctx.pos[0]
    open_zones = {q.get("header") for q in ctx.log if not q.get("complete")}
    for key, lst in groups.items():
        lst.sort(key=lambda t: dist(ctx, t[1]))
        q, w, status, target = lst[0]
        same = w is not None and w["map"] == pmap
        zone = (w or {}).get("map_name") or "zonă necunoscută"
        on_route = zone in open_zones
        names = ", ".join(f"{t[0]['title']} → {t[3]}" for t in lst)
        qlvl = max((t[0].get("level") or 0) for t in lst)
        if same:
            prio = 90
        elif w:  # other map: bonus if you have open quests there anyway, plus quest level
            prio = 60 + (8 if on_route else 0) + max(0, min(5, qlvl - ctx.level + 3))
        else:
            prio = 50
        where = ("sunt pe harta pe care ești acum." if same else
                 f"ai oricum quest-uri deschise în {zone}." if on_route else
                 f"sunt în {zone}; merită doar dacă ajungi pe acolo.")
        out.append(Suggestion(
            id=f"turnin-{q['quest_id']}", rule="a_turnin", priority=prio,
            what=f"Predă {len(lst)} quest(uri) gata ({zone}): {names}.",
            why="Quest-urile terminate dau XP doar la predare; " + where,
            sources=["char.json quest_log.current (complete=true)",
                     "QuestieDB local: quest finishedBy + spawn NPC/obiect"],
            waypoint=w, waypoint_status=status,
            extra={"quest_ids": [t[0]["quest_id"] for t in lst]}))
    return out


def r_talent(ctx: Ctx) -> list[Suggestion]:
    """b) unspent points now, otherwise the next planned point."""
    t = ctx.char.get("talents") or {}
    unspent = int(t.get("unspent_points") or 0)
    learned = {l["name"]: (l["rank"], l["max_rank"]) for tr in t.get("trees") or [] for l in tr.get("learned") or []}
    lvl = ctx.level
    if unspent > 0:
        picks = [TALENT_PLAN.get(l, f"nivel {l}: în afara planului, alege tu") for l in range(lvl - unspent + 1, lvl + 1)]
        return [Suggestion(
            id="talent-unspent", rule="b_talent", priority=95,
            what=f"Ai {unspent} punct(e) de talent necheltuit(e): {', '.join(picks)}.",
            why="Un punct necheltuit e putere pierdută; ordinea urmează planul tău 22-30.",
            sources=["char.json talents.unspent_points", TALENT_SOURCE])]
    nxt = TALENT_PLAN.get(lvl + 1)
    if not nxt:
        return []
    have = learned.get(nxt.split(" (")[0])
    have_txt = f" (acum {have[0]}/{have[1]})" if have else " (nod neînvățat; numele nu e verificat în export)"
    return [Suggestion(
        id=f"talent-next-{lvl + 1}", rule="b_talent", priority=35,
        what=f"La nivelul {lvl + 1}: pune punctul în {nxt}{have_txt}.",
        why="Nu ai puncte libere acum; ăsta e următorul pas din planul de talente.",
        sources=["char.json talents.trees[].learned", TALENT_SOURCE])]


def _chain_in_log(ctx: Ctx, qid: int) -> list[int]:
    """Prequests (preQuestSingle/Group, max depth 6) of qid that are in the current log."""
    if not ctx.questie:
        return []
    log_ids = {q["quest_id"] for q in ctx.log}
    seen, stack, hit = set(), [qid], []
    for _ in range(40):
        if not stack:
            break
        cur = stack.pop()
        for f in (qdb.QUEST_PRE_GROUP, qdb.QUEST_PRE_SINGLE):
            pre = qdb._field("Quest", cur, f) or []
            pre = list(pre.values()) if isinstance(pre, dict) else pre
            for p in pre:
                if isinstance(p, int) and p not in seen:
                    seen.add(p)
                    stack.append(p)
                    if p in log_ids:
                        hit.append(p)
    return hit


def r_ranged(ctx: Ctx) -> list[Suggestion]:
    """c) best accessible ranged upgrade vs the equipped weapon."""
    eq = (ctx.char.get("equipment") or {}).get("ranged") or {}
    cur = next((i for i in ctx.items if i["id"] == eq.get("id")), None)
    cur_dps = cur["dps"] if cur and cur["dps"] else None
    if cur_dps is None:
        m = re.search(r"\((\d+), ranged echipat\) = ([\d.]+) DPS", Path(ctx.items_path).read_text(encoding="utf-8"))
        cur_dps = float(m.group(2)) if m and int(m.group(1)) == eq.get("id") else None
    if cur_dps is None:
        return []
    cands = []
    for it in ctx.items:
        if it["slot"] != "ranged" or not it["dps"] or it["dps"] <= cur_dps:
            continue
        if it["level"] > ctx.level + 2 or it["status"].startswith("neverificat"):
            continue
        if it["access"] in ("craft", "unknown"):
            continue
        if it["quest_id"] and it["quest_id"] in ctx.completed:
            continue
        drop_pen = 0.0 if it["access"] != "drop" else (100 - (it["drop_pct"] or 0)) / 10
        cands.append((ACCESS_ORDER[it["access"]], drop_pen, -it["dps"], it))
    if not cands:
        return []
    cands.sort(key=lambda c: c[:3])
    it = cands[0][3]
    w, status = None, "lipsește coordonate"
    extra_why = ""
    if it["access"] == "quest" and it["quest_id"] and ctx.questie:
        sb = qdb._field("Quest", it["quest_id"], qdb.QUEST_STARTED_BY) or []
        npcs = qdb._as_list(sb, 1)
        if npcs:
            w, status = wp(ctx, "npc", npcs[0], f"Wowish: {it['name']} (quest)")
        else:
            status = "lipsește coordonate: quest-ul pornește din item/obiect"
        chain = _chain_in_log(ctx, it["quest_id"])
        if chain:
            names = [q["title"] for q in ctx.log if q["quest_id"] in chain]
            extra_why = f" Lanțul e deja început: {', '.join(names)} e în log."
    lvl_note = "" if it["level"] <= ctx.level else f" (nivel {it['level']}, ești {ctx.level})"
    if w:
        extra_why += f" Punctul e la {w['target']} ({w.get('map_name') or w['map']}) după QuestieDB."
    alts = [c[3] for c in cands[1:3]]
    return [Suggestion(
        id=f"ranged-{it['id']}", rule="c_ranged", priority=75 if it["dps"] >= cur_dps * 1.5 else 60,
        what=f"Țintește {it['name']}{lvl_note}: {it['dps']} DPS față de {cur_dps} acum. Sursă: {it['source']}.",
        why=("Arma ranged e principala sursă de damage la Hunter; "
             "am ales cea mai ușor de obținut (quest > vendor > drop cu rată mare)." + extra_why),
        sources=[f"items_20-30_forever.md ({it['link']})", "char.json equipment.ranged",
                 "char.json quest_log.questie_completed_ids (exclude quest-uri făcute)"],
        waypoint=w, waypoint_status=status,
        extra={"alternatives": [f"{a['name']} {a['dps']} DPS ({a['access']})" for a in alts]})]


def r_ammo(ctx: Ctx) -> list[Suggestion]:
    """d) at 25+, replace level-10 ammo."""
    if ctx.level < 25:
        return []
    old = {}
    for i in all_items(ctx):
        if i["id"] in OLD_AMMO:
            old[i["id"]] = old.get(i["id"], 0) + int(i.get("count") or 1)
    if not old:
        return []
    # ammo type follows the equipped weapon (bow/crossbow -> arrows, gun -> bullets), not bag order
    eq_name = ((ctx.char.get("equipment") or {}).get("ranged") or {}).get("name") or ""
    kind = (("arrow" if any(w in eq_name for w in BOW_WORDS) else "bullet") if eq_name
            else OLD_AMMO[next(iter(old))][1])
    old = {k: v for k, v in old.items() if OLD_AMMO[k][1] == kind}
    if not old:
        return []
    nid, nname, nlvl = AMMO_UPGRADE[kind]
    have_new = any(i["id"] == nid for i in all_items(ctx))
    if have_new:
        return []
    w, status = None, "lipsește coordonate"
    if ctx.questie:
        open_zones = {q.get("header") for q in ctx.log if not q.get("complete")}
        spec = ("Bow", "Fletch", "Ammo") if kind == "arrow" else ("Gun", "Ammo")
        here, route = [], []
        for v in _item_vendors(nid):
            info = qdb.npc_info(v)
            if not info or ctx.faction not in (info.get("friendly") or ""):
                continue
            ww = qdb.npc_waypoint(v)
            if not ww:
                continue
            is_spec = any(k in (info.get("subname") or "") for k in spec)
            if dist(ctx, ww) < math.inf:
                here.append((dist(ctx, ww), ww))
            elif ww.get("map_name") in open_zones:
                route.append((0 if is_spec else 1, ww["map_name"], ww))
        if here:
            w = min(here, key=lambda t: t[0])[1]
            status = "ok (vendor pe harta ta; QuestieDB local; neverificat în joc)"
        elif route:
            w = sorted(route, key=lambda t: t[:2])[0][2]
            status = f"ok (vendor în {w['map_name']}, unde ai quest-uri deschise; QuestieDB local; neverificat în joc)"
        else:
            status = f"lipsește coordonate: niciun vendor {ctx.faction_name} pe harta curentă sau în zonele quest-urilor tale"
        if w:
            w["title"] = f"Wowish: {nname} ({w['target']})"
    olds = ", ".join(f"{OLD_AMMO[k][0]} x{v}" for k, v in old.items())
    return [Suggestion(
        id=f"ammo-{nid}", rule="d_ammo", priority=85,
        what=f"Cumpără {nname} (nivel {nlvl}) și înlocuiește {olds}.",
        why="Muniția adaugă damage la fiecare împușcătură; cea de nivel 10 rămâne mult în urmă la 25.",
        sources=["char.json bags", f"QuestieDB local item {nid} (requiredLevel, vendors)"],
        waypoint=w, waypoint_status=status)]


def _item_vendors(iid: int) -> list[int]:
    raw = qdb._get(f"X-Item-{iid}-14")
    if not raw:
        return []
    v = qdb.decode(raw)
    return list(v.values()) if isinstance(v, dict) else list(v)


def r_fishing(ctx: Ctx) -> list[Suggestion]:
    """e) Fishing very low: only worth it if a trainer city is already on the route."""
    fish = next((s for s in ctx.char.get("skills") or [] if s.get("skill_id") == 356), None)
    if not fish or fish["rank"] > 25:
        return []
    route_maps = set()
    if ctx.questie:
        for q in ctx.log:
            if q.get("complete"):
                info = qdb.quest_info(q["quest_id"]) or {}
                for n in info.get("finished_by_npcs", []):
                    w = qdb.npc_waypoint(n)
                    if w:
                        route_maps.add(w["map"])
    trainers = [t for t in (qdb.find_npcs_by_subname("Fishing Trainer") if ctx.questie else [])
                if ctx.faction in (t.get("friendly") or "")]
    on_route = [t for t in trainers if (qdb.npc_waypoint(t["id"]) or {}).get("map") in route_maps]
    has_pole = any(i["id"] == 6256 for i in all_items(ctx))
    if on_route:
        t = on_route[0]
        w, status = wp(ctx, "npc", t["id"], f"Wowish: {t['name']} (Fishing)")
        what = f"Fishing e {fish['rank']}/{fish['max_rank']}: treci pe la {t['name']} cât timp ești oricum acolo pentru quest."
    else:
        w, status = None, f"lipsește coordonate: niciun Fishing Trainer {ctx.faction_name} pe drumul quest-urilor de predat"
        what = f"Fishing e {fish['rank']}/{fish['max_rank']}: nu merită drum separat acum."
    pole = "" if has_pole else " Nu ai Fishing Pole în bagaje."
    return [Suggestion(
        id="prof-fishing", rule="e_profession", priority=20, what=what,
        why=("Ai deja rangul de start; ca să crească trebuie să pescuiești, iar trainerul contează "
             "la 75. Prioritate mică, doar dacă e în cale." + pole),
        sources=["char.json skills (356 Fishing)", "QuestieDB local: NPC subName 'Fishing Trainer'"],
        waypoint=w, waypoint_status=status)]


def r_zone(ctx: Ctx) -> list[Suggestion]:
    """f) where to quest next: zone header with most open quests near your level (log only)."""
    lvl = ctx.level
    zones: dict[str, list[dict[str, Any]]] = {}
    # not solo questing zones: professions, battlegrounds, level 15-30 dungeons (need a group)
    skip = {"Cooking", "Arathi Basin", "Warsong Gulch", "Ragefire Chasm", "Wailing Caverns",
            "Shadowfang Keep", "Blackfathom Deeps", "Razorfen Kraul"}
    for q in ctx.log:
        if q.get("complete") or q.get("header") in skip:
            continue
        ql = q.get("level") or (qdb.quest_info(q["quest_id"]) or {}).get("level") if ctx.questie else q.get("level")
        if ql and lvl - 3 <= ql <= lvl + 3:
            zones.setdefault(q["header"], []).append(q)
    if not zones:
        return []
    zone, qs = max(zones.items(), key=lambda kv: len(kv[1]))
    xp = ctx.char.get("xp") or {}
    xp_txt = f" Ești la {xp['percent']}% din nivel {lvl}." if xp.get("max") else " XP necunoscut în export."
    others = ", ".join(f"{z} ({len(v)})" for z, v in sorted(zones.items(), key=lambda kv: -len(kv[1])) if z != zone)
    return [Suggestion(
        id=f"zone-{zone}", rule="f_zone", priority=50,
        what=f"Continuă în {zone}: {len(qs)} quest-uri deschise la nivelul tău (" +
             ", ".join(q["title"] for q in qs[:4]) + ("…" if len(qs) > 4 else "") + ").",
        why="Cele mai multe obiective active apropiate de nivelul tău sunt acolo, deci cel mai puțin drum pe XP." +
            xp_txt + (f" Alte zone: {others}." if others else ""),
        sources=["char.json quest_log.current (header, level)", "char.json xp"],
        waypoint=None, waypoint_status="n/a: sfat la nivel de zonă")]


def r_bags(ctx: Ctx) -> list[Suggestion]:
    """g) bank never scanned / bags almost full."""
    out = []
    bags = ctx.char.get("bags") or []
    total = sum(b.get("slots", 0) for b in bags)
    used = sum(b.get("used", 0) for b in bags)
    free = total - used
    if total and free <= 4:
        out.append(Suggestion(
            id="bags-full", rule="g_bags", priority=65,
            what=f"Bagaje aproape pline: {free} slot(uri) libere din {total}.",
            why="Cu bagajele pline pierzi loot și materiale de Mining/Herbalism.",
            sources=["char.json bags[].slots/used (include pungi speciale)"]))
    if not ctx.char.get("bank") and any("bank" in m for m in ctx.char.get("missing") or []):
        out.append(Suggestion(
            id="bank-unknown", rule="g_bags", priority=25,
            what="Deschide banca o dată (cu Syndicator activ) data viitoare când ești într-un oraș.",
            why=f"Nu știu ce ai în bancă, deci nu pot ține cont de el în sfaturi. Bagaje: {free}/{total} libere.",
            sources=["char.json bank (gol)", "char.json missing"]))
    return out


RULES: list[Callable[[Ctx], list[Suggestion]]] = [r_turnin, r_talent, r_ranged, r_ammo, r_fishing, r_zone, r_bags]


def pick_char(explicit: str | None) -> str:
    if explicit:
        return explicit
    cands = [os.path.join(WOW, f) for f in ("char.json", "char_msi.json") if os.path.isfile(os.path.join(WOW, f))]
    if not cands:
        sys.exit(f"niciun char.json/char_msi.json în {WOW} (setează WOWISH_DATA_DIR sau --char)")

    def ts(p: str) -> datetime:
        d = json.loads(Path(p).read_text(encoding="utf-8"))
        raw = (d.get("agent_export") or {}).get("timestamp") or d.get("generated_at") or ""
        try:  # compare instants, not text: offsets differ across DST or PCs
            return datetime.fromisoformat(raw).astimezone()  # naive -> local time
        except ValueError:
            return datetime.min.replace(tzinfo=timezone.utc)
    return max(cands, key=ts)


def run(char_path: str, items_path: str, use_questie: bool = True) -> dict[str, Any]:
    char = json.loads(Path(char_path).read_text(encoding="utf-8"))
    ctx = Ctx(char=char, char_path=char_path, items_path=items_path, items=load_items(items_path),
              questie=use_questie and qdb.available())
    sugg: list[Suggestion] = []
    for rule in RULES:
        sugg.extend(rule(ctx))
    sugg.sort(key=lambda s: -s.priority)
    top: list[Suggestion] = []
    turnins = 0
    for s in sugg:  # diversity: max 2 turn-in groups in the top 5
        if s.rule == "a_turnin":
            if turnins >= 2:
                continue
            turnins += 1
        top.append(s)
        if len(top) == 5:
            break
    c = char["character"]
    return {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "char_file": char_path,
        "char_exported_at": (char.get("agent_export") or {}).get("timestamp") or char.get("generated_at"),
        "character": {"name": c["name"], "level": c["level"], "class": c["class"], "race": c["race"]},
        "questie_used": ctx.questie,
        "top": [dict(rank=i + 1, **s.__dict__) for i, s in enumerate(top)],
        "all": [s.__dict__ for s in sugg],
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--char")
    ap.add_argument("--items", default=os.path.join(WOW, "items_20-30_forever.md"))
    ap.add_argument("--out", default=os.path.join(HERE, "data", "suggestions.json"))
    ap.add_argument("--no-questie", action="store_true")
    a = ap.parse_args()
    res = run(pick_char(a.char), a.items, not a.no_questie)
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(res, fh, ensure_ascii=False, indent=1, default=str)
    print(f"char: {res['char_file']} (export {res['char_exported_at']}), questie={res['questie_used']}")
    for s in res["top"]:
        w = s["waypoint"]
        loc = f"[{w['map']} {w['x']*100:.1f},{w['y']*100:.1f}]" if w else f"[{s['waypoint_status']}]"
        print(f"{s['rank']}. ({s['priority']}) {s['what']}\n   de ce: {s['why']}\n   wp: {loc}")
    print(f"-> {a.out} ({len(res['all'])} sugestii, top {len(res['top'])})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
