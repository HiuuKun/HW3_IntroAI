"""Regression tests for the bonus constraints and atomic GA operations."""
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from random import Random

from fitness import favorite_professors, require_feasible, score, validate
from ga import WorkingSchedule, crossover, mutate, seed_favorites, teacher_swap
from generate import generate, load_dataset, save_dataset
from main import read_timetable, write_timetable
from model import Placement


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.baseline = generate(42)

    def test_dataset(self):
        s = self.baseline
        self.assertEqual(len(s.professors), 60)
        self.assertEqual(len(s.sections), 480)
        self.assertEqual(sum(len(r.closures) for r in s.rooms.values()), 30)
        for p in s.professors.values():
            self.assertEqual(len(p.qualified_courses), 6)
            self.assertEqual(len(set(p.favorite_courses)), 3)
            self.assertTrue(set(p.favorite_courses) <= p.qualified_courses)
            self.assertIn('c' + p.professor_id[1:], p.qualified_courses)
        require_feasible(s)
        with tempfile.TemporaryDirectory() as d:
            a, b = Path(d)/'a.json', Path(d)/'b.json'
            save_dataset(a, s, 42)
            save_dataset(b, generate(42), 42)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(load_dataset(a), (s, 42))

    def test_unqualified_rejected(self):
        child = WorkingSchedule(self.baseline)
        s = child.schedule
        sid = 'c01-s01'
        teacher = next(p for p in sorted(s.professors) if 'c01' not in s.professors[p].qualified_courses)
        self.assertFalse(child.try_replace({sid: s.placements[sid]}, {sid: teacher}))
        self.assertEqual(s.teachers, self.baseline.teachers)
        s.teachers[sid] = teacher
        self.assertEqual(validate(s).violations['unqualified_teachers'], 1)

    def test_closed_room_rejected(self):
        child = WorkingSchedule(self.baseline)
        s = child.schedule
        sid, pair, room = next((sid, pair, r) for sid, pair in s.placements.items()
                              for r in s.rooms.values() if (pair[0].day, pair[0].slot) in r.closures
                              and r.size >= s.sections[sid].registration_size)
        bad = (Placement(pair[0].day, pair[0].slot, room.room_id), pair[1])
        self.assertFalse(child.try_replace({sid: bad}))
        self.assertEqual(s.placements[sid], pair)
        s.placements[sid] = bad
        self.assertEqual(validate(s).violations['room_unavailable'], 1)

    def test_teacher_swap_and_mutations(self):
        rng = Random(42)
        child = WorkingSchedule(self.baseline)
        before = child.professor_keys.copy(), child.professor_load.copy(), child.room_keys.copy()
        self.assertTrue(any(teacher_swap(child, rng.choice(child.section_ids), rng) for _ in range(1000)))
        self.assertEqual(before, (child.professor_keys, child.professor_load, child.room_keys))
        self.assertNotEqual(child.schedule.teachers, self.baseline.teachers)
        seed_favorites(child, rng)
        for _ in range(150):
            mutate(child, rng)
            require_feasible(child.schedule)
        mixed = crossover(self.baseline, child.schedule, rng)
        require_feasible(mixed.schedule)
        self.assertEqual(mixed.professor_load, Counter({p: n*2 for p,n in Counter(mixed.schedule.teachers.values()).items()}))

    def test_final_csv(self):
        root = Path(__file__).resolve().parent
        baseline, _ = load_dataset(root/'dataset.json')
        final = read_timetable(root/'outputs/final_timetable.csv', baseline)
        self.assertEqual(require_feasible(final).sessions_scheduled, 960)
        self.assertEqual(len(favorite_professors(final)), 60)
        self.assertEqual(score(final).favorite_penalty, 0)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'final.csv'
            write_timetable(path, final)
            self.assertEqual(read_timetable(path, baseline), final)


if __name__ == '__main__':
    unittest.main()
