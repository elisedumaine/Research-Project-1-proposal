"""Prototype: a stylised low-poly character with a rich outfit (a forest traveller).

Run from the kit folder (after proto_soft_character.py has built /obj/soft_proto):
    python Tools/houdini.py -f scripts/dev/proto_lowpoly_outfit.py

The body is the soft prototype's single skin, cut down to clean, even facets
(one piece: nothing pokes through it).  The outfit is built on top of it in
layers, each a few flat-shaded facets: a vest flaring over the hips with an
embroidered hem, a belt with a buckle and pouches, a satchel on a strap across
the chest, a scarf with a hanging end, a short cape with a clasp, bracers,
boot cuffs, a wide hat with a feather, a bob of hair with a braid, earrings.
Builds /obj/outfit_proto, one figure per silhouette in FIGURES.
"""
import os
import sys

import hou

GAME_PYTHON = os.path.join(os.path.expanduser("~"), "Documents", "Unreal Projects",
                           "Midterm-a-tool-you-d-actually-use", "Content", "Python")
if GAME_PYTHON not in sys.path:
    sys.path.insert(0, GAME_PYTHON)
import lowpoly_silhouettes as silhouettes  # noqa: E402

PALETTE = {
    "skin": (0.8, 0.56, 0.42), "shirt": (0.86, 0.8, 0.66), "trousers": (0.24, 0.17, 0.13), "boots": (0.33, 0.2, 0.12),
    "vest": (0.13, 0.36, 0.38), "hem": (0.85, 0.6, 0.16), "belt": (0.36, 0.2, 0.1), "gold": (0.95, 0.72, 0.25),
    "pouch": (0.55, 0.36, 0.18), "bag": (0.62, 0.42, 0.22), "scarf": (0.72, 0.2, 0.16), "cape": (0.28, 0.4, 0.2),
    "hat": (0.42, 0.3, 0.2), "band": (0.72, 0.2, 0.16), "feather": (0.95, 0.9, 0.8), "hair": (0.22, 0.1, 0.05),
    "eye": (0.05, 0.035, 0.03), "blush": (0.9, 0.42, 0.38),
}

