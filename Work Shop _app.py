import base64
import csv
import io
import json
from datetime import datetime, time, timedelta
from pathlib import Path
import streamlit as st

DATA_FILE = Path("data.json")
ASSETS_DIR = Path(".")

DEFAULT_BACKGROUNDS = {
    "Workshop": ASSETS_DIR / "workshop.jpg",
    "Workspace": ASSETS_DIR / "workspace.jpg",
    "Hall": ASSETS_DIR / "hall.jpg",
}


def image_to_base64(image_bytes):
    return base64.b64encode(image_bytes).decode("utf-8")


def apply_background(image_bytes, mime_type="image/jpeg", overlay_opacity=0.68):
    encoded = image_to_base64(image_bytes)
    st.markdown(
        f"""
        <style>
        .stApp {{
            background-image: linear-gradient(
                rgba(10, 14, 23, {overlay_opacity}),
                rgba(10, 14, 23, {overlay_opacity})
            ), url("data:{mime_type};base64,{encoded}");
            background-size: cover;
            background-position: center;
            background-attachment: fixed;
            color: #f8fafc;
        }}
        .block-container {{
            background: rgba(15, 23, 42, 0.45);
            backdrop-filter: blur(6px);
            border-radius: 16px;
            padding: 2rem;
            border: 1px solid rgba(255, 255, 255, 0.14);
        }}
        [data-testid="stMetric"] {{
            background: rgba(15, 23, 42, 0.65);
            border-radius: 12px;
            padding: 12px 16px;
            border: 1px solid rgba(255, 255, 255, 0.12);
        }}
        .hero-banner {{
            padding: 1.5rem 2rem;
            border-radius: 14px;
            background: rgba(15, 23, 42, 0.58);
            border: 1px solid rgba(255, 255, 255, 0.18);
            margin-bottom: 1.25rem;
        }}
        .hero-banner h1 {{
            margin: 0;
            font-size: 2rem;
            color: #ffffff;
        }}
        .hero-banner p {{
            margin: 0.4rem 0 0 0;
            color: #e2e8f0;
            font-size: 1rem;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )


def resolve_background_path(base_path):
    search_dirs = [
        ASSETS_DIR,
        ASSETS_DIR / "assets",
        ASSETS_DIR / "images",
        ASSETS_DIR / "img",
    ]
    stem_target = base_path.stem.lower()
    exts = (".jpg", ".jpeg", ".png", ".webp")

    for folder in search_dirs:
        if not folder.exists() or not folder.is_dir():
            continue
        for file in folder.iterdir():
            if file.is_file() and file.stem.lower() == stem_target and file.suffix.lower() in exts:
                return file
    return None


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


def build_csv(rows):
    if not rows:
        return ""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue()


def delete_workshop_by_name(workshops, db, name, key_prefix):
    target = find_workshop(workshops, name)
    if target is None:
        st.warning("No matching booking found to cancel.")
        return
    if st.button("Cancel / Delete Booking", key=f"cancel_booking_{key_prefix}", type="secondary"):
        workshops[:] = [item for item in workshops if item["name"].lower() != name.lower()]
        save_data(db)
        st.success(f"Cancelled booking '{target['name']}'.")
        st.rerun()


def clear_hall_bookings_ui(workshops, halls, db, key_prefix, default_hall=None):
    hall_names = sorted({w["hall"] for w in workshops} | {h["name"] for h in halls})
    if not hall_names:
        return

    st.caption("Cancel All Bookings for a Hall")
    default_index = 0
    if default_hall and default_hall in hall_names:
        default_index = hall_names.index(default_hall)

    target_hall = st.selectbox(
        "Select hall to clear all bookings",
        hall_names,
        index=default_index,
        key=f"clear_hall_select_{key_prefix}",
    )
    matching_count = sum(1 for w in workshops if w["hall"].lower() == target_hall.lower())

    if st.button(
        f"Clear All Bookings for '{target_hall}' ({matching_count})",
        key=f"clear_hall_btn_{key_prefix}",
        type="secondary",
        disabled=(matching_count == 0),
    ):
        workshops[:] = [w for w in workshops if w["hall"].lower() != target_hall.lower()]
        save_data(db)
        st.success(f"Removed {matching_count} booking(s) for '{target_hall}'.")
        st.rerun()


st.set_page_config(page_title="Workshop & Hall Booking", page_icon="🏛️", layout="wide")

with st.sidebar:
    st.header("Background Settings")
    bg_choice = st.selectbox("Select scene", list(DEFAULT_BACKGROUNDS.keys()))
    overlay_opacity = st.slider("Dark overlay opacity", 0.25, 0.90, 0.68, 0.05)
    uploaded_bg = st.file_uploader(
        "Or upload custom image",
        type=["jpg", "jpeg", "png", "webp"],
    )

bg_bytes = None
bg_mime = "image/jpeg"

if uploaded_bg is not None:
    bg_bytes = uploaded_bg.getvalue()
    bg_mime = uploaded_bg.type or "image/jpeg"
else:
    candidate_path = resolve_background_path(DEFAULT_BACKGROUNDS[bg_choice])
    if candidate_path is not None:
        bg_bytes = candidate_path.read_bytes()
        suffix = candidate_path.suffix.lower()
        if suffix == ".png":
            bg_mime = "image/png"
        elif suffix == ".webp":
            bg_mime = "image/webp"

if bg_bytes:
    apply_background(bg_bytes, mime_type=bg_mime, overlay_opacity=overlay_opacity)

if "db" not in st.session_state:
    st.session_state.db = load_data()

db = st.session_state.db
halls = db["halls"]
workshops = db["workshops"]

st.markdown(
    """
    <div class="hero-banner">
        <h1>Workshop Booking &amp; Conference Hall Management</h1>
        <p>Book a hall, set time and duration, track who booked it, and manage seats.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.subheader("Space Previews")
preview_cols = st.columns(3)

for col, (label, base_path) in zip(preview_cols, DEFAULT_BACKGROUNDS.items()):
    img_path = resolve_background_path(base_path)
    with col:
        if img_path is not None:
            st.image(str(img_path), caption=label, use_container_width=True)
        else:
            st.info(f"{label} image not found")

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
                st.error("Hall name cannot be empty.")
            elif find_hall(halls, clean_name):
                st.error("This hall already exists.")
            else:
                halls.append({"name": clean_name, "capacity": int(capacity)})
                save_data(db)
                st.success(f"Hall '{clean_name}' added with {capacity} seats.")
                st.rerun()

    if halls:
        st.dataframe(halls, use_container_width=True)

    if workshops:
        st.divider()
        st.caption("Cancel Scheduled Workshop / Booking")
        hall_cancel_target = st.selectbox(
            "Select booking to cancel",
            [w["name"] for w in workshops],
            key="halls_tab_cancel_select",
        )
        delete_workshop_by_name(workshops, db, hall_cancel_target, "halls_tab")

    st.divider()
    clear_hall_bookings_ui(workshops, halls, db, "halls_tab")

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

    if workshops:
        st.divider()
        st.caption("Cancel an Existing Booking")
        book_cancel_target = st.selectbox(
            "Select booking to cancel",
            [w["name"] for w in workshops],
            key="book_tab_cancel_select",
        )
        delete_workshop_by_name(workshops, db, book_cancel_target, "book_tab")

    st.divider()
    clear_hall_bookings_ui(workshops, halls, db, "book_tab")

with tab_list:
    st.subheader("Bookings & Organizer Filter")
    organizers = sorted({w["organizer"] for w in workshops})
    col_f1, col_f2 = st.columns(2)
    with col_f1:
        filter_org = st.selectbox("Filter by organizer", ["All"] + organizers)
    with col_f2:
        hall_filter_options = ["All"] + [h["name"] for h in halls]
        filter_hall = st.selectbox("Filter by hall", hall_filter_options)

    rows = []
    filtered_names = []
    for w in workshops:
        if filter_org != "All" and w["organizer"] != filter_org:
            continue
        if filter_hall != "All" and w["hall"] != filter_hall:
            continue
        hall_obj = find_hall(halls, w["hall"])
        cap = hall_obj["capacity"] if hall_obj else 0
        free_seats = max(0, cap - len(w["attendees"]))
        dur = w.get("duration_minutes") or compute_duration_minutes(w["start"], w["end"])
        status = "FULL" if cap > 0 and free_seats == 0 else ("LOW" if free_seats <= 3 else "OPEN")
        filtered_names.append(w["name"])
        rows.append({
            "Title": w["name"],
            "Booked By": w["organizer"],
            "Hall": w["hall"],
            "Date": w["date"],
            "Time": f"{w['start']} - {w['end']}",
            "Duration": format_duration(dur),
            "Capacity": cap,
            "Free Seats": free_seats,
            "Status": status,
            "Attendees": ", ".join(w["attendees"]) if w["attendees"] else "-",
        })

    if rows:
        st.dataframe(rows, use_container_width=True)
        st.download_button(
            "Download Schedule CSV",
            data=build_csv(rows),
            file_name="workshop_schedule.csv",
            mime="text/csv",
        )
        st.divider()
        st.caption("Cancel Filtered Booking")
        list_cancel_target = st.selectbox(
            "Select booking to cancel",
            filtered_names,
            key="list_tab_cancel_select",
        )
        delete_workshop_by_name(workshops, db, list_cancel_target, "list_tab")
    else:
        st.info("No bookings match the selected filter.")

    st.divider()
    clear_hall_bookings_ui(
        workshops,
        halls,
        db,
        "list_tab",
        default_hall=(filter_hall if filter_hall != "All" else None),
    )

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

        st.divider()
        st.caption("Delete Workshop / Hall Booking")
        delete_workshop_by_name(workshops, db, w["name"], "seats_tab")

        st.divider()
        clear_hall_bookings_ui(workshops, halls, db, "seats_tab", default_hall=w["hall"])
