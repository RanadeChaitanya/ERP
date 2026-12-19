"""Tool definitions for the calendar: list, book and move events."""

from ._base import CUSTOMER, UndoRecipe, drafts, enum, ep, n, obj, reads, s, tool

todays_agenda = tool(
    "todays_agenda",
    "Use to read the calendar events of one day, today unless a date is given. "
    "Do not use to add or move an event.",
    obj({"date": s("Day to read as YYYY-MM-DD. Leave out for today", "2026-12-16")}),
    **reads(required_rights=["agenda.myactions.read"],
            dolibarr_endpoint=ep("GET", "/agendaevents"),
            notes="sqlfilters on t.datep. Dolibarr checks agenda.allactions.read to see other people's events."),
)

create_agenda_event = tool(
    "create_agenda_event",
    "Use to add a calendar event such as a call, meeting or follow-up visit. "
    "Do not use to read the calendar or to attach a note to a record.",
    obj({"title": s("Short title of the event", "Follow-up visit with Verma"),
         "start": s("Start as YYYY-MM-DD HH:MM", "2026-12-22 10:00"),
         "duration_minutes": n("How long it lasts in minutes", 60, "integer", minimum=5),
         "event_type": enum("Kind of event", ["call", "meeting", "visit", "task"]),
         "customer_name": s("Customer the event is about, if any", "Verma Textiles")},
        ["title", "start"]),
    **drafts(enabled=True, status="callable",
              required_rights=["agenda.myactions.create"],
             dolibarr_endpoint=ep("POST", "/agendaevents"),
             supporting_endpoints=[ep("GET", "/thirdparties")],
             resolvers=[CUSTOMER()],
             validators=["date_not_past"],
             preview_template="Add a {event_type} '{title}' on {start} for {duration_minutes} minutes{customer_clause}.",
             undo_recipe=UndoRecipe(endpoint=ep("DELETE", "/agendaevents/{id}"), id_from="result", only_if="event was created by this session"),
             notes="Body fields used by the working seeder: label, type_code, datep, datef, userownerid, socid, percentage, fulldayevent."),
)
TOOLS = [todays_agenda, create_agenda_event]
