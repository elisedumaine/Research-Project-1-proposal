"""Characters v3 ("Wanderers"): Quaternius characters (CC0) made low poly with floating parts.

For each base (0 = woman, 1 = man), every piece of the character creator:
  body           the head and neck (a very low-poly face), the eyes
  hair_0..7      a short faceted cap and the eyebrows, with floating strands
                 (none, a lock, pigtails, a ponytail, a crest...)
  face_1         a faceted beard
  top_0..4       the shirts and sleeves (peasant, ranger, hood, pauldrons), with the hands
                 floating a little off the wrists
  bottom_0..2, shoes_0..2

Everything is turned from the T pose of the models into the A pose of Quinn (the
animations' mannequin), and written with Quinn's bone names, in Unreal centimetres,
to <kit>/captures/character_q_<base>.json, which Content/Python/lowpoly_character_q.py
bakes into Skeletal Meshes.

Each triangle: three corners (position, normal, rgba, [[bone, weight], ...]); rgba.a is
the paint: 0 keep the colour, 0.5 skin, 1 the chosen colour (rgb is then a shade).

    python Tools/houdini.py "import build_character_q as b; b.build(0)"
"""
import json
import math
import os

import hou

ROOT = "C:/Users/lilis/Documents/Quaternius"
UBC = ROOT + "/UBC/Universal Base Characters[Standard]"
BASE = UBC + "/Base Characters/Godot - UE"
HAIR = UBC + "/Hairstyles/Rigged to Head Bone/glTF (Godot -Unreal)"
PARTS = ROOT + "/Outfits/Modular Character Outfits - Fantasy[Standard]/Exports/glTF (Godot-Unreal)/Modular Parts"
KIT = "C:/Users/lilis/Documents/Low-Poly-Nature-Kit"

BASES = [
    {"name": "Female", "body": "Superhero_Female", "file": "Superhero_Female", "cap": "Hair_BuzzedFemale", "brows": "Eyebrows_Female",
     "skin": BASE + "/T_Superhero_Female_Dark_BaseColor.png"},
    {"name": "Male", "body": "SuperHero_Male", "file": "Superhero_Male", "cap": "Hair_Buzzed", "brows": "Eyebrows_Regular",
     "skin": BASE + "/T_Superhero_Male_Dark.png"},
]

# Quaternius bones -> Quinn's (the leaf bones join their parent's).
BONES = {"spine_02": "spine_03", "spine_03": "spine_05", "Head": "head", "ball_leaf_l": "ball_l", "ball_leaf_r": "ball_r"}
for _finger in ("thumb", "index", "middle", "ring", "pinky"):
    for _side in ("l", "r"):
        BONES["%s_04_leaf_%s" % (_finger, _side)] = "%s_03_%s" % (_finger, _side)

# Quinn's A pose (Unreal cm): the directions the arms and legs must point to.
QUINN = {
    "upperarm_l": (16.06, -2.51, 142.84), "lowerarm_l": (32.4, -1.76, 121.24), "hand_l": (45.47, 14.37, 105.44),
    "upperarm_r": (-16.06, -2.51, 142.84), "lowerarm_r": (-32.4, -1.76, 121.24), "hand_r": (-45.47, 14.37, 105.44),
    "thigh_l": (11.15, 2.65, 95.47), "calf_l": (13.06, 1.7, 49.77), "foot_l": (14.68, 0.04, 8.13),
    "thigh_r": (-11.15, 2.65, 95.47), "calf_r": (-13.06, 1.7, 49.77), "foot_r": (-14.68, 0.04, 8.13),
}
ALIGN = [("upperarm_l", "lowerarm_l"), ("lowerarm_l", "hand_l"), ("upperarm_r", "lowerarm_r"), ("lowerarm_r", "hand_r"),
         ("thigh_l", "calf_l"), ("calf_l", "foot_l"), ("thigh_r", "calf_r"), ("calf_r", "foot_r")]

