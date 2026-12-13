import pandas as pd
import DataModels , GlobalConfiguration  

# Convert the text entered by the user into a list
def parse_string_to_list(text_input):

    if text_input is None:
        return []

    if isinstance(text_input, list): # It checks the data type
        return text_input

    if pd.isna(text_input) or str(text_input).strip() == "":
        return []

    return [item.strip()
        for item in str(text_input).split(",")
        if item.strip()]

# Converting room and laboratory data from a GUI table into Room Objects
def parse_rooms_from_gui(rooms_df):

    rooms_list = []
    for _, row in rooms_df.iterrows():
        if pd.notna(row["Room Name"]) and str(row["Room Name"]).strip():
            room_obj = DataModels.Room(
                name = row["Room Name"],
                capacity = int(row["Capacity"]),
                type = row["Type"])
            rooms_list.append(room_obj)
    return rooms_list

# Converting data for professors and teaching assistants into Lecturer objects
def parse_lecturers_from_gui(lecturers_df):

    lecturers_list = []
    for _, row in lecturers_df.iterrows():
        if pd.notna(row["Name"]) and str(row["Name"]).strip():
            lecturer_obj = DataModels.Lecturer(
                name = row["Name"],
                type = row["Type"],
                max_hours_per_day = int(row["Max Hours/Day"]))
            lecturers_list.append(lecturer_obj)
    return lecturers_list

# Converting the course schedule into Course Objects
def parse_courses_from_gui(courses_df):
    courses_list = []
    for index, row in courses_df.iterrows():
        if pd.notna(row["Course Name"]) and str(row["Course Name"]).strip():
            course_obj = DataModels.Course(
                id = index + 1,
                name = row["Course Name"],
                levels = parse_string_to_list(row["Level"]),
                departments = parse_string_to_list(row["Dept"]),
                weekly_hours = row.get("Weekly Hours", GlobalConfiguration.HOURS_PER_COURSE),
                assigned_lecturer = parse_string_to_list(row["Lecturers"]))
            courses_list.append(course_obj)
    return courses_list


def load_all_data(rooms_df, lecturers_df, courses_df):

    rooms = parse_rooms_from_gui(rooms_df)
    lecturers = parse_lecturers_from_gui(lecturers_df)
    courses = parse_courses_from_gui(courses_df)
    return {"rooms": rooms,"lecturers": lecturers,"courses": courses}


def generate_all_timeslots():
    return [DataModels.TimeSlot(day, time_range)
            for day in GlobalConfiguration.ALLOWED_DAYS
            for time_range in GlobalConfiguration.ALLOWED_TIMES]


def convert_sessions_to_grid_dataframe(sessions):
    days = list(GlobalConfiguration.ALLOWED_DAYS)
    times = list(GlobalConfiguration.ALLOWED_TIMES)
    grid = {t: {d: [] for d in days} for t in times}

    for s in sessions:
        day, time_range = s.timeslot.day, s.timeslot.time_range
        if day in grid.get(time_range, {}):
            lecturer = s.lecturer.name if s.lecturer is not None else "-"
            room = s.room.name if s.room is not None else "-"
            grid[time_range][day].append(
                f"{s.course.name} ({getattr(s, 'session_type', 'Lecture')}) | {room} | {lecturer}")

    rows = []
    for t in times:
        row = {"TimeSlot": t}
        for d in days:
            row[d] = "\n".join(grid[t][d])
        rows.append(row)
    return pd.DataFrame(rows, columns=["TimeSlot"] + days)


TABLE_SPECS = {
    "rooms": ["Room Name", "Capacity", "Type"],
    "lecturers": ["Name", "Type", "Max Hours/Day"],
    "courses": ["Course Name", "Level", "Dept", "Lecturers"],
}


def _whole_number(text):
    try:
        number = float(text)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else None


def read_uploaded_table(kind, uploaded_file):
    import io
    columns = TABLE_SPECS[kind]

    raw = uploaded_file.getvalue() if hasattr(uploaded_file, "getvalue") else uploaded_file.read()
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None, ["The file is not UTF-8 text. In Excel use: Save As > CSV UTF-8."], []
    if not text.strip():
        return None, ["The file is empty."], []

    try:
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False)
        if len(df.columns) == 1 and ";" in str(df.columns[0]):
            df = pd.read_csv(io.StringIO(text), sep=";", dtype=str, keep_default_na=False)
    except Exception as exc:
        return None, [f"Could not read the file as CSV: {exc}"], []

    lookup = {str(c).strip().casefold(): c for c in df.columns}
    missing = [c for c in columns if c.casefold() not in lookup]
    if missing:
        return None, [f"Missing column(s): {', '.join(missing)}. "
                      f"Expected: {', '.join(columns)}. Found: {', '.join(map(str, df.columns))}."], []

    df = df[[lookup[c.casefold()] for c in columns]].copy()
    df.columns = columns
    df = df.apply(lambda col: col.str.strip())
    df = df[~(df == "").all(axis=1)]           # ignore completely empty rows
    if df.empty:
        return None, ["The file has a header but no data rows."], []

    errors = []
    skipped = []
    typed = {c: [] for c in columns}
    type_names = {"rooms": {"lecture hall": "Lecture Hall", "lab": "Lab"},
                  "lecturers": {"doctor": "Doctor", "ta": "TA"}}.get(kind, {})

    for idx, row in df.iterrows():
        line = idx + 2                          # line 1 is the header
        if any(row[col] == "" for col in columns):
            skipped.append(line)                # the tables drop incomplete rows when you run
            continue

        values = dict(row)
        # the checks below are the tables' own column rules (min value / dropdown options)
        if kind == "rooms":
            capacity = _whole_number(row["Capacity"])
            if capacity is None or capacity < 1:
                errors.append(f"Row {line}: Capacity must be a whole number of at least 1 (got '{row['Capacity']}').")
            values["Capacity"] = capacity
        if kind in ("rooms", "lecturers"):
            canonical = type_names.get(row["Type"].casefold())
            if canonical is None:
                allowed = " / ".join(type_names.values())
                errors.append(f"Row {line}: Type must be {allowed} (got '{row['Type']}').")
            values["Type"] = canonical
        if kind == "lecturers":
            hours = _whole_number(row["Max Hours/Day"])
            if hours not in (2, 4, 6):
                errors.append(f"Row {line}: Max Hours/Day must be 2, 4 or 6 (got '{row['Max Hours/Day']}').")
            values["Max Hours/Day"] = hours
        if kind == "courses":
            level = _whole_number(row["Level"])
            if level not in (1, 2, 3, 4):
                errors.append(f"Row {line}: Level must be 1, 2, 3 or 4 (got '{row['Level']}').")
            values["Level"] = level
        for col in columns:
            typed[col].append(values[col])

    if errors:
        return None, errors, []
    if not typed[columns[0]]:
        return None, ["The file has no complete rows."], []

    notes = []
    if skipped:
        shown = ", ".join(map(str, skipped[:10])) + (" ..." if len(skipped) > 10 else "")
        notes.append(f"Skipped {len(skipped)} incomplete row(s) (rows {shown}). "
                     "The tables drop incomplete rows when you run, so the result is the same.")

    result = pd.DataFrame(typed, columns=columns)
    for col in ("Capacity", "Max Hours/Day", "Level"):
        if col in result.columns:
            result[col] = result[col].astype("int64")
    return result.reset_index(drop=True), [], notes