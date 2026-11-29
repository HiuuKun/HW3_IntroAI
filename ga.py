"""A genetic algorithm whose operators preserve timetable feasibility."""

from collections import Counter
from dataclasses import dataclass
from random import Random

from fitness import Score, favorite_professors, require_feasible, score
from model import DAYS, SLOTS, MAX_PROFESSOR_SESSIONS, Placement, PlacementPair, Schedule, separated, valid_time

Booking = tuple[int, int, str]
SectionPlacements = dict[str, PlacementPair]


class WorkingSchedule:
    """A child timetable and its current room and professor occupancy indexes."""

    def __init__(self, parent: Schedule) -> None:
        self.schedule = Schedule(parent.rooms, parent.sections, parent.placements.copy(),
                                 parent.professors, parent.teachers.copy())
        self.room_keys, self.professor_keys = self._keys(self.schedule.placements, self.schedule.teachers)
        self.professor_load = Counter(self.schedule.teachers.values())
        for teacher in self.professor_load:
            self.professor_load[teacher] *= 2
        self.section_ids = tuple(sorted(self.schedule.placements))
        self.room_ids = tuple(sorted(self.schedule.rooms))
        self.by_course = {}
        for sid in self.section_ids:
            self.by_course.setdefault(self.schedule.sections[sid].course_id, []).append(sid)

    def _keys(self, sections: SectionPlacements, teachers: dict[str, str]) -> tuple[set[Booking], set[Booking]]:
        rooms, professors = set(), set()
        for sid, pair in sections.items():
            for placement in pair:
                rooms.add(placement.room_key)
                professors.add(placement.professor_key(teachers[sid]))
        return rooms, professors

    def try_replace(self, changes: SectionPlacements, teacher_changes: dict[str, str] | None = None) -> bool:
        """Atomically commit placements and teachers or retain all original bookings."""
        teacher_changes = teacher_changes or {}
        if not teacher_changes.keys() <= changes.keys():
            return False
        proposed_teachers = {}
        delta = Counter()
        for sid, pair in changes.items():
            if sid not in self.schedule.sections or len(pair) != 2 or not separated(*pair):
                return False
            section = self.schedule.sections[sid]
            old_teacher = self.schedule.teachers[sid]
            teacher = teacher_changes.get(sid, old_teacher)
            professor = self.schedule.professors.get(teacher)
            if professor is None or section.course_id not in professor.qualified_courses:
                return False
            proposed_teachers[sid] = teacher
            delta[old_teacher] -= 2
            delta[teacher] += 2
            for placement in pair:
                if not valid_time(placement):
                    return False
                room = self.schedule.rooms.get(placement.room_id)
                if room is None or room.size < section.registration_size:
                    return False
                if not room.is_available(placement.day, placement.slot):
                    return False
        if any(not 0 <= self.professor_load[t] + d <= MAX_PROFESSOR_SESSIONS for t, d in delta.items()):
            return False
        proposed_rooms, proposed_professors = self._keys(changes, proposed_teachers)
        count = 2 * len(changes)
        if len(proposed_rooms) != count or len(proposed_professors) != count:
            return False
        original = {sid: self.schedule.placements[sid] for sid in changes}
        original_rooms, original_professors = self._keys(original, self.schedule.teachers)
        if (all(k not in self.room_keys or k in original_rooms for k in proposed_rooms)
                and all(k not in self.professor_keys or k in original_professors for k in proposed_professors)):
            self.room_keys.difference_update(original_rooms)
            self.professor_keys.difference_update(original_professors)
            self.room_keys.update(proposed_rooms)
            self.professor_keys.update(proposed_professors)
            self.schedule.placements.update(changes)
            self.schedule.teachers.update(proposed_teachers)
            self.professor_load.update(delta)
            return True
        return False


