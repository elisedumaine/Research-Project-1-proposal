"""Build the character generator v2 (lpk_character_v2) in the open Houdini.

Run from the kit folder:
    python Tools/houdini.py -f scripts/build_character_v2.py

What changes from lpk_character (v1, Research Project 1, left as it was):

- Silhouettes.  Seven body shapes (average, tall and slim, sturdy, grandma,
  child, chibi, tiny chibi), each with its own skeleton: the joints come from
  lowpoly_silhouettes.py (shared with Unreal, which moves the bones of the baked
  meshes to the same places, so Quinn's animations keep each silhouette's
  proportions).
- A soft body.  Every limb is one tube from the shoulder (or the hip) to the
  wrist (or the ankle) with extra rings around the elbow and the knee, and its
  points are weighted between two bones there: it bends instead of breaking
  into pieces.  More sides, smooth normals: less "low poly".
- Clothes that never poke through.  A sleeve, a trouser leg, a shoe is the same
  tube as the body under it, a little wider, with the same weights: they bend
  together.
- Pieces.  Every face says which piece it belongs to (prim attribute `piece`:
  body, hair_3, top_1, shoes_2, hat_4...) and how the game paints it (`paint`:
  0 keep its colour, 1 skin, 2 the piece's colour; `shade` darkens a painted
  face).  With "All pieces" on, one cook makes every variant of every piece for
  the silhouette, ready to bake.

Points carry `bone_a`, `bone_b` and `wb` (the weight of bone_b).  Units:
metres, Y up, facing +Z (Unreal: centimetres, Z up, facing +Y).
"""
import os
import sys

import hou

KIT = os.path.join(os.path.expanduser("~"), "Documents", "Low-Poly-Nature-Kit").replace("\\", "/")
HDA_PATH = KIT + "/hda/lpk_character_v2.hda"
# The silhouettes live with the game's Python (one source of truth for Houdini and Unreal).
GAME_PYTHON = os.path.join(os.path.expanduser("~"), "Documents", "Unreal Projects",
                           "Midterm-a-tool-you-d-actually-use", "Content", "Python")
if GAME_PYTHON not in sys.path:
    sys.path.insert(0, GAME_PYTHON)
import lowpoly_silhouettes as silhouettes  # noqa: E402

SKIN = (("Peach", (0.72, 0.45, 0.32)), ("Light", (0.82, 0.58, 0.45)), ("Tan", (0.55, 0.32, 0.20)),
        ("Brown", (0.34, 0.17, 0.09)), ("Deep", (0.17, 0.08, 0.045)), ("Fairy blue", (0.30, 0.46, 0.78)),
        ("Forest green", (0.30, 0.52, 0.28)))
HAIR = ("Short", "Bob", "Long", "Ponytail", "Bun", "Spiky", "Mohawk", "Curly", "Bald")
HAIR_COLOR = (("Brown", (0.12, 0.06, 0.03)), ("Black", (0.02, 0.016, 0.016)), ("Auburn", (0.30, 0.08, 0.04)),
              ("Blonde", (0.75, 0.55, 0.25)), ("Ginger", (0.70, 0.25, 0.05)), ("Silver", (0.60, 0.60, 0.62)),
              ("Pink", (0.90, 0.35, 0.55)), ("Blue", (0.15, 0.30, 0.80)))
FACIAL = ("None", "Moustache", "Beard", "Goatee", "Full beard")
TOP = ("T-shirt", "Long sleeves", "Tank top", "Hoodie", "Striped")
BOTTOM = ("Trousers", "Shorts", "Skirt")
SHOES = ("Sneakers", "Boots", "Sandals")
HAT = ("None", "Cap", "Beanie", "Wizard", "Flower crown", "Bucket hat")
EXTRA = ("None", "Backpack", "Scarf", "Glasses")
CLOTH = (("Apricot", (0.86, 0.42, 0.18)), ("Cream", (0.85, 0.78, 0.62)), ("Blush", (0.70, 0.27, 0.23)),
         ("Sage", (0.36, 0.52, 0.30)), ("Forest", (0.08, 0.20, 0.08)), ("Navy", (0.04, 0.07, 0.20)),
         ("Denim", (0.15, 0.25, 0.45)), ("Charcoal", (0.05, 0.05, 0.06)), ("Lilac", (0.45, 0.35, 0.70)),
         ("Mustard", (0.75, 0.55, 0.08)), ("Red", (0.70, 0.05, 0.04)), ("White", (0.90, 0.90, 0.88)))


def _vex_colors(name, table):
    return "vector %s[] = array(%s);" % (name, ", ".join("set(%g, %g, %g)" % c for _n, c in table))


def _vex_silhouettes():
    """Per silhouette: the joints (J_bone = JT_bone[sil]) and the proportions (S_key = ST_key[sil])."""
    lines = ["int sil = clamp(chi(\"../silhouette\"), 0, %d);" % (len(silhouettes.SILHOUETTES) - 1)]
    tables = [silhouettes.joints(i) for i in range(len(silhouettes.SILHOUETTES))]
    for bone in silhouettes.ORDER:
        # Unreal cm (x, y forward, z up) -> Houdini m (x, y up, z forward).
        values = ", ".join("set(%g, %g, %g)" % (t[bone][0] / 100.0, t[bone][2] / 100.0, t[bone][1] / 100.0) for t in tables)
        lines.append("vector JT_%s[] = array(%s); vector J_%s = JT_%s[sil];" % (bone, values, bone, bone))
    for key in silhouettes.KEYS:
        values = ", ".join("%g" % silhouettes.shape(i)[key] for i in range(len(silhouettes.SILHOUETTES)))
        lines.append("float ST_%s[] = array(%s); float S_%s = ST_%s[sil];" % (key, values, key, key))
    return "\n".join(lines)


