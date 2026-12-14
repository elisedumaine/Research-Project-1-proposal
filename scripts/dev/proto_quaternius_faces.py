"""Low-poly faces for the Quaternius heads: the face is reduced to fewer and fewer flat facets,
each piece on its own (the eyes stay round, the hair is reduced gently).

Builds /obj/quat_faces (needs /obj/quat_proto from proto_quaternius.py) and saves
captures/quaternius_faces.png: original, then the face at about 1500, 700 and 350 triangles.
"""
import hou
import toolutils

KIT = "C:/Users/lilis/Documents/Low-Poly-Nature-Kit"
proto = hou.node("/obj/quat_proto")
obj = hou.node("/obj")
old = obj.node("quat_faces")
if old:
    old.destroy()
geo = obj.createNode("geo", "quat_faces")


def fetch(source):
    path = geo.createNode("object_merge")
    path.parm("objpath1").set(source.path())
    clean = geo.createNode("attribdelete")
    clean.setInput(0, path, 0)
    clean.parm("ptdel").set("Cd Alpha")
    clean.parm("vtxdel").set("Cd Alpha N")
    clean.parm("primdel").set("shop_materialpath material_override")
    return clean


def reduce(source, count=None, percent=None):
    node = geo.createNode("polyreduce::2.0")
    node.setInput(0, source, 0)
    if count:
        node.parm("target").set(2)            # a final count of polygons
        node.parm("finalcount").set(count)
    else:
        node.parm("percentage").set(percent)
    node.parm("boundaryweight").set(4.0)
    return node


def facets(source, flat):
    node = geo.createNode("normal")
    node.setInput(0, source, 0)
    node.parm("type").set(2 if flat else 1)   # 2: one normal per face (facets), 1: smooth
    return node


face = fetch(proto.node("head_only"))
eyes = fetch(proto.node("eyes_0"))
hair = fetch(proto.node("b_hair_0"))
brows = fetch(proto.node("b_brows_0"))

board = geo.createNode("merge", "board")
for index, (count, hair_percent) in enumerate(((None, None), (1500, 40.0), (700, 25.0), (350, 15.0))):
    merge = geo.createNode("merge")
    if count:
        merge.setInput(0, facets(reduce(face, count=count), True), 0)
        merge.setInput(1, facets(reduce(hair, percent=hair_percent), True), 0)
    else:
        merge.setInput(0, facets(face, False), 0)
        merge.setInput(1, facets(hair, False), 0)
    merge.setInput(2, eyes, 0)
    merge.setInput(3, brows, 0)
    move = geo.createNode("xform")
    move.setInput(0, merge, 0)
    move.parm("tx").set(index * 0.36 - 0.54)
    board.setInput(index, move, 0)
board.setDisplayFlag(True)
board.setRenderFlag(True)
geo.layoutChildren()
proto.setDisplayFlag(False)
board.cook(force=True)

cam = obj.node("faces_cam") or obj.createNode("cam", "faces_cam")
cam.parmTuple("t").set((0.0, 1.58, 1.45))
cam.parmTuple("r").set((-2.0, 0.0, 0.0))
cam.parm("resx").set(1800)
cam.parm("resy").set(700)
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
flip.output(KIT + "/captures/quaternius_faces.png")
flip.outputToMPlay(False)
flip.resolution((1800, 700))
viewer.flipbook(viewport, flip)
print("saved")
