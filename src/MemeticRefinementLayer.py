import random
import time
import FitnessEngine
import DataModels
import GlobalConfiguration

def session_has_conflicts(session, schedule):
    for other_session in schedule:
        if other_session is session:
            continue
        same_day = (other_session.timeslot.day == session.timeslot.day)
        same_time = (other_session.timeslot.time_range == session.timeslot.time_range)
        if not (same_day and same_time):
            continue
        same_room = (other_session.room.name == session.room.name)
        same_lecturer = (other_session.lecturer.name == session.lecturer.name)
        common_group = (FitnessEngine.has_common_student_group(other_session.course,session.course))
        if same_room or same_lecturer or common_group:
            return True
    return False

def deep_copy_schedule(schedule):
    cloned = []
    for s in schedule:
        cloned_session = DataModels.ScheduleSession(s.course, session_type=getattr(s, 'session_type', 'Lecture'), 
            room=s.room,lecturer=s.lecturer,timeslot=s.timeslot)
        cloned.append(cloned_session)
    return cloned

def get_score(schedule):
    fit, conflicts, soft = FitnessEngine.calculate_fitenss(schedule)
    return conflicts, soft

def apply_memetic_local_search(individual_schedule, rooms_list, timeslots_list, max_passes=10, history=None):
    refined_schedule = deep_copy_schedule(individual_schedule)
    current_score = FitnessEngine.calculate_fitness(refined_schedule)[0]
    improved = False
    for _ in range(max_passes):
        improved = False
        for i in range(len(refined_schedule)):
            session = refined_schedule[i]
            original_slot = session.timeslot
            original_room = session.room
            best_slot = original_slot
            best_room = original_room
            best_score = current_score
            for alt_slot in timeslots_list:
                if alt_slot == original_slot:
                    continue
                session.timeslot = alt_slot
                candidate_score = FitnessEngine.calculate_fitness(refined_schedule)[0]
                if candidate_score > best_score:
                    best_score = candidate_score
                    best_slot = alt_slot
                    best_room = original_room
                session.timeslot = original_slot
            for alt_room in rooms_list:
                if alt_room == original_room:
                    continue
                session.room = alt_room
                candidate_score = FitnessEngine.calculate_fitness(refined_schedule)[0]
                if candidate_score > best_score:
                    best_score = candidate_score
                    best_slot = original_slot
                    best_room = alt_room
                session.room = original_room
                
            if best_score > current_score:
                session.timeslot = best_slot
                session.room = best_room
                current_score = best_score
                improved = True
        if improved and history is not None:
            history.append(current_score)
        if not improved:
            break
    return refined_schedule
                
def sessions_in_conflict(schedule):
    buckets = {}
    for index, session in enumerate(schedule):
        buckets.setdefault((session.timeslot.day, session.timeslot.time_range), []).append(index)

    in_conflict = set()
    for indexes in buckets.values():
        for a in range(len(indexes)):
            for b in range(a + 1, len(indexes)):
                x, y = schedule[indexes[a]], schedule[indexes[b]]
                same_lecturer = (x.lecturer is not None and y.lecturer is not None
                                 and x.lecturer.name == y.lecturer.name)
                if (x.room.name == y.room.name or same_lecturer
                        or FitnessEngine.has_common_student_group(x.course, y.course)):
                    in_conflict.update((indexes[a], indexes[b]))
    for index, session in enumerate(schedule):
        if sum(FitnessEngine.session_violations(session).values()) > 0:
            in_conflict.add(index)
    return in_conflict



def budgeted_local_search(individual, rooms_list, timeslots_list, max_evals):
    refined = deep_copy_schedule(individual)
    current_score = FitnessEngine.calculate_fitness(refined)[0]
    evals = 1

    conflicting = sessions_in_conflict(refined)
    order = [i for i in range(len(refined)) if i in conflicting]
    others = [i for i in range(len(refined)) if i not in conflicting]
    random.shuffle(order)
    random.shuffle(others)

    for index in order + others:
        if evals >= max_evals or current_score >= 1.0:
            break
        session = refined[index]
        original_slot, original_room = session.timeslot, session.room
        moves = [("slot", t) for t in timeslots_list if t is not original_slot]
        moves += [("room", r) for r in rooms_list
                  if r is not original_room and FitnessEngine.room_type_ok(session.session_type, r)]
        random.shuffle(moves)

        for kind, value in moves:
            if evals >= max_evals:
                break
            if kind == "slot":
                session.timeslot = value
            else:
                session.room = value
            score = FitnessEngine.calculate_fitness(refined)[0]
            evals += 1
            if score > current_score:
                current_score = score
                break
            session.timeslot, session.room = original_slot, original_room

    return refined, current_score, evals



def run_memetic_algorithm(courses_list, rooms_list, lecturers_list, timeslots_list, generations=None):
    from PureGAEngine import initialize_population, select_parent, crossover, mutate, clone_individual

    start_time = time.time()
    max_generations = generations or getattr(GlobalConfiguration, "MA_GENERATIONS", GlobalConfiguration.MAX_GENERATIONS)
    ls_individuals = getattr(GlobalConfiguration, "MA_LS_INDIVIDUALS", 1)
    ls_evals = getattr(GlobalConfiguration, "MA_LS_EVALS", 200)

    current_population = initialize_population(courses_list, rooms_list, lecturers_list, timeslots_list)
    best_ever_individual = None
    best_ever_fitness = -1
    history = []
    evaluations = 0

    for generation in range(1, max_generations + 1):
        scored_population = []
        for ind in current_population:
            fit, conf, sof = FitnessEngine.calculate_fitness(ind)
            evaluations += 1
            scored_population.append({"individual": ind, "fitness": fit, "conflicts": conf, "soft": sof})
        scored_population.sort(key=lambda x: x["fitness"], reverse=True)

        for entry in scored_population[:ls_individuals]:
            improved, improved_fit, used = budgeted_local_search(
                entry["individual"], rooms_list, timeslots_list, ls_evals)
            evaluations += used
            if improved_fit > entry["fitness"]:
                fit, conf, sof = FitnessEngine.calculate_fitness(improved)
                evaluations += 1
                entry.update({"individual": improved, "fitness": fit, "conflicts": conf, "soft": sof})
        scored_population.sort(key=lambda x: x["fitness"], reverse=True)

        generation_best = scored_population[0]
        history.append(generation_best["fitness"])
        if generation_best["fitness"] > best_ever_fitness:
            best_ever_fitness = generation_best["fitness"]
            best_ever_individual = clone_individual(generation_best["individual"])

        next_population = [clone_individual(x["individual"])
                           for x in scored_population[:GlobalConfiguration.ELITISM_COUNT]]
        while len(next_population) < GlobalConfiguration.POPULATION_SIZE:
            p1 = select_parent(scored_population)
            p2 = select_parent(scored_population)
            c1, c2 = crossover(p1, p2)
            mutate(c1, rooms_list, timeslots_list)
            mutate(c2, rooms_list, timeslots_list)
            next_population.extend([c1, c2])
        current_population = next_population[:GlobalConfiguration.POPULATION_SIZE]

    return best_ever_individual, history, time.time() - start_time, evaluations