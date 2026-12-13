import random, time, copy
import GlobalConfiguration, FitnessEngine, DataModels



def find_lecturer_by_name(lecturers_list, lecturer_name):
    if isinstance(lecturer_name, (list, tuple)):
        lecturer_name = lecturer_name[0] if lecturer_name else None
    wanted = str(lecturer_name).strip().casefold()
    for lec in lecturers_list:
        if str(getattr(lec, 'name', '')).strip().casefold() == wanted:
            return lec
    raise ValueError(f"Course is assigned to '{lecturer_name}' but no Doctor with that name exists.")



def create_random_individual(courses_list, rooms_list, lecturers_list, timeslots_list):
    individual_sessions = []

    doctors_list = []
    for l in lecturers_list:
        if getattr(l, 'type', None) == "Doctor":
            doctors_list.append(l)

    tas_list = []
    for l in lecturers_list:
        if getattr(l, 'type', None) == "TA":
            tas_list.append(l)

    lecture_halls = []
    for r in rooms_list:
        if getattr(r, 'type', None) == "Lecture Hall":
            lecture_halls.append(r)

    labs_list = [r for r in rooms_list if FitnessEngine.is_lab_room(r)]
    all_rooms = rooms_list

    for course_index, course in enumerate(courses_list):
        if lecture_halls:
            lecture_room = random.choice(lecture_halls)
        else:
            lecture_room = random.choice(all_rooms)

        lecture_timeslot = random.choice(timeslots_list)
        doc_name = course.assigned_lecturer
        assigned_doctor = find_lecturer_by_name(doctors_list, doc_name)
        lecture_session = DataModels.ScheduleSession(
            course = course,
            session_type = "Lecture",
            room = lecture_room,
            lecturer = assigned_doctor,
            timeslot = lecture_timeslot
        )

        individual_sessions.append(lecture_session)

        section_room = random.choice(labs_list) if labs_list else random.choice(all_rooms)
        section_timeslot = random.choice(timeslots_list)

        if len(tas_list) > 0:
            assigned_ta = tas_list[course_index % len(tas_list)]
        else:
            assigned_ta = None

        section_session = DataModels.ScheduleSession(
            course = course,
            session_type = "Section",
            room = section_room,
            lecturer = assigned_ta,
            timeslot = section_timeslot
        )

        individual_sessions.append(section_session)

    return individual_sessions



def initialize_population(courses_list, rooms_list, lecturers_list, timeslots_list):
    population = []
    for i in range(GlobalConfiguration.POPULATION_SIZE):
        ind = create_random_individual(courses_list, rooms_list, lecturers_list, timeslots_list)
        population.append(ind)

    return population



def tournament_selection(scored_population):
    best_competitor = None
    best_score = -1

    for i in range(GlobalConfiguration.TOURNAMENT_SIZE):
        competitor = random.choice(scored_population)
        if competitor['fitness'] > best_score:
            best_score = competitor['fitness']
            best_competitor = competitor['individual']

    return best_competitor


def roulette_selection(scored_population):
    total = sum(x["fitness"] for x in scored_population)
    pick = random.uniform(0, total)
    running = 0.0
    for x in scored_population:
        running += x["fitness"]
        if running >= pick:
            return x["individual"]
    return scored_population[-1]["individual"]


def rank_selection(scored_population):
    n = len(scored_population)
    weights = [n - i for i in range(n)]
    return random.choices(scored_population, weights=weights, k=1)[0]["individual"]


def select_parent(scored_population):
    method = GlobalConfiguration.SELECTION_METHOD
    if method == "roulette":
        return roulette_selection(scored_population)
    if method == "rank":
        return rank_selection(scored_population)
    else:
        return tournament_selection(scored_population)


def clone_individual(individual):
    return [copy.copy(s) for s in individual]