# The silhouettes (found in scripts/dev/proto_quaternius_bodies.py): the flesh around
# each bone pushed out or pulled in, the head and the hands grown, the body taller or shorter.
# name (English, French for each base), girth per region, head, hands, height
SHAPES = [
    (("Wanderer", "Voyageuse", "Voyageur"), {}, 1.15, 1.25, 1.0),
    (("Pear", "Poire", "Poire"), {"torso_low": 1.7, "torso_high": 0.85, "thighs": 1.55, "shins": 1.15, "arms": 0.8}, 1.2, 1.4, 0.95),
    (("Pebble", "Galet", "Galet"), {"torso_low": 1.4, "torso_high": 1.3, "thighs": 1.15, "shins": 0.9, "arms": 1.05, "neck": 0.85}, 1.3, 1.6, 0.9),
    (("Twig", "Brindille", "Brindille"), {"torso_low": 0.62, "torso_high": 0.62, "thighs": 0.6, "shins": 0.55, "arms": 0.6, "neck": 0.7}, 1.55, 1.6, 1.08),
    (("Bear", "Ourse", "Ours"), {"torso_low": 1.05, "torso_high": 1.2, "thighs": 0.7, "shins": 0.65, "arms": 1.7, "neck": 1.6}, 0.9, 2.3, 1.0),
]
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
HAND_BONES = ("hand_", "thumb", "index", "middle", "ring", "pinky")

FACE_TRIANGLES = 800
SPACING = 0.6          # each floating strand fills this much of its place in the chain


# --- Helpers ------------------------------------------------------------------------------

def _vec(a):
    return hou.Vector3(a[0], a[1], a[2])


def to_unreal(v, scale=100.0):
    """Houdini (m, Y up, facing +Z) to Unreal (cm, Z up, facing +Y)."""
    return (v[0] * scale, v[2] * scale, v[1] * scale)


def from_unreal(v):
    return hou.Vector3(v[0], v[2], v[1]) * 0.01


def skinned_node(path, name=None):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    found = [(i, n.get("name", "")) for i, n in enumerate(data["nodes"]) if "skin" in n and "mesh" in n]
    for index, node_name in found:
        if name is None or node_name == name:
            return index
    raise RuntimeError("no skinned mesh %s in %s" % (name, path))


def texture_of(path):
    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    folder = os.path.dirname(path)
    for image in data.get("images", []):
        if "BaseColor" in image.get("uri", ""):
            return (folder + "/" + image["uri"]).replace("\\", "/")
    return None


