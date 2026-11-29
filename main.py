"""Run the HW3 experiment and export the timetable, score history, and plot."""

import argparse
import csv
import hashlib
import json
from collections import defaultdict
from dataclasses import asdict
from pathlib import Path

from fitness import Score, Validation, favorite_professors, require_feasible, score
from ga import optimize
from generate import generate, load_dataset, save_dataset
from model import DAYS, Placement, Schedule

ROOT = Path(__file__).resolve().parent


def write_timetable(path: Path, schedule: Schedule) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(
            (
                "section_id", "course_id", "professor_id", "session", "day", "slot",
                "room_id", "section_size", "room_size",
            )
        )
        for section_id, pair in schedule.placements.items():
            section = schedule.sections[section_id]
            for session, placement in enumerate(sorted(pair, key=lambda p: p.day), start=1):
                writer.writerow(
                    (
                        section_id, section.course_id, schedule.teachers[section_id], session,
                        DAYS[placement.day], placement.slot, placement.room_id,
                        section.registration_size, schedule.rooms[placement.room_id].size,
                    )
                )


def read_timetable(path: Path, dataset: Schedule) -> Schedule:
    sections: dict[str, list[Placement]] = defaultdict(list)
    teachers: dict[str, str] = {}
    with path.open(encoding="utf-8", newline="") as file:
        for row in csv.DictReader(file):
            sid, teacher = row["section_id"], row["professor_id"]
            if sid in teachers and teachers[sid] != teacher:
                raise ValueError(f"Inconsistent teachers for {sid}")
            teachers[sid] = teacher
            sections[row["section_id"]].append(
                Placement(DAYS.index(row["day"]), int(row["slot"]), row["room_id"])
            )
    return Schedule(dataset.rooms, dataset.sections, {key: tuple(pair) for key, pair in sections.items()}, dataset.professors, teachers)


def write_history(path: Path, history: list[Score]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=["generation", "total", *asdict(history[0])])
        writer.writeheader()
        for generation, breakdown in enumerate(history):
            writer.writerow({"generation": generation, "total": breakdown.total, **asdict(breakdown)})


