"""Objects built from Manim shapes. ``NarratedScene.picture`` prefers them to the ready-made artwork.

Each drawing is a ``VGroup`` whose ``parts`` name the pieces a scene can move, such as a car's
``wheels`` or a pendulum's ``swing``. Vehicles face right. ``pictures/index.json`` lists the parts.
"""

from __future__ import annotations

import numpy as np
from manim import (
    PI,
    TAU,
    UP,
    Annulus,
    Arc,
    ArcBetweenPoints,
    Circle,
    Ellipse,
    Polygon,
    Rectangle,
    RoundedRectangle,
    Triangle,
    UpdateFromAlphaFunc,
    VGroup,
)

RED, BLUE, SKY, GREEN, LEAF = "#E5484D", "#2F80ED", "#8FD3FF", "#2EB67D", "#4CB944"
AMBER, SAND, BROWN, SKIN = "#F5B83D", "#F2C48D", "#9A6240", "#F4B58A"
DARK, STEEL, LIGHT = "#5B6675", "#A9B4C2", "#EEF2F6"


def _style(shape, fill, stroke=LIGHT, line=2.0):
    return shape.set_fill(fill, 1).set_stroke(stroke, line)


def _box(width, height, fill, at=(0, 0), radius=0.0, **kw):
    if radius:
        shape = RoundedRectangle(corner_radius=radius, width=width, height=height)
    else:
        shape = Rectangle(width=width, height=height)
    return _style(shape, fill, **kw).move_to([*at, 0])


def _poly(points, fill, round_by=0.0, **kw):
    shape = _style(Polygon(*[[x, y, 0] for x, y in points]), fill, **kw)
    return shape.round_corners(round_by) if round_by else shape


def _disc(radius, fill, at=(0, 0), **kw):
    return _style(Circle(radius=radius), fill, **kw).move_to([*at, 0])


def _oval(width, height, fill, at=(0, 0), **kw):
    return _style(Ellipse(width=width, height=height), fill, **kw).move_to([*at, 0])


def _rod(a, b, color=STEEL, width=5.0):
    """A bar of ``width`` hundredths of a unit. It is filled, because strokes keep their width when scaled."""
    a, b, thick = np.array([*a, 0.0]), np.array([*b, 0.0]), width / 100
    length = float(np.linalg.norm(b - a))
    bar = RoundedRectangle(corner_radius=0.49 * thick, width=length + thick, height=thick)
    angle = float(np.arctan2(b[1] - a[1], b[0] - a[0]))
    return _style(bar, color, stroke=color, line=0).rotate(angle).move_to((a + b) / 2)


def _spokes(at, length, count, color, width):
    angles = np.linspace(0, TAU, count, endpoint=False)
    return [_rod(at, (at[0] + length * np.cos(a), at[1] + length * np.sin(a)), color, width) for a in angles]


def _wheel(radius, at):
    """The first piece is the tyre, whose centre and width define the rolling motion."""
    return VGroup(
        _disc(radius, DARK, at),
        _disc(0.62 * radius, LIGHT, at, line=0),
        *_spokes(at, 0.55 * radius, 5, DARK, 3),
        _disc(0.14 * radius, DARK, at),
    )


def _made(*pieces, **parts):
    group = VGroup(*pieces)
    group.parts = parts
    return group


def car():
    wheels = VGroup(_wheel(0.36, (-0.95, -0.5)), _wheel(0.36, (0.95, -0.5)))
    body = _poly([(-1.75, -0.5), (-1.75, 0.15), (-1.2, 0.25), (1.0, 0.25), (1.75, 0.05), (1.75, -0.5)], RED, 0.1)
    cabin = _poly([(-1.2, 0.25), (-0.8, 0.9), (0.45, 0.9), (1.0, 0.25)], RED, 0.08)
    windows = VGroup(
        _poly([(-0.98, 0.3), (-0.7, 0.78), (-0.2, 0.78), (-0.2, 0.3)], SKY),
        _poly([(-0.05, 0.3), (-0.05, 0.78), (0.38, 0.78), (0.78, 0.3)], SKY),
    )
    lamps = VGroup(_box(0.16, 0.16, AMBER, (1.65, -0.08), line=1), _box(0.12, 0.18, LIGHT, (-1.68, -0.02), line=1))
    return _made(cabin, body, windows, lamps, wheels, body=body, wheels=wheels)


