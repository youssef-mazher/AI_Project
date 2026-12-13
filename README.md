# Faculty Timetable Scheduler: Genetic Algorithm (GA) and Memetic Algorithm (MA)

Course project for **AI310 / CS361 Artificial Intelligence, Fall 2026-2027** (Project 23).

The program builds a weekly timetable for a whole faculty (lecturers, teaching assistants, rooms, labs and courses of several levels and departments) so that there are **no clashes**, and compares two evolutionary approaches on the same problem:

- **GA**: Genetic Algorithm
- **MA**: Memetic Algorithm (the same GA with a local search applied inside every generation)

---

## Table of contents
1. [Features](#features)
2. [Project structure](#project-structure)
3. [Installation](#installation)
4. [Running the application](#running-the-application)
5. [Using the GUI](#using-the-gui)
6. [Input data format](#input-data-format)
7. [Problem model](#problem-model)
8. [Algorithms](#algorithms)
9. [Configuration](#configuration)
10. [Test data](#test-data)
11. [Running experiments from the terminal](#running-experiments-from-the-terminal)
12. [Assumptions and known limitations](#assumptions-and-known-limitations)
13. [Team](#team)

---

## Features
- Editable input tables for **rooms, lecturers and courses**, with validation of every cell.
- **CSV upload** for each table (comma or semicolon separated, UTF-8 / Excel BOM, flexible header names). Invalid files are rejected with a clear message and the table is left unchanged.
- Buttons to **reset** the tables to the default data, **clear all** tables, or **clear a single** table.
- **Run GA** and **Run MA** buttons. The MA button runs both algorithms on the same seed and the same number of generations and shows a comparison.
- Generated timetable grid with **Level** and **Department** filters.
- Convergence charts per generation, conflict details, TA weekly hours and a GA vs MA comparison table.
- The last generated schedule is saved to `saved_schedule.json` and reloaded when the app starts.

## Project structure
```
AI_Project/
├── README.md
├── requirements.txt
├── csv_test_files/            # ready-made CSV files for testing (see below)
│   ├── 1_default_data/        #   same data as the GUI defaults
│   ├── 2_small_custom/        #   small dataset (8 courses)
│   ├── 3_flexible_format/     #   semicolon, lowercase headers, Excel BOM
│   ├── 4_invalid_files/       #   files that must be rejected
│   ├── 5_large_data/          #   larger dataset
│   └── README.txt             #   expected result of every file
└── src/
    ├── project.py                       # Streamlit GUI (entry point)
    ├── DataLoaderGUI.py                 # CSV reading/validation, conversion to objects, time slots
    ├── DataModels.py                    # Course, Room, Lecturer, TimeSlot, ScheduleSession
    ├── FitnessEngine.py                 # hard/soft constraints and the fitness function
    ├── PureGAEngine.py                  # GA: initialisation, selection, crossover, mutation, main loop
    ├── MemeticRefinementLayer.py        # MA: GA loop + budgeted local search
    ├── MemeticPipelineAndComparison.py  # input validation, GA vs MA pipeline, result packages
    ├── GlobalConfiguration.py           # all parameters in one place
    └── saved_schedule.json              # last generated schedule (created automatically)
```

## Installation
Requires **Python 3.10 or newer**.

```bash
# (optional) create a virtual environment
python -m venv venv
# Windows:  venv\Scripts\activate
# Linux/Mac: source venv/bin/activate

pip install -r requirements.txt
```

## Running the application
The modules import each other by name, so start the app **from inside the `src` folder**:

```bash
cd src
streamlit run project.py
```

Streamlit opens the app in the browser (usually at http://localhost:8501).

## Using the GUI
1. **Edit or load the inputs** in the left column: edit the tables directly, or upload a CSV under each table. Use *Reset input tables to defaults*, *Clear ALL input tables* or the per-table *Clear ... table* buttons when needed.
2. Press **Generate Final Optimal Timetable (Run MA)** to run GA and MA on the same seed and compare them, or **Run Genetic Algorithm (GA)** to run the GA alone.
3. Read the results: the timetable (filter by level and department), the convergence charts, the metrics and the GA vs MA comparison.

Clearing or resetting a table also removes the previous result, because it no longer matches the inputs.

## Input data format
All three tables are required. Column names are matched case-insensitively and extra columns are ignored.

| Table | Columns | Rules |
|---|---|---|
| Rooms | `Room Name, Capacity, Type` | Type is `Lecture Hall` or `Lab`; capacity is a positive whole number; names are unique |
| Lecturers | `Name, Type, Max Hours/Day` | Type is `Doctor` or `TA`; Max Hours/Day is 2, 4 or 6; names are unique |
| Courses | `Course Name, Level, Dept, Lecturers` | Level is 1 to 4; Dept is `General`, `CS`, `IS`, `IT` or `AI`; `Lecturers` must be the exact name of a **Doctor** in the Lecturers table |

Example (`courses.csv`):
```csv
Course Name,Level,Dept,Lecturers
CS101 - Introduction to Computer Science,1,General,Dr. Ahmed Hassan
CS201 - Object-Oriented Programming,2,General,Dr. Ahmed Hassan
```

## Problem model
**Time slots.** 5 days (Sunday to Thursday) x 5 two-hour periods (`8-10`, `10-12`, `12-2`, `2-4`, `4-6`) = **25 slots**.

**Sessions.** Every course produces two sessions per week: a **lecture** (2 h, taught by the course's Doctor, in a Lecture Hall) and a **section** (2 h, taught by a TA, in a Lab). The default data (42 courses) therefore gives 84 sessions.

**Chromosome (encoding).** A schedule is a list of sessions, two genes per course. Each gene holds `(course, session type, room, lecturer, time slot)`. The GA searches over the room, the time slot and (for sections) the TA of every gene.

**Hard constraints** (each violation costs 10,000):
- a room cannot host two sessions in the same slot;
- a lecturer or TA cannot teach two sessions in the same slot;
- students of the same group cannot have two sessions in the same slot (a student group is a level + department; `General` courses of a level clash with every department of that level);
- lectures must be in Lecture Halls and sections in Labs;
- lectures must be taught by a Doctor and sections by a TA;
- room capacity must fit the number of students (checked only when a course has a student count, see limitations).

**Soft constraints** (each violation costs 5):
- gaps in a student group's day;
- lecturers working more than their `Max Hours/Day`;
- unbalanced daily load between TAs.

**Fitness.**

```
penalty = 10000 x hard_violations + 5 x soft_violations
fitness = 1 / (1 + penalty)          # 1.0 means a perfect timetable
```

## Algorithms
### Genetic Algorithm (`PureGAEngine.py`)
1. **Initialisation**: random population (rooms of the right type, random slots, TAs assigned round-robin).
2. **Parent selection**: `tournament` (size 3), `roulette` or `rank`.
3. **Crossover**: `course` (swaps all sessions of half of the courses), `uniform` or `one_point`.
4. **Mutation**: `reset` (new random room or slot) or `swap` (exchange the slots of two sessions); sections can also receive a different TA.
5. **Survivors**: `generational` (elites + offspring) or `mu_plus_lambda` (best of parents and offspring together).
6. **Elitism**: the best `ELITISM_COUNT` individuals are copied unchanged.
7. **Stopping**: after `MAX_GENERATIONS`, or earlier in the GA-only mode as soon as a schedule with 0 hard conflicts is found.

### Memetic Algorithm (`MemeticRefinementLayer.py`)
Same loop as the GA (same selection, crossover, mutation and elitism), with one extra step in every generation: a **local search** on the best `MA_LS_INDIVIDUALS` individuals.

- Neighbourhood: move one session to another time slot, or to another room of the correct type.
- Sessions that are involved in conflicts are tried first, then the rest, in random order.
- First-improvement: a move is kept as soon as it improves the fitness.
- Each local search is limited to `MA_LS_EVALS` fitness evaluations.
- The improved individual replaces the original one in the population (Lamarckian learning).

### Fair comparison
The *Run MA* button runs the GA and the MA with the **same random seed** (so they start from the same initial population), the **same number of generations** (`MA_GENERATIONS`) and **without early stopping**, then reports hard conflicts, soft violations, execution time and the number of fitness evaluations for both.

## Configuration
All parameters are in `src/GlobalConfiguration.py`. Restart the app after changing them.

| Parameter | Default | Meaning |
|---|---|---|
| `POPULATION_SIZE` | 50 | individuals per generation |
| `MAX_GENERATIONS` | 300 | generation limit for the GA-only run |
| `MUTATION_RATE` | 0.05 | probability of mutating each session |
| `TOURNAMENT_SIZE` | 3 | competitors in tournament selection |
| `ELITISM_COUNT` | 2 | individuals copied unchanged |
| `HARD_PENALTY_WEIGHT` | 10000 | cost of one hard violation |
| `SOFT_PENALTY_WEIGHT` | 5 | cost of one soft violation |
| `MA_GENERATIONS` | 100 | generations used for the GA vs MA comparison |
| `MA_LS_INDIVIDUALS` | 1 | individuals refined by local search per generation |
| `MA_LS_EVALS` | 100 | fitness evaluations allowed per local search |
| `SELECTION_METHOD` | `"tournament"` | `tournament`, `roulette`, `rank` |
| `CROSSOVER_METHOD` | `"course"` | `course`, `uniform`, `one_point` |
| `MUTATION_METHOD` | `"reset"` | `reset`, `swap` |
| `SURVIVOR_METHOD` | `"generational"` | `generational`, `mu_plus_lambda` |

## Test data
`csv_test_files/` contains ready-made files. Upload the rooms, lecturers and courses file of the same group together. Details and the expected result of each file are in `csv_test_files/README.txt`.

| Folder | Purpose |
|---|---|
| `1_default_data` | same data as the GUI defaults (10 rooms, 12 lecturers, 42 courses) |
| `2_small_custom` | small dataset (4 rooms, 4 lecturers, 8 courses) |
| `3_flexible_format` | semicolon separator, lowercase headers, extra column, Excel BOM |
| `4_invalid_files` | files that must be rejected with an error message |
| `5_large_data` | larger dataset |

## Running experiments from the terminal
To compare parameter settings without the GUI, run this from inside `src` (change a value in `GlobalConfiguration` between runs, or set it in code as shown):

```python
import random
import pandas as pd
import DataLoaderGUI as D
import PureGAEngine as P
import MemeticRefinementLayer as M
import FitnessEngine as F
import GlobalConfiguration as G

base = "../csv_test_files/1_default_data/"
rooms = D.parse_rooms_from_gui(pd.read_csv(base + "rooms.csv"))
lecturers = D.parse_lecturers_from_gui(pd.read_csv(base + "lecturers.csv"))
courses = D.parse_courses_from_gui(pd.read_csv(base + "courses.csv"))
slots = D.generate_all_timeslots()

G.SELECTION_METHOD = "rank"          # example: change one parameter at a time

for seed in range(5):                # same seeds for every setting
    random.seed(seed)
    ind, history, seconds = P.run_pure_ga(courses, rooms, lecturers, slots,
                                          generations=100, stop_when_feasible=False)
    _, hard, soft = F.calculate_fitness(ind)
    print("GA", seed, "hard", hard, "soft", soft, round(seconds, 1), "s")

    random.seed(seed)
    ind, history, seconds, evals = M.run_memetic_algorithm(courses, rooms, lecturers, slots,
                                                           generations=100)
    _, hard, soft = F.calculate_fitness(ind)
    print("MA", seed, "hard", hard, "soft", soft, round(seconds, 1), "s", evals, "evaluations")
```

## Assumptions and known limitations
- Every course has **4 weekly hours**: one 2-hour lecture and one 2-hour section.
- Students are modelled as **groups** (level + department), not individually. The input does not contain student enrolment, so the room-capacity check is implemented but inactive (a course without a student count always fits).
- Sections are assumed to be split into lab-sized groups.
- Lectures are always taught by the Doctor written in the courses table; only TAs are chosen by the algorithm.
- The MA is slower than the GA per generation because of the extra fitness evaluations used by the local search.

## Team
| Name | University ID | Level | Department / Section | Contribution |
|---|---|---|---|---|
| | | | | |
| | | | | |
| | | | | |
| | | | | |
