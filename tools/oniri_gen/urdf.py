"""Write a model as URDF. Each sensor frame is a link of its own, fixed to the base.

The joints have no limits: URDF asks for a top speed there, and robot.yaml does not have one."""
import math
import xml.etree.ElementTree as ET

from .model import inertial, number, numbers

# ROS names (REP-105 base_link, the usual laser), for the URDF only: the MJCF and the simulation keep the registry ids.
ROS_NAMES = {"base": "base_link", "lidar": "laser"}


def ros(name):
    return ROS_NAMES.get(name, name)


def write(model):
    root = ET.Element("robot", name=model.config)
    root.append(ET.Comment(f" Made from hardware/robot.yaml, revision {model.revision}. Do not edit; run make generate. "))
    for link in model.links:
        element = ET.SubElement(root, "link", name=ros(link.id))
        mass, centre, inertia = inertial(link)
        block = ET.SubElement(element, "inertial")
        _origin(block, centre)
        ET.SubElement(block, "mass", value=number(mass))
        ET.SubElement(block, "inertia", {key: number(v) for key, v in zip(("ixx", "iyy", "izz", "ixy", "ixz", "iyz"), inertia)})
        for use in ("visual", "collision"):
            for shape in link.shapes:
                if shape.solid:
                    block = ET.SubElement(element, use, name=shape.id)
                    _origin(block, shape.pos, shape.rpy)
                    size = {"size": numbers(shape.size)} if shape.kind == "box" else dict(zip(("radius", "length"), map(number, shape.size)))
                    ET.SubElement(ET.SubElement(block, "geometry"), shape.kind, size)
    for frame in model.frames:
        ET.SubElement(root, "link", name=ros(frame.id))

    for link in model.links:
        if link.joint:
            joint = _joint(root, link.joint.name, "continuous", link.parent, link.id, link.pos)
            ET.SubElement(joint, "axis", xyz=numbers(link.joint.axis))
            ET.SubElement(joint, "dynamics", damping=number(link.joint.damping), friction=number(link.joint.friction_loss))
    for frame in model.frames:
        _joint(root, f"{frame.id}_mount", "fixed", frame.link, frame.id, frame.pos, frame.rpy)
    ET.indent(root)
    return ET.tostring(root, encoding="unicode") + "\n"


def _joint(root, name, kind, parent, child, pos, rpy=(0, 0, 0)):
    joint = ET.SubElement(root, "joint", name=name, type=kind)
    ET.SubElement(joint, "parent", link=ros(parent))
    ET.SubElement(joint, "child", link=ros(child))
    _origin(joint, pos, rpy)
    return joint


def _origin(element, pos, rpy=(0, 0, 0)):
    ET.SubElement(element, "origin", xyz=numbers(pos), rpy=numbers(map(math.radians, rpy)))