def crossover(parent_a: Schedule, parent_b: Schedule, rng: Random) -> WorkingSchedule:
    child = WorkingSchedule(parent_a)
    section_ids = rng.sample(child.section_ids, k=len(child.section_ids) // 4)
    for section_id in section_ids:
        inherited = parent_b.placements[section_id]
        teacher = parent_b.teachers[section_id]
        if inherited != child.schedule.placements[section_id] or teacher != child.schedule.teachers[section_id]:
            child.try_replace({section_id: inherited}, {section_id: teacher})
    return child


def _replace_session(pair: PlacementPair, index: int, placement: Placement) -> PlacementPair:
    if index == 0:
        return placement, pair[1]
    return pair[0], placement


def teacher_swap(child: WorkingSchedule, section_a: str, rng: Random) -> bool:
    """Exchange teachers and both placements; qualification and room fit are checked."""
    schedule = child.schedule
    teacher_a = schedule.teachers[section_a]
    course_a = schedule.sections[section_a].course_id
    candidates = [sid for course in sorted(schedule.professors[teacher_a].qualified_courses)
                  if course != course_a for sid in child.by_course[course]
                  if schedule.teachers[sid] != teacher_a
                  and course_a in schedule.professors[schedule.teachers[sid]].qualified_courses]
    if not candidates:
        return False
    section_b = rng.choice(candidates)
    return child.try_replace(
        {section_a: schedule.placements[section_b], section_b: schedule.placements[section_a]},
        {section_a: schedule.teachers[section_b], section_b: teacher_a},
    )


def mutate(child: WorkingSchedule, rng: Random, attempts: int = 24) -> bool:
    """Attempt moves (35%), session swaps (35%) or teacher swaps (30%)."""
    for _ in range(attempts):
        section_a = rng.choice(child.section_ids)
        index_a = rng.randrange(2)
        pair_a = child.schedule.placements[section_a]
        old = pair_a[index_a]

        operator = rng.random()
        if operator >= 0.70:
            if teacher_swap(child, section_a, rng):
                return True
            continue
        if operator < 0.35:
            if rng.random() < 0.5:
                day, slot = old.day, old.slot
            else:
                day, slot = rng.randrange(len(DAYS)), rng.choice(SLOTS)
            new = Placement(day, slot, rng.choice(child.room_ids))
            if new == old:
                continue
            changes = {section_a: _replace_session(pair_a, index_a, new)}
        else:
            section_b = rng.choice(child.section_ids)
            if section_a == section_b:
                continue
            index_b = rng.randrange(2)
            pair_b = child.schedule.placements[section_b]
            changes = {
                section_a: _replace_session(pair_a, index_a, pair_b[index_b]),
                section_b: _replace_session(pair_b, index_b, old),
            }

        if child.try_replace(changes):
            return True
    return False


def seed_favorites(child: WorkingSchedule, rng: Random) -> int:
    """Give unsatisfied professors a favorite section using spare teaching capacity.

    A donor must keep a favorite if already satisfied. Existing room/time bundles
    stay fixed; try_replace checks the receiving professor's timetable and load.
    This is an initialization heuristic, not an extra mutation operator.
    """
    schedule = child.schedule
    counts = Counter(teacher for sid, teacher in schedule.teachers.items()
                     if schedule.sections[sid].course_id in schedule.professors[teacher].favorite_courses)
    missing = sorted(set(schedule.professors) - set(counts))
    rng.shuffle(missing)
    for teacher in missing:
        candidates = [sid for course in schedule.professors[teacher].favorite_courses
                      for sid in child.by_course[course]]
        rng.shuffle(candidates)
        for sid in candidates:
            donor = schedule.teachers[sid]
            donor_favorite = schedule.sections[sid].course_id in schedule.professors[donor].favorite_courses
            if donor == teacher or (donor_favorite and counts[donor] <= 1):
                continue
            if child.try_replace({sid: schedule.placements[sid]}, {sid: teacher}):
                counts[teacher] += 1
                if donor_favorite:
                    counts[donor] -= 1
                break
    return len(favorite_professors(schedule))


@dataclass(frozen=True, slots=True)
class Individual:
    schedule: Schedule
    score: Score


def tournament(population: list[Individual], rng: Random) -> Individual:
    return min(rng.sample(population, k=3), key=lambda candidate: candidate.score.total)


def optimize(
    baseline: Schedule, seed: int, population_size: int = 30, generations: int = 100
) -> tuple[Individual, list[Score]]:
    if population_size < 3 or generations < 0:
        raise ValueError("The population must have at least 3 individuals and generations cannot be negative.")
    require_feasible(baseline)
    rng = Random(seed)
    population = [Individual(baseline, score(baseline))]
    for _ in range(population_size - 1):
        candidate = WorkingSchedule(baseline)
        for _ in range(20):
            mutate(candidate, rng)
        seed_favorites(candidate, rng)
        population.append(Individual(candidate.schedule, score(candidate.schedule)))

    best = min(population, key=lambda candidate: candidate.score.total)
    history = [best.score]
    for _ in range(generations):
        # Copy the elite's placements so no child can modify its timetable.
        elite = Schedule(
            best.schedule.rooms, best.schedule.sections, best.schedule.placements.copy(),
            best.schedule.professors, best.schedule.teachers.copy()
        )
        next_population = [Individual(elite, best.score)]
        for _ in range(population_size - 1):
            parent_a = tournament(population, rng)
            parent_b = tournament(population, rng)
            child = crossover(parent_a.schedule, parent_b.schedule, rng)
            for _ in range(2):
                mutate(child, rng)
            next_population.append(Individual(child.schedule, score(child.schedule)))

        population = next_population
        best = min(population, key=lambda candidate: candidate.score.total)
        history.append(best.score)

    return best, history
