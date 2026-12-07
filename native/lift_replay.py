"""Bake a VIEW-ONLY GLB replay from committed native fixed-tick samples.

No movement or door interpolation is simulated here. All animated translations
come from the native host. The two landing slabs and equipment marker reuse the
reference cabin-floor box mesh. This replay is deliberately NOT a runtime asset.
"""
import copy
import json
import math
import struct

from bim_lift_runtime_bundle import _reference_json


def _point(value):
    if (not isinstance(value, list) or len(value) != 3 or
            any(type(x) not in (int, float) or not math.isfinite(x) or abs(x) > 100000 for x in value)):
        raise ValueError("Invalid native replay point")
    return value


def build_replay(reference, trace):
    doc = _reference_json(reference)
    if (trace.get("format") != "hospital-native-lift-trace" or
            trace.get("schema") != 1 or trace.get("synthetic") is not True or
            trace.get("tickRate") != 20):
        raise ValueError("Invalid native trace")
    frames = trace.get("frames")
    shell = trace.get("shell")
    if not isinstance(frames, list) or not 2 <= len(frames) <= 500 or not isinstance(shell, list) or len(shell) != 2:
        raise ValueError("Native replay budget")
    original_ids = [node["name"] for node in doc["nodes"]]
    if len(original_ids) != 16 or len(set(original_ids)) != 16 or "c-floor" not in original_ids:
        raise ValueError("Expected reviewed synthetic reference")
    poses, actor, ticks = {name: [] for name in original_ids}, [], []
    for frame in frames:
        tick = frame["tick"]
        if type(tick) is not int or tick < 0 or (ticks and tick != ticks[-1] + 1):
            raise ValueError("Native trace ticks must be consecutive")
        ticks.append(tick)
        actor.append(_point(frame["actorM"]))
        nodes = frame["nodes"]
        if not isinstance(nodes, list) or [n["id"] for n in nodes] != original_ids:
            raise ValueError("Native trace node identity differs")
        for n in nodes:
            poses[n["id"]].append(_point(n["translationM"]))
    if (not any(f["riding"] is True for f in frames) or frames[-1]["riding"] or
            frames[-1]["queuedTrips"] != 0 or frames[-1]["agentPhase"] != 7):
        raise ValueError("Native trace does not contain completed ride")
    json_size = struct.unpack_from("<I", reference, 12)[0]
    data = bytearray(reference[28+json_size:])
    if len(doc["buffers"]) != 1 or doc["buffers"][0]["byteLength"] != len(data):
        raise ValueError("Unexpected replay reference buffer")
    if doc.get("animations"):
        raise ValueError("Reference must be immutable and unanimated")

    def accessor(values, kind, bounds=False):
        width = 1 if kind == "SCALAR" else 3
        start = len(data)
        for value in values:
            data.extend(struct.pack("<" + "f"*width, *value))
        index = len(doc["bufferViews"])
        doc["bufferViews"].append({"buffer": 0, "byteOffset": start, "byteLength": len(data)-start})
        acc = {"bufferView": index, "componentType": 5126, "count": len(values), "type": kind}
        if bounds:
            acc["min"] = list(struct.unpack_from("<"+"f"*width,data,start))
            acc["max"] = list(struct.unpack_from("<"+"f"*width,data,len(data)-4*width))
        doc["accessors"].append(acc)
        return len(doc["accessors"])-1

    # The reviewed cabin floor is a solid rectangular box. Instance its
    # mesh with a fitted scale; no duplicate source mesh generation.
    floor_node = doc["nodes"][original_ids.index("c-floor")]
    floor_mesh = doc["meshes"][floor_node["mesh"]]
    primitive = floor_mesh["primitives"][0]
    bounds = doc["accessors"][primitive["attributes"]["POSITION"]]
    lower, upper = _point(bounds["min"]), _point(bounds["max"])
    size = [b-a for a,b in zip(lower,upper)]
    if any(v <= 0 for v in size):
        raise ValueError("Degenerate replay box mesh")

    def instance_box(name, lo, hi, color):
        lo, hi = _point(lo), _point(hi)
        scale = [(b-a)/s for a,b,s in zip(lo,hi,size)]
        if any(s <= 0 for s in scale):
            raise ValueError("Degenerate replay instance")
        translation = [a-b*s for a,b,s in zip(lo,lower,scale)]
        mesh = copy.deepcopy(floor_mesh)
        material = len(doc["materials"])
        doc["materials"].append({"name": name, "pbrMetallicRoughness": {
            "baseColorFactor": color, "metallicFactor": 0, "roughnessFactor": .85}})
        for p in mesh["primitives"]:
            p["material"] = material
        mesh["name"] = name
        node_index = len(doc["nodes"])
        doc["nodes"].append({"name": name, "mesh": len(doc["meshes"]),
                             "scale": scale, "translation": translation})
        doc["meshes"].append(mesh)
        doc["scenes"][doc.get("scene", 0)]["nodes"].append(node_index)
        return node_index, translation

    for i, slab in enumerate(shell):
        instance_box("synthetic-landing-"+str(i),slab["minM"],slab["maxM"],[.55,.65,.7,1])
    marker, offset = instance_box("synthetic-equipment-marker",[-.1,.005,-.1],[.1,.305,.1],[.12,.7,.9,1])
    actor_translations = [[x+y for x,y in zip(p,offset)] for p in actor]

    animation = {"name": "Committed native lift trip", "samplers": [], "channels": []}
    time = accessor([((t-ticks[0])/20,) for t in ticks], "SCALAR", True)
    def animate(node, values):
        doc["nodes"][node]["translation"] = values[0]
        if all(v == values[0] for v in values):
            return
        animation["samplers"].append({"input": time, "output": accessor(values,"VEC3"),
                                      "interpolation": "STEP"})
        animation["channels"].append({"sampler": len(animation["samplers"])-1,
                                      "target": {"node": node, "path": "translation"}})
    for i, name in enumerate(original_ids):
        animate(i, poses[name])
    animate(marker, actor_translations)
    if not animation["channels"]:
        raise ValueError("Missing animated native samples")
    doc["animations"] = [animation]
    doc["extras"]["viewOnlyNativeReplay"] = True
    doc["extras"]["tickRate"] = 20
    doc["buffers"][0]["byteLength"] = len(data)
    payload = json.dumps(doc,separators=(",",":"),allow_nan=False).encode()
    payload += b" " * (-len(payload)%4)
    return (struct.pack("<4sII",b"glTF",2,28+len(payload)+len(data))+
            struct.pack("<I4s",len(payload),b"JSON")+payload+
            struct.pack("<I4s",len(data),b"BIN\0")+data)

