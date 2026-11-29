# Class Scheduling Using a Genetic Algorithm

**Course:** CO3061 – Introduction to Artificial Intelligence  
**Assignment:** Homework 3  
**Institution:** Ho Chi Minh City University of Technology (HCMUT), VNU-HCM

## Abstract

This project addresses the university class timetabling problem using a feasibility-preserving genetic algorithm (GA). The problem consists of assigning 960 weekly teaching sessions belonging to 480 sections of 60 courses to 35 classrooms and 60 professors over five teaching days. The algorithm optimizes professor timetable compactness, morning/afternoon consistency, classroom size matching, and professor course preferences while satisfying all hard constraints.

The implementation also covers the two bonus requirements: allowing each professor to teach at least one of their three favorite courses, and prohibiting assignments outside their qualified course list. A third extension introduces synthetic classroom closures representing maintenance, examination reservations, or other departmental uses. The teacher assigned to each section is part of the chromosome rather than a fixed property of the course.

For the reported experiment, a fixed dataset generated with seed 42 was optimized using a population of 30 individuals over 1,000 generations with GA seed 42. The total penalty decreased from **1,595 to 1,092**, an improvement of **31.54%**. Favorite-course coverage increased from **38/60 to 60/60 professors**, and all 960 sessions in the final exported timetable satisfy every implemented hard constraint. The result is the best solution found in the experiment, not a proof of global optimality.

## 1. Problem formulation

### 1.1. Objective

University timetabling is a combinatorial optimization problem involving limited classrooms, shared teaching staff, room capacity categories, and restrictions on when classes may occur. Assignments are interdependent: changing a single lecture may create a room conflict, a professor conflict, or an invalid separation between the two sessions of a section.

The objective is to find a complete feasible weekly schedule and minimize its soft-constraint penalty. In particular, a solution must:

- Assign every section exactly two sessions on non-adjacent days.
- Assign a suitable and available classroom to each session.
- Assign one qualified professor to both sessions of each section without exceeding their weekly teaching limit.
- Avoid collisions among classroom bookings and professor bookings.
- Improve timetable quality and satisfy as many professor preferences as possible.

A genetic algorithm is used because it can explore a large discrete solution space through a population of candidate schedules. Instead of generating arbitrary infeasible chromosomes and penalizing them, the implementation starts from a feasible schedule and allows only feasible modifications.

### 1.2. Sets and notation

| Symbol | Meaning |
| --- | --- |
| $C$ | Set of courses, `c01`–`c60` |
| $S$ | Set of sections, eight per course |
| $P$ | Set of professors, `p01`–`p60` |
| $R$ | Set of classrooms, `rm01`–`rm35` |
| $D$ | Teaching days, indexed 0–4 (Monday–Friday) |
| $T$ | Daily timeslots, indexed 1–6 |
| $c(s)$ | Course associated with section $s$ |
| $q(s)$ | Registration size category of section $s$ |
| $u(r)$ | Size category of room $r$ |
| $Q_p$ | Courses that professor $p$ is qualified to teach |
| $F_p$ | Three favorite courses of professor $p$, a subset of $Q_p$ |
| $U_r$ | Set of closed (day, slot) pairs for classroom $r$ |
| $p_s$ | Professor assigned to section $s$ |
| $(d_{s,i},t_{s,i},r_{s,i})$ | Day, slot and room for session $i$ of section $s$, where $i=1,2$ |

The course and registration size of a section are immutable dataset attributes. Its teacher and two placements are decision variables. The two sessions may take place in different classrooms and at different timeslots, provided all hard constraints are met.

## 2. Dataset configuration

### 2.1. Instance parameters

The experiment uses `dataset.json`, a persisted synthetic instance generated with a deterministic pseudo-random number generator.

| Parameter | Configuration |
| --- | --- |
| Dataset filename | `dataset.json` |
| Dataset generation seed | 42 |
| Number of courses | 60 |
| Sections per course | 8 |
| Total sections | 480 |
| Sessions per section | 2 |
| Total sessions | 960 |
| Number of professors | 60 |
| Number of teaching days | 5 (Monday–Friday) |
| Timeslots per day | 6 |
| Morning slots | 1, 2, 3 |
| Afternoon slots | 4, 5, 6 |
| Number of classrooms | 35 |
| Room and section size categories | 0 = small; 1 = average; 2 = large |
| Maximum weekly sessions per professor | 20 (equivalent to 10 complete sections) |
| Qualified courses per professor | 6 (own course and 5 other distinct courses) |
| Favorite courses per professor | 3 distinct courses sampled from the qualified list |
| Closed room/time cells | 30 |
| Rooms affected by closures in this instance | 21 of 35 |