class Builder:
    def __init__(self, base, shape=0):
        self.base = BASES[base]
        _names, girths, self.head_scale, self.hand_scale, self.height = SHAPES[shape]
        self.girth = {bone: girths.get(region, 1.0) for region, bones in REGIONS.items() for bone in bones}
        obj = hou.node("/obj")
        old = obj.node("char_q")
        if old:
            old.destroy()
        self.geo = obj.createNode("geo", "char_q")
        self.geo.setDisplayFlag(False)
        self.lookups = {}
        body_path = BASE + "/%s_FullBody.gltf" % self.base["file"]
        self.body_path = body_path
        skeleton_node = self.load(body_path, self.base["body"])
        skeleton_node.cook(force=True)
        skeleton = skeleton_node.geometry(1)
        self.rest = {p.attribValue("name"): p.position() for p in skeleton.points()}
        self.children = {}
        for prim in skeleton.prims():
            parent = prim.vertices()[0].point().attribValue("name")
            child = prim.vertices()[1].point().attribValue("name")
            self.children.setdefault(parent, []).append(child)
        self.pose()

    # --- Nodes ---------------------------------------------------------------------------

    def load(self, path, mesh_name=None):
        node = self.geo.createNode("kinefx::gltfcharacterimport")
        node.parm("gltffile").set(path)
        node.parm("nodeid").set(skinned_node(path, mesh_name))
        return node

    def piece(self, path, mesh_name=None, keep=None, code=None, texture=None):
        """Imported, cleaned, reduced (keep: polygons or a percentage), coloured from its texture, weights unpacked."""
        last = self.load(path, mesh_name)
        clean = self.geo.createNode("attribdelete")
        clean.setInput(0, last, 0)
        clean.parm("ptdel").set("Cd Alpha")
        clean.parm("vtxdel").set("Cd Alpha N")
        last = clean
        if code:
            cut = self.geo.createNode("attribwrangle")
            cut.setInput(0, last, 0)
            cut.parm("snippet").set(code)
            last = cut
        # The bone weights before any reduction: polyreduce keeps the points where they were
        # but scales their weights down, so they are looked up again by position.
        before = self.geo.createNode("captureattribunpack")
        before.setInput(0, last, 0)
        before.cook(force=True)
        original = before.geometry()
        lookup = {}
        for point in original.points():
            p = point.position()
            lookup[(round(p[0], 5), round(p[1], 5), round(p[2], 5))] = (point.attribValue("boneCapture_index"), point.attribValue("boneCapture_data"))
        if keep:
            reduce = self.geo.createNode("polyreduce::2.0")
            reduce.setInput(0, last, 0)
            if keep > 100:
                reduce.parm("target").set(2)
                reduce.parm("finalcount").set(int(keep))
            else:
                reduce.parm("percentage").set(float(keep))
            reduce.parm("originalpoints").set(True)        # points keep their place and their bone weights
            reduce.parm("boundaryweight").set(4.0)
            last = reduce
        triangulate = self.geo.createNode("divide")
        triangulate.setInput(0, last, 0)
        last = triangulate
        texture = texture or texture_of(path)
        if texture:
            colour = self.geo.createNode("attribwrangle")
            colour.setInput(0, last, 0)
            colour.parm("class").set(1)                     # primitives
            colour.parm("snippet").set('vector uv = primuv(0, "uv", @primnum, {0.333, 0.333});\n'
                                       'v@Cd = colormap("%s", uv.x, 1.0 - uv.y);' % texture)
            last = colour
        unpack = self.geo.createNode("captureattribunpack")
        unpack.setInput(0, last, 0)
        unpack.cook(force=True)
        self.lookups[unpack.path()] = lookup
        return unpack.geometry()

    # --- The A pose ------------------------------------------------------------------------

    def subtree(self, joint):
        out = [joint]
        for child in self.children.get(joint, []):
            out += self.subtree(child)
        return out

    def pose(self):
        """Each bone's move (a 4x4, row vectors) from the T pose of the model to Quinn's A pose."""
        self.delta = {name: hou.hmath.identityTransform() for name in self.rest}

        def posed(name):
            return self.rest[name] * self.delta[name]

        for bone, child in ALIGN:
            start, end = posed(bone), posed(child)
            have = (end - start).normalized()
            want = (from_unreal(QUINN[child]) - from_unreal(QUINN[bone])).normalized()
            axis = have.cross(want)
            if axis.length() < 1e-6:
                continue
            angle = math.degrees(math.acos(max(-1.0, min(1.0, have.dot(want)))))
            turn = hou.hmath.buildTranslate(-start) * hou.hmath.buildRotateAboutAxis(axis.normalized(), angle) * hou.hmath.buildTranslate(start)
            for name in self.subtree(bone):
                self.delta[name] = self.delta[name] * turn
        self.joints = {}
        for name in self.rest:
            quinn = BONES.get(name, name)
            if name.endswith("_leaf_l") or name.endswith("_leaf_r") or name == "root" and False:
                continue
            self.joints[quinn] = to_unreal(posed(name))
        # Quinn has more spine and neck bones: halfway between their neighbours.
        mid = lambda a, b: tuple((x + y) * 0.5 for x, y in zip(self.joints[a], self.joints[b]))
        self.joints["spine_02"] = mid("spine_01", "spine_03")
        self.joints["spine_04"] = mid("spine_03", "spine_05")
        self.joints["neck_02"] = mid("neck_01", "head")

    # --- Triangles -------------------------------------------------------------------------

    def triangles(self, geo, paint, shade_from_texture=True, skin_bones=(), rigid=None, fixed=None):
        """The triangles of a piece, posed, with Quinn's bone names.

        paint: 0 keep, 0.5 skin, 1 chosen colour.  skin_bones: points mostly on these bones are skin.
        rigid: every point on this one bone.  fixed: a colour to keep (paint 0)."""
        names = list(geo.attribValue("boneCapture_pCaptPath")) if geo.findGlobalAttrib("boneCapture_pCaptPath") else []
        names = [n.split("/")[-1] for n in names]
        lookup = self.lookups.get(geo.sopNode().path(), {}) if geo.sopNode() else {}
        points = []
        for point in geo.points():
            if rigid:
                weights = [(rigid, 1.0)]
            else:
                p0 = point.position()
                found = lookup.get((round(p0[0], 5), round(p0[1], 5), round(p0[2], 5)))
                indices, data = found if found else (point.attribValue("boneCapture_index"), point.attribValue("boneCapture_data"))
                pairs = sorted(zip(data, indices), reverse=True)[:3]
                top = pairs[0][0] if pairs else 0.0
                pairs = [(w, names[i]) for w, i in pairs if top > 0.0 and w > top * 0.02 and i >= 0]
                total = sum(w for w, _ in pairs) or 1.0
                weights = [(name, w / total) for w, name in pairs]
            p = point.position()
            if not weights:
                nearest = min(self.rest, key=lambda n: (self.rest[n] - p).length() if n != "root" else 1e9)
                weights = [(nearest, 1.0)]
            p = self.reshape(p, weights)
            # Linear blend of the bones' moves into the A pose.
            moved = hou.Vector3(0.0, 0.0, 0.0)
            for name, w in weights:
                moved += (p * self.delta.get(name, hou.hmath.identityTransform())) * w
            quinn = {}
            for name, w in weights:
                bone = BONES.get(name, name)
                quinn[bone] = quinn.get(bone, 0.0) + w
            main = weights[0][0] if weights else ""
            points.append((to_unreal(moved), [[b, round(w, 4)] for b, w in quinn.items()], main, to_unreal(p)))
        lums = []
        colours = geo.findPrimAttrib("Cd")
        for prim in geo.prims():
            if colours:
                c = prim.attribValue("Cd")
                lums.append(0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2])
        median = sorted(lums)[len(lums) // 2] if lums else 1.0
        out = []
        for index, prim in enumerate(geo.prims()):
            corners = [v.point().number() for v in prim.vertices()]
            if len(corners) != 3:
                continue
            # Winding decided in the T pose, where the face's normal was computed (posing only turns faces).
            a, b, c = (points[k][3] for k in corners)
            ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            ac = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
            cross = (ab[1] * ac[2] - ab[2] * ac[1], ab[2] * ac[0] - ab[0] * ac[2], ab[0] * ac[1] - ab[1] * ac[0])
            # The face's own outward normal (Houdini's), in Unreal's axes.
            n = to_unreal(prim.normal(), 1.0)
            length = math.sqrt(sum(x * x for x in n)) or 1.0
            n = tuple(x / length for x in n)
            # Unreal is left-handed: a face is seen from the side its corners turn away from
            # (the rule of lowpoly_character_v2.pieces).
            order = (0, 2, 1) if cross[0] * n[0] + cross[1] * n[1] + cross[2] * n[2] > 0.0 else (0, 1, 2)
            mostly_skin = sum(1 for k in corners if points[k][2] in skin_bones) >= 2
            if fixed is not None:
                rgba = (fixed[0], fixed[1], fixed[2], 0.0)
            elif paint == 0 and colours:
                c0 = prim.attribValue("Cd")
                rgba = (c0[0], c0[1], c0[2], 0.0)
            else:
                lum = lums[index] if lums else median
                shade = max(0.55, min(1.3, lum / max(median, 0.02))) if shade_from_texture else 1.0
                rgba = (shade, shade, shade, 0.5 if (paint == 0.5 or mostly_skin) else 1.0)
            # The shading normal of the posed face (the arms and legs have turned): outward,
            # against the corners' turn, as Unreal sees it.
            pa, pb, pc = (points[corners[k]][0] for k in order)
            u = (pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2])
            v = (pc[0] - pa[0], pc[1] - pa[1], pc[2] - pa[2])
            posed = (-(u[1] * v[2] - u[2] * v[1]), -(u[2] * v[0] - u[0] * v[2]), -(u[0] * v[1] - u[1] * v[0]))
            size = math.sqrt(sum(x * x for x in posed)) or 1.0
            posed = tuple(x / size for x in posed)
            out.append([[points[corners[k]][0], posed, rgba, points[corners[k]][1]] for k in order])
        return out

    def reshape(self, rest, weights):
        """The silhouette: flesh pushed from (or pulled to) each bone's axis, a bigger head, bigger hands."""
        moved = hou.Vector3(0.0, 0.0, 0.0)
        used = head = hands = 0.0
        for name, w in weights:
            if name in ("Head", "head"):      # "head": the floating strands, rigid on it
                head += w
            if name.startswith(HAND_BONES):
                hands += w
            if name not in self.girth:
                continue
            a = self.rest[name]
            d = self.rest[CHILD.get(name, name)] - a
            t = max(0.0, min(1.0, (rest - a).dot(d) / d.dot(d))) if d.dot(d) > 1e-8 else 0.0
            q = a + d * t
            moved += (q + (rest - q) * self.girth[name]) * w
            used += w
        p = moved + rest * (1.0 - used) if used > 0.0 else rest
        neck = self.rest["neck_01"]
        p = p + ((neck + (p - neck) * self.head_scale) - p) * min(1.0, head)
        wrist = self.rest["hand_l" if rest[0] > 0 else "hand_r"]
        p = p + ((wrist + (p - wrist) * self.hand_scale) - p) * min(1.0, hands)
        return p

    # --- Floating strands ------------------------------------------------------------------

    def strands(self, chains):
        """Faceted beads along chains of points (offsets from the head, metres), all on the head bone."""
        head = self.rest["Head"]
        merge = self.geo.createNode("merge")
        slot = 0
        for points, sizes, stretch in chains:
            for index, (offset, size) in enumerate(zip(points, sizes)):
                nxt = points[min(index + 1, len(points) - 1)]
                prev = points[max(index - 1, 0)]
                d = [nxt[k] - prev[k] for k in range(3)]
                length = math.sqrt(sum(x * x for x in d)) or 1.0
                d = [x / length for x in d]
                ball = self.geo.createNode("sphere")
                ball.parm("type").set("polymesh")
                ball.parm("rows").set(6)
                ball.parm("cols").set(7)
                size = size * SPACING
                ball.parmTuple("rad").set((size * stretch[0], size * stretch[1], size * stretch[2]))
                ball.parmTuple("r").set((-math.degrees(math.asin(max(-1.0, min(1.0, d[1])))), math.degrees(math.atan2(d[0], d[2])), 0.0))
                ball.parmTuple("t").set((head[0] + offset[0], head[1] + offset[1], head[2] + offset[2]))
                merge.setInput(slot, ball, 0)
                slot += 1
        divide = self.geo.createNode("divide")
        divide.setInput(0, merge, 0)
        divide.cook(force=True)
        return divide.geometry()


