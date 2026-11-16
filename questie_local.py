"""Read-only local lookup in the installed QuestieDB (Forever, baked mode).

PRIVATE PROTOTYPE ONLY. QuestieDB data is read at run time from the game folder;
nothing from it is copied into the repo. Only the few coordinates actually used by a
suggestion end up in suggestions.json / Wowish_Data.lua (generated, not committed).

Format (verified from QuestieDB/src/read/baked.lua + src/meta/*Meta.lua):
  TOC line  "## X-<Entity>-<id>-<field>: <base64(CBOR)>"   table fields
            "## X-<Entity>-<id>-S: <base64(CBOR)>"         scalar row (map fieldIndex->value, 'p' = presence mask)
  Chunked values: "~N~" header, parts in "<key>-1".."<key>-N" (concatenated).
  Npc field 7 = spawns {[areaId] = {{x, y, phase?}, ...}}, x/y in percent (0..100).
  Quest field 3 = finishedBy {npcIds?, objectIds?}; field 5 = questLevel; 1 = name.
  Static corrections are already folded into the TOC (foreverNPCFixes.lua says so).
  areaId -> uiMapId: support/Forever/Zones/areaIdToUiMapId.lua (override table wins).
"""
from __future__ import annotations

import base64
import os
from pathlib import Path
import re
import struct
from functools import lru_cache
from typing import Any



ADDONS = os.environ.get("WOWISH_ADDONS_DIR",
                        "/mnt/c/Program Files (x86)/World of Warcraft/_forever_/Interface/AddOns")
QDB_TOC = os.path.join(ADDONS, "QuestieDB", "QuestieDB_Forever.toc")
AREA_MAP = os.path.join(ADDONS, "QuestieDB", "support", "Forever", "Zones", "areaIdToUiMapId.lua")

QUEST_NAME, QUEST_FINISHED_BY, QUEST_REQ_LEVEL, QUEST_LEVEL, QUEST_STARTED_BY = 1, 3, 4, 5, 2
QUEST_PRE_GROUP, QUEST_PRE_SINGLE = 12, 13
OBJ_NAME, OBJ_SPAWNS = 1, 4
NPC_NAME, NPC_SPAWNS, NPC_ZONE, NPC_FRIENDLY, NPC_SUBNAME = 1, 7, 9, 13, 14


# ---------------------------------------------------------------- minimal CBOR decoder
def _cbor(buf: bytes, i: int = 0) -> tuple[Any, int]:
    ib = buf[i]
    major, info = ib >> 5, ib & 31
    i += 1
    if major == 7:
        if info == 20:
            return False, i
        if info == 21:
            return True, i
        if info in (22, 23):
            return None, i
        if info == 25:  # half float
            h = struct.unpack(">H", buf[i:i + 2])[0]
            return _half(h), i + 2
        if info == 26:
            return struct.unpack(">f", buf[i:i + 4])[0], i + 4
        if info == 27:
            return struct.unpack(">d", buf[i:i + 8])[0], i + 8
        raise ValueError(f"cbor simple {info}")
    if info < 24:
        n = info
    elif info == 24:
        n, i = buf[i], i + 1
    elif info == 25:
        n, i = struct.unpack(">H", buf[i:i + 2])[0], i + 2
    elif info == 26:
        n, i = struct.unpack(">I", buf[i:i + 4])[0], i + 4
    elif info == 27:
        n, i = struct.unpack(">Q", buf[i:i + 8])[0], i + 8
    else:
        raise ValueError(f"cbor indefinite length not supported (info={info})")
    if major == 0:
        return n, i
    if major == 1:
        return -1 - n, i
    if major == 2:  # Lua strings are byte strings; QuestieDB text is UTF-8
        raw = buf[i:i + n]
        try:
            return raw.decode("utf-8"), i + n
        except UnicodeDecodeError:
            return raw, i + n
    if major == 3:
        return buf[i:i + n].decode("utf-8", "replace"), i + n
    if major == 4:
        out = []
        for _ in range(n):
            v, i = _cbor(buf, i)
            out.append(v)
        return out, i
    if major == 5:
        d: dict[Any, Any] = {}
        for _ in range(n):
            k, i = _cbor(buf, i)
            v, i = _cbor(buf, i)
            d[k] = v
        return d, i
    if major == 6:  # tag: ignore, decode payload
        return _cbor(buf, i)
    raise ValueError(f"cbor major {major}")


def _half(h: int) -> float:
    s, e, f = (h >> 15) & 1, (h >> 10) & 31, h & 1023
    if e == 0:
        v = f * 2 ** -24
    elif e == 31:
        v = float("inf") if f == 0 else float("nan")
    else:
        v = (1 + f / 1024) * 2 ** (e - 15)
    return -v if s else v


def decode(b64: str) -> Any:
    return _cbor(base64.b64decode(b64))[0]


