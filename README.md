# CO3061 HW3 — Genetic Algorithm Timetabling (Bonus)

Requires Python 3.10+; the experiment uses only the standard library.

Run from this folder:

```sh
python main.py --dataset dataset.json --data-seed 42 --seed 42 --population 30 --generations 1000
python -m unittest -v
```

The supplied dataset is fixed and is loaded rather than overwritten. To generate an independent instance, use a new dataset filename. The original legacy JSON format is not supported. The output directory defaults to `outputs/`.

## Contents
- `model.py`, `generate.py`, `fitness.py`, `ga.py`, `main.py`: implementation.
- `dataset_bonus.json`: 480 sections, 60 professors, 35 rooms, 30 closed room/time cells.
- `outputs/final_timetable.csv`: 960 final session rows, with actual assigned professor.
- `outputs/fitness_history.csv`, `outputs/fitness.svg`, `outputs/score_summary.json`: experiment results.
- `test_schedule.py`: regression tests (qualification, room closures, teacher swaps, dataset and CSV round trip).
- `report.pdf`: experimental documentation.

## Results (data seed 42, GA seed 42)
- Favorite coverage: 38/60 to 60/60; favorite penalty 220 to 0.
- Hard violations: 0 throughout the exported baseline and final schedules.
- Total penalty: 1595 to 1264 (20.75% lower).
- A repeat with a different Python hash seed produced byte-identical output files.

In addition to the requested mutation operators, the initial population uses a favorite-aware teacher reassignment heuristic to overcome sparse mutual qualifications. It preserves feasibility and does not change the 35/35/30 mutation-attempt probabilities. Favorite coverage is a soft objective, so other seeds are not guaranteed to reach 60/60.

**Before submitting:** fill in the full names and contribution percentages in the report (not provided), and rename the ZIP according to the assignment instructions (`HW3_YOURNAME.zip`).

To edit group information and regenerate the PDF, edit the group paragraph in `build_report.py`, install the optional report dependencies (`python -m pip install reportlab svglib`), and run `python build_report.py`. These packages are not needed to run the GA or tests.