# The floating hairstyles: chains of (points, sizes, stretch), offsets from the head joint in metres.
def _ponytail():
    return [([(0, 0.15, -0.12), (0, 0.13, -0.19), (0, 0.08, -0.25), (0, 0.01, -0.29), (0, -0.07, -0.31), (0, -0.15, -0.31)],
             [0.04, 0.036, 0.031, 0.026, 0.021, 0.016], (0.75, 0.75, 1.5))]


def _pigtails():
    side = lambda s: ([(0.12 * s, 0.11, -0.05), (0.16 * s, 0.05, -0.07), (0.18 * s, -0.02, -0.08), (0.19 * s, -0.09, -0.08)],
                      [0.034, 0.03, 0.025, 0.019], (0.75, 0.75, 1.5))
    return [side(1), side(-1)]


def _lock(s=1.0):
    curl = [(s * (0.035 + 0.04 * math.sin(a / 4.0 * 2.6)), 0.17 - 0.11 * a / 4.0, 0.135 + 0.02 * math.cos(a / 4.0 * 2.6)) for a in range(5)]
    return [(curl, [0.022, 0.02, 0.018, 0.015, 0.012], (0.7, 0.6, 1.7))]


def _crest():
    return [([(0, 0.2, 0.08), (0, 0.23, 0.0), (0, 0.22, -0.08), (0, 0.17, -0.15), (0, 0.1, -0.2)],
             [0.03, 0.034, 0.032, 0.027, 0.02], (0.6, 1.0, 1.5))]


