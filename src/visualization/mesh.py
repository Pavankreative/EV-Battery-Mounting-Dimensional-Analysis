"""Convert the local AP242 components to display meshes in G, in millimetres."""
import json
from hashlib import sha256
from pathlib import Path

import cadquery as cq
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "src/visualization"
VIEW = ROOT / "visualizations/interactive/assembly.html"


def tessellate(path, xyz):
    shape = cq.importers.importStep(str(path)).val().translate(tuple(xyz))
    if not shape.isValid() or len(shape.Solids()) != 1:
        raise ValueError(path)
    points, triangles = shape.tessellate(0.015, 0.09)
    coords = np.array([p.toTuple() for p in points])
    # Merge coincident vertices across trimmed face boundaries for crease detection.
    vertices, mapping = np.unique(coords.round(6), axis=0, return_inverse=True)
    faces = mapping.ravel()[triangles]
    a, b, c = vertices[faces].transpose(1, 0, 2)
    normals = np.cross(b - a, c - a)
    normals /= np.linalg.norm(normals, axis=1)[:, None]
    lines, seen = [], {}
    for face, normal in zip(faces, normals):
        for i, j in zip(face, np.roll(face, 1)):
            edge = tuple(sorted([int(i), int(j)]))
            other = seen.setdefault(edge, normal)
            if normal @ other < 0.95:
                lines.extend(edge)
    return dict(xyz=vertices.ravel().tolist(), indices=faces.ravel().tolist(),
                edges=lines, source=sha256(path.read_bytes()).hexdigest(),
                volume=round(shape.Volume(), 7))


def build():
    meshes = {}
    for option in ("E", "Round"):
        directory = ROOT / "cad/assemblies" / option
        config = json.loads((directory / "configuration.json").read_text())
        if config["length_unit"] != "mm" or config["frame"] != "G":
            raise ValueError("Coordinates must use G and millimetres")
        for path in sorted((ROOT / "cad/components" / option).glob("*.step")):
            key = path.stem if option == "E" else "Round"
            meshes[key] = tessellate(path, config["positions"][path.stem])
        assembly = cq.importers.importStep(str(directory / config["assembly"])).solids().vals()
        if len(assembly) != 10:
            raise ValueError("Component count")
        for part in assembly:
            bb = part.BoundingBox()
            box = [bb.xmin, bb.ymin, bb.zmin, bb.xmax, bb.ymax, bb.zmax]
            ids = set(meshes) - ({"Round"} if option == "E" else {"T-TR"})
            for key in ids:
                cloud = np.reshape(meshes[key]["xyz"], (-1, 3))
                bounds = np.r_[cloud.min(0), cloud.max(0)]
                if (abs(meshes[key]["volume"] - part.Volume()) < 1e-5
                        and np.allclose(box, bounds, rtol=0, atol=0.005)):
                    break
            else:
                raise ValueError((option, box))
        print(option, "10 solid bounds and volumes matched")
    if abs(meshes["Round"]["volume"] - meshes["T-TR"]["volume"] - 38.88) > 1e-5:
        raise ValueError("Unexpected opening volume")
    html = (SOURCE / "viewer.template").read_text(encoding="utf-8")
    for name in ("renderer", "controls"):
        html = html.replace("{{" + name + "}}", (SOURCE / (name + ".js")).read_text(encoding="utf-8"))
    html = html.replace("{{mesh}}", json.dumps(meshes, separators=(",", ":"), allow_nan=False))
    VIEW.parent.mkdir(parents=True, exist_ok=True)
    VIEW.write_text(html, encoding="utf-8", newline="\n")
    print("Wrote", VIEW.name)


if __name__ == "__main__":
    build()
