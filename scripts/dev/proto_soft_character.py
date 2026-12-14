"""Prototype of the soft character (v3): one continuous, smooth skin per silhouette.

Run from the kit folder:
    python Tools/houdini.py -f scripts/dev/proto_soft_character.py

Every bone becomes a row of overlapping spheres (their radius eases from one joint
to the next); the spheres melt into one surface (a VDB), which is smoothed and
turned back into polygons.  Nothing is stacked on anything: no piece can poke
through another.  The clothes are painted on that same skin (by height and by
bone), so they bend with it.  Builds /obj/soft_proto with one figure per
silhouette side by side.
"""
import os
import sys

import hou

GAME_PYTHON = os.path.join(os.path.expanduser("~"), "Documents", "Unreal Projects",
                           "Midterm-a-tool-you-d-actually-use", "Content", "Python")
if GAME_PYTHON not in sys.path:
    sys.path.insert(0, GAME_PYTHON)
import importlib  # noqa: E402

import lowpoly_silhouettes as silhouettes  # noqa: E402

importlib.reload(silhouettes)


def to_houdini(p):
    """Unreal cm (x, y forward, z up) -> Houdini m (x, y up, z forward)."""
    return hou.Vector3(p[0] / 100.0, p[2] / 100.0, p[1] / 100.0)


def segments(index):
    """(start, end, start radius, end radius, region) for every part of the body, in metres."""
    j = {bone: to_houdini(p) for bone, p in silhouettes.joints(index).items()}
    s = silhouettes.shape(index)
    w, hips, belly, head = s["width"], s["hips"], s["belly"], s["head"]
    up = hou.Vector3(0, 1, 0)
    fwd = hou.Vector3(0, 0, 1)
    out = []
    # Torso: hips, belly, chest, shoulders.
    pelvis, chest, top = j["pelvis"], j["spine_04"], j["spine_05"]
    out.append((pelvis - up * 0.02, j["spine_02"] + fwd * 0.025 * belly, 0.13 * hips * w, (0.125 + 0.055 * belly) * w, "top"))
    out.append((j["spine_02"] + fwd * 0.025 * belly, chest, (0.125 + 0.055 * belly) * w, 0.135 * w, "top"))
    out.append((chest, top, 0.135 * w, 0.115 * w, "top"))
    for side in ("l", "r"):
        out.append((top, j["upperarm_" + side], 0.095 * w, 0.065 * w ** 0.5, "top"))
    # Hips into the legs (the bottom of the trunk is the trousers).
    for side in ("l", "r"):
        out.append((pelvis - up * 0.03, j["thigh_" + side] - up * 0.04, 0.125 * hips * w, 0.088 * hips * w, "bottom"))
    # Neck and head (a soft egg, a little bigger at the back of the skull).
    out.append((top, j["head"], 0.062 * w ** 0.5, 0.058, "skin"))
    centre = j["head"] + up * 0.085 * head + fwd * 0.012 * head
    out.append((centre - up * 0.03 * head, centre + up * 0.02 * head, 0.105 * head, 0.11 * head, "skin"))
    # Hair: a soft cap over the top and the back of the head (the face stays bare).
    cap = centre + up * 0.022 * head - fwd * 0.016 * head
    out.append((cap - fwd * 0.012 * head, cap + up * 0.006 * head, 0.116 * head, 0.113 * head, "hair"))
    # Arms: sleeves to the elbow, skin below.
    for side in ("l", "r"):
        out.append((j["upperarm_" + side], j["lowerarm_" + side], 0.06 * w ** 0.5, 0.049, "top"))
        out.append((j["lowerarm_" + side], j["hand_" + side], 0.047, 0.04, "skin"))
        hand = j["hand_" + side] + (j["hand_" + side] - j["lowerarm_" + side]).normalized() * 0.045
        out.append((j["hand_" + side], hand, 0.048, 0.043, "skin"))
    # Legs: trousers to below the knee, shoes.
    for side in ("l", "r"):
        out.append((j["thigh_" + side], j["calf_" + side], 0.088 * hips * w, 0.062, "bottom"))
        out.append((j["calf_" + side], j["foot_" + side] + up * 0.05, 0.062, 0.052, "bottom"))
        toe = j["ball_" + side] + fwd * 0.05
        toe = hou.Vector3(toe[0], 0.035, toe[2])
        out.append((j["foot_" + side] + up * 0.025, toe, 0.062, 0.05, "shoes"))
        out.append((j["foot_" + side] + up * 0.05, j["foot_" + side] + up * 0.09, 0.058, 0.055, "shoes"))
    return out, centre + fwd * 0.1 * head, head