There are $35\times5\times6=1,050$ potential room/time cells. After 30 closures, 1,020 remain available. Scheduling 960 sessions therefore requires approximately 94.12% of available room/time capacity, leaving only 60 unused available cells. This is a relatively dense scheduling instance; unconstrained random assignments are likely to cause conflicts.

The distribution of the actual generated size categories is:

| Size category | Rooms | Sections |
| --- | ---: | ---: |
| 0 – Small | 12 | 358 |
| 1 – Average | 12 | 103 |
| 2 – Large | 11 | 19 |
| **Total** | **35** | **480** |

These are categorical sizes, not numbers of students or seats. The room distribution is approximately balanced by construction; section sizes are sampled conditional on the baseline rooms, so the section distribution is not uniform. This avoids creating a dataset without a known feasible timetable but also biases the instance toward smaller sections.

### 2.2. Feasible baseline generation

`generate.py` constructs the initial timetable before the GA runs. The steps are as follows:

1. Create 35 classrooms, cycling through size categories 0, 1 and 2, then shuffle the sizes using the dataset seed.
2. Create 60 courses, each containing eight sections. Assign successive sections cyclically to one of the five non-adjacent day pairs below.
3. For each day, distribute its sections across the six timeslots by taking every sixth entry in the ordered section list. This produces 32 sessions per timeslot. Sample 32 distinct classrooms for each day/slot combination to prevent room collisions.
4. For each section, choose its registration size uniformly from 0 to the smaller of its two assigned room sizes. Both initial rooms therefore fit the section.
5. Select 30 unused room/time cells as classroom closures. Since no initial session occupies these cells, the baseline remains feasible.
6. Create a professor for every course, including that course in the professor's qualified list, and sample five other distinct courses. Sample three favorites from these six courses.
7. Assign professor `pXX` to the eight sections of course `cXX`, then validate the complete schedule using `require_feasible`.

| Day pair | Day indices | Number of sections |
| --- | --- | ---: |
| Monday / Wednesday | (0, 2) | 96 |
| Wednesday / Friday | (2, 4) | 96 |
| Tuesday / Friday | (1, 4) | 96 |
| Tuesday / Thursday | (1, 3) | 96 |
| Monday / Thursday | (0, 3) | 96 |

Each day appears in two groups, resulting in 192 sessions per day and 32 per timeslot in the baseline. The course-ordered distribution prevents professors from receiving simultaneous sessions; the complete timetable is also checked explicitly. Each professor initially teaches eight sections or 16 sessions, which is below the limit of 20 sessions.

The baseline is feasible by construction and validation, but its room choices and teaching preferences are not optimized. In particular, a professor's own course is guaranteed to be qualified, but it is not guaranteed to be a favorite.

### 2.3. Professor qualifications and preferences

The `Professor` record contains the professor ID, six qualified courses and three favorites. Qualification is a hard constraint; preference is a soft objective. A professor can teach different qualified courses across their assigned sections, while each individual section still has exactly one professor for both lectures.

For example, the actual dataset contains the following record:

```json
{
  "professor_id": "p01",
  "qualified_courses": ["c01", "c05", "c06", "c21", "c24", "c34"],
  "favorite_courses": ["c21", "c34", "c01"]
}
```

The professor may teach any of the six listed courses. Teaching at least one section of `c21`, `c34` or `c01` satisfies the favorite-course objective. Although the list contains three entries, the current fitness function treats all three favorites equally; it does not distinguish first, second and third preference ranks.

### 2.4. Classroom availability

The classroom closure extension models unavailable classrooms at specific times, rather than merely reducing room count. A closure is a pair `[day, slot]` attached to a room. For example, the actual record for `rm05` is:

```json
{
  "room_id": "rm05",
  "size": 1,
  "closures": [[1, 1], [3, 4]]
}
```

This room cannot be used on Tuesday at slot 1 or Thursday at slot 4. These synthetic closures represent plausible availability restrictions; they are not measured maintenance or booking records from a real university.

The generator creates closures only in unoccupied baseline cells. During optimization, however, candidate placements may attempt to use these cells. `Room.is_available()` and `WorkingSchedule.try_replace()` reject such changes, and the final validator independently checks room availability.

### 2.5. JSON structure and persistence

| Field in `dataset.json` | Contents |
| --- | --- |
| `data_seed` | Seed used to generate the dataset |
| `rooms` | Room IDs, sizes and closure lists |
| `sections` | Section IDs, course IDs and registration size categories |
| `professors` | Professor IDs, qualified courses and favorite courses |
| `teachers` | Initial mapping from section ID to professor ID |
| `baseline` | Initial mapping from section ID to its two session placements |

Example excerpts from the dataset (individual fields, not a complete valid dataset):

