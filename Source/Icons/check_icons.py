"""Check every <Icon> in GVK_Suspension's SBCs and ModAdjuster XMLs (XML comments skipped): the file must exist in the
mod or the game (mod-only for ModAdjuster files, since ModAdjuster prefixes every <Icon> with the mod root), and must
not be one of Keen's retired blue icons (a suspension icon in the game older than Warfare III, 2026-11-16).
Also checks the track badge (GVK-Settings#822): a block gets Textures\\Icons\\Track_Icon.dds as its last <Icon> when
its [Blocks] line in Data/TankTracks.ini names a GVK tread (Kharak Tread, Kharak Double Tread, Kharak Tread Mk II,
Rubber Track), and a block variant group gets it when any of its members does. No other block or group may list it,
and every block that needs it must be defined in the mod or adjusted via Data/ModAdjuster/ModAdjusterFiles.txt.
    python check_icons.py [Content dir] [--fix]     prints problems; exit 1 if any
--fix adds the badge where it's missing (after the last <Icon>) and rechecks. It never removes one.
"""
import datetime, glob, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ARGS = [a for a in sys.argv[1:] if a != "--fix"]
FIX = "--fix" in sys.argv
CONTENT = ARGS[0] if ARGS else os.path.join(HERE, "..", "..", "Content")
GAME = r"C:\Program Files (x86)\Steam\steamapps\common\SpaceEngineers\Content"
WF3 = datetime.datetime(2026, 11, 16).timestamp()
BADGE = r"Textures\Icons\Track_Icon.dds"
GVK_TREADS = ("KharakTread_", "KharakDoubleTread_", "KharakTreadMk2_", "GVK_RubberTrack_")
BLOCK_RE = re.compile(r"<Definition\b.*?</Definition>|<BlockVariantGroup\b.*?</BlockVariantGroup>", re.S)


def tread_blocks():
    """Type/Subtype of every block whose TankTracks.ini [Blocks] line names a GVK tread design."""
    ini = open(os.path.join(CONTENT, "Data", "TankTracks.ini"), encoding="utf-8-sig").read()
    section, out = None, set()
    for line in ini.splitlines():
        line = line.split(";", 1)[0].strip()
        if line.startswith("["):
            section = line
        elif section == "[Blocks]" and "=" in line:
            block, styles = (s.strip() for s in line.split("=", 1))
            if any(s.strip().startswith(GVK_TREADS) for s in styles.split(",")):
                out.add(block.replace("MyObjectBuilder_", ""))
    return out


def block_id(blk):
    m = re.search(r"<TypeId>([^<]+)</TypeId>\s*<SubtypeId>([^<]*)</SubtypeId>", blk)
    return "%s/%s" % (m.group(1).replace("MyObjectBuilder_", ""), m.group(2)) if m else None


def adjuster_files(bad):
    """Return paths listed in Data/ModAdjuster/ModAdjusterFiles.txt, flagging any missing file."""
    list_fp = os.path.join(CONTENT, "Data", "ModAdjuster", "ModAdjusterFiles.txt")
    if not os.path.exists(list_fp):
        return []
    out = []
    for line in open(list_fp, encoding="utf-8-sig").read().splitlines():
        name = line.strip()
        if not name:
            continue
        fp = os.path.join(CONTENT, "Data", "ModAdjuster", name.replace("\\", os.sep))
        if os.path.exists(fp):
            out.append(fp)
        else:
            bad.append("MISSING  ModAdjusterFiles.txt  %s" % name)
    return out


def vanilla_group_members():
    """Map BlockVariantGroup Subtype -> set of Type/Subtype members from Keen's BlockVariantGroups.sbc."""
    fp = os.path.join(GAME, "Data", "BlockVariantGroups.sbc")
    if not os.path.exists(fp):
        return {}
    raw = open(fp, encoding="utf-8-sig").read()
    t = re.sub(r"<!--.*?-->", "", raw, flags=re.S)
    out = {}
    for m in re.finditer(r"<BlockVariantGroup\b.*?</BlockVariantGroup>", t, re.S):
        blk = m.group(0)
        gm = re.search(r'Subtype="([^"]+)"', blk)
        if gm:
            out[gm.group(1)] = {"%s/%s" % (a.replace("MyObjectBuilder_", ""), b)
                                for a, b in re.findall(r'<Block Type="([^"]+)" Subtype="([^"]+)"', blk)}
    return out


