import streamlit as st
import pandas as pd
import numpy as np
import os
import json
import altair as alt
import DataLoaderGUI, MemeticPipelineAndComparison
import PureGAEngine
import DataModels



import streamlit as st
import pandas as pd
import numpy as np
import DataLoaderGUI
import MemeticPipelineAndComparison
import PureGAEngine
import DataModels

def gui_filter_dropdowns(schedule_sessions, selected_level, selected_dept):
    filtered_sessions = []
    if schedule_sessions is None:
        return pd.DataFrame()

    for session in schedule_sessions:
        dept_ok = (selected_dept == "General") or (selected_dept in session.course.departments)
        if (selected_level in session.course.levels) and dept_ok:
            filtered_sessions.append(session)


    try:
        final_dataframe = DataLoaderGUI.convert_sessions_to_grid_dataframe(filtered_sessions)
        return final_dataframe
    except:
        return pd.DataFrame([{"Notice": "Schedule Data Ready, Grid Converter Missing"}])


def render_timetable(df):
    html = ('<table style="width:100%;border-collapse:collapse;font-size:13px;'
            'text-align:center">')
    html += '<tr>'
    for c in df.columns:
        html += ('<th style="border:1px solid #555;padding:6px;background:#262730;'
                 'color:#fff">{}</th>').format(c)
    html += '</tr>'
    for _, row in df.iterrows():
        html += '<tr>'
        for c in df.columns:
            val = str(row[c]).replace("\n", "<br>")
            weight = "bold" if c == "TimeSlot" else "normal"
            align = "center" if c == "TimeSlot" else "left"
            html += ('<td style="border:1px solid #555;padding:6px;vertical-align:top;'
                     'font-weight:{};text-align:{}">{}</td>').format(weight, align, val)
        html += '</tr>'
    html += '</table>'
    st.markdown(html, unsafe_allow_html=True)


SCHEDULE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saved_schedule.json")


def _session_to_dict(s):
    return {
        "course": {
            "id": getattr(s.course, "id", None),
            "name": s.course.name,
            "levels": list(s.course.levels),
            "departments": list(s.course.departments),
            "assigned_lecturer": getattr(s.course, "assigned_lecturer", None),
        },
        "room": None if s.room is None else {
            "name": s.room.name, "capacity": s.room.capacity, "type": s.room.type,
        },
        "lecturer": None if s.lecturer is None else {
            "name": s.lecturer.name,
            "max_hours_per_day": s.lecturer.max_hours_per_day,
            "type": s.lecturer.type,
            "role": getattr(s.lecturer, "role", s.lecturer.type),
        },
        "timeslot": {"day": s.timeslot.day, "time_range": s.timeslot.time_range},
        "session_type": getattr(s, "session_type", "Lecture"),
    }


def _dict_to_session(d):
    c = d["course"]
    course = DataModels.Course(c["id"], c["name"], c["levels"], c["departments"], c["assigned_lecturer"])
    room = None
    if d.get("room"):
        room = DataModels.Room(d["room"]["name"], d["room"]["capacity"], d["room"]["type"])
    lecturer = None
    if d.get("lecturer"):
        lecturer = DataModels.Lecturer(d["lecturer"]["name"], d["lecturer"]["max_hours_per_day"], d["lecturer"]["type"])
    ts = DataModels.TimeSlot(d["timeslot"]["day"], d["timeslot"]["time_range"])
    return DataModels.ScheduleSession(course, room, lecturer, ts, session_type=d.get("session_type", "Lecture"))


def save_master_schedule(master, meta, mode):
    try:
        data = {"mode": mode, "meta": meta, "master": [_session_to_dict(s) for s in master]}
        with open(SCHEDULE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f)
    except Exception as e:
        st.warning(f"Could not save schedule locally: {e}")