```json
{
  "data_seed": 42,
  "sections": [
    {"section_id": "c01-s01", "course_id": "c01", "registration_size": 1}
  ],
  "teachers": {"c01-s01": "p01"},
  "baseline": {
    "c01-s01": [
      {"day": 0, "slot": 1, "room_id": "rm22"},
      {"day": 2, "slot": 1, "room_id": "rm16"}
    ]
  }
}
```

The dataset file is created only if the requested path does not exist; an existing file is loaded without being overwritten. Thus the problem instance and raw baseline remain fixed across GA experiments. The SHA-256 of the dataset bytes used for the reported results is:

```text
2041e0bfaaf0e297e0fa9625f8a30ea7267d80ab1c0aeb20657486fe1985f996
```

## 3. Hard constraints

Hard constraints define feasibility. Any violation invalidates a schedule; it is not traded against the soft fitness score.

| Constraint | Mathematical or logical condition | Validator field(s) |
| --- | --- | --- |
| Complete section coverage | Every known section is scheduled exactly once as a pair of sessions; no unknown sections | `missing_sections`, `unknown_sections`, `wrong_session_counts` |
| Valid times | $d_{s,i}\in D$, $t_{s,i}\in T$ | `invalid_times` |
| Non-adjacent days | $\lvert d_{s,1}-d_{s,2}\rvert\geq2$ | `non_separated_days` |
| No simultaneous sessions of a section | Its two day/slot pairs must differ | `simultaneous_section_sessions` |
| Valid classroom and sufficient size | $r_{s,i}\in R$, $u(r_{s,i})\geq q(s)$ | `unknown_rooms`, `undersized_rooms` |
| Classroom availability | $(d_{s,i},t_{s,i})\notin U_{r_{s,i}}$ | `room_unavailable` |
| No classroom double-booking | Each $(d,t,r)$ appears at most once | `room_collisions` |
| Valid professor assignment | Every section has one known professor and no unknown section has a teacher | `missing_teachers`, `unknown_teacher_sections`, `unknown_teachers` |
| No professor double-booking | Each $(d,t,p)$ appears at most once | `professor_collisions` |
| Weekly professor load | $2\lvert\{s:p_s=p\}\rvert\leq20$ for every $p$ | `professor_sessions_over_limit` |
| Qualification (Bonus 2) | $c(s)\in Q_{p_s}$ for every $s$ | `unqualified_teachers` |

The validator reports counts for each category. The load-violation count measures excess sessions above the limit; qualification violations are counted per section. Counts across categories can overlap, so the total is a diagnostic rather than the number of distinct erroneous sections.

The GA checks feasibility locally before each modification and validates the baseline and final export globally. Given a feasible parent, every accepted modification preserves feasibility.

## 4. Fitness function and soft constraints

The fitness function is a penalty to be minimized. For a feasible schedule $X$:

$$
J(X)=G(X)+B(X)+H(X)+E(X)+10M(X).
$$

The original four soft constraints have unit weight. The favorite-course objective has weight 10. Zero is the theoretical lower bound of the summed penalty, but it need not be attainable for a particular dataset.

### 4.1. Professor timetable compactness

Let $D_p$ be the set of days on which professor $p$ teaches, and let $T_{p,d}$ be the set of occupied slots on teaching day $d$. The implementation counts unused days between the first and last teaching days, plus idle slots between the first and last class on each teaching day:

$$
G(X)=\sum_{p:D_p\ne\varnothing}\left[\max D_p-\min D_p+1-|D_p|+\sum_{d\in D_p}(\max T_{p,d}-\min T_{p,d}+1-|T_{p,d}|)\right].
$$

For example, teaching at slots 1 and 6 on Monday produces four within-day gaps. Teaching only on Monday and Wednesday produces one within-week gap. Time before the first class and after the last class is not penalized. Professors without any assignments contribute zero to this term.

### 4.2. Professor morning/afternoon consistency

A professor should ideally teach in only one half of a given day. Let $I[\cdot]$ denote an indicator that equals 1 when its condition is true and 0 otherwise.

$$
B(X)=\sum_p\sum_{d\in D_p}I[\min T_{p,d}\leq3<\max T_{p,d}].
$$

Each professor-day containing both morning and afternoon classes contributes one point, regardless of how many sessions occur in either half.

### 4.3. Course morning/afternoon consistency

Let $m_c$ and $a_c$ denote the total number of morning and afternoon sessions for course $c$, across all its sections and teachers. The penalty counts the smaller group:

$$
H(X)=\sum_{c\in C}\min(m_c,a_c).
$$

For example, if a course has 12 morning sessions and four afternoon sessions, its contribution is four. The objective does not prescribe morning or afternoon in advance; whichever half contains the majority of sessions becomes the preferred half for that candidate schedule.

### 4.4. Room size matching

