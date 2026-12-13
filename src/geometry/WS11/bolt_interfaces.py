"""Prismatic working sections. Coordinates supplied in the caller's frame."""
import cadquery as cq

def cylinder(x, y, bottom, height, diameter):
    return cq.Solid.makeCylinder(diameter / 2, height, cq.Vector(x, y, bottom))

def block(x0, y0, z0, length, width, height):
    return cq.Solid.makeBox(length, width, height, cq.Vector(x0, y0, z0))

def bore(part, x, y, bottom, thickness, diameter):
    return part.cut(cylinder(x,y,bottom,thickness,diameter))