def check(fix):
    need = tread_blocks()
    van_groups = vanilla_group_members()
    bad, n, defined, changed = [], 0, set(), {}
    files = [(fp, False) for fp in sorted(glob.glob(os.path.join(CONTENT, "Data", "*.sbc")))]
    files += [(fp, True) for fp in adjuster_files(bad)]
    for fp, is_adjuster in files:
        raw = open(fp, encoding="utf-8-sig", newline="").read()
        t = re.sub(r"<!--.*?-->", lambda m: re.sub(r"[^\r\n]", " ", m.group(0)), raw, flags=re.S)
        edits = []
        for m in BLOCK_RE.finditer(t):
            blk = m.group(0)
            group = blk.startswith("<BlockVariantGroup")
            if group:
                gm = re.search(r'Subtype="([^"]+)"', blk)
                name = gm.group(1) if gm else "?"
                members = {"%s/%s" % (a.replace("MyObjectBuilder_", ""), b)
                           for a, b in re.findall(r'<Block Type="([^"]+)" Subtype="([^"]+)"', blk)}
                if is_adjuster and not members:
                    members = van_groups.get(name, set())
                wants = bool(members & need)
            else:
                name = block_id(blk) or "?"
                defined.add(name)
                wants = name in need
            icons = re.findall(r"<Icon>([^<]+)</Icon>", blk)
            for p in icons:
                n += 1
                rel = p.replace("\\", os.sep)
                mod, van = os.path.join(CONTENT, rel), os.path.join(GAME, rel)
                if os.path.exists(mod):
                    continue
                if is_adjuster:
                    bad.append("MISSING  %s  %s  %s (ModAdjuster needs mod-local copy)" % (os.path.basename(fp), name, p))
                elif not os.path.exists(van):
                    bad.append("MISSING  %s  %s  %s" % (os.path.basename(fp), name, p))
                elif "uspension" in rel and os.path.getmtime(van) < WF3:
                    bad.append("RETIRED  %s  %s  %s" % (os.path.basename(fp), name, p))
            has = BADGE in icons
            if wants and not has:
                last = list(re.finditer(r"([ \t]*)<Icon>[^<]+</Icon>", blk))
                if fix and last:
                    end = m.start() + last[-1].end()
                    nl = "\r\n" if "\r\n" in raw else "\n"
                    edits.append((end, "%s%s<Icon>%s</Icon>" % (nl, last[-1].group(1), BADGE)))
                else:
                    bad.append("NO BADGE %s  %s  takes a GVK tread" % (os.path.basename(fp), name))
            elif has and not wants:
                bad.append("BADGE    %s  %s  takes no GVK tread" % (os.path.basename(fp), name))
            elif has and icons[-1] != BADGE:
                bad.append("ORDER    %s  %s  the badge must be the last <Icon>" % (os.path.basename(fp), name))
        if edits:
            for pos, text in sorted(edits, reverse=True):
                raw = raw[:pos] + text + raw[pos:]
            bom = open(fp, "rb").read(3) == b"\xef\xbb\xbf"
            open(fp, "w", encoding="utf-8-sig" if bom else "utf-8", newline="").write(raw)
            changed[os.path.basename(fp)] = len(edits)
    for b in sorted(need - defined):
        bad.append("NOT IN MOD  %s  takes a GVK tread but the mod doesn't define it, so it can't carry the badge" % b)
    return bad, n, len(need), changed


bad, n, need, changed = check(FIX)
if changed:
    print("added the badge: " + ", ".join("%s %d" % kv for kv in sorted(changed.items())))
    bad, n, need, _ = check(False)
print("\n".join(bad) or "ok", "(%d icons checked, %d blocks take a GVK tread)" % (n, need))
sys.exit(1 if bad else 0)