Once sufficient room capacity is guaranteed by the hard constraint, the excess size category is penalized:

$$
E(X)=\sum_{s\in S}\sum_{i=1}^{2}(u(r_{s,i})-q(s)).
$$

Assigning a small section to a large room contributes two points per session; assigning it to an average room contributes one point. An exact match contributes zero. This encourages efficient use of large classrooms without ever permitting undersized classrooms.

### 4.5. Professor favorite-course coverage (Bonus 1)

A professor is satisfied if at least one section assigned to them belongs to their favorite list. Define:

$$
z_p(X)=I[\exists s\in S:p_s=p\land c(s)\in F_p],
$$

$$
M(X)=|P|-\sum_{p\in P}z_p(X),\qquad J_{favorite}(X)=10M(X).
$$

The maximum favorite penalty for 60 professors is 600, and the minimum is zero. A professor teaching one favorite section contributes zero, just as a professor teaching several favorite sections does. The design encourages distribution of preferred assignments across professors rather than concentrating all preferred courses among a few people.

**Why weight 10?** The original four penalties sum to 1,375 points in the raw baseline and remain of the order of 1,100 points in the final result. With weight 1, satisfying one additional professor offsets only one ordinary penalty point. Weight 10 makes satisfying one professor comparable to eliminating ten ordinary penalty points, giving the bonus meaningful influence on selection without making it a hard restriction. It is a heuristic design choice, not a statistically tuned or mathematically optimal weight. Because the objective is still weighted rather than lexicographic, full favorite coverage is not guaranteed for every dataset or every generation.

## 5. Genetic algorithm design

### 5.1. Chromosome representation

A chromosome represents the entire timetable. Each gene contains the assigned professor and the two complete session placements of one section:

```text
section_id -> (teacher_id, (day_1, slot_1, room_1), (day_2, slot_2, room_2))
```

In the Python implementation, `Schedule.placements` and `Schedule.teachers` store these two variable parts separately. The room, professor and section dictionaries contain shared fixed dataset information. Removing the teacher from the immutable `Section` record is essential: without this change, a professor could not be reassigned to a different qualified course.

### 5.2. Population initialization

The initial population contains 30 feasible individuals. One is the unchanged baseline. For each of the remaining 29 individuals:

1. Copy the baseline's placement and teacher dictionaries.
2. Invoke the mutation routine 20 times to diversify the schedule.
3. Run the favorite-aware initialization heuristic `seed_favorites`.
4. Evaluate the candidate's total soft penalty.

The heuristic identifies professors with no favorite assignment, shuffles them deterministically using the GA random generator, and tries to transfer a section of a favorite course to each of them. It keeps the section's room and time placements unchanged. A transfer is accepted only if the recipient is qualified, has enough spare teaching capacity, and has no timetable conflict. If the donor already teaches a favorite, the transfer cannot remove their last favorite section.

This heuristic is used only during initialization. It is an additional design decision motivated by the sparsity of mutually qualified professor pairs: a teacher swap alone may not readily reach every professor who lacks a favorite course. The raw baseline remains unchanged for comparison. The heuristic can fail to find an acceptable transfer, so it does not guarantee universal favorite coverage.

### 5.3. Parent selection

Tournament selection with tournament size 3 is used. Three different individuals are sampled from the current population, and the one with the lowest total penalty becomes a parent. This is repeated independently to select the second parent. The two selected parents may be the same individual.

Tournament selection favors better schedules without requiring normalization of fitness values or converting penalties to positive probabilities.

### 5.4. Crossover

The algorithm uses feasibility-aware section-level crossover:

1. Copy parent A into a working child.
2. Randomly select 25% of its section IDs (120 of 480).
3. For each selected section, propose inheriting both placements and the teacher from parent B.
4. Commit the inherited gene only if the replacement preserves all hard constraints; otherwise retain the current gene.

Crossover may inherit only a subset of the sampled genes, because a gene feasible in parent B can collide with the remaining genes of parent A. The feasibility check handles the interactions without needing a separate repair phase. Its limitation is that it may reject beneficial multi-gene combinations that would only be feasible if inherited simultaneously.

### 5.5. Mutation operators

The mutation routine tries up to 24 random proposals and stops after the first accepted modification. Each proposal uses the following probabilities:

| Operator | Probability per attempt | Modification |
| --- | ---: | --- |
| Move | 35% | Change one session's room, or propose a new day, slot and room |
| Session swap | 35% | Exchange a single session placement between two different sections |
| Teacher swap | 30% | Exchange the two sections' teachers and their complete two-session placement bundles |

A move chooses one session and, with equal probability, keeps its current day/slot or samples a random day/slot. It then samples a room. A session swap exchanges two placements while retaining both teachers. Each is checked for capacity, separation, availability and collisions.

