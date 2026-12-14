"""Prototype: funny body shapes and low-poly hands for the Quaternius characters.

Reads the pieces of /obj/quat_proto (proto_quaternius.py, not changed here) and builds
/obj/quat_bodies: five silhouettes side by side, all with floating, faceted (low-poly) hands.
Every change follows the skin weights, bone by bone, so the shapes will still bend with
the animations once baked:

  girth  - each bone's flesh pushed away from (or pulled to) the bone's axis,
  head   - the head (and its hair, brows, eyes) grown around the neck,
  hands  - the hands grown around the wrist,
  height - the whole body taller or shorter.

Saves captures/quaternius_bodies.png and captures/quaternius_hands.png.
Run through the bridge:  python Tools/houdini.py -f <this file>
"""
import hou
import toolutils

KIT = "C:/Users/lilis/Documents/Low-Poly-Nature-Kit"
# Built off to the side, away from the other prototypes and their cameras.
AWAY = 40.0
proto = hou.node("/obj/quat_proto")
obj = hou.node("/obj")
old = obj.node("quat_bodies")
if old:
    old.destroy()
geo = obj.createNode("geo", "quat_bodies")

# The rest skeleton of the base character.
base = proto.node("base_0")
base.cook(force=True)
joints = {p.attribValue("name"): p.position() for p in base.geometry(1).points()}
CHILD = {"pelvis": "spine_01", "spine_01": "spine_02", "spine_02": "spine_03", "spine_03": "neck_01", "neck_01": "Head",
         "clavicle_l": "upperarm_l", "upperarm_l": "lowerarm_l", "lowerarm_l": "hand_l",
         "clavicle_r": "upperarm_r", "upperarm_r": "lowerarm_r", "lowerarm_r": "hand_r",
         "thigh_l": "calf_l", "calf_l": "foot_l", "foot_l": "ball_l",
         "thigh_r": "calf_r", "calf_r": "foot_r", "foot_r": "ball_r"}
REGIONS = {
    "torso_low": ("pelvis", "spine_01"),
    "torso_high": ("spine_02", "spine_03", "clavicle_l", "clavicle_r"),
    "arms": ("upperarm_l", "lowerarm_l", "upperarm_r", "lowerarm_r"),
    "thighs": ("thigh_l", "thigh_r"),
    "shins": ("calf_l", "calf_r"),
    "feet": ("foot_l", "foot_r", "ball_l", "ball_r"),
    "neck": ("neck_01",),
}

# name, girth per region, head, hands, height
SHAPES = [
    ("Wanderer", {}, 1.15, 1.25, 1.0),
    ("Pear", {"torso_low": 1.7, "torso_high": 0.85, "thighs": 1.55, "shins": 1.15, "arms": 0.8}, 1.2, 1.4, 0.95),
    ("Pebble", {"torso_low": 1.85, "torso_high": 1.6, "thighs": 1.2, "shins": 0.85, "arms": 1.1, "neck": 0.6}, 1.45, 1.7, 0.82),
    ("Twig", {"torso_low": 0.62, "torso_high": 0.62, "thighs": 0.6, "shins": 0.55, "arms": 0.6, "neck": 0.7}, 1.55, 1.6, 1.08),
    ("Bear", {"torso_low": 1.05, "torso_high": 1.2, "thighs": 0.7, "shins": 0.65, "arms": 1.7, "neck": 1.6}, 0.9, 2.3, 1.0),
]


def vec(p):
    return "{%f, %f, %f}" % (p[0], p[1], p[2])