COLOURS = {
    "soft": {"skin": (0.78, 0.55, 0.42), "top": (0.78, 0.6, 0.22), "bottom": (0.36, 0.24, 0.16), "shoes": (0.16, 0.11, 0.08),
             "hair": (0.2, 0.1, 0.05), "blush": (0.9, 0.42, 0.38), "scarf": (0.7, 0.2, 0.15)},
    "tale": {"skin": (0.8, 0.6, 0.48), "top": (0.27, 0.4, 0.55), "bottom": (0.82, 0.76, 0.62), "shoes": (0.3, 0.17, 0.09),
             "hair": (0.32, 0.12, 0.06), "blush": (0.92, 0.45, 0.42), "scarf": (0.75, 0.18, 0.14)},
    "plush": {"skin": (0.86, 0.68, 0.56), "top": (0.52, 0.64, 0.42), "bottom": (0.88, 0.82, 0.68), "shoes": (0.45, 0.28, 0.16),
              "hair": (0.52, 0.64, 0.42), "blush": (0.95, 0.5, 0.48), "scarf": (0.9, 0.7, 0.3)},
}


def styled(index, style):
    """The body of segments(), dressed in one of the styles: soft, tale (storybook), plush."""
    out, face, head = segments(index)
    if style == "soft":
        return out, face, head, 0.021
    j = {bone: to_houdini(p) for bone, p in silhouettes.joints(index).items()}
    sh = silhouettes.shape(index)
    w, hips = sh["width"], sh["hips"]
    up = hou.Vector3(0, 1, 0)
    fwd = hou.Vector3(0, 0, 1)
    side_x = hou.Vector3(1, 0, 0)
    centre = j["head"] + up * 0.085 * head + fwd * 0.012 * head
    if style == "tale":
        # A tunic flaring over the hips, a bob with a fringe, a scarf, tall boots.
        thigh_mid = (j["thigh_l"] + j["thigh_r"]) * 0.5 * 0.5 + (j["calf_l"] + j["calf_r"]) * 0.5 * 0.5
        thigh_mid = hou.Vector3(0.0, thigh_mid[1], thigh_mid[2])
        out.append((j["pelvis"] + up * 0.03, thigh_mid, 0.15 * w * hips, 0.21 * w * hips, "top"))
        for side in (-1.0, 1.0):
            out.append((centre + side_x * side * 0.07 * head + up * 0.02 * head - fwd * 0.02 * head,
                        centre + side_x * side * 0.075 * head - up * 0.05 * head - fwd * 0.015 * head, 0.06 * head, 0.055 * head, "hair"))
        out.append((centre + up * 0.065 * head + fwd * 0.05 * head - side_x * 0.05 * head,
                    centre + up * 0.065 * head + fwd * 0.05 * head + side_x * 0.05 * head, 0.045 * head, 0.045 * head, "hair"))
        out.append((j["spine_05"] - up * 0.005, j["spine_05"] + up * 0.04, 0.085 * w, 0.072 * w ** 0.5, "scarf"))
        for side in ("l", "r"):
            knee = j["calf_" + side] * 0.7 + j["foot_" + side] * 0.3
            out.append((knee, j["foot_" + side] + up * 0.05, 0.066, 0.06, "shoes"))
        return out, face, head, 0.019
    # Plush: everything rounder and fatter, a hood with little ears, big soft hands and feet.
    grown = []
    for a, b, ra, rb, region in out:
        k = 1.25 if region in ("top", "bottom") else 1.55
        if region == "hair":
            # The hood: behind and above the face, which stays open.
            a, b = a - fwd * 0.035 * head, b - fwd * 0.03 * head + up * 0.01 * head
            region, ra, rb, k = "top", 0.12 * head, 0.118 * head, 1.0
        if region == "skin" and ra > 0.09 * head:
            k = 1.0
        grown.append((a, b, ra * k, rb * k, region))
    for side in (-1.0, 1.0):
        ear = centre + up * 0.1 * head + side_x * side * 0.065 * head - fwd * 0.01 * head
        grown.append((ear, ear + up * 0.025 * head, 0.035 * head, 0.03 * head, "top"))
    return grown, face + fwd * 0.004 * head, head, 0.026