The teacher swap is particularly important for the bonus objectives. Suppose section A of course `cA` is taught by professor `pA` with placement bundle `BA`, and section B of course `cB` is taught by `pB` with bundle `BB`:

| Section | Before mutation | After mutation |
| --- | --- | --- |
| A | (`pA`, `BA`) | (`pB`, `BB`) |
| B | (`pB`, `BB`) | (`pA`, `BA`) |

The courses and registration sizes remain attached to their original section IDs. The operator chooses a different-course section whose current teacher is mutually qualified for the exchange. Each teacher retains exactly the same day/slot bookings and number of sessions, and the set of occupied classroom cells is unchanged. This preserves teacher collision freedom, room collision freedom and weekly loads by construction. Nevertheless, a bundle may not fit the newly assigned section's registration size, so the entire exchange is passed through `try_replace` before being committed.

The percentages describe **attempted** mutation types, not the observed distribution of accepted mutations. Different operators have different acceptance rates. A mutation invocation may return without changing the chromosome if all 24 attempts fail.

### 5.6. Atomic replacement and feasibility preservation

`WorkingSchedule` maintains three indexes: occupied room keys `(day, slot, room_id)`, occupied professor keys `(day, slot, professor_id)`, and current professor session loads. Its `try_replace` method:

1. Verifies that every proposed section has exactly two separated placements and a qualified teacher.
2. Checks time validity, room existence, room size and room availability.
3. Computes changes in professor workloads and rejects any load outside the allowed range.
4. Checks that proposed room and professor bookings contain no internal duplicates or conflicts with unaffected sections. Old bookings belonging to replaced sections are excluded from the conflict check.
5. Updates placements, teachers and all indexes together only if every check succeeds.

If a check fails, the working schedule is left unchanged. This atomic behavior is necessary for two-section swaps: applying the first half of a swap before the second could otherwise create a temporary collision.

### 5.7. Elitism and termination

The best individual is copied unchanged into the next generation. The remaining 29 individuals are produced using tournament selection, crossover and two calls to the mutation routine per offspring. Each offspring is evaluated after its mutations.

The process stops after 1,000 generations; no early stopping criterion is used. Elitism ensures the best total penalty cannot increase from generation to generation. Individual penalty components, including favorite coverage, can fluctuate because selection is based on their weighted sum.

### 5.8. Overall algorithm

```text
INPUT: fixed dataset, GA seed, population size N, generations G
OUTPUT: best feasible schedule, best-fitness history

Load or generate dataset and validate baseline
population = [baseline]

Repeat N - 1 times:
    candidate = copy(baseline)
    Invoke mutation 20 times
    Apply favorite-aware initialization
    Evaluate candidate
    Add candidate to population

best = minimum-penalty individual in population
history = [fitness(best)]

For generation = 1 to G:
    next_population = [copy(best)]
    Repeat N - 1 times:
        parent_a = tournament(population, 3)
        parent_b = tournament(population, 3)
        child = feasible_crossover(parent_a, parent_b)
        Invoke mutation twice on child
        Evaluate child
        Add child to next_population
    population = next_population
    best = minimum-penalty individual in population
    Append fitness(best) to history

Validate best, export timetable, reload and verify export
Return best and history
```

### 5.9. Computational considerations

Let $n$ be the number of sections, $N$ the population size and $G$ the number of generations. Each section has two placements. Full scoring and validation scan the placements and teachers, taking approximately $O(n+|P|+|C|)$ time. Crossover samples $n/4$ genes and checks each independently. For a fixed one- or two-section replacement, indexed collision and load checks are small, with average constant-time set and dictionary lookups; teacher-swap candidate discovery additionally scans sections of the relevant qualified courses. The implementation still copies timetable dictionaries and rebuilds indexes for each child, so the overall generational work grows roughly with $GNn$ for this fixed-size scheduling model, excluding variations in candidate discovery and initialization cost. Population storage grows approximately with $Nn$; fixed dataset records are shared.

## 6. Implementation organization

| File | Responsibility |
| --- | --- |
| `model.py` | Defines `Room`, `Section`, `Professor`, `Placement`, `Schedule`, shared constants and basic scheduling rules. |
| `generate.py` | Generates the fixed feasible instance, synthetic closures, qualifications and preferences; saves and loads JSON. |
| `fitness.py` | Checks hard constraints and evaluates all five soft penalties; measures favorite coverage. |
| `ga.py` | Implements indexed feasibility checks, initialization, tournament selection, crossover, three mutation operators and elitism. |
| `main.py` | Parses configuration, runs optimization, validates exports, writes CSV/JSON/SVG results. |
| `test_schedule.py` | Tests dataset generation, forbidden teacher assignments, room closures, mutation and crossover feasibility, final CSV round-trip. |
| `dataset.json` | Fixed experiment instance and raw baseline. |
| `outputs/final_timetable.csv` | Final schedule, one row per session. |
| `outputs/fitness_history.csv` | Best total penalty and component scores per generation, including generation 0. |
| `outputs/fitness.svg` | Convergence plot with raw baseline as a reference line. |
| `outputs/score_summary.json` | Seeds, dataset hash, configuration, hard/soft metrics and comparison results. |

