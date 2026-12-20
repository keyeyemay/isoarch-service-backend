"""Generate the demo 3D models (binary glTF 2.0, .glb) without external libraries.

    python -m scripts.generate_models

Writes:
  static/models/default_signature.glb  — stylized femur, the default model of every service;
  docs/demo_models/amphora.glb         — amphora to show uploading a model on the «Добавление» page.

Both models are deliberately asymmetric, so a change of the rotation angles is visible.
"""
import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Mesh:
    def __init__(self):
        self.positions: list[tuple[float, float, float]] = []
        self.indices: list[int] = []

    def add(self, positions, indices):
        offset = len(self.positions)
        self.positions.extend(positions)
        self.indices.extend(offset + i for i in indices)

    def normals(self):
        acc = [[0.0, 0.0, 0.0] for _ in self.positions]
        for a, b, c in zip(*[iter(self.indices)] * 3):
            pa, pb, pc = self.positions[a], self.positions[b], self.positions[c]
            u = [pb[i] - pa[i] for i in range(3)]
            v = [pc[i] - pa[i] for i in range(3)]
            n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            for k in (a, b, c):
                for i in range(3):
                    acc[k][i] += n[i]
        result = []
        for n in acc:
            length = math.sqrt(sum(x * x for x in n)) or 1.0
            result.append(tuple(x / length for x in n))
        return result


def grid_indices(rows: int, cols: int):
    """Quads of a (rows+1) x (cols+1) vertex grid, columns wrap around."""
    indices = []
    stride = cols + 1
    for r in range(rows):
        for c in range(cols):
            a, b = r * stride + c, r * stride + c + 1
            d, e = (r + 1) * stride + c, (r + 1) * stride + c + 1
            indices += [a, d, b, b, d, e]
    return indices


def lathe(profile, segments=48, center=(0.0, 0.0, 0.0)):
    """Surface of revolution around Y; profile is a list of (radius, y) from bottom to top."""
    positions = []
    for radius, y in profile:
        for s in range(segments + 1):
            angle = 2 * math.pi * s / segments
            positions.append((center[0] + radius * math.cos(angle), center[1] + y,
                              center[2] - radius * math.sin(angle)))
    return positions, grid_indices(len(profile) - 1, segments)


def sphere(center, radius, scale=(1.0, 1.0, 1.0), rings=20, segments=32):
    profile = [(math.sin(math.pi * r / rings), -math.cos(math.pi * r / rings)) for r in range(rings + 1)]
    positions, indices = lathe(profile, segments)
    return [(center[0] + x * radius * scale[0], center[1] + y * radius * scale[1], center[2] + z * radius * scale[2])
            for x, y, z in positions], indices


def tube(points, radius, segments=16):
    """Tube along a polyline (used for the amphora handles)."""
    positions = []
    for i, p in enumerate(points):
        q = points[min(i + 1, len(points) - 1)]
        o = points[max(i - 1, 0)]
        t = [q[k] - o[k] for k in range(3)]
        length = math.sqrt(sum(x * x for x in t)) or 1.0
        t = [x / length for x in t]
        # Handles lie in the XY plane, so Z is always perpendicular to the tangent.
        n = [0.0, 0.0, 1.0]
        b = [t[1] * n[2] - t[2] * n[1], t[2] * n[0] - t[0] * n[2], t[0] * n[1] - t[1] * n[0]]
        for s in range(segments + 1):
            a = 2 * math.pi * s / segments
            positions.append(tuple(p[k] + radius * (math.cos(a) * n[k] + math.sin(a) * b[k]) for k in range(3)))
    return positions, grid_indices(len(points) - 1, segments)


def femur() -> Mesh:
    mesh = Mesh()
    shaft = [(0.0, -0.80), (0.13, -0.80), (0.12, -0.6), (0.095, -0.3), (0.085, 0.0),
             (0.09, 0.3), (0.11, 0.6), (0.13, 0.76), (0.0, 0.76)]
    mesh.add(*lathe(shaft))
    # Proximal end: femoral head on a slanted neck and the greater trochanter.
    mesh.add(*sphere((0.0, 0.78, 0.0), 0.15))
    neck = [(-0.27 * i / 12, 0.74 + 0.21 * i / 12, 0.0) for i in range(13)]
    mesh.add(*tube(neck, 0.095, segments=24))
    mesh.add(*sphere((-0.27, 0.95, 0.0), 0.17))
    mesh.add(*sphere((0.13, 0.86, 0.0), 0.12, scale=(1.0, 1.4, 1.0)))
    # Distal end: two condyles turned slightly backwards.
    mesh.add(*sphere((0.0, -0.80, 0.0), 0.16))
    mesh.add(*sphere((-0.12, -0.92, 0.05), 0.15, scale=(1.0, 0.9, 1.25)))
    mesh.add(*sphere((0.12, -0.90, 0.05), 0.14, scale=(1.0, 0.9, 1.2)))
    return mesh