def truck():
    wheels = VGroup(*[_wheel(0.33, (x, -0.72)) for x in (-1.35, -0.6, 1.2)])
    cargo = _box(2.4, 1.5, AMBER, (-0.75, 0.2), 0.08)
    cab = _poly([(0.55, -0.6), (0.55, 0.65), (1.2, 0.65), (1.75, 0.0), (1.75, -0.6)], BLUE, 0.08)
    window = _poly([(0.75, 0.05), (0.75, 0.48), (1.13, 0.48), (1.5, 0.05)], SKY)
    return _made(_box(3.6, 0.18, DARK, (-0.1, -0.6)), cargo, cab, window, wheels, cargo=cargo, wheels=wheels)


def bicycle():
    back, front, pedal, seat, bar = (-0.95, -0.4), (0.95, -0.4), (-0.1, -0.4), (-0.4, 0.45), (0.65, 0.5)
    wheels = VGroup()
    for hub in (back, front):
        rim = Circle(radius=0.55, color=LIGHT, stroke_width=5).move_to([*hub, 0])
        wheels.add(VGroup(rim, *_spokes(hub, 0.55, 8, STEEL, 1.5)))
    tubes = ((back, pedal), (back, seat), (pedal, seat), (seat, bar), (pedal, bar), (bar, front))
    frame = VGroup(*[_rod(a, b, RED, 6) for a, b in tubes])
    saddle = _box(0.5, 0.1, LIGHT, (-0.42, 0.52), 0.04)
    handlebar = VGroup(_rod(bar, (0.55, 0.75)), _rod((0.55, 0.75), (0.85, 0.8)))
    return _made(wheels, frame, saddle, handlebar, _disc(0.12, AMBER, pedal), wheels=wheels, frame=frame)


def airplane():
    outline = [(-1.9, 0.12), (-1.6, 0.28), (1.2, 0.28), (1.65, 0.16), (1.95, -0.05), (1.6, -0.25), (-1.0, -0.25)]
    body = _poly(outline, LIGHT, 0.1, stroke=STEEL)
    tail = _poly([(-1.85, 0.2), (-2.05, 0.95), (-1.65, 0.95), (-1.05, 0.26)], BLUE)
    wing = _poly([(0.35, -0.02), (-0.55, -0.95), (-0.95, -0.95), (-0.45, -0.02)], BLUE)
    far = _poly([(0.3, 0.26), (-0.2, 0.75), (-0.5, 0.75), (-0.3, 0.26)], BLUE)
    windows = VGroup(*[_disc(0.06, BLUE, (x, 0.12), line=0) for x in np.linspace(-1.0, 1.0, 9)])
    cockpit = _poly([(1.25, 0.06), (1.25, 0.21), (1.5, 0.16), (1.66, 0.06)], BLUE, line=0)
    return _made(far, tail, body, windows, cockpit, wing, body=body, wings=VGroup(far, wing), tail=tail)


def rocket():
    flame = VGroup(
        _poly([(-0.28, -1.0), (0, -1.9), (0.28, -1.0)], AMBER, line=0),
        _poly([(-0.14, -1.0), (0, -1.5), (0.14, -1.0)], RED, line=0),
    )
    body = _poly([(-0.4, -1.0), (-0.42, 0.5), (0, 1.5), (0.42, 0.5), (0.4, -1.0)], LIGHT, 0.12, stroke=STEEL)
    nose = _poly([(-0.32, 0.74), (0, 1.48), (0.32, 0.74)], RED, 0.05, line=0)
    fins = VGroup(*[_poly([(s * 0.4, -0.35), (s * 0.85, -1.15), (s * 0.4, -0.95)], RED) for s in (-1, 1)])
    return _made(flame, fins, body, nose, _disc(0.18, SKY, (0, 0.2), stroke=STEEL), flame=flame, body=body)


def ship():
    hull = _poly([(-1.8, 0.1), (1.95, 0.1), (1.35, -0.65), (-1.55, -0.65)], RED, 0.06)
    deck = VGroup(
        _box(1.9, 0.42, LIGHT, (-0.45, 0.33), stroke=STEEL),
        _box(1.1, 0.38, LIGHT, (-0.6, 0.73), stroke=STEEL),
        *[_disc(0.07, BLUE, (x, 0.33), line=0) for x in np.linspace(-1.2, 0.3, 6)],
    )
    funnel = VGroup(_box(0.32, 0.5, BLUE, (-0.75, 1.15)), _box(0.32, 0.12, LIGHT, (-0.75, 1.22), line=0))
    rudder = _box(0.14, 0.42, STEEL, (-1.68, -0.62), line=1)
    mast = _rod((0.9, 0.1), (0.9, 0.85), STEEL, 4)
    return _made(rudder, mast, hull, funnel, deck, hull=hull, deck=deck, rudder=rudder)