The experiment uses Python 3.10 or newer and the standard library. The fitness plot is produced directly as SVG, so external plotting packages are not necessary.

## 7. Experimental setup

### 7.1. GA configuration

| Parameter | Value |
| --- | --- |
| Data seed | 42 |
| GA seed | 42 |
| Population size | 30 |
| Generations | 1,000 |
| Tournament size | 3 |
| Elite individuals per generation | 1 |
| Initial mutation calls per non-baseline individual | 20 |
| Favorite-aware initialization | Enabled |
| Crossover sampling fraction | 25% of sections |
| Mutation calls per offspring | 2 |
| Maximum attempts per mutation call | 24 |
| Mutation attempt probabilities | 35% move / 35% session swap / 30% teacher swap |
| Favorite penalty weight | 10 |

The optimization command is:

```bash
python main.py --dataset dataset.json --data-seed 42 --seed 42 --population 30 --generations 1000 --output-dir outputs
```

Two different random seeds serve different purposes. The data seed controls the problem instance when creating a new JSON file; the GA seed controls stochastic decisions during optimization. Changing the data seed while loading an existing file does not alter that file or its baseline.

### 7.2. Baseline, generation 0 and final schedule

These three stages must be distinguished when interpreting the results:

- **Raw baseline:** the original feasible timetable stored in `dataset.json`, before population initialization or optimization.
- **Generation 0:** the best individual among the 30 initialized population members, after mutations and the favorite-aware heuristic have already been applied to the non-baseline candidates.
- **Final:** the best individual after 1,000 generations, reloaded from the exported timetable and independently validated.

Generation 0 is not the raw baseline. The graph's first GA point is therefore lower than the baseline reference line.

## 8. Results and analysis

### 8.1. Fitness comparison

| Soft penalty | Raw baseline | Generation 0 | Final (generation 1000) | Baseline-to-final reduction |
| --- | ---: | ---: | ---: | ---: |
| Professor gaps | 232 | 246 | 134 | 98 |
| Professor split days | 220 | 218 | 160 | 60 |
| Course half-day mismatches | 272 | 272 | 199 | 73 |
| Room size excess | 651 | 651 | 599 | 52 |
| Favorite penalty (weighted) | 220 | 0 | 0 | 220 |
| **Total penalty** | **1,595** | **1,387** | **1,092** | **503** |

The overall reduction is:

$$
\frac{1595-1092}{1595}\times100\%=31.54\%.
$$

The original four soft penalties alone decrease from 1,375 to 1,092 (283 points, approximately 20.58%). The favorite penalty contributes the remaining 220 points of improvement. Thus, the reported overall improvement includes both the added favorite objective and improvements to the original objectives.

Initialization reduces the penalty by 208 points compared with the raw baseline, while the subsequent 1,000 generations reduce it by another 295 points (approximately 21.27% relative to generation 0). The professor-gap penalty initially increases from 232 to 246, illustrating that improvements in the weighted objective may temporarily come at the expense of another component. All five components are lower in the final timetable than in the raw baseline.

### 8.2. Convergence

![Best fitness by generation, including baseline reference](outputs/fitness.svg)

*Figure 1. Best total soft penalty over the course of the experiment.*

| Generation | Best total penalty | Favorite penalty |
| ---: | ---: | ---: |
| Raw baseline | 1,595 | 220 |
| 0 | 1,387 | 0 |
| 10 | 1,367 | 0 |
| 25 | 1,348 | 0 |
| 50 | 1,307 | 0 |
| 100 | 1,264 | 0 |
| 250 | 1,197 | 0 |
| 500 | 1,144 | 0 |
| 750 | 1,114 | 0 |
| 1000 | 1,092 | 0 |

The best total penalty decreases over the search, as expected under elitism. The convergence history records the best individual of each generation rather than the mean or worst population fitness. The best individual's favorite penalty is not always zero: for example, generation 6 has a favorite penalty of 10 and a lower total of 1,381, followed by restoration to zero at generation 7. This demonstrates that favorite coverage is a soft objective even when a fully satisfied individual has already been discovered.

### 8.3. Bonus requirement 1: favorite-course coverage

