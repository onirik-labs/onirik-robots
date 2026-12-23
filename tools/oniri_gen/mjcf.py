"""Write a model as MJCF: the robot alone, with no floor, light or scene."""
import xml.etree.ElementTree as ET

from .model import number, numbers


def motor(joint):
    return f"{joint.name.removesuffix('_joint')}_motor"


def write(model):
    root = ET.Element("mujoco", model=model.config)
    root.append(ET.Comment(f" Made from hardware/robot.yaml, revision {model.revision}. Do not edit; run make generate. "))
    # eulerseq XYZ turns about the fixed axes, as URDF does
    ET.SubElement(root, "compiler", angle="degree", eulerseq="XYZ")
    ET.SubElement(root, "option", timestep=number(model.timestep), integrator="implicitfast", cone="elliptic", impratio="5")
    # In a class of their own: defaults without one would also apply to the floor of a scene that loads this file
    default = ET.SubElement(ET.SubElement(root, "default"), "default", {"class": "robot"})
    ET.SubElement(default, "geom", contype="1", conaffinity="0")  # touches the scene, not itself
    for name, geom in (
        ("seen", {"contype": "0"}),  # a wheel as it looks
        ("tread", {"type": "ellipsoid", "mass": "0", "group": "3"}),  # and as it rolls: one contact point
        ("mass", {"contype": "0", "group": "3", "rgba": "0 0 0 0"}),  # rays and viewers skip it
    ):
        ET.SubElement(ET.SubElement(default, "default", {"class": name}), "geom", geom)

    bodies = {None: ET.SubElement(root, "worldbody")}
    for link in model.links:
        body = bodies[link.id] = ET.SubElement(bodies[link.parent], "body", name=link.id, pos=numbers(link.pos))
        if link.joint:
            joint = link.joint
            ET.SubElement(body, "joint", name=joint.name, type="hinge", axis=numbers(joint.axis), damping=number(joint.damping),
                          frictionloss=number(joint.friction_loss))  # fmt: skip
        else:
            body.set("childclass", "robot")
            ET.SubElement(body, "freejoint")
        for shape in link.shapes:
            style = "mass" if not shape.solid else "seen" if link.contact else None
            half = [v / 2 for v in shape.size] if shape.kind == "box" else (shape.size[0], shape.size[1] / 2)
            geom = {"name": shape.id, "type": shape.kind, "size": numbers(half), "pos": numbers(shape.pos)}
            if any(shape.rpy):
                geom["euler"] = numbers(shape.rpy)
            ET.SubElement(body, "geom", ({"class": style} if style else {}) | geom | {"mass": number(shape.mass)})
            if link.contact:
                tread = geom | {"name": f"{shape.id}_tread", "size": numbers((half[0], half[0], half[1])), "friction": numbers(link.contact)}
                del tread["type"]
                ET.SubElement(body, "geom", {"class": "tread"} | tread)
        for frame in model.frames:
            if frame.link == link.id:
                turn = {"euler": numbers(frame.rpy)} if any(frame.rpy) else {}
                ET.SubElement(body, "site", {"name": frame.id, "pos": numbers(frame.pos)} | turn)

    actuators = ET.SubElement(root, "actuator")
    limit = model.torque_limit
    for joint in model.joints:
        if joint.driven:
            ET.SubElement(actuators, "velocity", name=motor(joint), joint=joint.name, kv=number(model.speed_gain), forcerange=numbers((-limit, limit)))
    ET.indent(root)
    return ET.tostring(root, encoding="unicode") + "\n"
