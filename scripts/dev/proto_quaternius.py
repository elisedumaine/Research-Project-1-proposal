"""Prototype: Quaternius characters (CC0) with a twist, side by side in /obj/quat_proto.

A: the head of the base character, the peasant outfit, as is.
B: floating hands (the arms between shoulder and wrist are gone, the hands follow their bones),
   a bigger head, buns.
C: B with floating feet too (the shins are gone) and long hair.

Run through the bridge:  python Tools/houdini.py -f <this file>
Saves captures/quaternius_board.png.
"""
import os

import hou

ROOT = "C:/Users/lilis/Documents/Quaternius"
UBC = ROOT + "/UBC/Universal Base Characters[Standard]"
OUTFITS = ROOT + "/Outfits/Modular Character Outfits - Fantasy[Standard]/Exports/glTF (Godot-Unreal)/Modular Parts"
HAIR = UBC + "/Hairstyles/Rigged to Head Bone/glTF (Godot -Unreal)"
KIT = "C:/Users/lilis/Documents/Low-Poly-Nature-Kit"

obj = hou.node("/obj")
old = obj.node("quat_proto")
if old:
    old.destroy()
geo = obj.createNode("geo", "quat_proto")


def skinned_nodes(path):
    """The glTF nodes that carry a skinned mesh."""
    import json
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    return [(index, node.get("name", "")) for index, node in enumerate(data["nodes"]) if "skin" in node and "mesh" in node]


def character(name, path, only=None):
    """One import per skinned mesh of the file, merged (only: keep the meshes with these names)."""
    found = [n for n in skinned_nodes(path) if not only or n[1] in only]
    nodes = []
    for index, (node_id, node_name) in enumerate(found):
        node = geo.createNode("kinefx::gltfcharacterimport", "%s_%d" % (name, index))
        node.parm("gltffile").set(path)
        node.parm("nodeid").set(node_id)
        nodes.append(node)
    if len(nodes) == 1:
        return nodes[0]
    merge = geo.createNode("merge", name)
    for index, node in enumerate(nodes):
        merge.setInput(index, node, 0)
    return merge


# The skeleton's joints in the rest pose, from the base character.
base = character("base", UBC + "/Base Characters/Godot - UE/Superhero_Female_FullBody.gltf", ("Superhero_Female",))
eyes = character("eyes", UBC + "/Base Characters/Godot - UE/Superhero_Female_FullBody.gltf", ("Eyes",))
base.cook(force=True)
skeleton = base.geometry(1) or base.geometry(0)
print(base.errors(), base.warnings())
joints = {}
for point in skeleton.points():
    joints[point.attribValue("name")] = point.position()
print(sorted(joints)[:10], joints.get("Head"), joints.get("hand_l"))


def vec(name):
    p = joints[name]
    return "{%f, %f, %f}" % (p[0], p[1], p[2])


def wrangle(name, source, code):
    node = geo.createNode("attribwrangle", name)
    node.setInput(0, source, 0)
    node.parm("snippet").set(code)
    return node


# Only the head of the base body is kept: the clothes cover the rest.
head_only = wrangle("head_only", base, """
vector neck = %s;
if (@P.y < neck.y - 0.03) removepoint(0, @ptnum);
""" % vec("neck_01"))

GAP_ARMS = """
// Remove what lies along shoulder -> wrist on each side: the hands float.
foreach (string side; {"l", "r"}) {
    vector a = point(1, "P", findattribval(1, "point", "name", "upperarm_" + side));
    vector b = point(1, "P", findattribval(1, "point", "name", "hand_" + side));
    vector d = b - a;
    float t = dot(@P - a, d) / dot(d, d);
    vector q = a + clamp(t, 0, 1) * d;
    if (t > 0.08 && t < 0.93 && length(@P - q) < 0.11) removepoint(0, @ptnum);
}
"""
GAP_LEGS = """
// Remove the shins: the feet float under the knees.
foreach (string side; {"l", "r"}) {
    vector a = point(1, "P", findattribval(1, "point", "name", "calf_" + side));
    vector b = point(1, "P", findattribval(1, "point", "name", "foot_" + side));
    vector d = b - a;
    float t = dot(@P - a, d) / dot(d, d);
    vector q = a + clamp(t, 0, 1) * d;
    if (t > 0.12 && t < 0.86 && length(@P - q) < 0.14) removepoint(0, @ptnum);
}
"""
BIG_HEAD = """
// A bigger head (and its hair), grown from the neck.
vector neck = %s;
if (@P.y > neck.y - 0.01) @P = neck + (@P - neck) * 1.28;
""" % vec("neck_01")


def outfit(prefix, hair, arms_gap, legs_gap, big_head, offset):
    pieces = [head_only, eyes] + [character(prefix + p, OUTFITS + "/Female_Peasant_%s.gltf" % p) for p in ("Body", "Legs", "Feet", "Arms")]
    pieces.append(character(prefix + "hair", HAIR + "/%s.gltf" % hair))
    pieces.append(character(prefix + "brows", HAIR + "/Eyebrows_Female.gltf"))
    merge = geo.createNode("merge", prefix + "merge")
    for index, piece in enumerate(pieces):
        merge.setInput(index, piece, 0)
    last = merge
    for flag, code, name in ((arms_gap, GAP_ARMS, "arms"), (legs_gap, GAP_LEGS, "legs")):
        if flag:
            node = wrangle(prefix + name, last, code)
            node.setInput(1, base, 1)
            last = node
    if big_head:
        last = wrangle(prefix + "head", last, BIG_HEAD)
    move = geo.createNode("xform", prefix + "place")
    move.setInput(0, last, 0)
    move.parm("tx").set(offset)
    return move


variants = [outfit("a_", "Hair_SimpleParted", False, False, False, -1.0),
            outfit("b_", "Hair_Buns", True, False, True, 0.0),
            outfit("c_", "Hair_Long", True, True, True, 1.0)]
board = geo.createNode("merge", "board")
for index, node in enumerate(variants):
    board.setInput(index, node, 0)
board.setDisplayFlag(True)
board.setRenderFlag(True)
geo.layoutChildren()
board.cook(force=True)
print("points", len(board.geometry().points()), "prims", len(board.geometry().prims()))

# A front picture of the three.
cam = obj.node("quat_cam") or obj.createNode("cam", "quat_cam")
cam.parmTuple("t").set((0.0, 1.05, 4.6))
cam.parmTuple("r").set((-3.0, 0.0, 0.0))
cam.parm("resx").set(1600)
cam.parm("resy").set(900)
import toolutils
viewer = toolutils.sceneViewer()
viewer.setPwd(obj)
viewport = viewer.curViewport()
viewport.setCamera(cam)
settings = viewport.settings()
settings.setLighting(hou.viewportLighting.Headlight)
settings.displaySet(hou.displaySetType.DisplayModel).setShadedMode(hou.glShadingType.Smooth)
hou.clearAllSelected()
os.makedirs(KIT + "/captures", exist_ok=True)
flip = viewer.flipbookSettings().stash()
flip.frameRange((hou.frame(), hou.frame()))
flip.output(KIT + "/captures/quaternius_board.png")
flip.outputToMPlay(False)
flip.resolution((1600, 900))
viewer.flipbook(viewport, flip)
print("saved")