def write_plot(path: Path, history: list[Score], baseline: Score) -> None:
    """Draw an SVG convergence plot so the experiment runs with Python alone."""
    left, top, width, height = 82, 80, 650, 290
    bottom = top + height
    generations = len(history) - 1
    totals = [item.total for item in history]
    step = max(1, (baseline.total - min(totals) + 5) // 5)
    low = max(0, (min(totals) // step - 1) * step)
    high = (baseline.total // step + 1) * step

    def x(generation: int) -> float:
        return left + width * generation / max(1, generations)

    def y(penalty: int) -> float:
        return top + height * (high - penalty) / (high - low)

    grid = []
    for value in range(low, high + 1, step):
        row = y(value)
        grid.append(
            f'<path d="M {left} {row} h {width}" stroke="#e3e9f0"/>'
            f'<text x="{left - 10}" y="{row + 5}" text-anchor="end">{value}</text>'
        )
    for generation in sorted({generations * tick // 5 for tick in range(6)}):
        column = x(generation)
        grid.append(
            f'<path d="M {column} {bottom} v 5" stroke="#536579"/>'
            f'<text x="{column}" y="{bottom + 24}" text-anchor="middle">{generation}</text>'
        )

    points = " ".join(f"{x(g):.2f},{y(total):.2f}" for g, total in enumerate(totals))
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 760 460" role="img" aria-labelledby="title">
  <title id="title">GA fitness by generation, baseline {baseline.total}, final {totals[-1]}</title>
  <rect width="760" height="460" fill="white"/>
  <g font-family="Arial, sans-serif" font-size="13" fill="#32465d">
    <text x="{left}" y="33" fill="#162b42" font-size="22" font-weight="bold">Timetable fitness by generation</text>
    <path d="M {left} 56 h 22" stroke="#006b70" stroke-width="3"/>
    <text x="{left + 29}" y="60">Best in population</text>
    <path d="M 245 56 h 22" stroke="#74675d" stroke-width="2" stroke-dasharray="5 4"/>
    <text x="274" y="60">Baseline ({baseline.total})</text>
    {''.join(grid)}
    <path d="M {left} {top} V {bottom} h {width}" fill="none" stroke="#536579"/>
    <path d="M {left} {y(baseline.total)} h {width}" stroke="#74675d" stroke-width="2" stroke-dasharray="5 4"/>
    <polyline points="{points}" stroke="#006b70" stroke-width="3" stroke-linejoin="round" fill="none"/>
    <circle cx="{x(generations)}" cy="{y(totals[-1])}" r="4" fill="#006b70"/>
    <text x="{left + width / 2}" y="{bottom + 51}" text-anchor="middle">Generation</text>
    <text transform="translate(23 {top + height / 2}) rotate(-90)" text-anchor="middle">Soft penalty (lower is better)</text>
  </g>
</svg>
"""
    path.write_text(svg, encoding="utf-8")


def score_summary(breakdown: Score, report: Validation, schedule: Schedule) -> dict:
    return {
        "soft_score": breakdown.total,
        "soft_penalties": asdict(breakdown),
        "hard_violations": report.total,
        "hard_constraint_counts": report.violations,
        "professors_with_at_least_one_favorite": len(favorite_professors(schedule)),
        "professors_total": len(schedule.professors),
        "sections": report.sections_scheduled,
        "sessions": report.sessions_scheduled,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=ROOT / "dataset_bonus.json")
    parser.add_argument("--data-seed", type=int, default=42, help="Used only to create a new dataset.")
    parser.add_argument("--seed", type=int, default=42, help="Seed for the genetic algorithm.")
    parser.add_argument("--population", type=int, default=30)
    parser.add_argument("--generations", type=int, default=100)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "outputs")
    args = parser.parse_args()
    if args.population < 3 or args.generations < 0:
        parser.error("--population must be at least 3 and --generations must be nonnegative")

    if not args.dataset.exists():
        baseline = generate(args.data_seed)
        save_dataset(args.dataset, baseline, args.data_seed)
    baseline, data_seed = load_dataset(args.dataset)
    baseline_report = require_feasible(baseline)
    baseline_score = score(baseline)
    print(f"Baseline penalty: {baseline_score.total}", flush=True)

    best, history = optimize(baseline, args.seed, args.population, args.generations)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    timetable_path = args.output_dir / "final_timetable.csv"
    require_feasible(best.schedule)
    write_timetable(timetable_path, best.schedule)
    exported = read_timetable(timetable_path, baseline)
    final_report = require_feasible(exported)
    final_score = score(exported)
    if best.schedule.teachers != exported.teachers or best.score != final_score or any(
        set(pair) != set(exported.placements[section_id])
        for section_id, pair in best.schedule.placements.items()
    ):
        raise RuntimeError("The exported timetable differs from the GA result.")

    write_history(args.output_dir / "fitness_history.csv", history)
    write_plot(args.output_dir / "fitness.svg", history, baseline_score)
    summary = {
        "data_seed": data_seed,
        "dataset_sha256": hashlib.sha256(args.dataset.read_bytes()).hexdigest(),
        "ga_seed": args.seed,
        "room_closures": sum(len(r.closures) for r in baseline.rooms.values()),
        "rooms_with_closures": sum(bool(r.closures) for r in baseline.rooms.values()),
        "changed_teachers": sum(baseline.teachers[s] != exported.teachers[s] for s in baseline.sections),
        "population_size": args.population,
        "generations": args.generations,
        "baseline": score_summary(baseline_score, baseline_report, baseline),
        "final": score_summary(final_score, final_report, exported),
        "soft_score_reduction": baseline_score.total - final_score.total,
    }
    (args.output_dir / "score_summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Final penalty: {final_score.total}")
    print(f"Professors with a favorite: {len(favorite_professors(baseline))} -> {len(favorite_professors(exported))} / {len(baseline.professors)}")
    print(f"Exported {final_report.sessions_scheduled} sessions with {final_report.total} hard violations.")


if __name__ == "__main__":
    main()
