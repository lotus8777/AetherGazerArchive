#!/usr/bin/env python3
"""Extract 3D weapon meshes + full-color textures from PC client into glTF 2.0 binary (.glb)."""

from __future__ import annotations

import io
import json
import math
import re
import struct
from pathlib import Path
from PIL import Image
import UnityPy
from UnityPy.export.MeshExporter import MeshHandler

UnityPy.config.FALLBACK_UNITY_VERSION = "2022.3.62f3"

REPO_DIR = Path(r"d:\GitHub\AetherGazerArchive")
DATA_DIR = REPO_DIR / "data"
WIN_DIR = Path(r"E:\games\AetherGazerLauncher\AetherGazer\AetherGazer_Data\StreamingAssets\Windows")
OUT_DIR = REPO_DIR / "game-dump" / "weapon-glb"
CAB_CACHE = REPO_DIR / "game-dump" / "comchar_cab_cache.json"

CAB_RE = re.compile(rb"CAB-([0-9a-f]{32})")
SKIP_SUBSTRS = ("_fx", "fx_", "vfx_", "shadow", "glow", "outline", "aura", "trail")
AUX_TEX_SUFFIXES = ("_mask", "_normal", "_nomal", "_property", "_ramp", "_n", "_m", "_p", "_r")


# ---------------------------------------------------------------------------
# 4x4 row-major matrix helpers (matching column-vector multiply M * v)
# ---------------------------------------------------------------------------
def mat_identity() -> list[float]:
    return [1.0, 0.0, 0.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
            0.0, 0.0, 1.0, 0.0,
            0.0, 0.0, 0.0, 1.0]


def mat_mul(a: list[float], b: list[float]) -> list[float]:
    out = [0.0] * 16
    for r in range(4):
        r4 = r * 4
        for c in range(4):
            out[r4 + c] = (
                a[r4 + 0] * b[0 + c]
                + a[r4 + 1] * b[4 + c]
                + a[r4 + 2] * b[8 + c]
                + a[r4 + 3] * b[12 + c]
            )
    return out


def trs_matrix(pos, rot, scale) -> list[float]:
    tx, ty, tz = float(pos.x), float(pos.y), float(pos.z)
    qx, qy, qz, qw = float(rot.x), float(rot.y), float(rot.z), float(rot.w)
    sx, sy, sz = float(scale.x), float(scale.y), float(scale.z)

    xx, yy, zz = qx * qx, qy * qy, qz * qz
    xy, xz, yz = qx * qy, qx * qz, qy * qz
    wx, wy, wz = qw * qx, qw * qy, qw * qz

    return [
        (1.0 - 2.0 * (yy + zz)) * sx, 2.0 * (xy - wz) * sy, 2.0 * (xz + wy) * sz, tx,
        2.0 * (xy + wz) * sx, (1.0 - 2.0 * (xx + zz)) * sy, 2.0 * (yz - wx) * sz, ty,
        2.0 * (xz - wy) * sx, 2.0 * (yz + wx) * sy, (1.0 - 2.0 * (xx + yy)) * sz, tz,
        0.0, 0.0, 0.0, 1.0,
    ]


def transform_point(m: list[float], v: tuple[float, float, float]) -> tuple[float, float, float]:
    x, y, z = v[0], v[1], v[2]
    return (
        m[0] * x + m[1] * y + m[2] * z + m[3],
        m[4] * x + m[5] * y + m[6] * z + m[7],
        m[8] * x + m[9] * y + m[10] * z + m[11],
    )