HAIRSTYLES = [[], _lock(), _pigtails(), _ponytail(), _ponytail() + _lock(), _lock(1.0) + _lock(-1.0), _crest(), _pigtails() + _lock()]


def build(base_index, shape=0):
    """Every piece of one base in one silhouette, written to captures/character_q_<base>_<shape>.json."""
    b = Builder(base_index, shape)
    base = b.base
    female = base["name"] == "Female"
    prefix = "Female" if female else "Male"
    rest = b.rest
    neck = rest["neck_01"]
    out = {"joints": b.joints, "pieces": {}}

    # The body: the head and neck (very low poly), the eyes.  The neck goes on down into
    # the chest, so no collar (lowered by the rounder silhouettes) leaves a gap under it.
    head = b.piece(b.body_path, base["body"], keep=FACE_TRIANGLES, texture=base["skin"],
                   code="if (@P.y < %f || (@P.y < %f && length(set(@P.x - %f, 0, @P.z - %f)) > 0.13)) removepoint(0, @ptnum);"
                   % (neck[1] - 0.2, neck[1] - 0.03, neck[0], neck[2]))
    eyes = b.piece(b.body_path, "Eyes")
    body = b.triangles(head, 0.5) + b.triangles(eyes, 0)
    out["pieces"]["body"] = body

    # The hair: a faceted cap and the eyebrows, with floating strands.
    cap = b.triangles(b.piece(HAIR + "/%s.gltf" % base["cap"], keep=35.0), 1)
    brows = b.triangles(b.piece(HAIR + "/%s.gltf" % base["brows"]), 1, shade_from_texture=False)
    for index, style in enumerate(HAIRSTYLES):
        extra = b.triangles(b.strands(style), 1, shade_from_texture=False, rigid="head") if style else []
        out["pieces"]["hair_%d" % index] = cap + brows + extra

    # A beard (for every "face" choice).
    beard = b.triangles(b.piece(HAIR + "/Hair_Beard.gltf", keep=30.0), 1)
    for index in range(1, 5):
        out["pieces"]["face_%d" % index] = beard

    # The clothes.  The hands, in the sleeves, float a little off the wrists and take the skin colour.
    gap = """
foreach (string side; {"l", "r"}) {
    vector wrist = side == "l" ? %s : %s;
    vector elbow = side == "l" ? %s : %s;
    vector along = normalize(wrist - elbow);
    float t = dot(@P - wrist, along);
    vector q = wrist + t * along;
    if (t > -0.045 && t < -0.005 && length(@P - q) < 0.09) removepoint(0, @ptnum);
}
""" % tuple("{%f,%f,%f}" % tuple(rest[n]) for n in ("hand_l", "hand_r", "lowerarm_l", "lowerarm_r"))
    hand_bones = set(n for n in rest if n.startswith(("hand_", "thumb", "index", "middle", "ring", "pinky")))

    def part(kind, name, keep=25.0, code=None):
        path = PARTS + "/%s_%s_%s.gltf" % (prefix, kind, name)
        if not os.path.exists(path):
            return []
        return b.triangles(b.piece(path, keep=keep, code=code), 1, skin_bones=hand_bones)

    peasant_top = part("Peasant", "Body") + part("Peasant", "Arms", code=gap)
    ranger_top = part("Ranger", "Body") + part("Ranger", "Arms", code=gap)
    hood = part("Ranger", "Head_Hood", 30.0)
    pauldrons = part("Ranger", "Acc_Pauldrons" if female else "Acc_Pauldron", 30.0)
    out["pieces"].update({"top_0": peasant_top, "top_1": ranger_top, "top_2": peasant_top,
                          "top_3": ranger_top + hood, "top_4": ranger_top + pauldrons})
    peasant_legs, ranger_legs = part("Peasant", "Legs"), part("Ranger", "Legs")
    out["pieces"].update({"bottom_0": peasant_legs, "bottom_1": ranger_legs, "bottom_2": peasant_legs})
    peasant_feet = part("Peasant", "Feet")
    ranger_feet = part("Ranger", "Feet") or part("Ranger", "Feet_Boots")
    out["pieces"].update({"shoes_0": peasant_feet, "shoes_1": ranger_feet, "shoes_2": peasant_feet})

    # Taller or shorter: everything, bones too, from the ground.
    height = b.height
    out["joints"] = {k: (v[0], v[1], v[2] * height) for k, v in out["joints"].items()}
    # The pieces share triangles (one top in three choices, one hair cap in eight): each corner once.
    done = set()
    for tris in out["pieces"].values():
        for triangle in tris:
            for corner in triangle:
                if id(corner) not in done:
                    done.add(id(corner))
                    corner[0] = (corner[0][0], corner[0][1], corner[0][2] * height)
    path = KIT + "/captures/character_q_%d_%d.json" % (base_index, shape)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(out, handle)
    counts = {k: len(v) for k, v in out["pieces"].items()}
    print("character_q", base_index, shape, sum(counts.values()))
    return path