SPHERES = r"""
// One row of overlapping spheres per segment of the detail arrays.
vector a[] = detail(1, "a"); vector b[] = detail(1, "b");
float ra[] = detail(1, "ra"); float rb[] = detail(1, "rb");
string region[] = detail(1, "region");
for (int i = 0; i < len(a); i++) {
    float len = length(b[i] - a[i]);
    int n = max(2, int(ceil(len / (0.35 * min(ra[i], rb[i])))));
    for (int k = 0; k <= n; k++) {
        float t = float(k) / n;
        int pt = addpoint(0, lerp(a[i], b[i], t));
        setpointattrib(0, "pscale", pt, lerp(ra[i], rb[i], smooth(0, 1, t)));
        setpointattrib(0, "region", pt, region[i]);
    }
}
"""

PAINT = r"""
// Each point of the skin takes the region of the part whose surface is nearest (clean borders).
vector a[] = detail(1, "a"); vector b[] = detail(1, "b");
float ra[] = detail(1, "ra"); float rb[] = detail(1, "rb");
string region[] = detail(1, "region");
float best = 1e9; string reg = "skin";
for (int i = 0; i < len(a); i++) {
    vector ab = b[i] - a[i];
    float t = clamp(dot(@P - a[i], ab) / max(dot(ab, ab), 1e-8), 0, 1);
    float d = distance(@P, a[i] + ab * t) - lerp(ra[i], rb[i], smooth(0, 1, t));
    // Clothes win a thin margin over skin: their edge stays crisp where they meet.
    if (region[i] != "skin") d -= 0.004;
    if (d < best) { best = d; reg = region[i]; }
}
s@region = reg;
vector skin = chv("skin"); vector top = chv("top"); vector bottom = chv("bottom"); vector shoes = chv("shoes");
v@Cd = reg == "top" ? top : (reg == "bottom" ? bottom : (reg == "shoes" ? shoes : (reg == "hair" ? chv("hair") : (reg == "scarf" ? chv("scarf") : skin))));
// Rosy cheeks, soft at the edges.
if (reg == "skin") {
    vector face = detail(1, "face"); float hs = detail(1, "headsize");
    float sides[] = {-1.0, 1.0};
    foreach (float side; sides) {
        vector cheek = face + set(side * 0.05 * hs, -0.03 * hs, -0.01 * hs);
        float k = 1 - smooth(0.0, 0.032 * hs, distance(@P, cheek));
        v@Cd = lerp(v@Cd, chv("blush"), 0.55 * k);
    }
}
"""


