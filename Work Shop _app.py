import json
from datetime import datetime, time, timedelta
from pathlib import Path
import streamlit as st

DATA_FILE = Path("data.json")


def normalize_time_str(value):
    if isinstance(value, int):
        return f"{value:02d}:00"
    text = str(value).strip()
    parts = text.split(":")
    if len(parts) == 1 and parts[0].isdigit():
        return f"{int(parts[0]):02d}:00"
    if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
        return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
    return text


def compute_duration_minutes(start_str, end_str):
    fmt = "%H:%M"
    start_dt = datetime.strptime(start_str, fmt)
    end_dt = datetime.strptime(end_str, fmt)
    return int((end_dt - start_dt).total_seconds() // 60)


def format_duration(minutes):
    hours, mins = divmod(max(0, int(minutes)), 60)
    if hours and mins:
        return f"{hours}h {mins}m"
    if hours:
        return f"{hours}h"
    return f"{mins}m"


def load_data():
    if not DATA_FILE.exists():
        return {"halls": [], "workshops": []}
    try:
        raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
        halls = raw.get("halls", [])
        workshops = raw.get("workshops", [])
        for w in workshops:
            w["start"] = normalize_time_str(w.get("start", "09:00"))
            w["end"] = normalize_time_str(w.get("end", "10:00"))
            w["attendees"] = list(w.get("attendees", []))
            w["duration_minutes"] = compute_duration_minutes(w["start"], w["end"])
        return {"halls": halls, "workshops": workshops}
    except (ValueError, KeyError, OSError):
        return {"halls": [], "workshops": []}


def save_data(data):
    DATA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def find_hall(halls, name):
    target = name.strip().lower()
    for h in halls:
        if h["name"].strip().lower() == target:
            return h
    return None


def find_workshop(workshops, name):
    target = name.strip().lower()
    for w in workshops:
        if w["name"].strip().lower() == target:
            return w
    return None


def find_conflict(workshops, hall_name, date_str, start_str, end_str):
    for w in workshops:
        if w["hall"] == hall_name and w["date"] == date_str:
            if start_str < w["end"] and end_str > w["start"]:
                return w
    return None


st.set_page_config(page_title="Workshop & Hall Booking", page_icon="🏛️", layout="wide")

if "db" not in st.session_state:
    st.session_state.db = load_data()

db = st.session_state.db
halls = db["halls"]
workshops = db["workshops"]

st.title("Workshop Booking & Conference Hall Management")
st.caption("Book a hall, set time and duration, track who booked it, and manage seats.")

with st.sidebar:
    st.header("Data Management")
    if st.button("Clear All Bookings", type="secondary"):
        workshops.clear()
        save_data(db)
        st.success("All bookings cleared.")
        st.rerun()

total_minutes = sum(w.get("duration_minutes", 0) for w in workshops)
c1, c2, c3, c4 = st.columns(4)
c1.metric("Halls", len(halls))
c2.metric("Bookings", len(workshops))
c3.metric("Total Booked Time", format_duration(total_minutes))
c4.metric("Total Attendees", sum(len(w["attendees"]) for w in workshops))

tab_book, tab_halls, tab_list, tab_seats = st.tabs([
    "Book Hall / Workshop",
    "Add Hall",
    "Schedule & Organizers",
    "Seats & Cancel",
])

with tab_halls:
    st.subheader("Add a Conference / Work Hall")
    with st.form("add_hall_form", clear_on_submit=True):
        hall_name = st.text_input("Hall name")
        capacity = st.number_input("Capacity (seats)", min_value=1, max_value=5000, value=20, step=1)
        submitted = st.form_submit_button("Save Hall")
        if submitted:
            clean_name = hall_name.strip()
            if not clean_name:
                pass
            elif find_hall(halls, clean_name):
                st.error("This hall already exists.")
            else:
                halls.append({"name": clean_name, "capacity": int(capacity)})
                save_data(db)
                st.success(f"Hall '{clean_name}' added with {capacity} seats.")
                st.rerun()

    if halls:
        st.dataframe(halls, use_container_width=True)

        st.divider()
        st.caption("Delete Hall")
        hall_to_delete = st.selectbox("Select hall to delete", [h["name"] for h in halls])
        remove_hall_bookings = st.checkbox("Also delete bookings in this hall", value=True)
        if st.button("Delete Hall", type="secondary"):
            halls[:] = [h for h in halls if h["name"] != hall_to_delete]
            if remove_hall_bookings:
                workshops[:] = [w for w in workshops if w["hall"] != hall_to_delete]
            save_data(db)
            st.success(f"Deleted hall '{hall_to_delete}'.")
            st.rerun()

    if workshops:
        st.divider()
        if st.button("Clear All Bookings", key="clear_all_halls_tab", type="secondary"):
            workshops.clear()
            save_data(db)
            st.success("All bookings cleared.")
            st.rerun()

with tab_book:
    st.subheader("Book a Hall & Time Slot")
    if not halls:
        st.warning("Add at least one hall in the 'Add Hall' tab first.")
    else:
        mode = st.radio(
            "Booking mode",
            ["Choose start & end time", "Choose start time & duration (minutes)"],
            horizontal=True,
        )
        with st.form("book_workshop_form", clear_on_submit=True):
            col_a, col_b = st.columns(2)
            with col_a:
                title = st.text_input("Session / Workshop title")
                organizer = st.text_input("Booked by (Organizer name)")
                hall_names = [h["name"] for h in halls]
                selected_hall = st.selectbox("Hall", hall_names)
            with col_b:
                booking_date = st.date_input("Date", value=datetime.today().date())
                start_time = st.time_input("Start time", value=time(10, 0), step=900)
                if mode == "Choose start & end time":
                    end_time = st.time_input("End time", value=time(12, 0), step=900)
                    duration_min = None
                else:
                    duration_min = st.selectbox(
                        "Duration",
                        [30, 45, 60, 90, 120, 150, 180, 240],
                        index=2,
                        format_func=lambda m: f"{m} min ({format_duration(m)})",
                    )
                    end_time = None

            submitted = st.form_submit_button("Confirm Booking")
            if submitted:
                clean_title = title.strip()
                clean_organizer = organizer.strip()
                date_str = booking_date.strftime("%Y-%m-%d")
                start_str = start_time.strftime("%H:%M")

                if duration_min is not None:
                    start_dt = datetime.combine(booking_date, start_time)
                    end_dt = start_dt + timedelta(minutes=int(duration_min))
                    if end_dt.date() != booking_date:
                        st.error("Booking must finish on the same day.")
                        st.stop()
                    end_str = end_dt.strftime("%H:%M")
                else:
                    end_str = end_time.strftime("%H:%M")

                if not clean_title or not clean_organizer:
                    st.error("Title and organizer name are required.")
                elif find_workshop(workshops, clean_title):
                    st.error("A workshop or booking with this title already exists.")
                elif end_str <= start_str:
                    st.error("End time must be after start time.")
                else:
                    conflict = find_conflict(workshops, selected_hall, date_str, start_str, end_str)
                    if conflict:
                        st.error(
                            f"Conflict: '{selected_hall}' is booked by {conflict['organizer']} "
                            f"({conflict['name']}) from {conflict['start']} to {conflict['end']}."
                        )
                    else:
                        dur = compute_duration_minutes(start_str, end_str)
                        workshops.append({
                            "name": clean_title,
                            "organizer": clean_organizer,
                            "hall": selected_hall,
                            "date": date_str,
                            "start": start_str,
                            "end": end_str,
                            "duration_minutes": dur,
                            "attendees": [],
                        })
                        save_data(db)
                        st.success(
                            f"Booked '{selected_hall}' for {clean_organizer} "
                            f"({date_str}, {start_str}-{end_str}, {format_duration(dur)})."
                        )
                        st.rerun()

with tab_list:
    st.subheader("Bookings & Organizer Filter")
    organizers = sorted({w["organizer"] for w in workshops})
    filter_org = st.selectbox("Filter by organizer", ["All"] + organizers)

    rows = []
    for w in workshops:
        if filter_org != "All" and w["organizer"] != filter_org:
            continue
        hall_obj = find_hall(halls, w["hall"])
        cap = hall_obj["capacity"] if hall_obj else 0
        free_seats = max(0, cap - len(w["attendees"]))
        dur = w.get("duration_minutes") or compute_duration_minutes(w["start"], w["end"])
        rows.append({
            "Title": w["name"],
            "Booked By": w["organizer"],
            "Hall": w["hall"],
            "Date": w["date"],
            "Time": f"{w['start']} - {w['end']}",
            "Duration": format_duration(dur),
            "Free Seats": free_seats,
            "Attendees": ", ".join(w["attendees"]) if w["attendees"] else "-",
        })

    if rows:
        st.dataframe(rows, use_container_width=True)
    else:
        st.info("No bookings match the selected filter.")

    if workshops:
        st.divider()
        if st.button("Clear All Bookings", key="clear_all_list_tab", type="secondary"):
            workshops.clear()
            save_data(db)
            st.success("All bookings cleared.")
            st.rerun()

with tab_seats:
    st.subheader("Book or Cancel a Seat")
    if not workshops:
        st.info("No workshops available yet.")
    else:
        titles = [w["name"] for w in workshops]
        chosen_title = st.selectbox("Select workshop", titles)
        w = find_workshop(workshops, chosen_title)
        hall_obj = find_hall(halls, w["hall"])
        cap = hall_obj["capacity"] if hall_obj else 0

        st.write(
            f"**Booked by:** {w['organizer']} | **Hall:** {w['hall']} | "
            f"**When:** {w['date']} ({w['start']} - {w['end']}) | "
            f"**Seats:** {len(w['attendees'])} / {cap}"
        )

        col1, col2 = st.columns(2)
        with col1:
            attendee_name = st.text_input("Attendee name")
            if st.button("Book Seat"):
                clean_person = attendee_name.strip()
                if not clean_person:
                    st.error("Enter attendee name.")
                elif len(w["attendees"]) >= cap:
                    st.error("Workshop is full.")
                elif any(p.lower() == clean_person.lower() for p in w["attendees"]):
                    st.warning("Already booked.")
                else:
                    w["attendees"].append(clean_person)
                    save_data(db)
                    st.success(f"Seat confirmed for {clean_person}.")
                    st.rerun()

        with col2:
            if w["attendees"]:
                remove_person = st.selectbox("Cancel booking for", w["attendees"])
                if st.button("Cancel Booking"):
                    w["attendees"].remove(remove_person)
                    save_data(db)
                    st.success(f"Cancelled {remove_person}.")
                    st.rerun()
            else:
                st.caption("No attendees to cancel.")