# ---------------------------------------------------------------- TOC store
@lru_cache(maxsize=1)
def _store() -> dict[str, str]:
    store: dict[str, str] = {}
    with open(QDB_TOC, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if line.startswith(("## X-Quest-", "## X-Npc-", "## X-Object-", "## X-Item-")):
                k, _, v = line[3:].partition(": ")
                store[k] = v.rstrip("\r\n")
    return store


def _get(key: str) -> str | None:
    s = _store()
    v = s.get(key)
    if v and v.startswith("~"):
        m = re.fullmatch(r"~(\d+)~", v)
        if m:
            v = "".join(s.get(f"{key}-{n}", "") for n in range(1, int(m.group(1)) + 1))
    return v


@lru_cache(maxsize=None)
def _row(prefix: str, eid: int) -> Any:
    """Decoded scalar row, cached: npc_info alone reads 5 fields from it. Callers must not mutate it."""
    raw = _get(f"X-{prefix}-{eid}-S")
    return None if raw is None else decode(raw)


def _field(prefix: str, eid: int, field: int) -> Any:
    row = _row(prefix, eid)
    if row is None:
        return None
    if field in row:
        return row[field]
    raw = _get(f"X-{prefix}-{eid}-{field}")
    return decode(raw) if raw else None


def available() -> bool:
    return os.path.isfile(QDB_TOC)


def quest_info(qid: int) -> dict[str, Any] | None:
    if _get(f"X-Quest-{qid}-S") is None:
        return None
    fin = _field("Quest", qid, QUEST_FINISHED_BY) or {}
    npcs = _as_list(fin, 1)
    objs = _as_list(fin, 2)
    return {
        "id": qid,
        "name": _field("Quest", qid, QUEST_NAME),
        "level": _field("Quest", qid, QUEST_LEVEL),
        "required_level": _field("Quest", qid, QUEST_REQ_LEVEL),
        "finished_by_npcs": npcs,
        "finished_by_objects": objs,
    }


def _as_list(container: Any, idx: int) -> list[int]:
    """Questie tables come back either as CBOR arrays (1-based Lua -> 0-based) or int-key maps."""
    if isinstance(container, dict):
        v = container.get(idx)
    elif isinstance(container, list):
        v = container[idx - 1] if len(container) >= idx else None
    else:
        v = None
    if isinstance(v, dict):
        return [int(x) for _, x in sorted(v.items())]
    return [int(x) for x in v] if isinstance(v, list) else []


def _spawns(raw: Any) -> dict[int, list[tuple[float, float]]]:
    spawns: dict[int, list[tuple[float, float]]] = {}
    for area, pts in (raw.items() if isinstance(raw, dict) else []):
        plist = pts.values() if isinstance(pts, dict) else pts
        for p in plist:
            p = list(p.values()) if isinstance(p, dict) else p
            if len(p) >= 2 and p[0] is not None and p[0] >= 0:
                spawns.setdefault(int(area), []).append((float(p[0]), float(p[1])))
    return spawns


def object_info(oid: int) -> dict[str, Any] | None:
    if _get(f"X-Object-{oid}-S") is None:
        return None
    return {"id": oid, "name": _field("Object", oid, OBJ_NAME),
            "spawns": _spawns(_field("Object", oid, OBJ_SPAWNS))}


def npc_info(nid: int) -> dict[str, Any] | None:
    if _get(f"X-Npc-{nid}-S") is None:
        return None
    spawns_raw = _field("Npc", nid, NPC_SPAWNS) or {}
    spawns = _spawns(spawns_raw)
    return {
        "id": nid,
        "name": _field("Npc", nid, NPC_NAME),
        "subname": _field("Npc", nid, NPC_SUBNAME),
        "zone_area": _field("Npc", nid, NPC_ZONE),
        "friendly": _field("Npc", nid, NPC_FRIENDLY),
        "spawns": spawns,
    }


@lru_cache(maxsize=1)
def area_to_uimap() -> dict[int, int]:
    txt = Path(AREA_MAP).read_text(encoding="utf-8")
    base_start = txt.index("ZoneDB.private.areaIdToUiMapId =")
    override, base = txt[:base_start], txt[base_start:]
    pat = re.compile(r"\[(\d+)\]\s*=\s*(\d+)")
    out = {int(a): int(b) for a, b in pat.findall(base)}
    out.update({int(a): int(b) for a, b in pat.findall(override)})
    return out


@lru_cache(maxsize=1)
def uimap_names() -> dict[int, str]:
    """uiMapId -> zone name, from the comments in uiMapIdToAreaId.lua (54 direct zones)."""
    path = os.path.join(os.path.dirname(AREA_MAP), "uiMapIdToAreaId.lua")
    txt = Path(path).read_text(encoding="utf-8")
    return {int(m): n.strip() for m, n in re.findall(r"\[(\d+)\]\s*=\s*\d+,\s*--\s*(.+)", txt)}


def npc_waypoint(nid: int, kind: str = "npc") -> dict[str, Any] | None:
    """Single-spawn NPC/object -> TomTom waypoint {map (uiMapId), x, y (0..1)}. Multi-spawn -> None."""
    info = npc_info(nid) if kind == "npc" else object_info(nid)
    if not info:
        return None
    pts = [(a, x, y) for a, lst in info["spawns"].items() for x, y in lst]
    if len(pts) != 1:
        return None  # ambiguous or missing: do not guess
    area, x, y = pts[0]
    ui = area_to_uimap().get(area)
    if not ui:
        return None
    return {
        "map": ui, "x": round(x / 100, 4), "y": round(y / 100, 4),
        f"{kind}_id": nid, "target": info["name"], "area_id": area,
        "map_name": uimap_names().get(ui),
        "source": f"QuestieDB local (Forever baked TOC), {kind} {nid} spawns",
    }


def find_npcs_by_subname(sub: str) -> list[dict[str, Any]]:
    """Linear scan of all NPC scalar rows; subName lives in the scalar row."""
    res = []
    for k in _store():
        if k.startswith("X-Npc-") and k.endswith("-S"):
            nid = int(k[6:-2])
            row = _row("Npc", nid)
            if isinstance(row, dict) and row.get(NPC_SUBNAME) == sub:
                res.append(nid)
    return [i for i in (npc_info(n) for n in res) if i]


if __name__ == "__main__":
    import json
    import sys
    for a in sys.argv[1:]:
        kind, _, n = a.partition("=")
        f = quest_info if kind == "quest" else npc_info
        print(json.dumps(f(int(n)), default=str, ensure_ascii=False))