def ship_above():
    hull = _poly(
        [(-1.8, 0.48), (0.7, 0.55), (1.35, 0.4), (1.95, 0), (1.35, -0.4), (0.7, -0.55), (-1.8, -0.48)], RED, 0.12
    )
    deck = VGroup(
        _box(2.3, 0.68, SAND, (-0.35, 0), 0.08, stroke=LIGHT),
        _box(1.0, 0.56, LIGHT, (-0.75, 0), 0.06, stroke=STEEL),
        _box(0.16, 0.8, SKY, (-0.16, 0), 0.04, stroke=STEEL),
        _disc(0.15, BLUE, (-0.9, 0)),
    )
    return _made(hull, deck, hull=hull, deck=deck)


def ship_behind():
    hull = _poly([(-0.95, 0.1), (0.95, 0.1), (0.7, -0.75), (-0.7, -0.75)], RED, 0.12)
    deck = VGroup(
        _rod((0, 1.2), (0, 1.7), STEEL, 4),
        _box(0.36, 0.5, BLUE, (0, 1.1)),
        _box(1.45, 0.45, LIGHT, (0, 0.33), stroke=STEEL),
        _box(1.05, 0.4, LIGHT, (0, 0.75), stroke=STEEL),
        *[_box(0.2, 0.18, SKY, (x, 0.77), stroke=STEEL, line=1) for x in (-0.32, 0, 0.32)],
    )
    return _made(deck, hull, hull=hull, deck=deck)


def airplane_above():
    wings = VGroup(
        *[_poly([(0.55, s * 0.15), (-0.35, s * 1.7), (-0.7, s * 1.7), (-0.35, s * 0.15)], BLUE) for s in (-1, 1)]
    )
    tail = VGroup(
        *[_poly([(-1.3, s * 0.1), (-1.75, s * 0.65), (-1.98, s * 0.65), (-1.8, s * 0.1)], BLUE) for s in (-1, 1)]
    )
    outline = [(-1.95, 0.06), (-1.4, 0.2), (1.3, 0.2), (1.75, 0.12), (1.95, 0)]
    body = _poly([*outline, *[(x, -y) for x, y in reversed(outline[:-1])]], LIGHT, 0.06, stroke=STEEL)
    window = _poly([(1.35, 0.13), (1.6, 0.09), (1.6, -0.09), (1.35, -0.13)], BLUE, line=0)
    return _made(wings, tail, body, window, body=body, wings=wings, tail=tail)


def airplane_behind():
    wings = VGroup(
        *[_poly([(s * 0.25, -0.12), (s * 1.9, 0.14), (s * 1.9, 0.2), (s * 0.25, 0.04)], BLUE) for s in (-1, 1)]
    )
    engines = VGroup(*[_disc(0.15, STEEL, (s * 0.85, -0.16)) for s in (-1, 1)])
    tail = VGroup(
        _poly([(-0.05, 0.25), (-0.03, 1.05), (0.03, 1.05), (0.05, 0.25)], BLUE), _box(1.2, 0.07, BLUE, (0, 0.38))
    )
    body = VGroup(_disc(0.34, LIGHT, stroke=STEEL), _disc(0.1, STEEL, line=0))
    return _made(wings, engines, tail, body, body=body, wings=wings, tail=tail)


def car_above():
    tyres = VGroup(*[_box(0.5, 0.16, DARK, (x, y), 0.05) for x in (-0.95, 0.95) for y in (-0.72, 0.72)])
    body = _box(3.5, 1.4, RED, radius=0.35)
    roof = _box(1.3, 1.05, RED, (-0.2, 0), 0.12)
    glass = VGroup(
        _poly([(0.45, 0.5), (0.85, 0.58), (0.85, -0.58), (0.45, -0.5)], SKY),
        _poly([(-0.85, 0.48), (-1.15, 0.54), (-1.15, -0.54), (-0.85, -0.48)], SKY),
    )
    lamps = VGroup(*[_box(0.1, 0.26, AMBER, (1.67, y), line=1) for y in (-0.42, 0.42)])
    return _made(tyres, body, lamps, glass, roof, body=body, tyres=tyres)


def submarine():
    propeller = VGroup(*[_oval(0.14, 0.42, STEEL, (-1.85, s * 0.2), line=1) for s in (-1, 1)])
    hull = _oval(3.4, 1.1, AMBER)
    tower = _box(0.75, 0.55, AMBER, (0.1, 0.62), 0.12)
    scope = VGroup(_rod((0.1, 0.85), (0.1, 1.25)), _rod((0.1, 1.25), (0.38, 1.25)))
    fins = _poly([(-1.75, 0.5), (-1.35, 0.5), (-1.05, 0), (-1.35, -0.5), (-1.75, -0.5), (-1.5, 0)], RED)
    windows = VGroup(*[_disc(0.15, SKY, (x, 0.05), stroke=DARK) for x in (-0.5, 0.1, 0.7)])
    return _made(propeller, fins, scope, tower, hull, windows, hull=hull, propeller=propeller)


