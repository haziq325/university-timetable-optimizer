# Scheduling constraints

Each section belongs to one course, instructor, and cohort. It requires
`sessions_per_week` separate meetings. A complete timetable has one assignment
for each meeting, numbered from 1 through that section's `sessions_per_week`.

- **Room capacity.** The room must seat at least the cohort's size.
- **Room type.** The room type must match the section's required type.
- **Instructor availability.** There must be an availability row for the
  section's instructor and the chosen slot. Missing rows mean unavailable.
- **Room overlap.** A room can host at most one meeting per slot.
- **Instructor overlap.** An instructor can teach at most one meeting per slot.
- **Cohort overlap.** A cohort can attend at most one meeting per slot.

Slots start on the hour and last 60 minutes. Each weekday and start time
identify at most one slot, so meetings overlap exactly when they share a slot.

Day 1 imports dataset records and checks their structure, values, and references.
The assignment table also enforces one row per section and meeting number and
one meeting per room and slot. The Day 2 scheduler applies the placement rules
while assigning meetings. The independent checker checks all rules above and
reports duplicate, invalid, and missing meetings in a proposed schedule.

Day 3 models each eligible meeting, room, and slot combination with a binary
variable. It selects exactly one combination per meeting and limits each room,
instructor, and cohort to one meeting per slot. Its soft objective adds one
penalty point for each meeting that starts before 10:00. Earlier meetings are
allowed when the availability and placement rules permit them.
