AGENDA, MEETINGS, PROJECTS AND TASKS

What it is
- The agenda holds events: calls, meetings, visits and reminders, each with a title, a start time and optionally an end time, an owner (a Dolibarr user) and a related third party.
- Projects group work; tasks belong to projects. Projects and tasks are mostly read-only through this assistant here.

Where it is on screen
- Top menu "Agenda": the calendar (month, week, day) and the list of events, with a "New event" button. A customer page also shows that customer's events.
- open_screen can open: agenda (the calendar).

What you can do here
- todays_agenda: calls, meetings and visits of one day, today unless a date is given (give it as a date, worked out from today for "tomorrow" or "next Monday").
- create_agenda_event: needs a title and a date with time. Adds a call, meeting or visit. "Book a visit to Sharma Trading Company on 12 January at 11."
- reschedule_event: needs words from the entry's title and the new date and time.
- delete_record (kind event): removes one calendar entry.
- list_projects and list_tasks read projects and their tasks; create_task needs a project reference and a title.

Rules and traps
- Dates and times are said in words: confirm the date in the preview (day, month, year, time). If the person gives no year, use the next coming date. If no time is given, ask.
- Today's date is given in the system text; use it to work out relative days.
- Dolibarr only shows other people's events if the person has the right to see them.
- Editing projects, closing tasks and timesheets are screen-only.

Examples
- "What is on my calendar today?" -> todays_agenda.
- "Book a meeting with Sharma Trading Company next Tuesday at 3 pm" -> create_agenda_event.
- "Move the Sharma visit to Friday at 10" -> reschedule_event.
- "Cancel the Sharma visit" -> delete_record (kind event).
- "Add a task to that project: call the supplier" -> create_task (it needs the project reference).

Links
- Events relate to customers (see customers). Follow-ups after quotes and invoices are usually booked here.