| Metric | Baseline | Final |
| --- | ---: | ---: |
| Professors with at least one favorite section | 38 | 60 |
| Professors without a favorite section | 22 | 0 |
| Favorite coverage | 63.33% | 100% |
| Sections assigned to a professor who lists their course as a favorite | 304 | 300 |
| Weighted favorite penalty | 220 | 0 |

The final timetable satisfies the intended bonus target for every professor. The number of favorite-assigned sections actually decreases slightly (304 to 300), while professor coverage increases. This is consistent with the objective: the penalty rewards giving each professor at least one favorite section, not maximizing the total number of such sections.

A total of 115 out of 480 sections (23.96%) have a different assigned teacher from the baseline. This count reflects the final assignment compared with the initial one, not the number of accepted teacher swaps during optimization.

### 8.4. Hard-constraint verification and Bonus 2

| Hard-constraint category | Baseline violations | Final violations |
| --- | ---: | ---: |
| Missing sections | 0 | 0 |
| Unknown sections | 0 | 0 |
| Wrong session counts | 0 | 0 |
| Invalid times | 0 | 0 |
| Non-separated days | 0 | 0 |
| Simultaneous section sessions | 0 | 0 |
| Unknown rooms | 0 | 0 |
| Undersized rooms | 0 | 0 |
| Room unavailable | 0 | 0 |
| Room collisions | 0 | 0 |
| Professor collisions | 0 | 0 |
| Professor sessions over limit | 0 | 0 |
| Missing teachers | 0 | 0 |
| Unknown teacher sections | 0 | 0 |
| Unknown teachers | 0 | 0 |
| Unqualified teachers | 0 | 0 |
| **Total** | **0** | **0** |

Both schedules contain 480 sections and 960 sessions. The final professor load distribution, computed from the exported CSV, is:

| Weekly sessions per professor | Baseline professors | Final professors |
| ---: | ---: | ---: |
| 12 | 0 | 4 |
| 14 | 0 | 13 |
| 16 | 60 | 28 |
| 18 | 0 | 9 |
| 20 | 0 | 6 |
| **Total professors** | **60** | **60** |

The maximum final load is exactly 20, and every professor receives at least 12 sessions in this run. The latter is an observed outcome, not an imposed minimum-load constraint. All professors teach only courses from their qualified lists, satisfying Bonus 2 as a hard constraint.

### 8.5. Classroom closure extension

All 30 generated room/time closures are active restrictions on the final timetable, and none is used by a final session. The remaining 1,020 room/time cells accommodate all 960 sessions. Room closure feasibility is additionally demonstrated by a regression test that proposes a placement in an otherwise suitable closed classroom, verifies rejection by `try_replace`, then deliberately inserts the placement and confirms that the full validator reports `room_unavailable`.

Zero violations therefore reflect both a feasible result and a tested enforcement mechanism, rather than an empty set of room closures.

### 8.6. Final timetable example

The complete final timetable is available in [final_timetable.csv](outputs/final_timetable.csv). Each row contains the section ID, course ID, professor ID, session number, day, timeslot, room ID, section size and room size.

The following actual example illustrates a change in teacher and placements:

| Schedule | Section | Professor | Session | Day | Slot | Room |
| --- | --- | --- | ---: | --- | ---: | --- |
| Baseline | c01-s05 | p01 | 1 | Monday | 2 | rm06 |
| Baseline | c01-s05 | p01 | 2 | Thursday | 2 | rm02 |
| Final | c01-s05 | p34 | 1 | Wednesday | 1 | rm35 |
| Final | c01-s05 | p34 | 2 | Friday | 3 | rm23 |

Professor `p34` is qualified for `c01`, and `c01` is also one of their three favorite courses. Both final sessions are in the morning and on non-adjacent days. The final classrooms have size categories 1 and 0, respectively, and both accommodate the section's registration size category of 0. This comparison illustrates the flexibility of the chromosome; it does not identify which specific genetic operator produced the final assignment.

## 9. Testing, verification and reproducibility

### 9.1. Regression tests

All five regression tests passed:

| Test | What it verifies |
| --- | --- |
| `test_dataset` | Correct instance sizes, qualifications, favorite subsets, closures, baseline feasibility, deterministic JSON generation and save/load equality. |
| `test_unqualified_rejected` | Atomic rejection of an unqualified teacher and detection by the full validator. |
| `test_closed_room_rejected` | Atomic rejection of a closed-room placement and detection by the full validator. |
| `test_teacher_swap_and_mutations` | Preservation of room/professor occupancy and loads under teacher swapping, feasibility after 150 mutation calls, and crossover/load-index consistency. |
| `test_final_csv` | Feasibility of the saved final 960 sessions, coverage of all 60 professors, zero favorite penalty and CSV round-trip equality. |

The tests can be executed with:

```bash
python -m unittest -v
```

### 9.2. Export validation