def drone():
    masts = [_rod((x, 0.2), (x, 0.45), DARK, 6) for x in (-1.3, 1.3)]
    arms = VGroup(_rod((-1.3, 0.2), (1.3, 0.2), DARK, 8), *masts)
    rotors = VGroup(*[_oval(1.1, 0.1, SKY, (x, 0.5), line=1) for x in (-1.3, 1.3)])
    legs = VGroup()
    for s in (-1, 1):
        legs.add(_rod((s * 0.35, -0.1), (s * 0.6, -0.6)), _rod((s * 0.4, -0.6), (s * 0.85, -0.6)))
    body = _box(1.05, 0.5, BLUE, (0, 0.15), 0.18)
    camera = VGroup(_disc(0.17, DARK, (0, -0.18)), _disc(0.07, SKY, (0, -0.18), line=0))
    return _made(arms, legs, body, camera, rotors, rotors=rotors, camera=camera, body=body)


def satellite():
    panels = VGroup()
    for s in (-1, 1):
        cells = [_box(0.36, 0.36, BLUE, (s * (0.85 + 0.38 * i), y), line=1) for i in range(3) for y in (-0.19, 0.19)]
        panels.add(VGroup(_rod((s * 0.35, 0), (s * 0.66, 0)), *cells))
    body = VGroup(_box(0.7, 0.85, AMBER, radius=0.06), _box(0.4, 0.2, STEEL, (0, 0.18), line=1))
    dish = _style(Arc(radius=0.4, angle=PI), LIGHT).move_to([0, -0.72, 0])
    return _made(panels, _rod((0, -0.42), (0, -0.6)), dish, body, panels=panels, body=body)


def person():
    legs = VGroup(*[_rod((s * 0.14, -0.35), (s * 0.2, -1.2), DARK, 16) for s in (-1, 1)])
    arms = VGroup(*[_rod((s * 0.3, 0.38), (s * 0.5, -0.25), SKIN, 12) for s in (-1, 1)])
    body = _box(0.62, 0.95, BLUE, (0, 0.08), 0.16)
    hair = _style(ArcBetweenPoints([0.3, 0.96, 0], [-0.3, 0.96, 0], angle=PI), BROWN, stroke=BROWN)
    smile = ArcBetweenPoints([-0.1, 0.82, 0], [0.1, 0.82, 0], angle=PI / 2, color=DARK, stroke_width=2)
    eyes = [_disc(0.035, DARK, (x, 0.93), line=0) for x in (-0.11, 0.11)]
    head = VGroup(_disc(0.3, SKIN, (0, 0.92), stroke=SKIN), hair, *eyes, smile)
    return _made(legs, arms, body, head, arms=arms, legs=legs, head=head)


def robot():
    head = VGroup(
        _rod((0, 0.95), (0, 1.25)),
        _disc(0.09, RED, (0, 1.28)),
        _box(1.0, 0.7, STEEL, (0, 0.65), 0.12),
        *[_disc(0.13, SKY, (x, 0.7), stroke=DARK) for x in (-0.23, 0.23)],
        _box(0.42, 0.08, DARK, (0, 0.44), line=0),
    )
    body = VGroup(_box(1.2, 0.95, BLUE, (0, -0.25), 0.12), _box(0.6, 0.4, LIGHT, (0, -0.2), 0.05, stroke=DARK))
    arms = VGroup()
    for s in (-1, 1):
        hand = _disc(0.12, AMBER, (s * 0.95, -0.5))
        arms.add(VGroup(_rod((s * 0.6, 0.0), (s * 0.95, -0.45), STEEL, 10), hand))
    wheels = VGroup(_wheel(0.24, (-0.38, -0.92)), _wheel(0.24, (0.38, -0.92)))
    return _made(arms, wheels, body, head, arms=arms, wheels=wheels, head=head)


def house():
    roof = _poly([(-1.3, 0.2), (0, 1.15), (1.3, 0.2)], RED, 0.05)
    door = VGroup(_box(0.42, 0.8, BROWN, (-0.45, -0.7)), _disc(0.04, AMBER, (-0.32, -0.7), line=0))
    bars = (_rod((0.45, -0.65), (0.45, -0.15), LIGHT, 3), _rod((0.15, -0.4), (0.75, -0.4), LIGHT, 3))
    window = VGroup(_box(0.6, 0.5, SKY, (0.45, -0.4)), *bars)
    chimney, walls = _box(0.28, 0.6, BROWN, (0.75, 0.8)), _box(2.0, 1.3, SAND, (0, -0.45))
    return _made(chimney, walls, roof, door, window, door=door, roof=roof)


