"""Prototype v3 (the user's pick): whole arms, the hands floating a little off the wrists,
a very low-poly face, low-poly hair floating just above the head, the clothes faceted too.

Builds /obj/quat_v3 from the pieces of /obj/quat_proto (proto_quaternius.py) and saves
captures/quaternius_v3.png (the whole body) and captures/quaternius_v3_face.png (close).
"""
import hou
import toolutils

KIT = "C:/Users/lilis/Documents/Low-Poly-Nature-Kit"
proto = hou.node("/obj/quat_proto")
obj = hou.node("/obj")
old = obj.node("quat_v3")
if old:
    old.destroy()
geo = obj.createNode("geo", "quat_v3")
geo.setDisplayFlag(True)
for other in ("quat_proto", "quat_faces"):
    if obj.node(other):
        obj.node(other).setDisplayFlag(False)

skeleton = geo.createNode("object_merge", "skeleton")
skeleton.parm("objpath1").set(proto.node("base_0").path())
skeleton.parm("objpath1").set(proto.node("base_0").path() + "")


def fetch(name):
    path = geo.createNode("object_merge", "in_" + name)
    path.parm("objpath1").set(proto.node(name).path())
    clean = geo.createNode("attribdelete", "clean_" + name)
    clean.setInput(0, path, 0)
    clean.parm("ptdel").set("Cd Alpha")
    clean.parm("vtxdel").set("Cd Alpha N")
    clean.parm("primdel").set("shop_materialpath material_override")
    return clean


def reduce(source, count=None, percent=None):
    node = geo.createNode("polyreduce::2.0")
    node.setInput(0, source, 0)
    if count:
        node.parm("target").set(2)
        node.parm("finalcount").set(count)
    else:
        node.parm("percentage").set(percent)
    node.parm("boundaryweight").set(4.0)
    flat = geo.createNode("normal")
    flat.setInput(0, node, 0)
    flat.parm("type").set(2)              # one normal per face: facets
    return flat


def wrangle(name, source, code):
    node = geo.createNode("attribwrangle", name)
    node.setInput(0, source, 0)
    node.parm("snippet").set(code)
    return node


# The joints of the rest pose, written into the code (the skeleton is the import's second output).
proto.node("base_0").cook(force=True)
joints = {p.attribValue("name"): p.position() for p in proto.node("base_0").geometry(1).points()}


def vec(name):
    p = joints[name]
    return "{%f, %f, %f}" % (p[0], p[1], p[2])


face = reduce(fetch("head_only"), count=700)
# The hair cards become one solid volume, then a few big facets: sculpted low-poly hair.
def solid(source, voxel, thickness, count):
    """Thin hair cards wrapped in one solid shell (a distance field around them), then big facets."""
    volume = geo.createNode("vdbfrompolygons")
    volume.setInput(0, source, 0)
    volume.parm("voxelsize").set(voxel)
    volume.parm("unsigneddist").set(True)
    volume.parm("exteriorbandvoxels").set(6)
    volume.parm("interiorbandvoxels").set(6)
    mesh = geo.createNode("convertvdb")
    mesh.setInput(0, volume, 0)
    mesh.parm("conversion").set("poly")
    mesh.parm("isovalue").set(thickness)
    return reduce(mesh, count=count)


hair = solid(fetch("b_hair_0"), 0.005, 0.012, 300)
# The hair floats a little above the head.
hair = wrangle("float_hair", hair, """
vector head = %s;
@P = head + (@P - head) * 1.06;
@P.y += 0.06;
""" % vec("Head"))
eyes = fetch("eyes_0")
brows = fetch("b_brows_0")
clothes = [reduce(fetch("b_%s_0" % part), percent=25.0) for part in ("Body", "Legs", "Feet")]
arms = reduce(fetch("b_Arms_0"), percent=25.0)
# A gap just before each hand: the hands float off the wrists.
arms = wrangle("wrist_gap", arms, """
foreach (string side; {"l", "r"}) {
    vector wrist = side == "l" ? %s : %s;
    vector elbow = side == "l" ? %s : %s;
    vector along = normalize(wrist - elbow);
    float t = dot(@P - wrist, along);
    vector q = wrist + t * along;
    if (t > -0.045 && t < -0.005 && length(@P - q) < 0.09) removepoint(0, @ptnum);
}
""" % (vec("hand_l"), vec("hand_r"), vec("lowerarm_l"), vec("lowerarm_r")))

body = geo.createNode("merge", "body")
for index, piece in enumerate([face, hair, eyes, brows, arms] + clothes):
    body.setInput(index, piece, 0)
body.setDisplayFlag(True)
body.setRenderFlag(True)
geo.layoutChildren()
body.cook(force=True)
print("prims", len(body.geometry().prims()))

viewer = toolutils.sceneViewer()
viewer.setPwd(obj)
viewport = viewer.curViewport()
settings = viewport.settings()
settings.setLighting(hou.viewportLighting.Headlight)
settings.displaySet(hou.displaySetType.DisplayModel).setShadedMode(hou.glShadingType.Smooth)
settings.setDisplayOrthoGrid(False) if hasattr(settings, "setDisplayOrthoGrid") else None


def shoot(name, position, rotation, size):
    cam = obj.node(name) or obj.createNode("cam", name)
    cam.parmTuple("t").set(position)
    cam.parmTuple("r").set(rotation)
    cam.parm("resx").set(size[0])
    cam.parm("resy").set(size[1])
    cam.setDisplayFlag(False)
    viewport.setCamera(cam)
    hou.clearAllSelected()
    flip = viewer.flipbookSettings().stash()
    flip.frameRange((hou.frame(), hou.frame()))
    flip.output(KIT + "/captures/%s.png" % name.replace("cam_", "quaternius_"))
    flip.outputToMPlay(False)
    flip.resolution(size)
    viewer.flipbook(viewport, flip)


shoot("cam_v3", (0.4, 0.95, 4.2), (0.0, 8.0, 0.0), (1600, 900))
shoot("cam_v3_face", (0.32, 1.66, 0.95), (-4.0, 20.0, 0.0), (1600, 900))
print("saved")