OUTFIT = r"""
// ------------------------------------------------------------------ helpers
// A tube from c0 to c1 (radii r0, r1), `sides` facets, closed at both ends.
void tube(vector c0; vector c1; float r0; float r1; int sides; vector cd; float twist) {
    vector d = normalize(c1 - c0);
    vector a = abs(d.y) > 0.9 ? normalize(cross(d, {0, 0, 1})) : normalize(cross(d, {0, 1, 0}));
    vector b = normalize(cross(d, a));
    int ring0[]; int ring1[];
    for (int s = 0; s < sides; s++) {
        float ang = 2 * PI * (s + 0.5) / sides + twist;
        vector o = a * cos(ang) + b * sin(ang);
        append(ring0, addpoint(0, c0 + o * r0));
        append(ring1, addpoint(0, c1 + o * r1));
    }
    for (int s = 0; s < sides; s++) {
        int t = (s + 1) % sides;
        int pr = addprim(0, "poly", ring0[s], ring0[t], ring1[t], ring1[s]);
        setprimattrib(0, "Cd", pr, cd);
    }
    int capa = addprim(0, "poly", ring0); setprimattrib(0, "Cd", capa, cd);
    int r1rev[] = reverse(ring1);
    int capb = addprim(0, "poly", r1rev); setprimattrib(0, "Cd", capb, cd);
}

// A box: centre, half sizes along the frame (x, y, z axes given).
void box(vector c; vector hx; vector hy; vector hz; vector cd) {
    int p[];
    for (int k = 0; k < 8; k++) {
        vector o = hx * ((k & 1) ? 1 : -1) + hy * ((k & 2) ? 1 : -1) + hz * ((k & 4) ? 1 : -1);
        append(p, addpoint(0, c + o));
    }
    int faces[] = {0,2,3,1, 4,5,7,6, 0,1,5,4, 2,6,7,3, 0,4,6,2, 1,3,7,5};
    for (int f = 0; f < 6; f++) {
        int pr = addprim(0, "poly", p[faces[f*4]], p[faces[f*4+1]], p[faces[f*4+2]], p[faces[f*4+3]]);
        setprimattrib(0, "Cd", pr, cd);
    }
}

// A low gem / bead: an octahedron.
void bead(vector c; float r; vector cd) {
    vector ax[] = array({1,0,0}, {0,1,0}, {0,0,1});
    int p[];
    foreach (vector v; ax) { append(p, addpoint(0, c + v * r)); append(p, addpoint(0, c - v * r)); }
    int tri[] = {0,2,4, 2,1,4, 1,3,4, 3,0,4, 2,0,5, 1,2,5, 3,1,5, 0,3,5};
    for (int f = 0; f < 8; f++) {
        int pr = addprim(0, "poly", p[tri[f*3]], p[tri[f*3+1]], p[tri[f*3+2]]);
        setprimattrib(0, "Cd", pr, cd);
    }
}

// ------------------------------------------------------------------ the outfit
vector J(string name) { return detail(1, "J_" + name); }
vector C(string name) { return chv(name); }
float W = detail(1, "width"); float HIPS = detail(1, "hips"); float HEAD = detail(1, "head");
vector UP = {0, 1, 0}; vector FW = {0, 0, 1}; vector SX = {1, 0, 0};
float SIDES[] = {-1.0, 1.0};
string LR[] = {"l", "r"};

vector pelvis = J("pelvis"); vector chest = J("spine_04"); vector neck = J("spine_05");
vector head = J("head") + UP * 0.085 * HEAD + FW * 0.012 * HEAD;
float torso = 0.135 * W;
float hipr = 0.13 * HIPS * W;
vector thighs = (J("thigh_l") + J("thigh_r")) * 0.5;
vector knees = (J("calf_l") + J("calf_r")) * 0.5;
vector hem = lerp(thighs, knees, 0.35); hem.x = 0;

// Vest: open low cone from the chest to below the hips, an embroidered band at the hem.
tube(neck - UP * 0.01, chest, torso * 1.2, torso * 1.32, 8, C("vest"), 0);
tube(chest, pelvis - UP * 0.02, torso * 1.32, hipr * 1.25, 8, C("vest"), 0);
tube(pelvis - UP * 0.02, hem, hipr * 1.25, hipr * 1.55, 8, C("vest"), 0);
tube(hem + UP * 0.035, hem - UP * 0.005, hipr * 1.5, hipr * 1.58, 8, C("hem"), 0);
// Belt with a buckle, two pouches and a little knife.
vector belt = pelvis + UP * 0.05;
tube(belt + UP * 0.025, belt - UP * 0.025, hipr * 1.3, hipr * 1.3, 8, C("belt"), 0);
box(belt + FW * hipr * 1.3, SX * 0.03, UP * 0.028, FW * 0.008, C("gold"));
foreach (float side; SIDES) {
    vector at = belt + SX * side * hipr * 0.95 + FW * hipr * 0.75 - UP * 0.05;
    box(at, SX * 0.045, UP * 0.05, FW * 0.03, C("pouch"));
    box(at + UP * 0.045 + FW * 0.005, SX * 0.048, UP * 0.012, FW * 0.034, C("belt"));
    bead(at + FW * 0.032 + UP * 0.02, 0.009, C("gold"));
}
// Satchel: a strap from the right shoulder to the left hip, the bag behind the hip.
vector shoulder = J("upperarm_r") - SX * 0.03 + UP * 0.02;
vector bagat = pelvis + SX * hipr * 1.15 - FW * hipr * 0.3 - UP * 0.04;
int steps = 6;
for (int i = 0; i < steps; i++) {
    float t0 = float(i) / steps; float t1 = float(i + 1) / steps;
    vector p0 = lerp(shoulder, bagat + UP * 0.1, t0); vector p1 = lerp(shoulder, bagat + UP * 0.1, t1);
    // Bend the strap over the chest.
    p0 += FW * torso * 1.15 * sin(PI * t0) * 0.9; p1 += FW * torso * 1.15 * sin(PI * t1) * 0.9;
    vector d = normalize(p1 - p0); vector n = normalize(cross(d, SX + {0, 0.001, 0}));
    box((p0 + p1) * 0.5, d * length(p1 - p0) * 0.5, normalize(cross(d, n)) * 0.022, n * 0.006, C("belt"));
}
box(bagat, SX * 0.035, UP * 0.075, FW * 0.09, C("bag"));
box(bagat + UP * 0.06 + SX * 0.012, SX * 0.03, UP * 0.03, FW * 0.092, C("pouch"));
bead(bagat + SX * 0.045 + UP * 0.03, 0.01, C("gold"));
// Short cape over the shoulders, a clasp under the chin.
tube(neck + UP * 0.05, neck - UP * 0.11, 0.075 * W, torso * 1.55, 9, C("cape"), PI / 9);
bead(neck + UP * 0.01 + FW * 0.095 * W, 0.016, C("gold"));
// Scarf: a thick ring at the neck and an end hanging in front.
tube(neck + UP * 0.07, neck + UP * 0.02, 0.07 * W, 0.08 * W, 7, C("scarf"), 0);
vector tail = neck + FW * 0.075 * W - SX * 0.035 + UP * 0.0;
box(tail - UP * 0.06, SX * 0.025, UP * 0.06, FW * 0.01, C("scarf"));
box(tail - UP * 0.13 - SX * 0.005, SX * 0.028, UP * 0.018, FW * 0.011, C("hem"));
// Bracers on the forearms, cuffs on the boots.
foreach (string s; LR) {
    vector e = J("lowerarm_" + s); vector h = J("hand_" + s);
    tube(lerp(e, h, 0.4), lerp(e, h, 0.92), 0.05, 0.046, 6, C("belt"), 0);
    vector foot = J("foot_" + s); vector calf = J("calf_" + s);
    vector top = lerp(foot, calf, 0.45);
    tube(top, top + UP * 0.05, 0.068, 0.078, 7, C("boots"), 0);
}
// Hat: a wide brim, a low crown, a band and a feather.
vector brim = head + UP * 0.07 * HEAD;
tube(brim, brim + UP * 0.015 * HEAD, 0.2 * HEAD, 0.2 * HEAD, 10, C("hat"), 0);
tube(brim + UP * 0.012 * HEAD, brim + UP * 0.11 * HEAD, 0.105 * HEAD, 0.08 * HEAD, 8, C("hat"), 0);
tube(brim + UP * 0.015 * HEAD, brim + UP * 0.04 * HEAD, 0.107 * HEAD, 0.104 * HEAD, 8, C("band"), 0);
box(brim + UP * 0.08 * HEAD + SX * 0.1 * HEAD - FW * 0.02 * HEAD, SX * 0.008 * HEAD, UP * 0.07 * HEAD, FW * 0.022 * HEAD, C("feather"));
// Hair: a bob under the hat and a braid over the shoulder, ending in a bead.
tube(head + UP * 0.04 * HEAD - FW * 0.02 * HEAD, head - UP * 0.07 * HEAD - FW * 0.03 * HEAD, 0.112 * HEAD, 0.1 * HEAD, 9, C("hair"), 0);
box(head + UP * 0.06 * HEAD + FW * 0.085 * HEAD, SX * 0.085 * HEAD, UP * 0.025 * HEAD, FW * 0.025 * HEAD, C("hair"));
vector braid = head - UP * 0.05 * HEAD - SX * 0.08 * HEAD;
for (int k = 0; k < 5; k++) bead(braid - UP * (0.035 + 0.045 * k) * HEAD + FW * 0.02 * k * HEAD - SX * 0.01 * k, 0.03 * HEAD, C("hair"));
bead(braid - UP * 0.26 * HEAD + FW * 0.09 * HEAD - SX * 0.05, 0.02 * HEAD, C("hem"));
// Eyes, and two gold earrings.
vector face = head + FW * 0.1 * HEAD;
foreach (float side; SIDES) {
    box(face + SX * side * 0.037 * HEAD + UP * 0.005 * HEAD - FW * 0.004 * HEAD, SX * 0.013 * HEAD, UP * 0.02 * HEAD, FW * 0.006 * HEAD, C("eye"));
    bead(head + SX * side * 0.108 * HEAD - UP * 0.035 * HEAD, 0.012 * HEAD, C("gold"));
}
"""