def load_master_schedule():
    if not os.path.exists(SCHEDULE_FILE):
        return None
    try:
        with open(SCHEDULE_FILE, encoding="utf-8") as f:
            data = json.load(f)
        return {
            "mode": data.get("mode"),
            "meta": data.get("meta", {}),
            "master": [_dict_to_session(x) for x in data.get("master", [])],
        }
    except Exception:
        return None


def filter_schedule(master, level, dept):
    out = []
    for s in master:
        level_ok = (level == "All") or any(str(lv) == str(level) for lv in s.course.levels)
        dept_ok = (dept == "All") or (dept in s.course.departments)
        if level_ok and dept_ok:
            out.append(s)
    return out


def _clean_editor_df(df, required_columns):
    if df is None:
        return pd.DataFrame()
    cleaned = df.copy()
    for column in cleaned.columns:
        if pd.api.types.is_object_dtype(cleaned[column]) or pd.api.types.is_string_dtype(cleaned[column]):
            cleaned[column] = cleaned[column].map(
                lambda value: value.strip() if isinstance(value, str) else value)
    if required_columns:
        mask = pd.Series(True, index=cleaned.index)
        for column in required_columns:
            if column not in cleaned.columns:
                mask = mask & False
                continue
            present = cleaned[column].notna()
            if pd.api.types.is_object_dtype(cleaned[column]) or pd.api.types.is_string_dtype(cleaned[column]):
                present = present & (cleaned[column].astype(str).str.strip() != "")
            mask = mask & present
        cleaned = cleaned[mask]
    return cleaned.reset_index(drop=True)


def _collect_course_levels_departments(courses_df):
    levels = set()
    departments = set()
    depts_by_level = {}
    for _, row in courses_df.iterrows():
        row_levels = [str(v) for v in DataLoaderGUI.parse_string_to_list(row.get("Level"))]
        row_depts = [str(v) for v in DataLoaderGUI.parse_string_to_list(row.get("Dept"))]
        levels.update(row_levels)
        departments.update(row_depts)
        for level in row_levels:
            depts_by_level.setdefault(level, set()).update(row_depts)

    def level_key(value):
        return (0, int(value)) if str(value).isdigit() else (1, str(value))

    return sorted(levels, key=level_key), sorted(departments), depts_by_level


def _validate_gui_inputs(rooms_df, lecturers_df, courses_df, complete_lecturers_df=None):
    errors = []
    if rooms_df.empty:
        errors.append("Rooms table is empty.")
    if lecturers_df.empty:
        errors.append("Lecturers table is empty.")
    if courses_df.empty:
        errors.append("Courses table is empty.")
    if errors:
        return errors

    room_types = rooms_df["Type"].astype(str).str.strip()
    if not (room_types == "Lecture Hall").any():
        errors.append("At least one room of type 'Lecture Hall' is required.")
    if not (room_types == "Lab").any():
        errors.append("At least one room of type 'Lab' is required.")

    for value in rooms_df["Capacity"]:
        try:
            int(float(value))
        except (TypeError, ValueError):
            errors.append(f"Invalid room capacity: {value!r}")
            break
    
    for table_df, name_column, table_label in ((rooms_df, "Room Name", "Rooms"),
                                               (lecturers_df, "Name", "Lecturers")):
        names = [str(n).strip() for n in table_df[name_column] if str(n).strip()]
        counts = {}
        for n in names:
            counts[n.casefold()] = counts.get(n.casefold(), 0) + 1
        repeated = sorted({n for n in names if counts[n.casefold()] > 1}, key=str.casefold)
        if repeated:
            errors.append(f"{table_label} table has repeated names (each name must appear once): " + ", ".join(repeated))

    lecturer_names = {}
    for name in lecturers_df["Name"]:
        text = str(name).strip()
        if text:
            lecturer_names[text.casefold()] = text
    lecturer_roles = {}
    for name, role in zip(lecturers_df["Name"], lecturers_df["Type"]):
        text = str(name).strip()
        if text:
            lecturer_roles[text.casefold()] = str(role).strip()

    complete_names = set(lecturer_names)
    if complete_lecturers_df is not None:
        complete_names = {
            str(name).strip().casefold()
            for name in complete_lecturers_df["Name"] if str(name).strip()
        }

    missing, incomplete, wrong_role = set(), set(), set()
    for value in courses_df["Lecturers"]:
        for name in DataLoaderGUI.parse_string_to_list(value):
            text = str(name).strip()
            key = text.casefold()
            if not key:
                continue
            if key not in lecturer_names:
                missing.add(text)
            elif key not in complete_names:
                incomplete.add(lecturer_names[key])
            elif lecturer_roles.get(key) != "Doctor":
                wrong_role.add(lecturer_names[key])
    if missing:
        errors.append("Courses reference lecturer(s) missing from the Lecturers table: "
                      + ", ".join(sorted(missing))
                      + ". Add them to the Lecturers table with the exact same spelling.")
    if incomplete:
        errors.append("These lecturers exist but their row is incomplete "
                      "(fill Name, Type and Max Hours/Day): "
                      + ", ".join(sorted(incomplete)))
    if wrong_role:
        errors.append("Course lectures must be assigned to a Doctor; these are not Doctors: "
                      + ", ".join(sorted(wrong_role)))
    if missing or incomplete:
        errors.append("Tip: after editing a cell, press Enter or click another cell so "
                      "Streamlit commits the value, then run again.")
    return errors