def shape_code(girths, head, hands, height):
    names, starts, ends, scales = [], [], [], []
    for region, bones in REGIONS.items():
        for bone in bones:
            names.append('"%s"' % bone)
            starts.append(vec(joints[bone]))
            ends.append(vec(joints[CHILD.get(bone, bone)]))
            scales.append("%f" % girths.get(region, 1.0))
    return """
string names[] = {%s};
vector starts[] = {%s};
vector ends[] = {%s};
float girth[] = {%s};
string paths[] = detail(0, "boneCapture_pCaptPath");
int index[] = i[]@boneCapture_index;
float weight[] = f[]@boneCapture_data;
vector rest = @P;
vector moved = {0, 0, 0};
float used = 0, headw = 0, handw = 0;
for (int k = 0; k < len(index); k++) {
    if (index[k] < 0) continue;
    string bone = paths[index[k]];
    float w = weight[k];
    if (bone == "Head") headw += w;
    if (match("hand_*", bone) || match("index_*", bone) || match("middle_*", bone) || match("ring_*", bone)
        || match("pinky_*", bone) || match("thumb_*", bone)) handw += w;
    int at = find(names, bone);
    if (at < 0) continue;
    // Push the flesh away from the bone's axis (or pull it in).
    vector a = starts[at], b = ends[at], d = b - a;
    float t = length2(d) > 1e-8 ? clamp(dot(rest - a, d) / dot(d, d), 0, 1) : 0;
    vector q = a + t * d;
    moved += w * (q + (rest - q) * girth[at]);
    used += w;
}
vector p = used > 0 ? moved + rest * (1 - used) : rest;
// The head grows around the neck, the hands around the wrists.
vector neck = %s;
p = lerp(p, neck + (p - neck) * %f, clamp(headw, 0, 1));
foreach (string side; {"l", "r"}) {
    vector wrist = side == "l" ? %s : %s;
    if (handw > 0 && sign(rest.x) == (side == "l" ? 1 : -1))
        p = lerp(p, wrist + (p - wrist) * %f, clamp(handw, 0, 1));
}
f@handw = handw;
// Taller or shorter, from the ground.
p.y *= %f;
@P = p;
""" % (", ".join(names), ", ".join(starts), ", ".join(ends), ", ".join(scales),
       vec(joints["neck_01"]), head, vec(joints["hand_l"]), vec(joints["hand_r"]), hands, height)


GAP_ARMS = """
// Floating hands: nothing between the shoulder and the wrist.
foreach (string side; {"l", "r"}) {
    vector a = %s, b = %s;
    if (side == "r") { a = %s; b = %s; }
    vector d = b - a;
    float t = dot(@P - a, d) / dot(d, d);
    vector q = a + clamp(t, 0, 1) * d;
    if (t > 0.08 && t < 0.93 && length(@P - q) < 0.11) removepoint(0, @ptnum);
}
""" % (vec(joints["upperarm_l"]), vec(joints["hand_l"]), vec(joints["upperarm_r"]), vec(joints["hand_r"]))

PIECES = ["head_only", "eyes_0", "b_Body_0", "b_Legs_0", "b_Feet_0", "b_Arms_0", "b_hair_0", "b_brows_0"]


def piece(name):
    fetch = geo.createNode("object_merge", "get_" + name)
    fetch.parm("objpath1").set(proto.node(name).path())
    unpack = geo.createNode("captureattribunpack", "unpack_" + name)
    unpack.setInput(0, fetch, 0)
    last = unpack
    if name == "b_Arms_0":
        gap = geo.createNode("attribwrangle", "gap_arms")
        gap.setInput(0, last, 0)
        gap.parm("snippet").set(GAP_ARMS)
        last = gap
    return last


sources = [piece(name) for name in PIECES]
together = geo.createNode("merge", "pieces")
for index, source in enumerate(sources):
    together.setInput(index, source, 0)
clean = geo.createNode("attribdelete", "clean")
clean.setInput(0, together, 0)
clean.parm("ptdel").set("Cd Alpha")
clean.parm("vtxdel").set("Cd Alpha N")
clean.parm("primdel").set("shop_materialpath material_override")


def lowpoly_hands(source, name, keep):
    """The hands (by their skin weights) reduced to big flat facets; the rest stays smooth."""
    group = geo.createNode("attribwrangle", name + "_handgroup")
    group.setInput(0, source, 0)
    group.parm("class").set(1)                 # primitives
    group.parm("snippet").set('float h = 0; int pts[] = primpoints(0, @primnum); foreach (int p; pts) h += point(0, "handw", p); i@group_hands = h / len(pts) > 0.5;')
    reduce = geo.createNode("polyreduce::2.0", name + "_reduce")
    reduce.setInput(0, group, 0)
    reduce.parm("group").set("hands")
    reduce.parm("percentage").set(keep)
    smooth = geo.createNode("normal", name + "_smooth")
    smooth.setInput(0, reduce, 0)
    smooth.parm("type").set(1)                 # vertices: smooth
    facets = geo.createNode("normal", name + "_facets")
    facets.setInput(0, smooth, 0)
    facets.parm("group").set("hands")
    facets.parm("type").set(2)                 # primitives: one flat normal per facet
    return facets