BODY_PAINT = r"""
// The clothes painted on the skin, as in the soft prototype, in this palette; cheeks blushed.
string reg = s@region;
v@Cd = reg == "top" ? chv("shirt") : (reg == "bottom" ? chv("trousers") : (reg == "shoes" ? chv("boots") : chv("skin")));
if (reg == "hair") v@Cd = chv("hair");
"""


def add_palette(node):
    for name, value in PALETTE.items():
        node.addSpareParmTuple(hou.FloatParmTemplate(name, name, 3, default_value=value,
                                                     naming_scheme=hou.parmNamingScheme.RGBA, look=hou.parmLook.ColorSquare))


def build(figures):
    proto = hou.node("/obj/soft_proto")
    obj = hou.node("/obj")
    old = obj.node("outfit_proto")
    if old:
        old.destroy()
    geo = obj.createNode("geo", "outfit_proto")
    merge = geo.createNode("merge", "all")
    for slot, sil in enumerate(figures):
        # The soft skin of this silhouette (soft style: slot = index in soft_proto when built with all silhouettes).
        skin = geo.createNode("object_merge", "skin_%d" % slot)
        skin.parm("objpath1").set(proto.path() + "/paint_%d" % sil)
        paint = geo.createNode("attribwrangle", "dress_%d" % slot)
        paint.setInput(0, skin)
        paint.parm("snippet").set(BODY_PAINT)
        add_palette(paint)
        low = geo.createNode("polyreduce::2.0", "facets_%d" % slot)
        low.setInput(0, paint)
        low.parm("percentage").set(9)
        promote = geo.createNode("attribpromote", "face_colours_%d" % slot)
        promote.setInput(0, low)
        promote.parm("inname").set("Cd")
        promote.parm("inclass").set("point")
        promote.parm("outclass").set("primitive")
        # The joints for the outfit.
        joints = geo.createNode("attribwrangle", "joints_%d" % slot)
        joints.parm("class").set(0)
        shape = silhouettes.shape(sil)
        code = ["f@width = %f; f@hips = %f; f@head = %f;" % (shape["width"], shape["hips"], shape["head"])]
        for bone, p in silhouettes.joints(sil).items():
            code.append("v@J_%s = set(%f, %f, %f);" % (bone, p[0] / 100.0, p[2] / 100.0, p[1] / 100.0))
        joints.parm("snippet").set("\n".join(code))
        joints.setInput(0, geo.createNode("null", "nothing_%d" % slot))
        outfit = geo.createNode("attribwrangle", "outfit_%d" % slot)
        outfit.parm("class").set(0)
        outfit.parm("snippet").set(OUTFIT)
        outfit.setInput(0, geo.createNode("null", "empty_%d" % slot))
        outfit.setInput(1, joints)
        add_palette(outfit)
        both = geo.createNode("merge", "dressed_%d" % slot)
        both.setInput(0, promote)
        both.setInput(1, outfit)
        # Flat facets everywhere: every face its own normal.
        flat = geo.createNode("facet", "flat_%d" % slot)
        flat.setInput(0, both)
        flat.parm("unique").set(True)
        normals = geo.createNode("normal", "normals_%d" % slot)
        normals.setInput(0, flat)
        normals.parm("type").set(2)  # primitives
        move = geo.createNode("xform", "place_%d" % slot)
        move.setInput(0, normals)
        move.parm("tx").set(slot * 0.85)
        merge.setNextInput(move)
    merge.setDisplayFlag(True)
    merge.setRenderFlag(True)
    for other in obj.children():
        other.setDisplayFlag(other == geo)
    geo.layoutChildren()
    g = merge.geometry()
    print("outfit_proto built:", len(g.prims()), "faces")


build(globals().get("FIGURES") or [0, 4, 5])