def mat3_inv_transpose(m: list[float]) -> list[float]:
    a00, a01, a02 = m[0], m[1], m[2]
    a10, a11, a12 = m[4], m[5], m[6]
    a20, a21, a22 = m[8], m[9], m[10]
    c00 = a11 * a22 - a12 * a21
    c01 = -(a10 * a22 - a12 * a20)
    c02 = a10 * a21 - a11 * a20
    c10 = -(a01 * a22 - a02 * a21)
    c11 = a00 * a22 - a02 * a20
    c12 = -(a00 * a21 - a01 * a20)
    c20 = a01 * a12 - a02 * a11
    c21 = -(a00 * a12 - a02 * a10)
    c22 = a00 * a11 - a01 * a10
    det = a00 * c00 + a01 * c01 + a02 * c02
    if abs(det) < 1e-12:
        return [1, 0, 0, 0, 1, 0, 0, 0, 1]
    inv_det = 1.0 / det
    # Transpose of cofactor matrix * inv_det = inverse; normal matrix = (M^-1)^T -> rows are cofactors * inv_det
    return [
        c00 * inv_det, c01 * inv_det, c02 * inv_det,
        c10 * inv_det, c11 * inv_det, c12 * inv_det,
        c20 * inv_det, c21 * inv_det, c22 * inv_det,
    ]


def transform_normal(nm: list[float], n: tuple[float, float, float]) -> tuple[float, float, float]:
    nx = nm[0] * n[0] + nm[1] * n[1] + nm[2] * n[2]
    ny = nm[3] * n[0] + nm[4] * n[1] + nm[5] * n[2]
    nz = nm[6] * n[0] + nm[7] * n[1] + nm[8] * n[2]
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    if ln < 1e-8:
        return (0.0, 1.0, 0.0)
    return (nx / ln, ny / ln, nz / ln)


# ---------------------------------------------------------------------------
# Build CAB -> .ys bundle map
# ---------------------------------------------------------------------------
def build_cab_index(by_lpath: dict[str, str]) -> dict[str, str]:
    if CAB_CACHE.is_file():
        return json.loads(CAB_CACHE.read_text(encoding="utf-8"))

    cab_to_lp: dict[str, str] = {}
    targets = [
        (lp, h) for lp, h in by_lpath.items()
        if lp.startswith(("comchar/weapon/", "comchar/assets/comchar/artresources/weapon/", "comeffect/assets/comchar/artresources/weapon/"))
    ]
    print(f"Scanning {len(targets)} weapon bundles for CAB directory index...")
    for lp, h in targets:
        f = WIN_DIR / h[0] / h[1] / f"{h}.ys"
        if not f.is_file():
            continue
        raw = f.read_bytes()
        idx = raw.find(b"UnityFS")
        if idx < 0:
            continue
        m = CAB_RE.search(raw[idx:idx + 1024])
        if m:
            cab_to_lp["cab-" + m.group(1).decode()] = lp
            continue
        try:
            env = UnityPy.load(raw[idx:])
            for af in env.files.values():
                if hasattr(af, "files"):
                    for fname in af.files.keys():
                        if fname.lower().startswith("cab-"):
                            cab_to_lp[fname.lower()] = lp
        except Exception:
            pass

    CAB_CACHE.parent.mkdir(parents=True, exist_ok=True)
    CAB_CACHE.write_text(json.dumps(cab_to_lp, indent=2), encoding="utf-8")
    print(f"Indexed {len(cab_to_lp)} weapon CAB archives.")
    return cab_to_lp


def load_bundle_tree(root_lp: str, by_lpath: dict[str, str], cab_map: dict[str, str], extra_lps: list[str]) -> tuple[UnityPy.Environment, set[int]]:
    env = UnityPy.Environment()
    loaded_lps: set[str] = set()
    root_sf_ids: set[int] = set()
    queue: list[tuple[str, int]] = [(root_lp, 0)] + [(lp, 0) for lp in extra_lps]

    while queue:
        lp, depth = queue.pop(0)
        if lp in loaded_lps:
            continue
        h = by_lpath.get(lp)
        if not h:
            continue
        f = WIN_DIR / h[0] / h[1] / f"{h}.ys"
        if not f.is_file():
            continue
        raw = f.read_bytes()
        idx = raw.find(b"UnityFS")
        if idx < 0:
            continue
        loaded_lps.add(lp)
        try:
            bf = env.load_file(raw[idx:], name=lp)
        except Exception:
            continue
        if hasattr(bf, "files"):
            if lp == root_lp:
                for sf in bf.files.values():
                    root_sf_ids.add(id(sf))
            if depth < 3:
                for sf in bf.files.values():
                    for ext in getattr(sf, "externals", []) or []:
                        m = CAB_RE.search(ext.path.lower().encode())
                        if m:
                            cab = "cab-" + m.group(1).decode()
                            dep_lp = cab_map.get(cab)
                            if dep_lp and dep_lp not in loaded_lps:
                                queue.append((dep_lp, depth + 1))
    return env, root_sf_ids


