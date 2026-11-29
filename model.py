"""Data types and shared scheduling rules for HW3."""

from dataclasses import dataclass

DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri")
SLOTS = tuple(range(1, 7))
SIZE_CATEGORIES = (0, 1, 2)
MORNING_END = 3
COURSE_COUNT = 60
SECTIONS_PER_COURSE = 8
ROOM_COUNT = 35
MAX_PROFESSOR_SESSIONS = 20


@dataclass(frozen=True, slots=True)
class Room:
    room_id: str
    size: int
    closures: frozenset[tuple[int, int]] = frozenset()

    def is_available(self, day: int, slot: int) -> bool:
        return (day, slot) not in self.closures


@dataclass(frozen=True, slots=True)
class Section:
    section_id: str
    course_id: str
    registration_size: int


@dataclass(frozen=True, slots=True)
class Professor:
    professor_id: str
    qualified_courses: frozenset[str]
    favorite_courses: tuple[str, str, str]


@dataclass(frozen=True, slots=True)
class Placement:
    day: int
    slot: int
    room_id: str

    @property
    def room_key(self) -> tuple[int, int, str]:
        return self.day, self.slot, self.room_id

    def professor_key(self, professor_id: str) -> tuple[int, int, str]:
        return self.day, self.slot, professor_id


PlacementPair = tuple[Placement, Placement]


@dataclass(slots=True)
class Schedule:
    rooms: dict[str, Room]
    sections: dict[str, Section]
    placements: dict[str, PlacementPair]
    professors: dict[str, Professor]
    teachers: dict[str, str]


def valid_time(placement: Placement) -> bool:
    return placement.day in range(len(DAYS)) and placement.slot in SLOTS


def separated(first: Placement, second: Placement) -> bool:
    return abs(first.day - second.day) >= 2