board = geo.createNode("merge", "board")
for index, (name, girths, head, hands, height) in enumerate(SHAPES):
    shaped = geo.createNode("attribwrangle", "shape_" + name)
    shaped.setInput(0, clean, 0)
    shaped.parm("snippet").set(shape_code(girths, head, hands, height))
    hands_done = lowpoly_hands(shaped, name, 12.0)
    move = geo.createNode("xform", "place_" + name)
    move.setInput(0, hands_done, 0)
    move.parm("tx").set(AWAY + (index - 2) * 2.3)
    board.setInput(index, move, 0)

# Close-up board of one hand: smooth, 25 %, 12 %, 6 %.
hand_board = geo.createNode("merge", "hand_board")
reference = geo.node("shape_Wanderer")
for index, keep in enumerate((100.0, 12.0, 6.0, 3.0)):
    last = lowpoly_hands(reference, "hand%d" % index, keep) if keep < 100 else reference
    keep_hand = geo.createNode("blast", "only_hand%d" % index)
    keep_hand.setInput(0, last, 0)
    keep_hand.parm("group").set("@handw<0.5 @P.x<0" if keep < 100 else "@handw<0.5 @P.x<0")
    keep_hand.parm("grouptype").set(3)          # points
    move = geo.createNode("xform", "place_hand%d" % index)
    move.setInput(0, keep_hand, 0)
    move.parm("tz").set(-index * 0.24)
    move.parm("tx").set(AWAY)
    hand_board.setInput(index, move, 0)

geo.layoutChildren()
for node in (board, hand_board):
    node.cook(force=True)
proto.setDisplayFlag(False)
faces = obj.node("quat_faces")
was_faces = faces.isDisplayFlagSet() if faces else False
if faces:
    faces.setDisplayFlag(False)


def picture(node, path, t, size, r=(-3.0, 0.0, 0.0), focal=50.0):
    node.setDisplayFlag(True)
    node.setRenderFlag(True)
    cam = obj.node("bodies_cam") or obj.createNode("cam", "bodies_cam")
    cam.parmTuple("t").set(t)
    cam.parmTuple("r").set(r)
    cam.parm("resx").set(size[0])
    cam.parm("resy").set(size[1])
    viewer = toolutils.sceneViewer()
    viewer.setPwd(obj)
    viewport = viewer.curViewport()
    viewport.setCamera(cam)
    settings = viewport.settings()
    settings.setLighting(hou.viewportLighting.Headlight)
    settings.displaySet(hou.displaySetType.DisplayModel).setShadedMode(hou.glShadingType.Smooth)
    # Only the geometry: no handles, guides or highlighted current geometry in the picture.
    for guide in (hou.viewportGuide.NodeGuides, hou.viewportGuide.NodeHandles, hou.viewportGuide.CurrentGeometry,
                  hou.viewportGuide.TemplateGeometry, hou.viewportGuide.FillSelections, hou.viewportGuide.OriginGnomon):
        settings.enableGuide(guide, False)
    cam.parm("focal").set(focal)
    hou.clearAllSelected()
    viewer.enterViewState()
    flip = viewer.flipbookSettings().stash()
    flip.frameRange((hou.frame(), hou.frame()))
    flip.output(path)
    flip.outputToMPlay(False)
    flip.resolution(size)
    viewer.flipbook(viewport, flip)


picture(board, KIT + "/captures/quaternius_bodies.png", (AWAY, 0.95, 5.6), (2400, 1000), focal=24.0)
picture(hand_board, KIT + "/captures/quaternius_hands.png", (AWAY + joints["hand_l"][0] + 0.1, joints["hand_l"][1] + 0.75, -0.37), (1600, 900), (-90.0, 0.0, 0.0))
board.setDisplayFlag(True)
geo.setDisplayFlag(False)
if faces and was_faces:
    faces.setDisplayFlag(True)
print("saved", [len(board.inputs()[i].geometry().prims()) for i in range(len(SHAPES))])