def _csv_upload_slot(slot, kind, label, columns_text):
    upload_version = st.session_state.get("upload_ver", 0)
    uploaded = slot.file_uploader(
        f"Upload {label} CSV (optional)", type="csv",
        key=f"{kind}_upload_{upload_version}",
        help=f"Columns: {columns_text}. The uploaded file replaces this table; "
             "you can still edit it by hand afterwards.")
    sig_key = f"{kind}_upload_sig"
    status_key = f"{kind}_upload_status"

    if uploaded is None:
        st.session_state.pop(sig_key, None)
        st.session_state.pop(status_key, None)
        return

    signature = (uploaded.name, uploaded.size, getattr(uploaded, "file_id", None))
    if st.session_state.get(sig_key) != signature:
        st.session_state[sig_key] = signature
        table, errors, notes = DataLoaderGUI.read_uploaded_table(kind, uploaded)
        if errors:
            st.session_state[status_key] = ("error", errors)
        else:
            st.session_state[f"default_{kind}_df"] = table
            st.session_state[f"{kind}_editor_ver"] = st.session_state.get(f"{kind}_editor_ver", 0) + 1
            st.session_state[status_key] = ("success", [f"Loaded {len(table)} rows from {uploaded.name}."] + notes)

    status = st.session_state.get(status_key)
    if status:
        level, messages = status
        if level == "success":
            slot.success(messages[0])
            for note in messages[1:]:
                slot.warning(note)
        else:
            shown = "\n".join(f"- {m}" for m in messages[:10])
            more = f"\n- ... and {len(messages) - 10} more problem(s)." if len(messages) > 10 else ""
            slot.error("This file was not used and the table was not changed:\n" + shown + more)


st.set_page_config(
    page_title="Faculty AI Timetable Scheduler (Project 23)",
    layout="wide"
)


def _clear_tables(kinds):
    for kind in kinds:
        current = st.session_state.get(f"default_{kind}_df")
        if current is not None:
            st.session_state[f"default_{kind}_df"] = current.iloc[0:0]     # نفس الأعمدة بدون صفوف
        st.session_state.pop(f"{kind}_upload_status", None)
        st.session_state[f"{kind}_editor_ver"] = st.session_state.get(f"{kind}_editor_ver", 0) + 1
    for state_key in ("master_schedule", "result_meta", "schedule_mode", "filter_level", "filter_dept"):
        st.session_state.pop(state_key, None)


