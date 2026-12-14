"""Floating hair for the low-poly faces: a short faceted cap close to the head, and floating pieces.

A: a ponytail of separate faceted beads, floating one after the other behind the head.
B: two floating pigtails, one on each side.
C: one floating lock curling in front of the forehead.

Builds /obj/quat_hair (needs /obj/quat_v3 and /obj/quat_proto) and saves captures/quaternius_hair.png.
"""
import math

import hou
import toolutils

KIT = "C:/Users/lilis/Documents/Low-Poly-Nature-Kit"
UBC = "C:/Users/lilis/Documents/Quaternius/UBC/Universal Base Characters[Standard]"
HAIR = UBC + "/Hairstyles/Rigged to Head Bone/glTF (Godot -Unreal)"
obj = hou.node("/obj")
v3 = hou.node("/obj/quat_v3")
proto = hou.node("/obj/quat_proto")
old = obj.node("quat_hair")
if old:
    old.destroy()
geo = obj.createNode("geo", "quat_hair")
for other in ("quat_proto", "quat_faces", "quat_v3", "quat_bodies"):
    if obj.node(other):
        obj.node(other).setDisplayFlag(False)

proto.node("base_0").cook(force=True)
joints = {p.attribValue("name"): p.position() for p in proto.node("base_0").geometry(1).points()}
HEAD = joints["Head"]


def fetch(path_node):
    node = geo.createNode("object_merge")
    node.parm("objpath1").set(path_node.path())
    return node


def flat(source):
    node = geo.createNode("normal")
    node.setInput(0, source, 0)
    node.parm("type").set(2)
    return node


def bead(centre, size, stretch=(1.0, 1.0, 1.0), turn=(0.0, 0.0, 0.0)):
    """A faceted bead of hair: a coarse polygon sphere, squashed and turned."""
    ball = geo.createNode("sphere")
    ball.parm("type").set("polymesh")
    ball.parm("rows").set(6)
    ball.parm("cols").set(7)
    ball.parmTuple("rad").set((size * stretch[0], size * stretch[1], size * stretch[2]))
    ball.parmTuple("r").set(turn)
    ball.parmTuple("t").set(centre)
    return ball


SPACING = 0.6


def chain(points, sizes, stretch, tilt=None):
    """Faceted strands along the points, each stretched towards the next: a floating lock."""
    merge = geo.createNode("merge")
    for index, (point, size) in enumerate(zip(points, sizes)):
        nxt = points[min(index + 1, len(points) - 1)]
        prev = points[max(index - 1, 0)]
        d = [nxt[k] - prev[k] for k in range(3)]
        length = math.sqrt(sum(c * c for c in d)) or 1.0
        d = [c / length for c in d]
        yaw = math.degrees(math.atan2(d[0], d[2]))
        pitch = -math.degrees(math.asin(max(-1.0, min(1.0, d[1]))))
        # Each strand smaller than its share of the chain: clear gaps between them.
        merge.setInput(index, bead(point, size * SPACING, stretch, (pitch, yaw, 0.0)), 0)
    return merge


def at(dx, dy, dz):
    return (HEAD[0] + dx, HEAD[1] + dy, HEAD[2] + dz)


# The face, eyes and brows of v3 (the very low-poly face).
face = fetch(v3.node(v3.node("body").inputs()[0].name()))
eyes = fetch(v3.node("clean_eyes_0"))
brows = fetch(v3.node("clean_b_brows_0"))
# A short cap close to the head: the buzzed hairstyle, faceted.
cap_in = geo.createNode("kinefx::gltfcharacterimport", "cap")
cap_in.parm("gltffile").set(HAIR + "/Hair_BuzzedFemale.gltf")
import json
with open(HAIR + "/Hair_BuzzedFemale.gltf", encoding="utf-8") as handle:
    data = json.load(handle)
cap_in.parm("nodeid").set([i for i, n in enumerate(data["nodes"]) if "skin" in n and "mesh" in n][0])
clean = geo.createNode("attribdelete")
clean.setInput(0, cap_in, 0)
clean.parm("ptdel").set("Cd Alpha")
clean.parm("vtxdel").set("Cd Alpha N")
clean.parm("primdel").set("shop_materialpath material_override")
reduce = geo.createNode("polyreduce::2.0")
reduce.setInput(0, clean, 0)
reduce.parm("percentage").set(35.0)
cap = flat(reduce)

# A: a ponytail of strands floating behind the head, rising a little then falling.
tail = chain([at(0, 0.15, -0.12), at(0, 0.13, -0.19), at(0, 0.08, -0.25), at(0, 0.01, -0.29), at(0, -0.07, -0.31), at(0, -0.15, -0.31)],
             [0.04, 0.036, 0.031, 0.026, 0.021, 0.016], (0.75, 0.75, 1.5))
# B: two pigtails floating close to each side.
left = chain([at(0.12, 0.11, -0.05), at(0.16, 0.05, -0.07), at(0.18, -0.02, -0.08), at(0.19, -0.09, -0.08)],
             [0.034, 0.03, 0.025, 0.019], (0.75, 0.75, 1.5))
right = chain([at(-0.12, 0.11, -0.05), at(-0.16, 0.05, -0.07), at(-0.18, -0.02, -0.08), at(-0.19, -0.09, -0.08)],
              [0.034, 0.03, 0.025, 0.019], (0.75, 0.75, 1.5))
pigtails = geo.createNode("merge")
pigtails.setInput(0, left, 0)
pigtails.setInput(1, right, 0)
# C: one lock curling down in front of the forehead, just off the face.
curl = []
for step in range(5):
    a = step / 4.0
    curl.append(at(0.035 + 0.04 * math.sin(a * 2.6), 0.17 - 0.11 * a, 0.135 + 0.02 * math.cos(a * 2.6)))
lock = chain(curl, [0.022, 0.02, 0.018, 0.015, 0.012], (0.7, 0.6, 1.7))

board = geo.createNode("merge", "board")
for index, (extra, shift) in enumerate(((tail, -0.42), (pigtails, 0.0), (lock, 0.42))):
    merge = geo.createNode("merge")
    for slot, piece in enumerate((face, eyes, brows, cap, flat(extra))):
        merge.setInput(slot, piece, 0)
    move = geo.createNode("xform")
    move.setInput(0, merge, 0)
    move.parm("tx").set(shift)
    # The ponytail shows best from the side.
    if index == 0:
        move.parm("ry").set(55.0)
    board.setInput(index, move, 0)
board.setDisplayFlag(True)
board.setRenderFlag(True)
geo.layoutChildren()
board.cook(force=True)

cam = obj.node("hair_cam") or obj.createNode("cam", "hair_cam")
cam.parmTuple("t").set((0.0, HEAD[1] + 0.07, 1.45))
cam.parmTuple("r").set((-2.0, 0.0, 0.0))
cam.setDisplayFlag(False)
viewer = toolutils.sceneViewer()
viewer.setPwd(obj)
viewport = viewer.curViewport()
viewport.setCamera(cam)
settings = viewport.settings()
settings.setLighting(hou.viewportLighting.Headlight)
settings.displaySet(hou.displaySetType.DisplayModel).setShadedMode(hou.glShadingType.Smooth)
hou.clearAllSelected()
flip = viewer.flipbookSettings().stash()
flip.frameRange((hou.frame(), hou.frame()))
flip.output(KIT + "/captures/quaternius_hair.png")
flip.outputToMPlay(False)
flip.resolution((1800, 800))
viewer.flipbook(viewport, flip)
print("saved")
