"""Pictures beside the text of a guided lesson. Each one is drawn when the narrator names it."""

from __future__ import annotations

from manim import LEFT, RIGHT, DrawBorderThenFill, FadeIn, FadeOut, Group, VGroup

from course_kit import pictures
from course_kit.registry import load_course, project_root
from course_kit.video.drawings import travel

# Centre and height of each picture, by how many share the right half of the frame.
_PLACES = {
    1: (((3.6, 0.2), 3.3),),
    2: (((2.1, 0.2), 2.3), ((5.2, 0.2), 2.3)),
    3: (((2.1, 1.5), 1.75), ((5.2, 1.5), 1.75), ((3.65, -1.25), 1.75)),
}


class PictureStage:
    """The pictures on screen. A scene that names nothing keeps the previous ones."""

    def __init__(self, scene):
        self.scene = scene
        self.language = load_course(project_root()).language
        self.names: tuple[str, ...] = ()
        self.shown: list[VGroup] = []

    def __bool__(self) -> bool:
        return bool(self.shown)

    def plan(self, text: str) -> list[pictures.Mention]:
        """What to draw for this text. Empty when the pictures already on screen fit."""
        found = pictures.mentions(text, self.language)
        return [] if {m.name for m in found} <= set(self.names) else found

    def clear(self) -> list:
        """Animations that remove the current pictures."""
        fades = [FadeOut(Group(*self.shown))] if self.shown else []
        self.names, self.shown = (), []
        return fades

    def play(self, found: list[pictures.Mention], text: str, start: float, spoken: float) -> None:
        """Draw each picture when its word is spoken, assuming an even speaking rate."""
        if not found:
            return
        scene = self.scene
        self.names = tuple(m.name for m in found)
        for mention, (center, height) in zip(found, _PLACES[len(found)], strict=True):
            art = scene.picture(mention.name, height=height, width=2.8 if len(found) > 1 else 4.6, label=mention.word)
            art.move_to([*center, 0])
            wait = start + spoken * mention.start / len(text) - 0.3 - scene.now()
            if wait > 1 / 15:
                scene.wait(wait)
            seconds = min(1.0, 0.45 * spoken / len(found))
            room = 0.25 if center[0] > 5 else 0.8  # stay clear of the picture on the left
            distance = room if pictures.moves(mention.name) else 0
            art.shift(distance * LEFT)
            scene.play(DrawBorderThenFill(art[0]), FadeIn(art[1]), run_time=seconds)
            if distance:
                scene.play(travel(art, distance * RIGHT), run_time=0.6 * seconds)
            self.shown.append(art)