def texture_to_png_bytes(img: Image.Image) -> bytes:
    rgba = img.convert("RGBA")
    if max(rgba.size) > 1024:
        rgba.thumbnail((1024, 1024), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    rgba.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


def resolve_pptr(pptr) -> object | None:
    if pptr is None or getattr(pptr, "path_id", 0) == 0:
        return None
    try:
        return pptr.deref_parse_as_object()
    except Exception:
        pass
    try:
        return pptr.read()
    except Exception:
        return None


def resolve_material_texture(mat_ptr, cab_sfs: dict[str, object], fallback_albedo_tex) -> tuple[object | None, list[float]]:
    base_color = [1.0, 1.0, 1.0, 1.0]
    tex_obj = None
    mat_name = ""
    try:
        mat_reader = mat_ptr.deref()
        tree = mat_reader.read_typetree()
        mat_name = (tree.get("m_Name") or "").lower()
        props = tree.get("m_SavedProperties", {})
        for cname, col in props.get("m_Colors", []) or []:
            if cname in ("_Color", "_BaseColor"):
                base_color = [
                    float(col.get("r", 1.0)),
                    float(col.get("g", 1.0)),
                    float(col.get("b", 1.0)),
                    float(col.get("a", 1.0)),
                ]
                break

        tex_envs = dict(props.get("m_TexEnvs", []) or [])
        af = mat_reader.assets_file
        for tname in ("_MainTex", "_BaseMap", "_DiffuseTex", "_Albedo"):
            te = tex_envs.get(tname)
            if not te:
                continue
            mt = te.get("m_Texture", {})
            pid = int(mt.get("m_PathID", 0))
            fid = int(mt.get("m_FileID", 0))
            if pid == 0:
                continue
            target_sf = af
            if fid > 0 and fid - 1 < len(af.externals):
                ext_path = af.externals[fid - 1].path.lower()
                m = CAB_RE.search(ext_path.encode())
                if m:
                    cab_key = "cab-" + m.group(1).decode()
                    if cab_key in cab_sfs:
                        target_sf = cab_sfs[cab_key]
            obj_rec = target_sf.objects.get(pid) if target_sf else None
            if obj_rec is not None and obj_rec.type.name == "Texture2D":
                tex_obj = obj_rec.read()
                break
    except Exception:
        pass

    if tex_obj is None:
        tex_obj = fallback_albedo_tex
    return tex_obj, base_color, mat_name


def build_glb(primitives_data: list[dict], out_path: Path) -> None:
    bin_buf = bytearray()
    buffer_views = []
    accessors = []
    images = []
    textures = []
    materials = []
    gltf_prims = []

    tex_cache: dict[tuple[str, int], int] = {}
    mat_cache: dict[tuple[int, tuple[float, ...]], int] = {}

    def add_bytes(data: bytes, target: int | None = None) -> int:
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)
        offset = len(bin_buf)
        bin_buf.extend(data)
        bv = {"buffer": 0, "byteOffset": offset, "byteLength": len(data)}
        if target is not None:
            bv["target"] = target
        bv_idx = len(buffer_views)
        buffer_views.append(bv)
        return bv_idx

    for p in primitives_data:
        pos = p["positions"]
        nrm = p["normals"]
        uv = p["uvs"]
        idx = p["indices"]
        if not pos or not idx:
            continue

        xs = [v[0] for v in pos]
        ys = [v[1] for v in pos]
        zs = [v[2] for v in pos]

        pos_bytes = b"".join(struct.pack("<fff", *v) for v in pos)
        nrm_bytes = b"".join(struct.pack("<fff", *n) for n in nrm)
        uv_bytes = b"".join(struct.pack("<ff", u[0], u[1]) for u in uv)
        idx_bytes = b"".join(struct.pack("<I", i) for i in idx)

        bv_pos = add_bytes(pos_bytes, 34962)
        bv_nrm = add_bytes(nrm_bytes, 34962)
        bv_uv = add_bytes(uv_bytes, 34962)
        bv_idx = add_bytes(idx_bytes, 34963)

        acc_pos = len(accessors)
        accessors.append({
            "bufferView": bv_pos,
            "componentType": 5126,
            "count": len(pos),
            "type": "VEC3",
            "min": [min(xs), min(ys), min(zs)],
            "max": [max(xs), max(ys), max(zs)],
        })
        acc_nrm = len(accessors)
        accessors.append({
            "bufferView": bv_nrm,
            "componentType": 5126,
            "count": len(nrm),
            "type": "VEC3",
        })
        acc_uv = len(accessors)
        accessors.append({
            "bufferView": bv_uv,
            "componentType": 5126,
            "count": len(uv),
            "type": "VEC2",
        })
        acc_idx = len(accessors)
        accessors.append({
            "bufferView": bv_idx,
            "componentType": 5125,
            "count": len(idx),
            "type": "SCALAR",
        })

        tex_idx = -1
        png_data = p.get("png_bytes")
        tex_key = p.get("tex_key")
        if png_data and tex_key:
            if tex_key in tex_cache:
                tex_idx = tex_cache[tex_key]
            else:
                bv_img = add_bytes(png_data)
                img_idx = len(images)
                images.append({"bufferView": bv_img, "mimeType": "image/png"})
                tex_idx = len(textures)
                textures.append({"source": img_idx})
                tex_cache[tex_key] = tex_idx

        col = p.get("color", [1.0, 1.0, 1.0, 1.0])
        mkey = (tex_idx, tuple(round(c, 3) for c in col))
        if mkey in mat_cache:
            mat_idx = mat_cache[mkey]
        else:
            pbr: dict = {"metallicFactor": 0.15, "roughnessFactor": 0.55}
            if tex_idx >= 0:
                pbr["baseColorTexture"] = {"index": tex_idx}
                pbr["baseColorFactor"] = [1.0, 1.0, 1.0, 1.0]
            else:
                pbr["baseColorFactor"] = col if sum(col[:3]) > 0.05 else [0.78, 0.82, 0.88, 1.0]
            mat_idx = len(materials)
            materials.append({"doubleSided": True, "pbrMetallicRoughness": pbr})
            mat_cache[mkey] = mat_idx

        gltf_prims.append({
            "attributes": {"POSITION": acc_pos, "NORMAL": acc_nrm, "TEXCOORD_0": acc_uv},
            "indices": acc_idx,
            "material": mat_idx,
        })

    if not gltf_prims:
        return

    while len(bin_buf) % 4 != 0:
        bin_buf.append(0)

    gltf: dict = {
        "asset": {"version": "2.0", "generator": "AetherGazerArchive"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0}],
        "meshes": [{"primitives": gltf_prims}],
        "materials": materials,
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    if images:
        gltf["images"] = images
        gltf["textures"] = textures

    json_bytes = json.dumps(gltf, separators=(",", ":")).encode("utf-8")
    while len(json_bytes) % 4 != 0:
        json_bytes += b" "

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    c0 = struct.pack("<II", len(json_bytes), 0x4E4F534A)
    c1 = struct.pack("<II", len(bin_buf), 0x004E4942)

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(header + c0 + json_bytes + c1 + bytes(bin_buf))