def verify_replay(reference, replay, trace):
    """Decode baked animation channels and compare every key to native samples."""
    source = _reference_json(reference)
    doc = _reference_json(replay)
    if doc["extras"].get("viewOnlyNativeReplay") is not True:
        raise ValueError("Missing replay marker")
    frames = trace["frames"]
    start = 28+struct.unpack_from("<I",replay,12)[0]
    binary = replay[start:]
    original = reference[28+struct.unpack_from("<I",reference,12)[0]:]
    if not binary.startswith(original):
        raise ValueError("Reference geometry changed")
    anim = doc["animations"][0]
    channels = {}
    def read(index,width):
        acc=doc["accessors"][index];view=doc["bufferViews"][acc["bufferView"]]
        return list(struct.iter_unpack("<"+"f"*width,binary[view["byteOffset"]:view["byteOffset"]+view["byteLength"]]))
    for ch in anim["channels"]:
        node=ch["target"]["node"];sampler=anim["samplers"][ch["sampler"]]
        if node in channels or sampler["interpolation"]!="STEP" or ch["target"]["path"]!="translation":
            raise ValueError("Unexpected animation channel")
        times=read(sampler["input"],1)
        if len(times)!=len(frames) or any(abs(t[0]-i/20)>1e-5 for i,t in enumerate(times)):
            raise ValueError("Replay tick clock differs")
        channels[node]=read(sampler["output"],3)
    for i,n in enumerate(source["nodes"]):
        expected=[f["nodes"][i]["translationM"] for f in frames]
        actual=channels.get(i,[doc["nodes"][i]["translation"]]*len(frames))
        if len(actual)!=len(expected) or any(abs(a-b)>1e-5 for x,y in zip(actual,expected) for a,b in zip(x,y)):
            raise ValueError("Replay node differs from native trace")
    marker=len(doc["nodes"])-1
    if doc["nodes"][marker]["name"]!="synthetic-equipment-marker" or marker not in channels:
        raise ValueError("Missing moving equipment marker")
    actual=channels[marker]
    offset=[a-b for a,b in zip(actual[0],frames[0]["actorM"])]
    if len(actual)!=len(frames) or any(abs(a-b-o)>1e-5 for p,f in zip(actual,frames)
                                       for a,b,o in zip(p,f["actorM"],offset)):
        raise ValueError("Replay equipment motion differs from native trace")
    return True