def build(figures=None):
    """figures: (style, silhouette) pairs, side by side; all silhouettes in the soft style by default."""
    figures = figures or [("soft", i) for i in range(len(silhouettes.SILHOUETTES))]
    obj = hou.node("/obj")
    old = obj.node("soft_proto")
    if old:
        old.destroy()
    geo = obj.createNode("geo", "soft_proto")
    merge = geo.createNode("merge", "all")
    for slot, (style, sil) in enumerate(figures):
        index = slot
        segs, face, head_size, eye_size = styled(sil, style)
        data = geo.createNode("attribwrangle", "segments_%d" % index)
        data.parm("class").set(0)  # detail
        code = []
        for name, values in (("a", [s[0] for s in segs]), ("b", [s[1] for s in segs])):
            code.append("v[]@%s = array(%s);" % (name, ", ".join("set(%f, %f, %f)" % tuple(v) for v in values)))
        code.append("f[]@ra = array(%s);" % ", ".join("%f" % s[2] for s in segs))
        code.append("f[]@rb = array(%s);" % ", ".join("%f" % s[3] for s in segs))
        code.append("s[]@region = array(%s);" % ", ".join('"%s"' % s[4] for s in segs))
        code.append("v@face = set(%f, %f, %f); f@headsize = %f;" % (face[0], face[1], face[2], head_size))
        data.parm("snippet").set("\n".join(code))
        null = geo.createNode("null", "empty_%d" % index)
        spheres = geo.createNode("attribwrangle", "spheres_%d" % index)
        spheres.parm("class").set(0)
        spheres.parm("snippet").set(SPHERES)
        spheres.setInput(0, null)
        spheres.setInput(1, data)
        vdb = geo.createNode("vdbfromparticles", "melt_%d" % index)
        vdb.setInput(0, spheres)
        vdb.parm("voxelsize").set(0.006)
        smooth = geo.createNode("vdbsmoothsdf", "soften_%d" % index)
        smooth.setInput(0, vdb)
        smooth.parm("iterations").set(4)
        smooth.parm("halfwidth").set(3)
        mesh = geo.createNode("convertvdb", "skin_%d" % index)
        mesh.setInput(0, smooth)
        mesh.parm("conversion").set("poly")
        reduce = geo.createNode("polyreduce::2.0", "lighter_%d" % index)
        reduce.setInput(0, mesh)
        reduce.parm("percentage").set(12)
        paint = geo.createNode("attribwrangle", "paint_%d" % index)
        paint.setInput(0, reduce)
        paint.setInput(1, data)
        paint.parm("snippet").set(PAINT)
        paint.parm("snippet").pressButton() if False else None
        for parm, value in COLOURS[style].items():
            paint.addSpareParmTuple(hou.FloatParmTemplate(parm, parm, 3, default_value=value, naming_scheme=hou.parmNamingScheme.RGBA, look=hou.parmLook.ColorSquare))
        normal = geo.createNode("normal", "soft_normals_%d" % index)
        normal.setInput(0, paint)
        move = geo.createNode("xform", "place_%d" % index)
        # Two small dark eyes, a little sunk into the face, flattened like painted dots.
        eyes = geo.createNode("attribwrangle", "eye_spots_%d" % index)
        eyes.parm("class").set(0)
        eyes.setInput(0, geo.createNode("null", "no_eyes_%d" % index))
        eyes.parm("snippet").set(
            "float sides[] = {-1.0, 1.0}; foreach (float side; sides) {"
            " int pt = addpoint(0, set(%f + side * %f, %f, %f));"
            " setpointattrib(0, 'pscale', pt, %f); }" % (face[0], 0.036 * head_size, face[1] + 0.006 * head_size, face[2] - 0.006 * head_size, eye_size * head_size))
        dot = geo.createNode("sphere", "eye_%d" % index)
        dot.parm("type").set("polymesh")
        dot.parm("rows").set(10)
        dot.parm("cols").set(12)
        dot.parm("scalez") if False else None
        dot.parmTuple("rad").set((1.0, 1.0, 0.55))
        place = geo.createNode("copytopoints::2.0", "eyes_%d" % index)
        place.setInput(0, dot)
        place.setInput(1, eyes)
        dark = geo.createNode("color", "eye_colour_%d" % index)
        dark.setInput(0, place)
        dark.parmTuple("color").set((0.05, 0.035, 0.03))
        both = geo.createNode("merge", "with_eyes_%d" % index)
        both.setInput(0, normal)
        both.setInput(1, dark)
        move.setInput(0, both)
        move.parm("tx").set(index * 0.7 + (slot // 3) * 0.5)
        merge.setNextInput(move)
    merge.setDisplayFlag(True)
    merge.setRenderFlag(True)
    geo.layoutChildren()
    count = merge.geometry().intrinsicValue("pointcount")
    print("soft_proto built:", count, "points;", len(merge.geometry().prims()), "polygons")


build(globals().get("FIGURES"))
