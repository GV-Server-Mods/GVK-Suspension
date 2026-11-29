"""Check every <Icon> in GVK_Suspension's SBCs (XML comments skipped): the file must exist in the mod or the game,
and must not be one of Keen's retired blue icons (a suspension icon in the game older than Warfare III, 2026-11-16).
    python check_icons.py [Content dir]     prints problems; exit 1 if any
"""
import datetime, glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
CONTENT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "..", "Content")
GAME = r"C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers\Content"
WF3 = datetime.datetime(2026, 11, 16).timestamp()
bad, n = [], 0
for fp in sorted(glob.glob(os.path.join(CONTENT, "Data", "*.sbc"))):
    t = re.sub(r"<!--.*?-->", "", open(fp, encoding="utf-8-sig").read(), flags=re.S)
    for blk in re.findall(r"<(Definition|BlockVariantGroup)\b.*?</\1>", t, re.S) and \
            re.findall(r"<(?:Definition|BlockVariantGroup)\b.*?</(?:Definition|BlockVariantGroup)>", t, re.S):
        m = re.search(r"<SubtypeId>([^<]+)</SubtypeId>|Subtype=\"([^\"]+)\"", blk)
        name = (m.group(1) or m.group(2)) if m else "?"
        for p in re.findall(r"<Icon>([^<]+)</Icon>", blk):
            n += 1
            rel = p.replace("\\", os.sep)
            mod, van = os.path.join(CONTENT, rel), os.path.join(GAME, rel)
            if os.path.exists(mod):
                continue
            if not os.path.exists(van):
                bad.append("MISSING  %s  %s  %s" % (os.path.basename(fp), name, p))
            elif "uspension" in rel and os.path.getmtime(van) < WF3:
                bad.append("RETIRED  %s  %s  %s" % (os.path.basename(fp), name, p))
print("\n".join(bad) or "ok", "(%d icons checked)" % n)
sys.exit(1 if bad else 0)
