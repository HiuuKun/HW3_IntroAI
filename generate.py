"""Build and persist one deterministic, feasible HW3 instance."""

import json
from dataclasses import asdict
from pathlib import Path
from random import Random

from fitness import require_feasible
from model import (
    COURSE_COUNT,
    DAYS,
    ROOM_COUNT,
    SECTIONS_PER_COURSE,
    SIZE_CATEGORIES,
    SLOTS,
    Placement,
    Professor,
    Room,
    Schedule,
    Section,
)

# Monday is day 0. Each of these pairs gets exactly 96 sections.
BASELINE_DAY_PAIRS = ((0, 2), (2, 4), (1, 4), (1, 3), (0, 3))


def generate(seed: int) -> Schedule:
    rng = Random(seed)
    room_sizes = [SIZE_CATEGORIES[index % len(SIZE_CATEGORIES)] for index in range(ROOM_COUNT)]
    rng.shuffle(room_sizes)
    rooms = {}
    for index, size in enumerate(room_sizes, start=1):
        room_id = f"rm{index:02}"
        rooms[room_id] = Room(room_id, size)

    # Course order also groups each day's entries by professor.
    sections: dict[str, Section] = {}
    sections_by_day: list[list[str]] = [[] for _ in DAYS]
    for course in range(1, COURSE_COUNT + 1):
        for number in range(1, SECTIONS_PER_COURSE + 1):
            section_id = f"c{course:02}-s{number:02}"
            day_pair = BASELINE_DAY_PAIRS[len(sections) % len(BASELINE_DAY_PAIRS)]
            sections[section_id] = Section(section_id, f"c{course:02}", 0)
            for day in day_pair:
                sections_by_day[day].append(section_id)

    assigned: dict[str, list[Placement]] = {section_id: [] for section_id in sections}
    for day, section_ids in enumerate(sections_by_day):
        for slot in SLOTS:
            slot_sections = section_ids[slot - 1 :: len(SLOTS)]
            slot_rooms = rng.sample(list(rooms), k=len(slot_sections))
            for section_id, room_id in zip(slot_sections, slot_rooms):
                assigned[section_id].append(Placement(day, slot, room_id))

    placements = {}
    for section_id, section in sections.items():
        first, second = assigned[section_id]
        largest_fit = min(rooms[first.room_id].size, rooms[second.room_id].size)
        sections[section_id] = Section(
            section_id, section.course_id, rng.randint(0, largest_fit)
        )
        placements[section_id] = (first, second)

    # Close only unused room/time cells, preserving baseline feasibility.
    used = {p.room_key for pair in placements.values() for p in pair}
    free = [(day, slot, rid) for day in range(len(DAYS)) for slot in SLOTS
            for rid in sorted(rooms) if (day, slot, rid) not in used]
    closures = {rid: set() for rid in rooms}
    for day, slot, rid in rng.sample(free, k=30):
        closures[rid].add((day, slot))
    rooms = {rid: Room(rid, room.size, frozenset(closures[rid])) for rid, room in rooms.items()}
    course_ids = [f"c{i:02}" for i in range(1, COURSE_COUNT + 1)]
    professors = {}
    for course in course_ids:
        pid = "p" + course[1:]
        qualified = frozenset([course, *rng.sample([c for c in course_ids if c != course], 5)])
        professors[pid] = Professor(pid, qualified, tuple(rng.sample(sorted(qualified), 3)))
    teachers = {sid: "p" + section.course_id[1:] for sid, section in sections.items()}
    baseline = Schedule(rooms, sections, placements, professors, teachers)
    require_feasible(baseline)
    return baseline


def save_dataset(path: Path, schedule: Schedule, seed: int) -> None:
    """Create the fixed instance, keeping any existing dataset intact."""
    data = {
        "data_seed": seed,
        "rooms": [
            {"room_id": room.room_id, "size": room.size, "closures": sorted(room.closures)}
            for room in schedule.rooms.values()
        ],
        "sections": [asdict(section) for section in schedule.sections.values()],
        "professors": [{"professor_id": p.professor_id,
                        "qualified_courses": sorted(p.qualified_courses),
                        "favorite_courses": list(p.favorite_courses)}
                       for p in schedule.professors.values()],
        "teachers": schedule.teachers,
        "baseline": {
            section_id: [asdict(placement) for placement in pair]
            for section_id, pair in schedule.placements.items()
        },
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    content = json.dumps(data, indent=2) + "\n"
    with path.open("x", encoding="utf-8") as file:
        file.write(content)


def load_dataset(path: Path) -> tuple[Schedule, int]:
    data = json.loads(path.read_text(encoding="utf-8"))
    rooms = {
        row["room_id"]: Room(
            row["room_id"], row["size"], frozenset(map(tuple, row["closures"]))
        )
        for row in data["rooms"]
    }
    if "professors" not in data or "teachers" not in data:
        raise ValueError("Legacy dataset: use --dataset dataset_bonus.json.")
    sections = {row["section_id"]: Section(**row) for row in data["sections"]}
    professors = {row["professor_id"]: Professor(row["professor_id"],
                  frozenset(row["qualified_courses"]), tuple(row["favorite_courses"]))
                  for row in data["professors"]}
    for p in professors.values():
        if len(p.qualified_courses) != 6 or len(p.favorite_courses) != 3 or len(set(p.favorite_courses)) != 3 or not set(p.favorite_courses) <= p.qualified_courses:
            raise ValueError(f"Invalid professor data: {p.professor_id}")
    placements = {
        section_id: tuple(Placement(**row) for row in records)
        for section_id, records in data["baseline"].items()
    }
    baseline = Schedule(rooms, sections, placements, professors, data["teachers"])
    require_feasible(baseline)
    return baseline, data["data_seed"]