def tree():
    trunk = _box(0.26, 0.9, BROWN, (0, -0.8), stroke=BROWN)
    leaves = ((0.5, (-0.45, 0.05)), (0.5, (0.45, 0.05)), (0.6, (0, 0.5)), (0.4, (0, 0)))
    crown = VGroup(*[_disc(r, LEAF, at, stroke=LEAF) for r, at in leaves])
    return _made(trunk, crown, crown=crown, trunk=trunk)


def sun():
    rays = VGroup()
    for angle in np.linspace(0, TAU, 12, endpoint=False):
        ray = _style(Triangle(), AMBER, stroke=AMBER).scale(0.16).move_to(UP * 0.98)
        rays.add(ray.rotate(angle, about_point=[0, 0, 0]))
    return _made(rays, _disc(0.66, AMBER, stroke="#FFE08A", line=4), rays=rays)


def gear():
    teeth = VGroup()
    for angle in np.linspace(0, TAU, 10, endpoint=False):
        tooth = _box(0.3, 0.34, STEEL, (0, 0.92), 0.04, stroke=STEEL)
        teeth.add(tooth.rotate(angle, about_point=[0, 0, 0]))
    return _made(teeth, _style(Annulus(inner_radius=0.32, outer_radius=0.82), STEEL, stroke=STEEL))


def pendulum():
    top = [0, 1.1, 0]
    swing = VGroup(_rod((0, 1.1), (0, -0.85), LIGHT, 5), _disc(0.3, AMBER, (0, -0.95)))
    swing.rotate(PI / 7, about_point=top)
    pivot = _disc(0.08, STEEL, (0, 1.1))
    rest = _rod((0, 1.1), (0, -1.25), DARK, 2)
    path = Arc(radius=2.05, start_angle=-PI / 2 - PI / 7, angle=2 * PI / 7, arc_center=top, color=DARK, stroke_width=2)
    return _made(_box(1.6, 0.16, DARK, (0, 1.18)), rest, path, swing, pivot, swing=swing, pivot=pivot)


def wind_turbine():
    tower = _poly([(-0.07, 0.4), (0.07, 0.4), (0.14, -1.6), (-0.14, -1.6)], LIGHT, stroke=STEEL)
    blades = VGroup()
    for angle in (0, TAU / 3, 2 * TAU / 3):
        blade = _poly([(0, 0.44), (0.12, 0.62), (0.03, 1.5), (-0.03, 1.5), (-0.05, 0.6)], LIGHT, stroke=STEEL)
        blades.add(blade.rotate(angle, about_point=[0, 0.4, 0]))
    hub = _disc(0.1, STEEL, (0, 0.4))
    return _made(_box(1.3, 0.14, GREEN, (0, -1.62), 0.05), tower, blades, hub, blades=blades, hub=hub)


DRAWINGS = {
    "airplane": airplane,
    "bicycle": bicycle,
    "car": car,
    "drone": drone,
    "gear": gear,
    "house": house,
    "pendulum": pendulum,
    "person": person,
    "robot": robot,
    "rocket": rocket,
    "satellite": satellite,
    "ship": ship,
    "submarine": submarine,
    "sun": sun,
    "tree": tree,
    "truck": truck,
    "wind-turbine": wind_turbine,
}


# Seen from above, vehicles face right, so starboard points down the screen. Seen from behind,
# starboard points right and a roll to starboard is a clockwise rotation.
VIEWS = {
    "airplane": {"above": airplane_above, "behind": airplane_behind},
    "car": {"above": car_above},
    "ship": {"above": ship_above, "behind": ship_behind},
}


def travel(picture, shift, **options):
    """An animation that moves a picture by ``shift`` while its wheels, if any, roll without slipping."""
    shift = np.asarray(shift, dtype=float)
    art = next((m for m in picture.get_family() if getattr(m, "parts", None)), picture)
    wheels = getattr(art, "parts", {}).get("wheels", ())
    done = [0.0]

    def step(mobject, alpha):
        move, done[0] = shift * (alpha - done[0]), alpha
        mobject.shift(move)
        for wheel in wheels:
            tyre = wheel[0]
            wheel.rotate(-2 * move[0] / tyre.width, about_point=tyre.get_center())

    return UpdateFromAlphaFunc(picture, step, **options)
