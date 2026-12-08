"""Transfer the single-screen layout geometry by named pane, retaining Japanese references."""
from collections import Counter
import math
import struct

from .resources import Change, digest, mapped_name, mapped_path
from onescreen_table import parse_layout, RECORD

LAYOUT = 0x15302EF4
FLOATS = {0: {0x0C, 0x10, 0x18, 0x1C},
          1: {0x0C, 0x10, 0x18, 0x1C},
          2: {0x0C, 0x10},
          3: {0x18, 0x1C, 0x28, 0x2C, 0x34, 0x38},
          4: {0x0C, 0x10, 0x14, 0x18},
          5: {0x0C, 0x10, 0x18, 0x1C}}
POSITION = {0: (0x0C, 0x10), 1: (0x0C, 0x10), 2: (0x0C, 0x10),
            3: (0x28, 0x2C), 4: (0x0C, 0x10), 5: (0x0C, 0x10)}
SIZE = {0: (0x18, 0x1C), 3: (0x34, 0x38), 4: (0x14, 0x18), 5: (0x18, 0x1C)}


def pane_key(pane):
    parts = []
    while pane:
        parts.append((pane.kind, pane.name))
        pane = pane.parent
    return tuple(reversed(parts))


def panes(data):
    out = {}
    def siblings(items, parent):
        counts = Counter()
        for pane in items:
            identity = pane.kind, pane.name
            key = parent + ((pane.kind, pane.name, counts[identity]),)
            counts[identity] += 1
            out[key] = pane
            siblings(pane.children, key)
    siblings(parse_layout(data), ())
    return out


def f(data, at):
    value = struct.unpack_from("<f", data, at)[0]
    if not math.isfinite(value):
        raise ValueError("Layout contains a non-finite geometry value")
    return value


def transfer(before, after, japanese, ctx, label):
    old, new, target = panes(before), panes(after), panes(japanese)
    if set(old) != set(new):
        raise ValueError(f"The original single-screen MOD changed the pane tree: {label}")
    output = bytearray(japanese)
    fields = 0
    missing = []
    for key, a in old.items():
        b = new[key]
        size = RECORD[a.kind] - 8
        differences = [at for at in range(0, size, 4)
                       if before[a.offset + at:a.offset + at + 4] != after[b.offset + at:b.offset + at + 4]]
        # These upper bits are unused serialized padding; source files contain allocator residue.
        differences = [at for at in differences if not (a.kind == 2 and at == 0x1C
                        and (struct.unpack_from("<I", before, a.offset + at)[0]
                             ^ struct.unpack_from("<I", after, b.offset + at)[0]) & 0x1FFF == 0)
                       and not (a.kind == 3 and at == 0x70
                        and (struct.unpack_from("<I", before, a.offset + at)[0]
                             ^ struct.unpack_from("<I", after, b.offset + at)[0]) & 0x3FFFFFFF == 0)]
        if not differences:
            continue
        if any(at not in FLOATS[a.kind] for at in differences):
            raise ValueError(f"Unclassified layout edit: {label}: {a.name}: {differences}")
        c = target.get(key)
        if c is None:
            missing.append(a.name)
            continue
        for at in differences:
            av, bv, cv = f(before, a.offset + at), f(after, b.offset + at), f(japanese, c.offset + at)
            if at in POSITION[a.kind]:
                axis = POSITION[a.kind].index(at)
                size_field = SIZE.get(a.kind, (None, None))[axis]
                scale = 1.0
                if size_field is not None:
                    sa, sb = f(before, a.offset + size_field), f(after, b.offset + size_field)
                    if sa:
                        scale = sb / sa
                value = bv + (cv - av) * scale
            else:
                if not av:
                    if cv != av:
                        raise ValueError(f"Cannot scale zero-sized regional pane: {label}: {a.name}")
                    value = bv
                else:
                    value = cv * bv / av
            if not math.isfinite(value) or abs(value) > 100000:
                raise ValueError(f"Invalid converted layout geometry: {label}: {a.name}")
            struct.pack_into("<f", output, c.offset + at, value)
            fields += 1
    result = bytes(output)
    if set(panes(result)) != set(target):
        raise ValueError(f"Converted layout changed Japanese pane identity: {label}")
    if missing:
        if not label.endswith("ui803") or len(missing) != 36:
            raise ValueError(f"Unexpected missing Japanese panes: {label}: {missing}")
        ctx.notes.append(f"hud: {label}: retained Japanese menu structure; omitted {len(missing)} US-only language/expansion panes")
    return result, fields


def changes(ctx):
    out = []
    layouts = Counter()
    fields = 0
    for path, source in ctx.source_arcs("chinese-4g-single-screen"):
        try:
            original = ctx.source("chinese-4g", path)
        except KeyError:
            original = ctx.usa(path)
        destination = "data/v00a00.arc" if path == "eng/data/v00a00_map.arc" else mapped_path(path)
        changed_layouts = [(key, member) for key, member in source.members.items()
                           if member.kind == LAYOUT and member.raw != original.members[key].raw]
        if not changed_layouts:
            continue
        japanese = ctx.japanese(destination)
        for key, member in changed_layouts:
            target_name = mapped_name(member.name)
            target = japanese.members.get((target_name, LAYOUT))
            if target is None:
                raise ValueError(f"Japanese layout does not exist: {destination}: {target_name}")
            data, count = transfer(original.members[key].raw, member.raw, target.raw, ctx, target_name)
            fields += count
            if data != target.raw:
                out.append(Change("hud", destination, target_name, LAYOUT, data, digest(target.raw)))
                layouts[destination] += 1
    ctx.notes.append(f"hud: transferred {fields} geometry fields in {len(out)} Japanese layouts across {len(layouts)} archives; "
                     "all Japanese member names, resource references, strings and pane trees retained")
    return out
