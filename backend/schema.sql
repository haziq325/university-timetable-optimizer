CREATE TABLE IF NOT EXISTS courses (
    id TEXT PRIMARY KEY CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS instructors (
    id TEXT PRIMARY KEY CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS cohorts (
    id TEXT PRIMARY KEY CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    size INTEGER NOT NULL CHECK (size > 0)
) STRICT;

CREATE TABLE IF NOT EXISTS rooms (
    id TEXT PRIMARY KEY CHECK (length(trim(id)) > 0),
    name TEXT NOT NULL CHECK (length(trim(name)) > 0),
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    room_type TEXT NOT NULL CHECK (room_type IN ('lecture', 'lab'))
) STRICT;

CREATE TABLE IF NOT EXISTS slots (
    id TEXT PRIMARY KEY CHECK (length(trim(id)) > 0),
    weekday TEXT NOT NULL CHECK (
        weekday IN ('Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun')
    ),
    start_time TEXT NOT NULL CHECK (
        start_time GLOB '[0-2][0-9]:00' AND start_time < '24:00'
    ),
    UNIQUE (weekday, start_time)
) STRICT;

CREATE TABLE IF NOT EXISTS sections (
    id TEXT PRIMARY KEY CHECK (length(trim(id)) > 0),
    course_id TEXT NOT NULL REFERENCES courses (id),
    instructor_id TEXT NOT NULL REFERENCES instructors (id),
    cohort_id TEXT NOT NULL REFERENCES cohorts (id),
    sessions_per_week INTEGER NOT NULL CHECK (sessions_per_week > 0),
    room_type TEXT NOT NULL CHECK (room_type IN ('lecture', 'lab'))
) STRICT;

CREATE TABLE IF NOT EXISTS instructor_availability (
    instructor_id TEXT NOT NULL REFERENCES instructors (id),
    slot_id TEXT NOT NULL REFERENCES slots (id),
    PRIMARY KEY (instructor_id, slot_id)
) STRICT;

CREATE TABLE IF NOT EXISTS assignments (
    section_id TEXT NOT NULL REFERENCES sections (id),
    session_number INTEGER NOT NULL CHECK (session_number > 0),
    room_id TEXT NOT NULL REFERENCES rooms (id),
    slot_id TEXT NOT NULL REFERENCES slots (id),
    PRIMARY KEY (section_id, session_number),
    UNIQUE (room_id, slot_id)
) STRICT;