CHARACTER_VEX = r"""
// ================================================================ helpers
void wset(int pt; string ba; string bb; float w) {
    setpointattrib(0, "bone_a", pt, ba);
    setpointattrib(0, "bone_b", pt, bb);
    setpointattrib(0, "wb", pt, w);
}

void ptag(int pr; string piece; int paint; vector cd; float shade; vector ctr) {
    setprimattrib(0, "piece", pr, piece);
    setprimattrib(0, "paint", pr, paint);
    setprimattrib(0, "Cd", pr, cd);
    setprimattrib(0, "shade", pr, shade);
    setprimattrib(0, "ctr", pr, ctr);
}

// Rings first..first+count-1 of a chain (one side, part of a limb).
function vector[] vpart(vector a[]; int first; int count) { vector r[]; for (int i = 0; i < count; i++) append(r, a[first + i]); return r; }
function float[] fpart(float a[]; int first; int count) { float r[]; for (int i = 0; i < count; i++) append(r, a[first + i]); return r; }
function string[] spart(string a[]; int first; int count) { string r[]; for (int i = 0; i < count; i++) append(r, a[first + i]); return r; }

// A tube through rings of points: ring i around c[i] (radii rx across, rz deep),
// its points weighted between ba[i] and bb[i] (w[i] = the weight of bb[i]).
// caps: 1 closes the start with a dome, 2 the end, 3 both.  stripe: every
// other band kept cream instead of painted.  grow widens it (a shell, a sleeve).
void tube(vector c[]; float rx[]; float rz[]; string ba[]; string bb[]; float w[]; int sides; vector ref; int caps;
          float grow; string piece; int paint; vector cd; int stripe) {
    int n = len(c);
    int first[];
    vector dirs[];
    for (int i = 0; i < n; i++) {
        vector d = (i == 0) ? c[1] - c[0] : ((i == n - 1) ? c[n - 1] - c[n - 2] : c[i + 1] - c[i - 1]);
        d = normalize(d);
        vector a = cross(ref, d);
        if (length(a) < 1e-4) a = cross({1, 0, 0}, d);
        a = normalize(a);
        vector b = normalize(cross(d, a));
        append(dirs, d);
        for (int s = 0; s < sides; s++) {
            float ang = 2.0 * PI * (s + 0.5) / sides;
            int pt = addpoint(0, c[i] + a * (rx[i] + grow) * cos(ang) + b * (rz[i] + grow) * sin(ang));
            wset(pt, ba[i], bb[i], w[i]);
            if (s == 0) append(first, pt);
        }
    }
    for (int i = 0; i < n - 1; i++) {
        int band = paint;
        vector bcd = cd;
        if (stripe > 0 && i % 2 == 1) { band = 0; bcd = {0.85, 0.78, 0.62}; }
        for (int s = 0; s < sides; s++) {
            int s2 = (s + 1) % sides;
            int pr = addprim(0, "poly", first[i] + s, first[i + 1] + s, first[i + 1] + s2, first[i] + s2);
            ptag(pr, piece, band, bcd, 1.0, (c[i] + c[i + 1]) * 0.5);
        }
    }
    for (int end = 0; end < 2; end++) {
        int bit = end == 0 ? 1 : 2;
        if ((caps & bit) == 0) continue;
        int i = end == 0 ? 0 : n - 1;
        vector out = end == 0 ? -dirs[0] : dirs[n - 1];
        int pole = addpoint(0, c[i] + out * (min(rx[i], rz[i]) + grow) * 0.65);
        wset(pole, ba[i], bb[i], w[i]);
        for (int s = 0; s < sides; s++) {
            int pr = addprim(0, "poly", first[i] + s, first[i] + (s + 1) % sides, pole);
            ptag(pr, piece, paint, cd, 1.0, c[i] - out * 0.01);
        }
    }
}

// A soft ellipsoid, or a band of it: latitudes lat0..lat1 (0 = bottom, 1 = top).
// mask 1: no faces in front below latitude `open` (hair around a face);
// mask 2: front only (a beard).  All on one bone.
void blob(vector c; vector r; int rows; int cols; float lat0; float lat1; int mask; float open;
          string bone; string piece; int paint; vector cd; float shade) {
    int ring[];
    for (int i = 0; i <= rows; i++) {
        float lat = lerp(lat0, lat1, float(i) / rows);
        float phi = PI * (lat - 0.5);
        for (int k = 0; k < cols; k++) {
            float th = 2.0 * PI * k / cols;
            int pt = addpoint(0, c + set(cos(phi) * sin(th) * r.x, sin(phi) * r.y, cos(phi) * cos(th) * r.z));
            wset(pt, bone, bone, 0.0);
            if (k == 0) append(ring, pt);
        }
    }
    for (int i = 0; i < rows; i++) {
        float lat = lerp(lat0, lat1, (i + 0.5) / rows);
        for (int k = 0; k < cols; k++) {
            float th = 2.0 * PI * (k + 0.5) / cols;
            if (mask == 1 && lat < open && cos(th) > 0.35) continue;
            if (mask == 2 && cos(th) < -0.15) continue;
            int k2 = (k + 1) % cols;
            int pr = addprim(0, "poly", ring[i] + k, ring[i] + k2, ring[i + 1] + k2, ring[i + 1] + k);
            ptag(pr, piece, paint, cd, shade, c);
        }
    }
    if (mask != 2) {
        for (int end = 0; end < 2; end++) {
            if ((end == 0 && lat0 > 0.001) || (end == 1 && lat1 < 0.999)) continue;
            int pole = addpoint(0, c + set(0, (end == 1 ? 1 : -1) * r.y, 0));
            wset(pole, bone, bone, 0.0);
            int base = ring[end == 1 ? rows : 0];
            for (int k = 0; k < cols; k++) {
                int pr = addprim(0, "poly", base + k, base + (k + 1) % cols, pole);
                ptag(pr, piece, paint, cd, shade, c);
            }
        }
    }
}

void cone(vector base; vector dir; float r; float h; int sides; string bone; string piece; int paint; vector cd) {
    vector d = normalize(dir);
    vector ref = abs(d.y) < 0.9 ? set(0, 1, 0) : set(1, 0, 0);
    vector a = normalize(cross(d, ref));
    vector b = normalize(cross(a, d));
    int first = -1;
    for (int s = 0; s < sides; s++) {
        float ang = 2.0 * PI * s / sides;
        int pt = addpoint(0, base + r * (cos(ang) * a + sin(ang) * b));
        wset(pt, bone, bone, 0.0);
        if (s == 0) first = pt;
    }
    int tip = addpoint(0, base + d * h);
    wset(tip, bone, bone, 0.0);
    vector ctr = base + d * h * 0.25;
    for (int s = 0; s < sides; s++) {
        int pr = addprim(0, "poly", first + s, first + (s + 1) % sides, tip);
        ptag(pr, piece, paint, cd, 1.0, ctr);
    }
    int bottom[];
    for (int s = sides - 1; s >= 0; s--) append(bottom, first + s);
    int pb = addprim(0, "poly", bottom);
    ptag(pb, piece, paint, cd, 1.0, ctr);
}

// A short straight tube between two points, on one bone (straps, glasses, a ponytail).
void stick(vector a; vector b; float ra; float rb; int sides; vector ref; int caps; string bone; string piece; int paint; vector cd) {
    vector c[] = array(a, b);
    float r[] = array(ra, rb);
    string bn[] = array(bone, bone);
    float w[] = array(0.0, 0.0);
    tube(c, r, r, bn, bn, w, sides, ref, caps, 0.0, piece, paint, cd, 0);
}

// A point on the head's ellipsoid: latitude (0 bottom .. 1 top), angle (0 = front).
vector onhead(vector hc; vector hr; float lat; float th; float lift) {
    float phi = PI * (lat - 0.5);
    return hc + set(cos(phi) * sin(th) * hr.x, sin(phi) * hr.y, cos(phi) * cos(th) * hr.z) * lift;
}

// ================================================================ choices
%(silhouettes)s
%(skin)s
%(hair_colors)s
%(cloth)s

int all = chi("../all_pieces");
int hair = chi("../hair");
int facial = chi("../facial_hair");
int top = chi("../top");
int bottom = chi("../bottom");
int shoes = chi("../shoes");
int hat = chi("../hat");
int extra = chi("../extra");
int detail = chi("../detail");
vector skin = SKIN[chi("../skin")];
vector hcol = HAIR_COLOR[chi("../hair_color")];
vector shirt = CLOTH[chi("../top_color")];
vector pants = CLOTH[chi("../bottom_color")];
vector shoe = CLOTH[chi("../shoe_color")];
vector acc = CLOTH[chi("../accent_color")];
vector dark = {0.025, 0.02, 0.025};
vector white = {0.9, 0.9, 0.88};
vector cream = {0.85, 0.78, 0.62};

addpointattrib(0, "bone_a", "");
addpointattrib(0, "bone_b", "");
addpointattrib(0, "wb", 0.0);
addprimattrib(0, "piece", "");
addprimattrib(0, "paint", 0);
addprimattrib(0, "shade", 1.0);
addprimattrib(0, "ctr", {0, 0, 0});
addprimattrib(0, "Cd", {1, 1, 1});

string LR[] = array("l", "r");
int SIDES = 8 + 2 * detail;          // around a limb
int TSIDES = 12 + 4 * detail;        // around the torso
vector UP = {0, 1, 0};
vector FWD = {0, 0, 1};

float WD = S_width;
float HD = S_head;
float EY = S_eyes;
float lw = pow(WD, 0.7);                      // limb girth
float ls = 0.7 + 0.3 * S_legs;                // leg thickness follows the legs' length (a little)
float as = 0.7 + 0.3 * S_arms;
float ts = 0.6 + 0.4 * S_torso;               // torso girth

// ================================================================ the body's chains
// Torso: from the crotch to the base of the neck, following the spine (and its hunch).
vector crotch = (J_thigh_l + J_thigh_r) * 0.5 + set(0, -0.035 * ts, 0.005);
vector TC[] = array(crotch, J_pelvis, J_spine_02, J_spine_03, J_spine_04, J_spine_05, lerp(J_spine_05, J_neck_01, 0.6));
float TRX[] = array(0.12 * S_hips, 0.15 * S_hips, 0.13, 0.14, 0.155 * S_shoulders, 0.16 * S_shoulders, 0.07);
float TRZ[] = array(0.085, 0.1, 0.095 + 0.03 * S_belly, 0.1 + 0.075 * S_belly, 0.105, 0.09, 0.06);
for (int i = 0; i < len(TC); i++) {
    float g = (i == len(TC) - 1) ? sqrt(WD) : WD * ts;
    TRX[i] *= g;
    TRZ[i] *= g;
}
string TBA[] = array("pelvis", "pelvis", "spine_01", "spine_03", "spine_04", "spine_05", "spine_05");
string TBB[] = array("pelvis", "pelvis", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01");
float TW[] = array(0.0, 0.0, 0.5, 0.0, 0.0, 0.0, 0.35);

// Neck, into the head.
vector NC[] = array(lerp(J_spine_05, J_neck_01, 0.3), J_neck_01, J_neck_02, J_head + set(0, 0.03 * HD, 0));
float nr = 0.046 * sqrt(WD) * (0.75 + 0.25 * sqrt(HD));
float NR[] = array(nr * 1.15, nr, nr * 0.95, nr * 0.95);
string NBA[] = array("spine_05", "neck_01", "neck_01", "neck_02");
string NBB[] = array("neck_01", "neck_01", "neck_02", "head");
float NW[] = array(0.6, 0.0, 0.5, 0.7);

// The head.
vector hc = J_head + set(0, 0.085, 0.012) * HD;
vector hr = set(0.098, 0.112, 0.106) * HD;

// The limbs, both sides in one array each: left at 0..n-1, right at n..2n-1.
// Arms: shoulder dome, upper arm, a soft elbow, forearm, wrist (8 rings).
vector AC[];
string ABA[];
string ABB[];
float AW[] = array(0.7, 0.0, 0.0, 0.2, 0.5, 0.85, 0.0, 0.35);
float ru = 0.056 * lw * as;
float re = 0.046 * lw * as;
float rw = 0.036 * lw * as;
float AR_[] = array(ru * 1.1, ru * 1.08, ru, re * 1.05, re, re * 0.98, (re + rw) * 0.52, rw);
// Legs: inside the hips, thigh, a soft knee, calf, ankle (8 rings).
vector LC[];
string LBA[];
string LBB[];
float LW[] = array(0.6, 0.0, 0.0, 0.2, 0.5, 0.85, 0.0, 0.4);
float rt = 0.088 * lw * ls * sqrt(S_hips);
float rk = 0.06 * lw * ls;
float ra = 0.043 * lw * ls;
float LR_[] = array(rt * 0.95, rt, (rt + rk) * 0.52, rk * 1.05, rk, rk * 0.98, (rk + ra) * 0.53, ra);
// Feet: heel to toe, flat underneath (4 rings).
float fs = (0.6 + 0.4 * S_legs) * pow(WD, 0.3);
vector FC[];
string FBA[];
string FBB[];
float FW[] = array(0.0, 0.0, 0.5, 0.0);
float FRX[] = array(0.034, 0.042, 0.044, 0.03);
float FRZ[] = array(0.034, 0.04, 0.03, 0.021);
for (int i = 0; i < 4; i++) {
    FRX[i] *= fs;
    FRZ[i] *= fs;
}
for (int k = 0; k < 2; k++) {
    string side = LR[k];
    vector cl = J_clavicle_l;
    vector sh = J_upperarm_l;
    vector el = J_lowerarm_l;
    vector wr = J_hand_l;
    vector th = J_thigh_l;
    vector kn = J_calf_l;
    vector an = J_foot_l;
    vector bal = J_ball_l;
    if (k == 1) {
        cl = J_clavicle_r; sh = J_upperarm_r; el = J_lowerarm_r; wr = J_hand_r;
        th = J_thigh_r; kn = J_calf_r; an = J_foot_r; bal = J_ball_r;
    }
    append(AC, lerp(cl, sh, 0.55)); append(AC, sh); append(AC, lerp(sh, el, 0.5)); append(AC, lerp(sh, el, 0.88));
    append(AC, el); append(AC, lerp(el, wr, 0.12)); append(AC, lerp(el, wr, 0.5)); append(AC, wr);
    string up = "upperarm_" + side;
    string lo = "lowerarm_" + side;
    string ha = "hand_" + side;
    string cv = "clavicle_" + side;
    string aa[] = array(cv, up, up, up, up, up, lo, lo);
    string ab[] = array(up, up, up, lo, lo, lo, lo, ha);
    append(ABA, aa);
    append(ABB, ab);

    append(LC, th + set(0, 0.045 * ts, 0)); append(LC, th); append(LC, lerp(th, kn, 0.5)); append(LC, lerp(th, kn, 0.88));
    append(LC, kn); append(LC, lerp(kn, an, 0.12)); append(LC, lerp(kn, an, 0.55)); append(LC, an);
    string tb = "thigh_" + side;
    string cb = "calf_" + side;
    string fb = "foot_" + side;
    string bl = "ball_" + side;
    string la[] = array("pelvis", tb, tb, tb, tb, tb, cb, cb);
    string lb[] = array(tb, tb, tb, cb, cb, cb, cb, fb);
    append(LBA, la);
    append(LBB, lb);

    vector fwd = normalize(set(bal.x - an.x, 0, bal.z - an.z));
    append(FC, set(an.x, 0.035 * fs, an.z) - fwd * 0.05 * fs);
    append(FC, set(lerp(an.x, bal.x, 0.5), 0.04 * fs, lerp(an.z, bal.z, 0.5)));
    append(FC, set(bal.x, 0.032 * fs, bal.z));
    append(FC, set(bal.x, 0.026 * fs, bal.z) + fwd * 0.055 * fs);
    string fa[] = array(fb, fb, fb, bl);
    string fz[] = array(fb, fb, bl, bl);
    append(FBA, fa);
    append(FBB, fz);
}

// ================================================================ body (skin)
tube(TC, TRX, TRZ, TBA, TBB, TW, TSIDES, FWD, 3, 0.0, "body", 1, skin, 0);
tube(NC, NR, NR, NBA, NBB, NW, SIDES, FWD, 0, 0.0, "body", 1, skin, 0);
for (int k = 0; k < 2; k++) {
    tube(vpart(AC, 8 * k, 8), AR_, AR_, spart(ABA, 8 * k, 8), spart(ABB, 8 * k, 8), AW, SIDES, FWD, 3, 0.0, "body", 1, skin, 0);
    // A mitten hand and its thumb, a little bigger on the small silhouettes.
    vector el = AC[8 * k + 4];
    vector wr = AC[8 * k + 7];
    vector hd = normalize(wr - el);
    float hsz = (0.75 + 0.25 * S_arms) * sqrt(lw);
    string hb = "hand_" + LR[k];
    blob(wr + hd * 0.045 * hsz, set(0.03, 0.045, 0.024) * hsz, 6, SIDES, 0, 1, 0, 0, hb, "body", 1, skin, 1.0);
    blob(wr + hd * 0.03 * hsz + set(0, 0, 0.025) * hsz, set(0.012, 0.022, 0.012) * hsz, 4, 8, 0, 1, 0, 0, hb, "body", 1, skin, 1.0);
    tube(vpart(LC, 8 * k, 8), LR_, LR_, spart(LBA, 8 * k, 8), spart(LBB, 8 * k, 8), LW, SIDES, FWD, 3, 0.0, "body", 1, skin, 0);
    tube(vpart(FC, 4 * k, 4), FRX, FRZ, spart(FBA, 4 * k, 4), spart(FBB, 4 * k, 4), FW, SIDES, UP, 3, 0.0, "body", 1, skin, 0);
}

// Head: a soft egg, a little face (bigger eyes on the small ones), ears, a blush on the young.
blob(hc, hr, 8 + 2 * detail, 14 + 4 * detail, 0, 1, 0, 0, "head", "body", 1, skin, 1.0);
for (int e = 0; e < 2; e++) {
    float sx = e == 0 ? -1.0 : 1.0;
    vector eye = onhead(hc, hr, 0.5, sx * 0.36, 0.97);
    float es = HD * pow(EY, 2.2);    // the young and the chibis get big eyes, the grown-ups small ones
    blob(eye, set(0.011, 0.015, 0.007) * es, 4, 10, 0, 1, 0, 0, "head", "body", 0, dark, 1.0);
    blob(eye + set(sx * 0.003, 0.005, 0.006) * es, set(0.0035, 0.0035, 0.003) * es, 3, 6, 0, 1, 0, 0, "head", "body", 0, white, 1.0);
    blob(onhead(hc, hr, 0.5, sx * PI * 0.5, 0.98), set(0.012, 0.024, 0.018) * HD, 4, 8, 0, 1, 0, 0, "head", "body", 1, skin, 0.9);
    if (EY > 1.1)
        blob(onhead(hc, hr, 0.4, sx * 0.62, 0.985), set(0.016, 0.01, 0.006) * HD, 3, 8, 0, 1, 0, 0, "head", "body", 0, set(0.95, 0.5, 0.5), 1.0);
}
blob(onhead(hc, hr, 0.42, 0, 1.0), set(0.012, 0.011, 0.012) * HD, 4, 8, 0, 1, 0, 0, "head", "body", 1, skin, 0.92);
blob(onhead(hc, hr, 0.33, 0, 0.985), set(0.013, 0.0035, 0.004) * HD, 2, 8, 0, 1, 0, 0, "head", "body", 0, set(0.3, 0.09, 0.09), 1.0);

// ================================================================ tops (shells over the torso and arms)
for (int ti = 0; ti < 5; ti++) {
    if (!all && ti != top) continue;
    string piece = sprintf("top_%d", ti);
    float grow = (ti == 3 ? 0.016 : 0.009) * WD;
    // The torso shell: the hem a little below the waist, then two rings per segment of the spine (for the stripes).
    vector sc[];
    float srx[];
    float srz[];
    string sba[];
    string sbb[];
    float sw[];
    append(sc, lerp(TC[0], TC[1], 0.55)); append(srx, lerp(TRX[0], TRX[1], 0.55)); append(srz, lerp(TRZ[0], TRZ[1], 0.55));
    append(sba, TBA[1]); append(sbb, TBB[1]); append(sw, TW[1]);
    for (int i = 1; i < len(TC); i++) {
        if (i > 1) {
            append(sc, lerp(TC[i - 1], TC[i], 0.5)); append(srx, lerp(TRX[i - 1], TRX[i], 0.5)); append(srz, lerp(TRZ[i - 1], TRZ[i], 0.5));
            append(sba, TBA[i - 1]); append(sbb, TBB[i - 1]); append(sw, TW[i - 1]);
        }
        append(sc, TC[i]); append(srx, TRX[i]); append(srz, TRZ[i]);
        append(sba, TBA[i]); append(sbb, TBB[i]); append(sw, TW[i]);
    }
    if (ti == 2) {
        // Tank top: narrow at the shoulders, the shoulders' skin shows.
        int n = len(srx);
        srx[n - 1] *= 0.75;
        srx[n - 2] *= 0.85;
        srx[n - 3] *= 0.92;
    }
    tube(sc, srx, srz, sba, sbb, sw, TSIDES, FWD, 2, grow, piece, 2, shirt, ti == 4 ? 1 : 0);
    // Sleeves: short (t-shirt, striped), long (long sleeves, hoodie), none (tank top).
    int rings = 0;
    if (ti == 0 || ti == 4) rings = 4;
    if (ti == 1 || ti == 3) rings = 8;
    if (rings > 0) {
        for (int k = 0; k < 2; k++) {
            float r[] = fpart(AR_, 0, rings);
            r[0] *= 0.85;    // the sleeve's top stays under the shoulder line
            if (rings == 4) r[3] *= 1.1;
            tube(vpart(AC, 8 * k, rings), r, r, spart(ABA, 8 * k, rings), spart(ABB, 8 * k, rings), fpart(AW, 0, rings),
                 SIDES, FWD, 1, grow, piece, 2, shirt, 0);
        }
    }
    if (ti == 3) {
        // The hood, down on the back.
        vector hood = lerp(J_spine_05, J_neck_01, 0.7) + set(0, 0.015, -0.075 * WD * ts);
        blob(hood, set(0.12 * WD * ts, 0.085, 0.075) * sqrt(HD), 5, 14, 0.15, 1.0, 0, 0, "spine_05", piece, 2, shirt, 0.85);
    }
}

// ================================================================ bottoms
for (int bi = 0; bi < 3; bi++) {
    if (!all && bi != bottom) continue;
    string piece = sprintf("bottom_%d", bi);
    float grow = 0.01 * WD;
    if (bi < 2) {
        // The hips: crotch to just above the waist, closed underneath.
        vector c[] = array(TC[0], TC[1], lerp(TC[1], TC[2], 0.6));
        float rx[] = array(TRX[0], TRX[1], lerp(TRX[1], TRX[2], 0.6));
        float rz[] = array(TRZ[0], TRZ[1], lerp(TRZ[1], TRZ[2], 0.6));
        string ba[] = array(TBA[0], TBA[1], TBA[2]);
        string bb[] = array(TBB[0], TBB[1], TBB[2]);
        float w[] = array(TW[0], TW[1], 0.25);
        tube(c, rx, rz, ba, bb, w, TSIDES, FWD, 1, grow, piece, 2, pants, 0);
        for (int k = 0; k < 2; k++) {
            int rings = bi == 0 ? 8 : 3;
            vector lcc[] = vpart(LC, 8 * k, rings);
            float r[] = fpart(LR_, 0, rings);
            string ba2[] = spart(LBA, 8 * k, rings);
            string bb2[] = spart(LBB, 8 * k, rings);
            float w2[] = fpart(LW, 0, rings);
            if (bi == 1) {
                // Shorts: to above the knee, a little wide at the hem.
                append(lcc, lerp(LC[8 * k + 2], LC[8 * k + 3], 0.4));
                append(r, LR_[2] * 1.12);
                append(ba2, LBA[8 * k + 2]);
                append(bb2, LBB[8 * k + 2]);
                append(w2, LW[2]);
            }
            tube(lcc, r, r, ba2, bb2, w2, SIDES, FWD, 1, grow, piece, 2, pants, 0);
        }
    } else {
        // Skirt: a flared cone from the waist; each point follows the thigh on its side, more towards the hem.
        int rows = 4;
        vector waist = lerp(TC[1], TC[2], 0.5);
        vector crotch_c = TC[0];
        vector pel = TC[1];
        float hem_y = lerp(J_calf_l.y, J_thigh_l.y, 0.25);
        int first[];
        for (int i = 0; i <= rows; i++) {
            float t = float(i) / rows;
            // As wide as the hips at the top (a grandma's hips are wide), flared at the hem.
            float rx = lerp(max(TRX[1], TRX[2]) * 1.04, TRX[1] * 1.55, t) + grow;
            float rz = lerp(max(TRZ[1], TRZ[2]) * 1.04, TRZ[1] * 1.75, t) + grow;
            vector cen = set(0, lerp(waist.y, hem_y, t), lerp(waist.z, crotch_c.z, t));
            for (int s = 0; s < TSIDES; s++) {
                float ang = 2.0 * PI * (s + 0.5) / TSIDES;
                int pt = addpoint(0, cen + set(sin(ang) * rx, 0, cos(ang) * rz));
                float lean = sin(ang);
                string leg = lean > 0 ? "thigh_l" : "thigh_r";
                wset(pt, "pelvis", leg, clamp(abs(lean), 0.0, 1.0) * 0.55 * t);
                if (s == 0) append(first, pt);
            }
        }
        for (int i = 0; i < rows; i++) {
            for (int s = 0; s < TSIDES; s++) {
                int s2 = (s + 1) % TSIDES;
                int pr = addprim(0, "poly", first[i] + s, first[i + 1] + s, first[i + 1] + s2, first[i] + s2);
                ptag(pr, piece, 2, pants, 1.0, set(0, lerp(waist.y, hem_y, (i + 0.5) / rows), pel.z));
            }
        }
    }
}

// ================================================================ shoes
for (int si = 0; si < 3; si++) {
    if (!all && si != shoes) continue;
    string piece = sprintf("shoes_%d", si);
    for (int k = 0; k < 2; k++) {
        vector fc[] = vpart(FC, 4 * k, 4);
        string fba[] = spart(FBA, 4 * k, 4);
        string fbb[] = spart(FBB, 4 * k, 4);
        // The sole: flat under the foot (white sneakers, brown boots, the sandal itself).
        vector sole[];
        float srx[];
        float srz[];
        for (int i = 0; i < 4; i++) {
            vector f = fc[i];
            append(sole, set(f.x, 0.011 * fs, f.z));
            append(srx, FRX[i] + 0.012 * fs);
            append(srz, 0.012 * fs);
        }
        if (si == 2) {
            tube(sole, srx, srz, fba, fbb, FW, SIDES, UP, 3, 0.0, piece, 2, shoe, 0);
            // Two straps, over the toes and the instep.
            vector along = normalize(fc[3] - fc[0]);
            for (int j = 1; j <= 2; j++) {
                vector c[] = array(fc[j] - along * 0.006, fc[j] + along * 0.006);
                float rx[] = array(FRX[j] + 0.006, FRX[j] + 0.006);
                float rz[] = array(FRZ[j] + 0.006, FRZ[j] + 0.006);
                string ba[] = array(fba[j], fba[j]);
                string bb[] = array(fbb[j], fbb[j]);
                float w[] = array(FW[j], FW[j]);
                tube(c, rx, rz, ba, bb, w, SIDES, UP, 0, 0.0, piece, 2, shoe, 0);
            }
        } else {
            tube(fc, FRX, FRZ, fba, fbb, FW, SIDES, UP, 3, 0.009 * fs, piece, 2, shoe, 0);
            vector solecol = si == 0 ? white : set(0.12, 0.07, 0.04);
            tube(sole, srx, srz, fba, fbb, FW, SIDES, UP, 3, 0.0, piece, 0, solecol, 0);
            if (si == 1) {
                // Boots: up the calf.
                vector lc[] = vpart(LC, 8 * k, 8);
                string lba[] = spart(LBA, 8 * k, 8);
                string lbb[] = spart(LBB, 8 * k, 8);
                vector c[] = array(lerp(lc[6], lc[5], 0.45), lc[6], lc[7]);
                float r[] = array(LR_[6] * 1.12, LR_[6], LR_[7]);
                string ba[] = array(lba[6], lba[6], lba[7]);
                string bb[] = array(lbb[6], lbb[6], lbb[7]);
                float w[] = array(LW[6], LW[6], LW[7]);
                tube(c, r, r, ba, bb, w, SIDES, FWD, 0, 0.012, piece, 2, shoe, 0);
            }
        }
    }
}

// ================================================================ hair
vector hair_r = hr * 1.07;
int hrows = 5 + detail;
int hcols = 14 + 4 * detail;
for (int hi = 0; hi < 8; hi++) {
    if (!all && hi != hair) continue;
    string piece = sprintf("hair_%d", hi);
    if (hi == 0) blob(hc, hair_r, hrows, hcols, 0.52, 1.0, 0, 0, "head", piece, 2, hcol, 1.0);
    if (hi == 1 || hi == 2 || hi == 3) blob(hc, hair_r * 1.03, hrows + 2, hcols, 0.28, 1.0, 1, 0.74, "head", piece, 2, hcol, 1.0);
    if (hi == 2) blob(hc + set(0, -hr.y * 0.85, -hr.z * 0.5), set(hr.x * 1.02, hr.y * 1.1, hr.z * 0.42), hrows, hcols, 0, 1, 0, 0, "head", piece, 2, hcol, 0.92);
    if (hi == 3) {
        vector c[] = array(hc + set(0, hr.y * 0.15, -hr.z * 0.95), hc + set(0, -hr.y * 0.25, -hr.z * 1.25), hc + set(0, -hr.y * 0.75, -hr.z * 1.3));
        float r[] = array(0.034 * HD, 0.03 * HD, 0.02 * HD);
        string b[] = array("head", "head", "head");
        float w[] = array(0.0, 0.0, 0.0);
        tube(c, r, r, b, b, w, SIDES, FWD, 3, 0.0, piece, 2, hcol, 0);
    }
    if (hi == 4) {
        blob(hc, hair_r, hrows, hcols, 0.45, 1.0, 1, 0.74, "head", piece, 2, hcol, 1.0);
        blob(hc + set(0, hr.y * 0.95, -hr.z * 0.45), set(0.06, 0.055, 0.06) * HD, 5, 12, 0, 1, 0, 0, "head", piece, 2, hcol, 0.95);
    }
    if (hi == 5) {
        blob(hc, hair_r, hrows, hcols, 0.55, 1.0, 0, 0, "head", piece, 2, hcol, 1.0);
        for (int s = 0; s < 9; s++) {
            float a = s * 2.0 * PI / 9.0;
            vector d = normalize(set(cos(a) * 0.65, 1.0, sin(a) * 0.65 - 0.2));
            cone(hc + d * hr.y * 0.85, d, 0.03 * HD, 0.085 * HD, 6, "head", piece, 2, hcol);
        }
    }
    if (hi == 6) {
        blob(hc, hair_r * 0.995, hrows, hcols, 0.6, 1.0, 0, 0, "head", piece, 2, hcol, 0.6);
        for (int s = 0; s < 6; s++) {
            float t = (s - 2.5) / 2.5;
            vector d = normalize(set(0, 1.0, t * 0.95));
            cone(hc + d * hr.y * 0.92, d, 0.032 * HD, 0.1 * HD, 6, "head", piece, 2, hcol);
        }
    }
    if (hi == 7) {
        blob(hc, hair_r, hrows, hcols, 0.5, 1.0, 0, 0, "head", piece, 2, hcol, 1.0);
        for (int s = 0; s < 14; s++) {
            float a = s * 2.39996;
            vector d = normalize(set(cos(a) * 0.85, 0.55 + rand(s) * 0.6, sin(a) * 0.85 - 0.3));
            blob(hc + d * hr.y * 0.97, set(0.045, 0.045, 0.045) * HD, 4, 8, 0, 1, 0, 0, "head", piece, 2, hcol, 0.95);
        }
    }
}

// ================================================================ facial hair
vector mouth = onhead(hc, hr, 0.33, 0, 1.0);
for (int fi = 1; fi < 5; fi++) {
    if (!all && fi != facial) continue;
    string piece = sprintf("face_%d", fi);
    if (fi == 1 || fi == 4) blob(mouth + set(0, 0.014, 0.006) * HD, set(0.034, 0.009, 0.013) * HD, 4, 12, 0, 1, 0, 0, "head", piece, 2, hcol, 1.0);
    if (fi == 2 || fi == 4) blob(hc, hr * 1.05, 6, 18, 0.03, 0.4, 2, 0, "head", piece, 2, hcol, 1.0);
    if (fi == 3) blob(mouth + set(0, -0.035, 0.0) * HD, set(0.02, 0.026, 0.017) * HD, 4, 10, 0, 1, 0, 0, "head", piece, 2, hcol, 1.0);
}

// ================================================================ hats
for (int ai = 1; ai < 6; ai++) {
    if (!all && ai != hat) continue;
    string piece = sprintf("hat_%d", ai);
    if (ai == 1) {
        blob(hc, hr * 1.14, 5, 18, 0.58, 1.0, 0, 0, "head", piece, 2, acc, 1.0);
        blob(hc + set(0, hr.y * 0.3, hr.z * 1.05), set(0.085, 0.01, 0.07) * HD, 3, 14, 0, 1, 0, 0, "head", piece, 2, acc, 0.85);
    }
    if (ai == 2) {
        blob(hc, hr * 1.15, 6, 18, 0.5, 1.0, 0, 0, "head", piece, 2, acc, 1.0);
        vector c[] = array(hc + set(0, -hr.y * 0.02, 0), hc + set(0, hr.y * 0.16, 0));
        float rx[] = array(hr.x * 1.17, hr.x * 1.17);
        float rz[] = array(hr.z * 1.17, hr.z * 1.17);
        string b[] = array("head", "head");
        float w[] = array(0.0, 0.0);
        tube(c, rx, rz, b, b, w, 18, FWD, 0, 0.0, piece, 2, acc, 0);
        blob(hc + set(0, hr.y * 1.2, 0), set(0.035, 0.035, 0.035) * HD, 4, 10, 0, 1, 0, 0, "head", piece, 0, white, 1.0);
    }
    if (ai == 3) {
        vector c[] = array(hc + set(0, hr.y * 0.52, 0), hc + set(0, hr.y * 0.6, 0));
        float rx[] = array(hr.x * 2.0, hr.x * 1.9);
        float rz[] = array(hr.z * 2.0, hr.z * 1.9);
        string b[] = array("head", "head");
        float w[] = array(0.0, 0.0);
        tube(c, rx, rz, b, b, w, 20, FWD, 3, 0.0, piece, 2, acc, 0);
        cone(hc + set(0, hr.y * 0.58, 0), set(0.15, 1.0, -0.25), hr.x * 1.05, 0.34 * HD, 12, "head", piece, 2, acc);
    }
    if (ai == 4) {
        for (int s = 0; s < 11; s++) {
            float a = s * 2.0 * PI / 11.0;
            vector p = hc + set(sin(a) * hr.x, hr.y * 0.52, cos(a) * hr.z);
            vector petal = set(0.75, 0.6, 0.95);
            if (s % 3 == 0) petal = set(0.95, 0.55, 0.65);
            if (s % 3 == 1) petal = set(0.95, 0.85, 0.35);
            blob(p, set(0.024, 0.02, 0.024) * HD, 3, 8, 0, 1, 0, 0, "head", piece, 0, petal, 1.0);
            blob(p + set(0, 0.012, 0) * HD, set(0.009, 0.009, 0.009) * HD, 2, 6, 0, 1, 0, 0, "head", piece, 0, set(0.95, 0.8, 0.2), 1.0);
        }
    }
    if (ai == 5) {
        blob(hc, hr * 1.13, 5, 18, 0.55, 1.0, 0, 0, "head", piece, 2, acc, 1.0);
        vector c[] = array(hc + set(0, hr.y * 0.36, 0), hc + set(0, hr.y * 0.14, 0));
        float rx[] = array(hr.x * 1.15, hr.x * 1.65);
        float rz[] = array(hr.z * 1.15, hr.z * 1.65);
        string b[] = array("head", "head");
        float w[] = array(0.0, 0.0);
        tube(c, rx, rz, b, b, w, 20, FWD, 0, 0.0, piece, 2, acc, 0);
    }
}

// ================================================================ extras
for (int ei = 1; ei < 4; ei++) {
    if (!all && ei != extra) continue;
    string piece = sprintf("extra_%d", ei);
    if (ei == 1) {
        float back = TRZ[4] + 0.05 * WD;
        float tall = pow(S_torso, 0.7);
        vector bag = J_spine_04 + set(0, -0.01, -back);
        blob(bag, set(0.12 * WD * ts, 0.15 * tall, 0.06), 6, 14, 0, 1, 0, 0, "spine_04", piece, 2, acc, 1.0);
        blob(bag + set(0, -0.06 * tall, -0.05), set(0.085 * WD * ts, 0.055 * tall, 0.03), 4, 12, 0, 1, 0, 0, "spine_04", piece, 2, acc, 0.75);
        // Straps over the shoulders.
        for (int e = 0; e < 2; e++) {
            float sx = e == 0 ? -1.0 : 1.0;
            vector p0 = bag + set(sx * 0.06 * WD, 0.12 * tall, 0.02);
            vector p1 = lerp(J_spine_05, J_neck_01, 0.3) + set(sx * 0.08 * WD, 0.03, 0);
            vector p2 = J_spine_04 + set(sx * 0.09 * WD * ts, 0, TRZ[4] + 0.008);
            stick(p0, p1, 0.012, 0.012, 6, UP, 0, "spine_05", piece, 2, acc);
            stick(p1, p2, 0.012, 0.012, 6, UP, 0, "spine_04", piece, 2, acc);
        }
    }
    if (ei == 2) {
        vector c[] = array(lerp(J_spine_05, J_neck_01, 0.35), lerp(J_spine_05, J_neck_01, 0.95));
        float r[] = array(nr * 1.9, nr * 1.7);
        string ba[] = array("spine_05", "neck_01");
        string bb[] = array("neck_01", "neck_01");
        float w[] = array(0.5, 0.0);
        tube(c, r, r, ba, bb, w, SIDES + 2, FWD, 0, 0.0, piece, 2, acc, 0);
        vector tail = J_spine_05 + set(0.05 * WD, -0.06 * S_torso, TRZ[5] + 0.025);
        blob(tail, set(0.028, 0.09 * pow(S_torso, 0.6), 0.012), 4, 8, 0, 1, 0, 0, "spine_05", piece, 2, acc, 0.9);
    }
    if (ei == 3) {
        for (int e = 0; e < 2; e++) {
            float sx = e == 0 ? -1.0 : 1.0;
            vector eye = onhead(hc, hr, 0.5, sx * 0.36, 1.0);
            stick(eye + set(0, 0, 0.004), eye + set(0, 0, 0.012), 0.026 * HD * EY, 0.026 * HD * EY, 10, UP, 0, "head", piece, 0, dark);
        }
        blob(onhead(hc, hr, 0.52, 0, 1.03), set(0.02, 0.004, 0.004) * HD, 2, 6, 0, 1, 0, 0, "head", piece, 0, dark, 1.0);
    }
}
"""