def run_app():
    st.title("Faculty AI Timetable Scheduler (Project 23)")

    st.session_state.setdefault("master_schedule", None)

    col_left, col_center, col_right = st.columns([1.15, 1.35, 1])

    with col_left:
        st.header("Control Panel")
        st.subheader("Dynamic Data Input")

        if st.button("Reset input tables to defaults", use_container_width=True):
            for state_key in ("rooms_editor", "lecturers_editor", "courses_editor",
                              "default_rooms_df", "default_lecturers_df", "default_courses_df",
                              "edited_rooms_df", "edited_lecturers_df", "edited_courses_df",
                              "master_schedule", "result_meta", "schedule_mode",
                              "filter_level", "filter_dept"):
                st.session_state.pop(state_key, None)
            st.session_state["upload_ver"] = st.session_state.get("upload_ver", 0) + 1
            for upload_kind in ("rooms", "lecturers", "courses"):
                st.session_state.pop(f"{upload_kind}_upload_sig", None)
                st.session_state.pop(f"{upload_kind}_upload_status", None)
                st.session_state[f"{upload_kind}_editor_ver"] = st.session_state.get(f"{upload_kind}_editor_ver", 0) + 1
            st.rerun()

        if st.button("Clear ALL input tables", use_container_width=True):
            _clear_tables(["rooms", "lecturers", "courses"])
            st.session_state["upload_ver"] = st.session_state.get("upload_ver", 0) + 1
            for upload_kind in ("rooms", "lecturers", "courses"):
                st.session_state.pop(f"{upload_kind}_upload_sig", None)
            st.rerun()

        st.write("**Rooms & Labs Input**")
        if st.button("Clear Rooms table", key="clear_rooms", use_container_width=True):
            _clear_tables(["rooms"])
            st.rerun()
        rooms_table_slot = st.container()
        _csv_upload_slot(st.container(), "rooms", "Rooms", "Room Name, Capacity, Type")
        room_df=pd.DataFrame({
            "Room Name":["Hall A", "Hall B", "Hall C", "Hall D",
                         "Lab 101 - Programming Lab", "Lab 102 - Networks Lab",
                         "Lab 103 - Systems Lab", "Lab 201 - Software Lab",
                         "Lab 202 - Database Lab", "Lab 203 - Multimedia Lab"],
            "Capacity":[150, 150, 120, 120, 35, 35, 35, 35, 35, 35],
            "Type":["Lecture Hall", "Lecture Hall", "Lecture Hall", "Lecture Hall",
                    "Lab", "Lab", "Lab", "Lab", "Lab", "Lab"]
        })
        st.session_state.setdefault("default_rooms_df", room_df)
        rooms_input=rooms_table_slot.data_editor(st.session_state["default_rooms_df"],num_rows="dynamic",key=f"rooms_editor_{st.session_state.get('rooms_editor_ver', 0)}",column_config={
            "Room Name":st.column_config.TextColumn(
                    help="Must start with a letter. Letters, numbers, spaces and dashes.",
                    validate=r"^[a-zA-Z][a-zA-Z0-9\s\-]*$",
                    required=True
                ),
            "Capacity":st.column_config.NumberColumn(
                help="Must be numbers",
                min_value=1,
                required=True
            ),
            "Type":st.column_config.SelectboxColumn(
                help="Select the room",
                options=["Lecture Hall", "Lab"],
                required=True
            )
        })
        st.session_state["edited_rooms_df"] = rooms_input

        st.write("**Lecturers Input**")
        if st.button("Clear Lecturers table", key="clear_lecturers", use_container_width=True):
            _clear_tables(["lecturers"])
            st.rerun()
        lecturers_table_slot = st.container()
        _csv_upload_slot(st.container(), "lecturers", "Lecturers", "Name, Type, Max Hours/Day")
        lecturer_df=pd.DataFrame({
            "Name":["Dr. Ahmed Hassan", "Dr. Sara Mahmoud", "Dr. Khaled Ibrahim",
                    "Dr. Mona El-Sayed", "Dr. Tarek Mansour", "Dr. Heba Mostafa",
                    "Eng. Omar Adel", "Eng. Nourhan Tarek", "Eng. Youssef Sherif",
                    "Eng. Salma Hany", "Eng. Karim Magdy", "Eng. Mariam Wael"],
            "Type":["Doctor", "Doctor", "Doctor", "Doctor", "Doctor", "Doctor",
                    "TA", "TA", "TA", "TA", "TA", "TA"],
            "Max Hours/Day":[6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6, 6]
        })
        st.session_state.setdefault("default_lecturers_df", lecturer_df)
        lecturers_input=lecturers_table_slot.data_editor(st.session_state["default_lecturers_df"],num_rows="dynamic",key=f"lecturers_editor_{st.session_state.get('lecturers_editor_ver', 0)}",column_config={
            "Name":st.column_config.TextColumn(
                help="Must be letters",
                validate=r"^[a-zA-Z][a-zA-Z\s\.\-]*$",
                required=True
            ),
            "Max Hours/Day":st.column_config.SelectboxColumn(
                help="Choose Number",
                options=[2,4,6],
                required=True
            ),
            "Type":st.column_config.SelectboxColumn(
                help="Choose Type",
                options=["Doctor","TA"],
                required=True
            )
        })
        st.session_state["edited_lecturers_df"] = lecturers_input

        st.write("**Courses Input**")
        if st.button("Clear Courses table", key="clear_courses", use_container_width=True):
            _clear_tables(["courses"])
            st.rerun()
        courses_table_slot = st.container()
        _csv_upload_slot(st.container(), "courses", "Courses", "Course Name, Level, Dept, Lecturers")
        courses_df=pd.DataFrame({
            "Course Name":[
                "CS101 - Introduction to Computer Science",
                "CS102 - Structured Programming",
                "MA101 - Discrete Mathematics",
                "IT101 - Digital Logic Design",
                "MA102 - Calculus I",
                "IS101 - Fundamentals of Information Systems",
                "CS201 - Object-Oriented Programming",
                "CS202 - Data Structures & Algorithms",
                "IT201 - Computer Organization & Architecture",
                "IS201 - Database Management Systems",
                "CS203 - Operating Systems",
                "IT202 - Computer Networks",
                "CS301 - Software Engineering",
                "CS302 - Web Development",
                "IS301 - Systems Analysis & Design",
                "CS303 - Theory of Computation",
                "CS304 - Compiler Design",
                "CS305 - Parallel & Distributed Computing",
                "IS302 - Enterprise Resource Planning (ERP)",
                "IS303 - Data Warehousing",
                "IS304 - Business Intelligence",
                "IT301 - Network Routing & Switching",
                "IT302 - Wireless & Mobile Networks",
                "IT303 - Multimedia Systems",
                "AI301 - Machine Learning",
                "AI302 - Natural Language Processing (NLP)",
                "AI303 - Knowledge Representation & Reasoning",
                "CS401 - Graduation Project",
                "CS402 - Cloud Computing",
                "IS401 - IT Project Management",
                "CS403 - Computer Graphics",
                "CS404 - Distributed Systems",
                "CS405 - Embedded Systems",
                "IS402 - Decision Support Systems",
                "IS403 - Big Data Analytics",
                "IS404 - Information Systems Auditing",
                "IT401 - Internet of Things (IoT)",
                "IT402 - Digital Signal Processing",
                "IT403 - Network Administration",
                "AI401 - Deep Learning",
                "AI402 - Computer Vision",
                "AI403 - Reinforcement Learning"],
            "Level":[1,1,1,1,1,1, 2,2,2,2,2,2,
                     3,3,3,3,3,3,3,3,3,3,3,3,3,3,3,
                     4,4,4,4,4,4,4,4,4,4,4,4,4,4,4],
            "Dept":["General","General","General","General","General","General",
                    "General","General","General","General","General","General",
                    "CS,IS,IT,AI","CS,IS,IT,AI","CS,IS,IT,AI",
                    "CS","CS","CS","IS","IS","IS","IT","IT","IT","AI","AI","AI",
                    "CS,IS,IT,AI","CS,IS,IT,AI","CS,IS,IT,AI",
                    "CS","CS","CS","IS","IS","IS","IT","IT","IT","AI","AI","AI"],
            "Lecturers":["Dr. Ahmed Hassan","Dr. Sara Mahmoud","Dr. Khaled Ibrahim",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Ahmed Hassan","Dr. Sara Mahmoud","Dr. Khaled Ibrahim",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Ahmed Hassan","Dr. Sara Mahmoud","Dr. Khaled Ibrahim",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Ahmed Hassan","Dr. Sara Mahmoud","Dr. Khaled Ibrahim",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa",
                         "Dr. Mona El-Sayed","Dr. Tarek Mansour","Dr. Heba Mostafa"]
        })
        st.session_state.setdefault("default_courses_df", courses_df)
        courses_input=courses_table_slot.data_editor(st.session_state["default_courses_df"],num_rows="dynamic",key=f"courses_editor_{st.session_state.get('courses_editor_ver', 0)}",column_config={
            "Course Name":st.column_config.TextColumn(
                help="Course code and title. Letters, numbers, spaces and - & ( ) . /",
                validate=r"^[a-zA-Z][a-zA-Z0-9\s\-&()./]*$",
                required=True
            ),
            "Level":st.column_config.SelectboxColumn(
                help="Select the room",
                options=[1, 2, 3, 4],
                required=True
            ),
            "Dept":st.column_config.TextColumn(
                help="Department(s) - comma separated for shared courses e.g. CS,IS,IT,AI",
                required=True
            ),
            "Lecturers":st.column_config.TextColumn(
                help="Must match a lecturer name from the Lecturers table (letters, spaces, . and -)",
                validate=r"^[a-zA-Z][a-zA-Z\s\.\-]*$",
                required=True
            ),
        })
        st.session_state["edited_courses_df"] = courses_input


        run_ma_button=st.button("Generate Final Optimal Timetable (Run MA)",use_container_width=True,type="primary")
        run_ga_button=st.button("Run Genetic Algorithm (GA)",use_container_width=True)

        def _run_pipeline(kind):
            edited_rooms = _clean_editor_df(
                st.session_state.get("edited_rooms_df"),
                ["Room Name", "Capacity", "Type"])
            edited_lecturers = _clean_editor_df(
                st.session_state.get("edited_lecturers_df"),
                ["Name", "Max Hours/Day", "Type"])
            raw_lecturers = _clean_editor_df(
                st.session_state.get("edited_lecturers_df"), [])
            edited_courses = _clean_editor_df(
                st.session_state.get("edited_courses_df"),
                ["Course Name", "Level", "Dept", "Lecturers"])

            input_errors = _validate_gui_inputs(
                edited_rooms, raw_lecturers, edited_courses, edited_lecturers)
            if input_errors:
                for message in input_errors:
                    st.error(message)
                return

            rooms_list = DataLoaderGUI.parse_rooms_from_gui(edited_rooms)
            lecturers_list = DataLoaderGUI.parse_lecturers_from_gui(edited_lecturers)
            courses_list = DataLoaderGUI.parse_courses_from_gui(edited_courses)
            try:
                timeslots_list = DataLoaderGUI.generate_all_timeslots()
            except AttributeError:
                st.error("Error: 'generate_all_timeslots' function is missing in DataLoaderGUI.")
                timeslots_list = []

            if not (courses_list and rooms_list and lecturers_list and timeslots_list):
                st.warning("Please provide courses, rooms and lecturers.")
                return

            if kind == "MA":
                with st.spinner("Running Optimization Engines (GA & Memetic Local Search)..."):
                    ga_res, ma_res = MemeticPipelineAndComparison.run_full_optimization_pipeline(
                        courses_list, rooms_list, lecturers_list, timeslots_list)
                master = list(ma_res.get("Individual", []))
                meta = {
                    "mode": "MA",
                    "ma_time": ma_res.get("TotalExecutionTime", 0),
                    "ma_soft": ma_res.get("FinalSoftViolations", 0),
                    "ma_conf": ma_res.get("FinalConflicts", 0),
                    "ga_time": ga_res.get("ExecutionTime", 0),
                    "ga_soft": ga_res.get("FinalSoftViolations", 0),
                    "ga_conf": ga_res.get("FinalConflicts", 0),
                    "history": list(ma_res.get("History") or []),
                    "ga_history": list(ga_res.get("History") or []),
                    "ma_history": list(ma_res.get("History") or []),
                    "comparison": dict(ma_res.get("Comparison") or {}),
                }
            else:
                with st.spinner("Running Genetic Algorithm (GA)..."):
                    ga_res, ma_res = MemeticPipelineAndComparison.run_ga_only(courses_list, rooms_list, lecturers_list, timeslots_list)
                master = list(ma_res.get("Individual", []))
                meta = {
                    "mode": "GA",
                    "ga_time": ga_res.get("ExecutionTime", 0),
                    "ga_soft": ga_res.get("FinalSoftViolations", 0),
                    "ga_conf": ga_res.get("FinalConflicts", 0),
                    "history": list(ma_res.get("History") or []),
                }

            st.session_state["master_schedule"] = master
            st.session_state["result_meta"] = meta
            st.session_state["schedule_mode"] = meta["mode"]
            save_master_schedule(master, meta, meta["mode"])
            st.success("Optimization Completed Successfully!")

        if run_ma_button:
            _run_pipeline("MA")
        if run_ga_button:
            _run_pipeline("GA")

    master = st.session_state.get("master_schedule")
    if master:
        edited_courses_df = st.session_state.get("edited_courses_df")
        if edited_courses_df is not None and not edited_courses_df.empty:
            level_values, dept_values, depts_by_level = _collect_course_levels_departments(edited_courses_df)
        else:
            level_values = sorted({str(lv) for s in master for lv in s.course.levels})
            dept_values = sorted({dp for s in master for dp in s.course.departments})
            depts_by_level = {}
            for s in master:
                for lv in s.course.levels:
                    depts_by_level.setdefault(str(lv), set()).update(s.course.departments)
        level_options = ["All"] + level_values
        if st.session_state.get("filter_level") not in level_options:
            st.session_state["filter_level"] = "All"

        with col_center:
            st.header("Generated Timetable")
            st.subheader("Generated Timetable Viewer")
            fcol1, fcol2 = st.columns([1, 1])
            with fcol1:
                sel_level = st.selectbox("Level", level_options, key="filter_level")
            if sel_level == "All":
                dept_options = ["All"] + dept_values
            else:
                dept_options = ["All"] + sorted(depts_by_level.get(str(sel_level), set()))
            if not dept_options:
                dept_options = ["All"]
            if st.session_state.get("filter_dept") not in dept_options:
                st.session_state["filter_dept"] = dept_options[0]
            with fcol2:
                sel_dept = st.selectbox("Department", dept_options, key="filter_dept")

            filtered = filter_schedule(master, sel_level, sel_dept)
            if not filtered:
                st.info("No matching courses found")
            else:
                render_timetable(DataLoaderGUI.convert_sessions_to_grid_dataframe(filtered))

        meta = st.session_state.get("result_meta", {})
        with col_right:
            st.header("Performance Analytics")
            mode = st.session_state.get("schedule_mode", meta.get("mode", ""))
            history = meta.get("history") or []
            ga_hist = meta.get("ga_history") or []
            ma_hist = meta.get("ma_history") or []
            to_penalty = lambda values: [(1.0 / max(v, 1e-9)) - 1.0 for v in values]
            if mode == "MA" and ga_hist and ma_hist:
                ga_pen = to_penalty(ga_hist)
                ma_pen = to_penalty(ma_hist)
                y_max = max(max(ga_pen), max(ma_pen))
                for title, values, color in (("GA", ga_pen, "#4da3ff"), ("MA", ma_pen, "#ff9f40")):
                    st.subheader("Convergence History ({})".format(title))
                    chart_data = pd.DataFrame({"Generation": range(1, len(values) + 1), "Penalty": values})
                    st.altair_chart(
                        alt.Chart(chart_data).mark_line(color=color, point=len(values) < 10).encode(
                            x=alt.X("Generation:Q"),
                            y=alt.Y("Penalty:Q", scale=alt.Scale(type="symlog", domain=[0, y_max])),
                            tooltip=["Generation", "Penalty"]),
                        use_container_width=True)
                st.caption("Best penalty in each generation (lower is better). GA and MA run the same number of "
                           "generations from the same starting population, and both charts use the same scale.")
            elif history:
                st.subheader("Convergence History ({})".format(mode))
                st.line_chart(pd.DataFrame({mode + " (penalty)": to_penalty(history)}, index=range(1, len(history) + 1)))
                st.caption("Penalty (lower is better).")
            else:
                st.info("No history chart available for this run.")

            st.subheader("Metrics")
            c1, c2 = st.columns(2)
            with c1:
                if "ma_time" in meta:
                    st.metric("Execution Time (MA)", f"{meta.get('ma_time', 0):.2f}s")
                    st.metric("Soft Violations (MA)", meta.get("ma_soft", 0))
                else:
                    st.metric("Execution Time (GA)", f"{meta.get('ga_time', 0):.2f}s")
                    st.metric("Soft Violations (GA)", meta.get("ga_soft", 0))
            with c2:
                st.metric("Hard Conflicts", meta.get("ma_conf", meta.get("ga_conf", 0)))
                st.metric("Mode", mode)

            comparison = meta.get("comparison")
            if mode == "MA" and comparison:
                st.subheader("GA vs MA Comparison")
                comparison_df = pd.DataFrame([
                    {
                        "Metric": "Hard Conflicts",
                        "GA": f"{comparison['ga_conflicts']:g}",
                        "MA": f"{comparison['ma_conflicts']:g}",
                        "MA - GA": f"{-comparison['conflicts_removed']:+g}" if comparison["conflicts_removed"] else "0",
                    },
                    {
                        "Metric": "Soft Violations",
                        "GA": f"{comparison['ga_soft']:g}",
                        "MA": f"{comparison['ma_soft']:g}",
                        "MA - GA": f"{-comparison['soft_reduced']:+g}" if comparison["soft_reduced"] else "0",
                    },
                    {
                        "Metric": "Execution Time (s)",
                        "GA": f"{comparison['ga_time']:.2f}",
                        "MA": f"{comparison['ma_time']:.2f}",
                        "MA - GA": f"{comparison['ma_time'] - comparison['ga_time']:+.2f}",
                    },
                    {
                        "Metric": "Fitness Evaluations",
                        "GA": f"{comparison['ga_evals']:,}",
                        "MA": f"{comparison['ma_evals']:,}",
                        "MA - GA": f"{comparison['ma_evals'] - comparison['ga_evals']:+,}",
                    },
                ])
                st.table(comparison_df.set_index("Metric"))
                
            conflicts = meta.get("ma_conf", meta.get("ga_conf", 0))
            if conflicts == 0:
                st.success("Status: Validated Schedule Found (0 Hard Conflicts)")
            else:
                st.warning("Optimization finished, but conflicts remain.")

run_app()