def amphora() -> Mesh:
    mesh = Mesh()
    body = [(0.0, -1.0), (0.05, -1.0), (0.07, -0.92), (0.12, -0.80), (0.28, -0.55), (0.42, -0.25),
            (0.46, 0.0), (0.42, 0.25), (0.30, 0.45), (0.16, 0.58), (0.13, 0.70), (0.13, 0.86),
            (0.17, 0.92), (0.17, 0.97), (0.12, 0.97), (0.10, 0.90), (0.0, 0.88)]
    mesh.add(*lathe(body))
    # Two handles of different height, so the amphora is not mirror-symmetric.
    for side, top in ((1, 0.86), (-1, 0.80)):
        arc = []
        for i in range(25):
            t = i / 24
            arc.append((side * (0.13 + 0.26 * math.sin(math.pi * t) + 0.12 * t),
                        top - 0.40 * t + 0.10 * math.sin(math.pi * t), 0.0))
        mesh.add(*tube(arc, 0.035))
    return mesh


def write_glb(mesh: Mesh, color, path: Path, name: str):
    normals = mesh.normals()
    pos_bytes = b"".join(struct.pack("<3f", *p) for p in mesh.positions)
    nrm_bytes = b"".join(struct.pack("<3f", *n) for n in normals)
    idx_bytes = b"".join(struct.pack("<I", i) for i in mesh.indices)
    binary = pos_bytes + nrm_bytes + idx_bytes
    mins = [min(p[i] for p in mesh.positions) for i in range(3)]
    maxs = [max(p[i] for p in mesh.positions) for i in range(3)]
    gltf = {
        "asset": {"version": "2.0", "generator": "IsoArch scripts/generate_models.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": name}],
        "meshes": [{"name": name, "primitives": [{"attributes": {"POSITION": 0, "NORMAL": 1}, "indices": 2,
                                                  "material": 0}]}],
        "materials": [{"name": name, "pbrMetallicRoughness": {"baseColorFactor": [*color, 1.0],
                                                              "metallicFactor": 0.0, "roughnessFactor": 0.85}}],
        "buffers": [{"byteLength": len(binary)}],
        "bufferViews": [
            {"buffer": 0, "byteOffset": 0, "byteLength": len(pos_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos_bytes), "byteLength": len(nrm_bytes), "target": 34962},
            {"buffer": 0, "byteOffset": len(pos_bytes) + len(nrm_bytes), "byteLength": len(idx_bytes),
             "target": 34963},
        ],
        "accessors": [
            {"bufferView": 0, "componentType": 5126, "count": len(mesh.positions), "type": "VEC3",
             "min": mins, "max": maxs},
            {"bufferView": 1, "componentType": 5126, "count": len(normals), "type": "VEC3"},
            {"bufferView": 2, "componentType": 5125, "count": len(mesh.indices), "type": "SCALAR"},
        ],
    }
    json_chunk = json.dumps(gltf, separators=(",", ":")).encode()
    json_chunk += b" " * (-len(json_chunk) % 4)
    binary += b"\0" * (-len(binary) % 4)
    total = 12 + 8 + len(json_chunk) + 8 + len(binary)
    data = (struct.pack("<4sII", b"glTF", 2, total)
            + struct.pack("<I4s", len(json_chunk), b"JSON") + json_chunk
            + struct.pack("<I4s", len(binary), b"BIN\0") + binary)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    print(f"{path.relative_to(ROOT)}: {len(data) // 1024} КиБ, {len(mesh.indices) // 3} треугольников")


def main():
    write_glb(femur(), (0.91, 0.86, 0.74), ROOT / "static" / "models" / "default_signature.glb", "femur")
    write_glb(amphora(), (0.74, 0.40, 0.22), ROOT / "docs" / "demo_models" / "amphora.glb", "amphora")


if __name__ == "__main__":
    main()
