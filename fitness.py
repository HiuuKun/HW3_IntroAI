"""Hard-constraint validation and soft penalties for feasible timetables."""

from collections import Counter, defaultdict
from dataclasses import dataclass, fields

from model import MAX_PROFESSOR_SESSIONS, MORNING_END, Schedule, separated, valid_time


@dataclass(frozen=True, slots=True)
class Validation:
    sections_scheduled: int
    sessions_scheduled: int
    violations: dict[str, int]

    @property
    def total(self) -> int:
        return sum(self.violations.values())


def validate(schedule: Schedule) -> Validation:
    violations = dict.fromkeys(
        (
            "missing_sections", "unknown_sections", "wrong_session_counts",
            "invalid_times", "non_separated_days", "simultaneous_section_sessions",
            "unknown_rooms", "undersized_rooms", "room_unavailable",
            "room_collisions", "professor_collisions", "professor_sessions_over_limit",
            "missing_teachers", "unknown_teacher_sections", "unknown_teachers", "unqualified_teachers",
        ),
        0,
    )
    violations["missing_sections"] = len(schedule.sections.keys() - schedule.placements.keys())
    violations["unknown_sections"] = len(schedule.placements.keys() - schedule.sections.keys())
    violations["missing_teachers"] = len(schedule.sections.keys() - schedule.teachers.keys())
    violations["unknown_teacher_sections"] = len(schedule.teachers.keys() - schedule.sections.keys())
    professor_load: Counter[str] = Counter()
    occupied_rooms: set[tuple[int, int, str]] = set()
    occupied_professors: set[tuple[int, int, str]] = set()

    for section_id, placements in schedule.placements.items():
        section = schedule.sections.get(section_id)
        if section is None:
            continue

        violations["wrong_session_counts"] += len(placements) != 2
        times = [(placement.day, placement.slot) for placement in placements]
        violations["simultaneous_section_sessions"] += len(times) - len(set(times))
        if len(placements) == 2 and all(map(valid_time, placements)):
            violations["non_separated_days"] += not separated(*placements)

        teacher = schedule.teachers.get(section_id)
        professor = schedule.professors.get(teacher)
        if section_id in schedule.teachers and professor is None:
            violations["unknown_teachers"] += 1
        if professor is not None:
            violations["unqualified_teachers"] += section.course_id not in professor.qualified_courses
            professor_load[teacher] += len(placements)
        for placement in placements:
            if not valid_time(placement):
                violations["invalid_times"] += 1
                continue

            room = schedule.rooms.get(placement.room_id)
            if room is None:
                violations["unknown_rooms"] += 1
            else:
                violations["undersized_rooms"] += room.size < section.registration_size
                violations["room_unavailable"] += not room.is_available(placement.day, placement.slot)

            room_key = placement.room_key
            violations["room_collisions"] += room_key in occupied_rooms
            occupied_rooms.add(room_key)
            if professor is not None:
                professor_key = placement.professor_key(teacher)
                violations["professor_collisions"] += professor_key in occupied_professors
                occupied_professors.add(professor_key)

    violations["professor_sessions_over_limit"] = sum(
        max(0, count - MAX_PROFESSOR_SESSIONS) for count in professor_load.values()
    )
    return Validation(
        sections_scheduled=len(schedule.placements),
        sessions_scheduled=sum(map(len, schedule.placements.values())),
        violations=violations,
    )


def require_feasible(schedule: Schedule) -> Validation:
    report = validate(schedule)
    if report.total:
        violations = {name: count for name, count in report.violations.items() if count}
        raise ValueError(f"Infeasible timetable: {violations}")
    return report


@dataclass(frozen=True, slots=True)
class Score:
    professor_gaps: int
    professor_split_days: int
    course_half_day_mismatches: int
    room_size_excess: int
    favorite_penalty: int

    @property
    def total(self) -> int:
        return sum(getattr(self, field.name) for field in fields(self))


FAVORITE_WEIGHT = 10


def favorite_professors(schedule: Schedule) -> set[str]:
    return {teacher for sid, teacher in schedule.teachers.items()
            if sid in schedule.placements and schedule.sections[sid].course_id
            in schedule.professors[teacher].favorite_courses}


def score(schedule: Schedule) -> Score:
    """Count four unit-weight penalties and the weighted favorite penalty."""
    teaching: dict[str, dict[int, list[int]]] = defaultdict(lambda: defaultdict(list))
    course_halves: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    room_excess = 0

    for section_id, placements in schedule.placements.items():
        section = schedule.sections[section_id]
        for placement in placements:
            teaching[schedule.teachers[section_id]][placement.day].append(placement.slot)
            course_halves[section.course_id][placement.slot > MORNING_END] += 1
            room_excess += schedule.rooms[placement.room_id].size - section.registration_size

    gaps = 0
    split_days = 0
    for days in teaching.values():
        gaps += max(days) - min(days) + 1 - len(days)
        for slots in days.values():
            first_slot, last_slot = min(slots), max(slots)
            gaps += last_slot - first_slot + 1 - len(slots)
            split_days += first_slot <= MORNING_END < last_slot

    mismatches = sum(min(halves) for halves in course_halves.values())
    return Score(gaps, split_days, mismatches, room_excess,
                 FAVORITE_WEIGHT * (len(schedule.professors) - len(favorite_professors(schedule))))