`main.py` validates the final in-memory candidate, writes `final_timetable.csv`, reloads the actual professor and session placements from the file, and validates and scores the reconstructed schedule. The reader rejects inconsistent professor IDs between the two rows belonging to the same section. The exported teacher mapping, placement pairs and fitness breakdown must agree with the GA result, otherwise execution raises an error.

This comparison guards against losing teacher assignments during CSV serialization. It uses the fixed dataset as the authority for course IDs and size attributes; it does not independently authenticate every redundant descriptive CSV field.

### 9.3. Determinism

The implementation uses dedicated `Random(seed)` instances and sorts set-derived collections before randomized iteration or serialization where ordering would affect reproducibility. Existing datasets are never overwritten. Repeating the experiment with a different Python hash seed produced byte-identical result files. The dataset SHA-256 and experiment configuration are saved in `score_summary.json` to support replication. Exact output equivalence is expected under the same implementation and compatible Python environment, rather than guaranteed across every Python version or modified input.

## 10. Running the experiment with another dataset

To reproduce the reported run:

```bash
python main.py --dataset dataset.json --data-seed 42 --seed 42 --population 30 --generations 1000 --output-dir outputs
```

To generate and optimize an independent dataset with another seed, use a new filename and output directory:

```bash
python main.py --dataset dataset_123.json --data-seed 123 --seed 42 --population 30 --generations 1000 --output-dir outputs_123
```

To test another GA seed on the same fixed dataset without changing its baseline:

```bash
python main.py --dataset dataset.json --seed 99 --population 30 --generations 1000 --output-dir outputs_seed99
```

A custom dataset must use the JSON structure described in Section 2, including professors, qualification lists, three distinct favorite courses per professor, initial teacher assignments and a feasible baseline. The current loader requires exactly six distinct qualified courses per professor, and the GA assumes qualified/favorite course IDs correspond to courses in the instance. The built-in generator uses fixed problem sizes, so changing the counts or number of closures requires modifying its configuration and verifying feasibility.

## 11. Limitations and possible improvements

- **No optimality guarantee.** The GA is a heuristic. The final score of 1,092 is the best observed score for the reported run, not a certified global minimum.
- **Single reported instance and GA seed.** The experiment establishes that all required targets were reached for seed 42. It does not establish average performance or full favorite coverage across arbitrary datasets. A multi-seed evaluation should report mean, best, worst and variability of fitness and favorite coverage under the same search budget.
- **Favorite weighting.** Weight 10 is justified heuristically but has not been tuned through a systematic experiment. A sensitivity study comparing weights such as 1, 5, 10 and 20 could quantify trade-offs. A lexicographic objective could prioritize full favorite coverage more strictly if required.
- **Synthetic and baseline-dependent data.** Registration sizes and closures are generated around a feasible baseline, which biases the size distribution and excludes closures that invalidate the initial schedule. Independently sampled real-world closures or registration sizes would require a more general feasible initialization or repair method.
- **Restricted feasible search.** The rejection-based crossover and mutations may struggle in a dense instance. Larger coordinated moves, multi-section teacher reassignment cycles, or a local improvement stage could expand the reachable search space.
- **Preference ranking and additional constraints.** All three favorites are treated equally. The model does not include student-cohort conflicts, professor unavailability, travel time between buildings, or preferences for specific timeslots. These could be incorporated when suitable data are available.

These are future extensions, not features implemented or evaluated in the reported experiment.

## 12. Conclusion

The feasibility-preserving genetic algorithm successfully produces a complete weekly timetable for 60 courses, 480 sections, 960 sessions, 60 professors and 35 classrooms. Dynamic teacher assignments allow professor preferences and qualifications to be considered directly during initialization and genetic operations. Room availability is enforced with 30 synthetic closure events.

The reported final solution has zero hard violations and achieves all 60 professors receiving at least one favorite course. The weighted fitness penalty improves from 1,595 to 1,092 (31.54%), with improvements in all five soft-constraint categories relative to the raw baseline. The additional reduction from generation 0 to generation 1,000 demonstrates that genetic optimization improves upon the initialized population, rather than relying solely on the feasible baseline or favorite-aware initialization.

The source code, fixed dataset, exported timetable, convergence history and validation summary provide a reproducible basis for examining the solution and conducting further experiments.

## References and supporting artifacts

- CO3061 Homework 3 assignment handout, *Class Scheduling using Genetic Algorithm*.
- Project implementation: `model.py`, `generate.py`, `fitness.py`, `ga.py`, `main.py`, `test_schedule.py`.
- Fixed dataset: `dataset.json` (data seed 42).
- [Final timetable](outputs/final_timetable.csv), [fitness history](outputs/fitness_history.csv), [fitness plot](outputs/fitness.svg), [score summary](outputs/score_summary.json).
