"""Issue parameters, coordinate conventions and file formats shared by CAD and inspection."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("ASM", "C-FR", "C-XM")
LEAVES = ("C-RL", "C-RR", "C-XM-R", "C-XM-F", "C-P1", "C-P2", "T-TR", "B-1", "B-2", "B-3")
RAILS = LEAVES[:2]
BEAMS = LEAVES[2:4]
BOLTS = LEAVES[-3:]
PARENTS = {"ASM": "", "C-FR": "ASM", "C-XM": "C-FR", **dict.fromkeys(RAILS + ("C-P1", "C-P2"), "C-FR"),
           **dict.fromkeys(BEAMS, "C-XM"), **dict.fromkeys(("T-TR",) + BOLTS, "ASM")}

def load(path=None):
    data = json.loads(Path(path or ROOT / "config/parameters.json").read_text(encoding="utf-8"))
    t, c, s, l, v, b = (data[k] for k in ("tray","cradle","seats","locators","provisional","bolts"))
    if data["global"]["unit"] != "mm" or l["slot_l"] <= l["slot_w"] or l["slot_w"] <= l["pin_d"]:
        raise ValueError("Positive round-ended slot relief and millimetre units required.")
    if not (c["opening"] > t["width"] > 2*v["side_strip_width"] > 0 and
            t["length"] > 2*v["end_band_width"] > 0 and v["rail_drop"] > v["beam_recess"] > 0):
        raise ValueError("Carrier and support proportions do not admit this topology.")
    if s["S1"][0] != s["S2"][0] or s["S1"][1] == s["S2"][1] or s["S1"][0] == s["S3"][0]:
        raise ValueError("Two distinct longitudinal rows and three non-collinear seats are required.")
    if not (l["round_d"] > l["pin_d"] > 0 and v["seat_od"] > b["bore_d"] > b["envelope_d"] > 0):
        raise ValueError("Locator, seat or fastener dimensions are inconsistent.")
    if not 0 < l["engagement"] <= min(t["front_flange_t"], t["rear_flange_t"]):
        raise ValueError("Working overlap must lie within both flange thicknesses.")
    return data

def coords(d):
    """Project coordinate of each local origin; all issued part axes are parallel to project axes."""
    s, c, l = d["seats"], d["cradle"], d["locators"]
    z = s["plane_z"]
    org = (*l["P1"], z)
    y = (c["opening"] + c["land_width"])/2
    return {"ASM":(0,0,0), "C-FR":org, "C-XM":org, "C-RL":(0,y,z), "C-RR":(0,-y,z),
            "C-XM-R":(s["S1"][0],0,z), "C-XM-F":(s["S3"][0],0,z), "C-P1":org,
            "C-P2":(*l["P2"],z), "T-TR":tuple(a+b for a,b in zip(org,d["assembly"]["nominal_tray_delta"])),
            **{bid:(*s[f"S{i}"],z) for i,bid in enumerate(BOLTS,1)}}

def parent_offsets(d):
    world = coords(d)
    return {k:tuple(a-b for a,b in zip(pos,world.get(PARENTS[k],(0,0,0)))) for k,pos in world.items()}

def read_csv(path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows):
    path=Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def sha(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()