ORIENT_VEX = r"""
// Each face must look away from the axis it was built around (ctr): Unreal only draws the outside.
vector n = prim_normal(0, @primnum, {0.5, 0.5});
vector mid = prim(0, "P", @primnum);
i@flip = dot(n, mid - v@ctr) < 0 ? 1 : 0;
"""


def _menu(name, label, options, default=0):
    labels = [o[0] if isinstance(o, tuple) else o for o in options]
    return hou.MenuParmTemplate(name, label, menu_items=[str(i) for i in range(len(labels))],
                                menu_labels=labels, default_value=default)


def build():
    work = hou.node("/obj").createNode("geo", "lpk_character_v2_build")
    subnet = work.createNode("subnet", "lpk_character_v2")
    body = subnet.createNode("attribwrangle", "body")
    body.parm("class").set("detail")
    snippet = CHARACTER_VEX
    for token, text in (("silhouettes", _vex_silhouettes()), ("skin", _vex_colors("SKIN", SKIN)),
                        ("hair_colors", _vex_colors("HAIR_COLOR", HAIR_COLOR)), ("cloth", _vex_colors("CLOTH", CLOTH))):
        snippet = snippet.replace("%(" + token + ")s", text)
    body.parm("snippet").set(snippet)

    orient = subnet.createNode("attribwrangle", "outward")
    orient.setInput(0, body)
    orient.parm("class").set("primitive")
    orient.parm("snippet").set(ORIENT_VEX)
    flip = subnet.createNode("reverse", "flip_inward")
    flip.setInput(0, orient)
    flip.parm("group").set("@flip==1")
    tidy = subnet.createNode("attribdelete", "tidy")
    tidy.setInput(0, flip)
    tidy.parm("primdel").set("flip ctr")
    # Soft shading: normals shared across a surface, hard only at sharp edges (the caps, the soles).
    soft = subnet.createNode("normal", "soft")
    soft.setInput(0, tidy)
    soft.parm("type").set(1)            # vertices: smooth, hard past the cusp angle
    soft.parm("cuspangle").set(55.0)
    out = subnet.createNode("output", "out")
    out.setInput(0, soft)
    out.setDisplayFlag(True)
    subnet.layoutChildren()

    asset = subnet.createDigitalAsset(name="lpk_character_v2", hda_file_name=HDA_PATH, description="LPK Character v2",
                                      min_num_inputs=0, max_num_inputs=0)
    definition = asset.type().definition()
    group = definition.parmTemplateGroup()
    look = hou.FolderParmTemplate("look_folder", "Character", folder_type=hou.folderType.Simple)
    for template in (
        _menu("silhouette", "Silhouette", [row[0] for row in silhouettes.SILHOUETTES]),
        _menu("skin", "Skin", SKIN),
        _menu("hair", "Hair", HAIR), _menu("hair_color", "Hair Color", HAIR_COLOR),
        _menu("facial_hair", "Facial Hair", FACIAL), _menu("top", "Top", TOP), _menu("top_color", "Top Color", CLOTH),
        _menu("bottom", "Bottom", BOTTOM), _menu("bottom_color", "Bottom Color", CLOTH, 6),
        _menu("shoes", "Shoes", SHOES), _menu("shoe_color", "Shoe Color", CLOTH, 7),
        _menu("hat", "Hat", HAT), _menu("extra", "Extra", EXTRA), _menu("accent_color", "Accent Color", CLOTH, 2),
        hou.IntParmTemplate("detail", "Detail", 1, default_value=(1,), min=0, max=3),
        hou.ToggleParmTemplate("all_pieces", "All Pieces (for baking)", default_value=False),
    ):
        look.addParmTemplate(template)
    group.append(look)
    definition.setParmTemplateGroup(group)
    definition.save(HDA_PATH)
    work.destroy()
    print("HDA saved:", HDA_PATH)


if __name__ in ("__main__", "__iwb_bridge__"):
    build()
