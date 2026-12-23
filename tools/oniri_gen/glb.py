"""Write the tessellated CAD tree as a binary glTF file, and read it back.

glTF is in metres with y up; the robot has z up. The root node, "robot", holds a rotation of -90 degrees about x. Everything
below it keeps the axes of the robot (x forward, y left, z up), so a viewer moves a part along robot axes by changing its
node's position. Seen from outside the root: forward is +x, left is -z, up is +y.

Nodes: robot / <system> / <part id>. A part is one node with one mesh. There is one material per system."""
import json
import math
import struct
from typing import NamedTuple

import numpy as np

ROOT_ROTATION = [-math.sqrt(0.5), 0.0, 0.0, math.sqrt(0.5)]
FLOAT, UINT32 = 5126, 5125
VERTICES, INDICES = 34962, 34963


class Mesh(NamedTuple):
    """One part as a file shows it."""

    points: np.ndarray  # three corners per triangle, n x 3
    colour: str  # "#rrggbb"
    alpha: float


def write(file, instances, tree):
    """instances and tree are what ocp-tessellate returns: meshes in millimetres, and the nested parts that use them."""
    blob, views, accessors, meshes, materials, nodes = bytearray(), [], [], [], [], []

    def accessor(array, kind, component, target):
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": array.nbytes, "target": target})
        blob.extend(array.tobytes())
        entry = {"bufferView": len(views) - 1, "componentType": component, "count": len(array), "type": kind}
        if target == VERTICES:
            entry |= {"min": array.min(0).tolist(), "max": array.max(0).tolist()}
        accessors.append(entry)
        return len(accessors) - 1

    buffers = []
    for mesh in instances:
        position = (np.asarray(mesh["vertices"], "<f8").reshape(-1, 3) / 1000).astype("<f4")
        normal = np.asarray(mesh["normals"], "<f4").reshape(-1, 3)
        buffers.append((
            {"POSITION": accessor(position, "VEC3", FLOAT, VERTICES), "NORMAL": accessor(normal, "VEC3", FLOAT, VERTICES)},
            accessor(np.asarray(mesh["triangles"], "<u4"), "SCALAR", UINT32, INDICES),
        ))  # fmt: skip

    def node(item):
        index = len(nodes)
        entry = {"name": item["name"]}
        nodes.append(entry)
        position, rotation = item["loc"]
        if any(position):
            entry["translation"] = [v / 1000 for v in position]
        if any(rotation[:3]):
            entry["rotation"] = list(rotation)
        if item.get("parts") is not None:
            entry["children"] = [node(child) for child in item["parts"]]
        else:
            attributes, indices = buffers[item["shape"]["ref"]]
            mesh = {"primitives": [{"attributes": attributes, "indices": indices, "material": _index(materials, _material(item))}]}
            entry["mesh"] = _index(meshes, mesh)
        return index

    root = node(tree)
    nodes[root]["rotation"] = ROOT_ROTATION
    gltf = {
        "asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [root]}], "nodes": nodes, "meshes": meshes, "materials": materials,
        "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}],
    }  # fmt: skip
    text = json.dumps(gltf, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(file, "wb") as out:
        out.write(struct.pack("<III", 0x46546C67, 2, 28 + len(text) + len(blob)))
        out.write(struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(blob), 0x004E4942) + blob)


def _index(items, item):
    """Place of the item in the list, which grows if it is new."""
    if item not in items:
        items.append(item)
    return items.index(item)


def _material(item):
    rgb = [int(item["color"][i : i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]  # glTF wants linear light
    surface = {"baseColorFactor": [*(round(c, 5) for c in linear), item["alpha"]], "metallicFactor": 0, "roughnessFactor": 0.8}
    return {"pbrMetallicRoughness": surface} | ({"alphaMode": "BLEND"} if item["alpha"] < 1 else {})


def _hex(linear):
    rgb = (c * 12.92 if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in linear)
    return "#" + "".join(f"{round(c * 255):02x}" for c in rgb)


def read(file):
    """{path: Mesh} of every part, as a viewer sees them: metres, y up."""
    data = file.read_bytes()
    length = struct.unpack_from("<I", data, 12)[0]
    gltf, blob = json.loads(data[20 : 20 + length]), data[28 + length :]
    found = {}

    def array(index, kind, width):
        accessor = gltf["accessors"][index]
        return np.frombuffer(blob, kind, accessor["count"] * width, gltf["bufferViews"][accessor["bufferView"]]["byteOffset"])

    def walk(index, path, matrix):
        node = gltf["nodes"][index]
        path, matrix = f"{path}/{node['name']}", matrix @ placement(node.get("translation", (0, 0, 0)), node.get("rotation", (0, 0, 0, 1)))
        for child in node.get("children", ()):
            walk(child, path, matrix)
        if "mesh" in node:
            primitive = gltf["meshes"][node["mesh"]]["primitives"][0]
            points = array(primitive["attributes"]["POSITION"], "<f4", 3).reshape(-1, 3)[array(primitive["indices"], "<u4", 1)]
            *linear, alpha = gltf["materials"][primitive["material"]]["pbrMetallicRoughness"]["baseColorFactor"]
            if path in found:
                raise ValueError(f"two nodes are called {path}")
            found[path] = Mesh(move(matrix, points), _hex(linear), alpha)

    for root in gltf["scenes"][gltf["scene"]]["nodes"]:
        walk(root, "", np.eye(4))
    return found


def placement(position, quaternion):
    """4 x 4 matrix of a position and an x, y, z, w quaternion."""
    x, y, z, w = quaternion
    matrix = np.eye(4)
    matrix[:3, 3] = position
    matrix[:3, :3] = [
        [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
        [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
        [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
    ]
    return matrix


def move(matrix, points):
    return points @ matrix[:3, :3].T + matrix[:3, 3]