def export_weapon(slug: str, hid: str, by_lpath: dict[str, str], cab_map: dict[str, str]) -> tuple[str, int]:
    root_lp = f"comchar/weapon/{hid}ui_weapon.ys"
    if root_lp not in by_lpath:
        return "", 0

    extra_lps = [
        k for k in by_lpath
        if (k.startswith(f"comchar/assets/comchar/artresources/weapon/{hid}00/model/ui/")
            or k.startswith(f"comchar/assets/comchar/artresources/weapon/{hid}/"))
        and "vfx" not in k
    ]
    env, root_sf_ids = load_bundle_tree(root_lp, by_lpath, cab_map, extra_lps)

    cab_sfs: dict[str, object] = {}
    for bf in env.files.values():
        if hasattr(bf, "files"):
            for fname, sf in bf.files.items():
                cab_sfs[fname.lower()] = sf

    # Collect Transforms/GameObjects/Renderers ONLY from root_lp, while keeping textures across env
    root_transforms: dict[tuple[int, int], object] = {}
    root_gos: dict[tuple[int, int], object] = {}
    root_rens_by_go: dict[tuple[int, int], list[tuple[bool, object]]] = {}
    prefab_roots: list[tuple[int, int]] = []
    all_textures: list[object] = []

    for o in env.objects:
        tname = o.type.name
        af_id = id(o.assets_file)
        if af_id in root_sf_ids:
            if tname == "AssetBundle":
                ab = o.read()
                for k, v in (getattr(ab, "m_Container", []) or []):
                    if k.lower().endswith(".prefab"):
                        pid = getattr(v.asset, "path_id", 0)
                        if pid:
                            prefab_roots.append((af_id, pid))
            elif tname == "Transform":
                root_transforms[(af_id, o.path_id)] = o.read()
            elif tname == "GameObject":
                root_gos[(af_id, o.path_id)] = o.read()
            elif tname in ("MeshRenderer", "SkinnedMeshRenderer"):
                d = o.read()
                gpid = getattr(getattr(d, "m_GameObject", None), "path_id", 0)
                if gpid:
                    root_rens_by_go.setdefault((af_id, gpid), []).append((tname == "SkinnedMeshRenderer", d))
        if tname == "Texture2D":
            all_textures.append(o.read())

    # Fallback albedo texture if a material external ref doesn't resolve directly
    fallback_tex = None
    for t in all_textures:
        nm = (getattr(t, "m_Name", "") or "").lower()
        if not any(nm.endswith(sfx) for sfx in AUX_TEX_SUFFIXES) and min(t.image.size) >= 128:
            fallback_tex = t
            break

    # Walk ONLY the active .prefab subtree in root_lp so raw FBX objects and dependency bundles are excluded
    root_tr_pid = 0
    prefab_af_id = 0
    for af_id, go_pid in prefab_roots:
        go = root_gos.get((af_id, go_pid))
        if go is not None:
            for comp_ptr in getattr(go, "m_Components", []) or []:
                cpid = getattr(comp_ptr, "path_id", 0)
                if (af_id, cpid) in root_transforms:
                    prefab_af_id = af_id
                    root_tr_pid = cpid
                    break
        if root_tr_pid:
            break

    renderers: list[tuple[bool, object, int]] = []
    if root_tr_pid:
        visited_trs: set[int] = set()

        def walk_subtree(tr_pid: int) -> None:
            if not tr_pid or tr_pid in visited_trs:
                return
            visited_trs.add(tr_pid)
            tr = root_transforms.get((prefab_af_id, tr_pid))
            if tr is None:
                return
            gpid = getattr(getattr(tr, "m_GameObject", None), "path_id", 0)
            go = root_gos.get((prefab_af_id, gpid))
            if go is None or getattr(go, "m_IsActive", True) is False:
                return
            for is_sk, ren in root_rens_by_go.get((prefab_af_id, gpid), []):
                if getattr(ren, "m_Enabled", True) is not False:
                    renderers.append((is_sk, ren, tr_pid))
            for ch in getattr(tr, "m_Children", []) or []:
                walk_subtree(getattr(ch, "path_id", 0))

        walk_subtree(root_tr_pid)

    def compute_world_mat(af_id: int, tr_pid: int, depth: int = 0) -> list[float]:
        if depth > 24 or not tr_pid or tr_pid == root_tr_pid:
            return mat_identity()
        tr = root_transforms.get((af_id, tr_pid))
        if tr is None:
            return mat_identity()
        local = trs_matrix(tr.m_LocalPosition, tr.m_LocalRotation, tr.m_LocalScale)
        father = getattr(tr, "m_Father", None)
        fpid = getattr(father, "path_id", 0) if father else 0
        if fpid == 0 or fpid == root_tr_pid:
            return local
        return mat_mul(compute_world_mat(af_id, fpid, depth + 1), local)

    raw_prims: list[dict] = []
    png_memo: dict[tuple[int, int], bytes] = {}

    for is_skinned, ren, tr_pid in renderers:
        go = resolve_pptr(getattr(ren, "m_GameObject", None))
        go_name = (getattr(go, "m_Name", "") or "").lower() if go else ""

        # Locate mesh & transform
        mesh_obj = None
        if is_skinned:
            mesh_obj = resolve_pptr(getattr(ren, "m_Mesh", None))
        elif go is not None:
            for comp_ptr in getattr(go, "m_Components", []) or []:
                comp = resolve_pptr(comp_ptr)
                if comp is not None and type(comp).__name__ == "MeshFilter":
                    mesh_obj = resolve_pptr(getattr(comp, "m_Mesh", None))
                    break

        if mesh_obj is None:
            continue

        wmat = compute_world_mat(prefab_af_id, tr_pid)
        nmat = mat3_inv_transpose(wmat)

        try:
            mh = MeshHandler(mesh_obj)
            mh.process()
            sub_tris = mh.get_triangles()
        except Exception:
            continue

        verts = mh.m_Vertices or []
        norms = mh.m_Normals or [(0.0, 1.0, 0.0)] * len(verts)
        uv0 = mh.m_UV0 or [(0.0, 0.0)] * len(verts)
        if not verts or not sub_tris:
            continue

        t_pos = [transform_point(wmat, v) for v in verts]
        t_nrm = [transform_normal(nmat, norms[i] if i < len(norms) else (0.0, 1.0, 0.0)) for i in range(len(verts))]

        # Convert Unity LH -> glTF RH (flip X) & flip V
        gl_pos = [(-p[0], p[1], p[2]) for p in t_pos]
        gl_nrm = [(-n[0], n[1], n[2]) for n in t_nrm]
        gl_uv = [(uv0[i][0], 1.0 - uv0[i][1]) if i < len(uv0) else (0.0, 0.0) for i in range(len(verts))]

        ren_mats = list(getattr(ren, "m_Materials", []) or [])
        for s_idx, tris in enumerate(sub_tris):
            if not tris:
                continue
            mat_ptr = ren_mats[s_idx] if s_idx < len(ren_mats) else (ren_mats[0] if ren_mats else None)
            tex_obj = fallback_tex
            col = [0.85, 0.87, 0.92, 1.0]
            mat_name = ""
            if mat_ptr is not None and getattr(mat_ptr, "path_id", 0) != 0:
                tex_obj, col, mat_name = resolve_material_texture(mat_ptr, cab_sfs, fallback_tex)
            is_fx = any(s in go_name or s in mat_name for s in SKIP_SUBSTRS)

            png_bytes = None
            tex_key = None
            if tex_obj is not None:
                reader = getattr(tex_obj, "object_reader", None)
                tk = (id(getattr(reader, "assets_file", tex_obj)), getattr(reader, "path_id", id(tex_obj)))
                if tk not in png_memo:
                    png_memo[tk] = texture_to_png_bytes(tex_obj.image)
                png_bytes = png_memo[tk]
                tex_key = (str(tk[0]), tk[1])

            flat_idx: list[int] = []
            for tri in tris:
                # Reverse winding order after X flip
                flat_idx.extend((int(tri[0]), int(tri[2]), int(tri[1])))

            raw_prims.append({
                "is_fx": is_fx,
                "positions": gl_pos,
                "normals": gl_nrm,
                "uvs": gl_uv,
                "indices": flat_idx,
                "png_bytes": png_bytes,
                "tex_key": tex_key,
                "color": col,
            })

    non_fx = [p for p in raw_prims if not p["is_fx"]]
    chosen = non_fx if non_fx else raw_prims
    if not chosen:
        return "", 0

    # Center bounding box & normalize max extent to 2.0
    all_pts = [pt for p in chosen for pt in p["positions"]]
    min_x = min(pt[0] for pt in all_pts); max_x = max(pt[0] for pt in all_pts)
    min_y = min(pt[1] for pt in all_pts); max_y = max(pt[1] for pt in all_pts)
    min_z = min(pt[2] for pt in all_pts); max_z = max(pt[2] for pt in all_pts)
    cx, cy, cz = (min_x + max_x) * 0.5, (min_y + max_y) * 0.5, (min_z + max_z) * 0.5
    extent = max(max_x - min_x, max_y - min_y, max_z - min_z, 1e-4)
    scale = 2.0 / extent

    norm_prims = []
    seen_pos_objs: dict[int, list[tuple[float, float, float]]] = {}
    for p in chosen:
        pid = id(p["positions"])
        if pid not in seen_pos_objs:
            seen_pos_objs[pid] = [((pt[0] - cx) * scale, (pt[1] - cy) * scale, (pt[2] - cz) * scale) for pt in p["positions"]]
        np = dict(p)
        np["positions"] = seen_pos_objs[pid]
        norm_prims.append(np)

    out_path = OUT_DIR / f"{slug}.glb"
    build_glb(norm_prims, out_path)
    return f"images/weapons-3d/{slug}.glb", out_path.stat().st_size if out_path.is_file() else 0


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ah = json.loads((WIN_DIR / "AssetHash_Info.bytes").read_text(encoding="utf-8"))
    by_lpath = {line.split("|")[0].lower(): line.split("|")[1] for line in ah["assetHashList"] if "|" in line}
    cab_map = build_cab_index(by_lpath)

    mods = json.loads((DATA_DIR / "modifiers.json").read_text(encoding="utf-8"))
    funcs = json.loads((DATA_DIR / "functors.json").read_text(encoding="utf-8"))

    wm_by_slug: dict[str, str] = {}
    ok_cnt = 0
    total_bytes = 0
    failed = []

    for m in mods:
        slug = m["slug"]
        hid = next((str(e["value"]).strip() for e in m.get("archive", []) if e.get("label") == "ID"), "")
        rel, sz = export_weapon(slug, hid, by_lpath, cab_map)
        m["weaponModel"] = rel
        if rel:
            wm_by_slug[slug] = rel
            ok_cnt += 1
            total_bytes += sz
        else:
            failed.append((slug, m["name"], hid))

    for f in funcs:
        f["weaponModel"] = wm_by_slug.get(f.get("modifierSlug", ""), "")

    (DATA_DIR / "modifiers.json").write_text(json.dumps(mods, ensure_ascii=False, indent=2), encoding="utf-8")
    (DATA_DIR / "functors.json").write_text(json.dumps(funcs, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Exported 3D weapon GLBs: {ok_cnt}/{len(mods)}, total={total_bytes / (1024 * 1024):.2f} MB")
    if failed:
        print(f"Missing 3D meshes ({len(failed)}):", failed)


if __name__ == "__main__":
    main()