def course_crossover(parent1, parent2):
    if len(parent1) != len(parent2):
        raise ValueError("Parents must have equal length")

    child1 = clone_individual(parent1)
    child2 = clone_individual(parent2)

    courses = list(dict.fromkeys(
        session.course.id for session in parent1
    ))

    selected_courses = set(
        random.sample(courses, len(courses) // 2)
    )

    for i in range(len(parent1)):
        course_id = parent1[i].course.id

        if course_id in selected_courses:
            child1[i] = copy.copy(parent2[i])
            child2[i] = copy.copy(parent1[i])

    return child1, child2


def uniform_crossover(parent1, parent2):
    child1 = clone_individual(parent1)
    child2 = clone_individual(parent2)
    for i in range(len(parent1)):
        if random.random() < 0.5:
            child1[i] = copy.copy(parent2[i])
            child2[i] = copy.copy(parent1[i])
    return child1, child2


def one_point_crossover(parent1, parent2):
    point = random.randint(1, len(parent1) - 1)
    child1 = clone_individual(parent1[:point]) + clone_individual(parent2[point:])
    child2 = clone_individual(parent2[:point]) + clone_individual(parent1[point:])
    return child1, child2


def crossover(parent1, parent2):
    method = GlobalConfiguration.CROSSOVER_METHOD
    if method == "uniform":
        return uniform_crossover(parent1, parent2)
    if method == "one_point":
        return one_point_crossover(parent1, parent2)
    else:
        return course_crossover(parent1, parent2)



def reset_mutation(individual, rooms_list, timeslots_list):
    lecture_halls = [r for r in rooms_list if getattr(r, 'type', None) == "Lecture Hall"]
    labs_list = [r for r in rooms_list if FitnessEngine.is_lab_room(r)]
    for session in individual:
        if random.random() < GlobalConfiguration.MUTATION_RATE:
            if random.random() < 0.5:
                if session.session_type == "Lecture" and lecture_halls:
                    session.room = random.choice(lecture_halls)
                elif session.session_type == "Section" and labs_list:
                    session.room = random.choice(labs_list)
                else:
                    session.room = random.choice(rooms_list)
            else:
                session.timeslot = random.choice(timeslots_list)


def swap_mutation(individual, rooms_list, timeslots_list):
    for i in range(len(individual)):
        if random.random() < GlobalConfiguration.MUTATION_RATE:
            j = random.randrange(len(individual))
            individual[i].timeslot, individual[j].timeslot = individual[j].timeslot, individual[i].timeslot


def mutate(individual, rooms_list, timeslots_list, lecturers_list=None):
    if GlobalConfiguration.MUTATION_METHOD == "swap":
        swap_mutation(individual, rooms_list, timeslots_list)
    else:
        reset_mutation(individual, rooms_list, timeslots_list)

    tas_list = [l for l in (lecturers_list or []) if getattr(l, 'type', None) == "TA"]
    if tas_list:
        for session in individual:
            if session.session_type == "Section" and random.random() < GlobalConfiguration.MUTATION_RATE:
                session.lecturer = random.choice(tas_list)



def run_pure_ga(courses_list, rooms_list, lecturers_list, timeslots_list, generations=None, stop_when_feasible=True):
    start_time = time.time()
    max_generations = generations or GlobalConfiguration.MAX_GENERATIONS
    ga_fitness_history = []
    current_population = initialize_population(courses_list, rooms_list, lecturers_list, timeslots_list)
    best_ever_individual = None
    best_ever_fitness = -1

    for generation in range(1, max_generations + 1):
        scored_population = []
        generation_best_fit = -1
        best_conflicts_in_gen = 0

        for ind in current_population:
            fit, conf, sof = FitnessEngine.calculate_fitness(ind)
            scored_population.append({
                "individual": ind,
                "fitness": fit,
                "conflicts": conf,
                "soft": sof
            })

            if fit > generation_best_fit:
                generation_best_fit = fit
                best_conflicts_in_gen = conf
            
            if fit > best_ever_fitness:
                best_ever_fitness = fit
                best_ever_individual = clone_individual(ind)
    
        ga_fitness_history.append(generation_best_fit)

        if stop_when_feasible and best_conflicts_in_gen == 0:
            break
        
        scored_population.sort(key=lambda x: x["fitness"], reverse=True)
        mu_plus_lambda = (GlobalConfiguration.SURVIVOR_METHOD == "mu_plus_lambda")
        elites_n = GlobalConfiguration.ELITISM_COUNT
        pop_size = GlobalConfiguration.POPULATION_SIZE
        n_offspring = pop_size if mu_plus_lambda else pop_size - elites_n

        offspring = []
        while len(offspring) < n_offspring:
            p1 = select_parent(scored_population)
            p2 = select_parent(scored_population)
            c1, c2 = crossover(p1, p2)
            mutate(c1, rooms_list, timeslots_list)
            mutate(c2, rooms_list, timeslots_list)
            offspring.extend([c1, c2])
        offspring = offspring[:n_offspring]

        if mu_plus_lambda:
            pool = scored_population + [
                {"individual": c, "fitness": FitnessEngine.calculate_fitness(c)[0]} for c in offspring]
            pool.sort(key=lambda x: x["fitness"], reverse=True)
            current_population = [x["individual"] for x in pool[:pop_size]]
        else:
            elites = [clone_individual(x["individual"]) for x in scored_population[:elites_n]]
            current_population = elites + offspring
    
    end_time = time.time()
    exec_time = end_time - start_time

    return best_ever_individual, ga_fitness_history, exec_time
