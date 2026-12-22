# Workshop Booking & Conference Hall Management (simple version)
import json
from datetime import datetime

FILE = "data.json"   # the file where we save everything
halls = []           # each hall: {"name": ..., "capacity": ...}
workshops = []       # each workshop: {"name", "organizer", "hall", "date", "start", "end", "attendees"}

# ---------- saving and loading ----------
def save():
    """Save halls and workshops to the file."""
    try:
        with open(FILE, "w", encoding="utf-8") as f:
            json.dump({"halls": halls, "workshops": workshops}, f, indent=2)
    except OSError:
        print("Warning: could not save the data to a file.")


def load():
    """Load halls and workshops from the file (if it exists and is fine)."""
    try:
        with open(FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        halls.extend(data["halls"])
        workshops.extend(data["workshops"])
        # old files saved the hour as a number (10), change it to "10:00"
        for w in workshops:
            for key in ("start", "end"):
                if isinstance(w[key], int):
                    w[key] = str(w[key]).zfill(2) + ":00"
    except FileNotFoundError:
        pass                      # first time: no file yet, that is fine
    except (ValueError, KeyError, OSError):
        print("Warning: the data file is damaged. Starting empty.")


# ---------- reading input safely ----------
def ask(message):
    """Ask a question and remove extra spaces from the answer."""
    return input(message).strip()


def read_number(message):
    """Ask for a whole number bigger than 0."""
    while True:
        try:
            number = int(ask(message))
            if number > 0:
                return number
            print("The number must be bigger than 0.")
        except ValueError:
            print("Please enter numbers only.")


def read_time(message):
    """Ask for a time. Examples: 10 or 10:00 or 10:15 or 10:30."""
    while True:
        parts = ask(message).split(":")
        if len(parts) == 1:
            parts.append("00")        # "10" means "10:00"

        if len(parts) != 2 or not parts[0].isdecimal() or not parts[1].isdecimal():
            print("Wrong time. Example: 10 or 10:30")
            continue

        hour = int(parts[0])
        minute = int(parts[1])
        if hour > 23 or minute > 59 or len(parts[1]) != 2:
            print("Hours are 0 to 23 and minutes are 00 to 59.")
        else:
            return str(hour).zfill(2) + ":" + str(minute).zfill(2)


def read_date():
    """Ask for a date. Examples: 2026-12-01 or 01/12/2026."""
    while True:
        text = ask("Date (example 2026-12-01): ")
        for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
            try:
                return datetime.strptime(text, pattern).strftime("%Y-%m-%d")
            except ValueError:
                pass
        print("Wrong date. Example: 2026-12-01")


# ---------- searching ----------
def find_hall(name):
    for hall in halls:
        if hall["name"].lower() == name.lower():
            return hall
    return None


def find_workshop(name):
    for workshop in workshops:
        if workshop["name"].lower() == name.lower():
            return workshop
    return None


def print_names(title, items):
    print(title)
    for item in items:
        print("  *", item["name"])


def find_conflict(hall_name, date, start, end):
    """Return the workshop that uses this hall at the same time, or None."""
    for w in workshops:
        if w["hall"] == hall_name and w["date"] == date:
            if start < w["end"] and end > w["start"]:
                return w
    return None


# ---------- main features ----------
def add_hall():
    name = ask("Hall name: ")
    if name == "":
        print("ERROR: the name cannot be empty.")
        return
    if find_hall(name):
        print("ERROR: this hall already exists.")
        return
    capacity = read_number("Capacity (number of seats): ")
    halls.append({"name": name, "capacity": capacity})
    save()
    print("Hall added:", name, "- seats:", capacity)


def add_workshop():
    if len(halls) == 0:
        print("ERROR: there are no halls yet. Choose 1 first to add a hall.")
        return
    name = ask("Workshop name: ")
    organizer = ask("Organizer name: ")
    if name == "" or organizer == "":
        print("ERROR: the name cannot be empty.")
        return
    if find_workshop(name):
        print("ERROR: this workshop already exists. Workshop was NOT added.")
        return
    print_names("Available halls:", halls)
    hall = find_hall(ask("Hall name: "))
    if hall is None:
        print("ERROR: hall not found. Workshop was NOT added.")
        return
    date = read_date()
    start = read_time("Start time (example 10:30): ")
    end = read_time("End time (example 12:00): ")
    if end <= start:
        print("ERROR: end time must be after start time. Workshop was NOT added.")
        return
    other = find_conflict(hall["name"], date, start, end)
    if other:
        print("ERROR: the hall is already booked by:", other["name"],
              "from", other["start"], "to", other["end"],
              "- Workshop was NOT added.")
        return
    workshops.append({"name": name, "organizer": organizer, "hall": hall["name"],
                      "date": date, "start": start, "end": end, "attendees": []})
    save()
    print("Workshop added:", name, "| total workshops now:", len(workshops))


def print_workshop(w):
    seats = find_hall(w["hall"])["capacity"] - len(w["attendees"])
    print("-", w["name"], "| organizer:", w["organizer"], "| hall:", w["hall"],
          "|", w["date"], "|", w["start"], "to", w["end"])
    if seats > 0:
        print("   Free seats:", seats)
    else:
        print("   FULL")
    print("   Attendees:", w["attendees"])


def show_workshops():
    if len(workshops) == 0:
        print("No workshops yet.")
    for w in workshops:
        print_workshop(w)


def show_organizer_schedule():
    organizer = ask("Organizer name: ")
    found = False
    for w in workshops:
        if w["organizer"].lower() == organizer.lower():
            print_workshop(w)
            found = True
    if not found:
        print("No workshops for this organizer.")


def book_seat():
    print_names("Workshops:", workshops)
    w = find_workshop(ask("Workshop name: "))
    if w is None:
        print("ERROR: workshop not found.")
        return
    if len(w["attendees"]) >= find_hall(w["hall"])["capacity"]:
        print("Sorry, the workshop is full.")
        return
    person = ask("Your name: ")
    if person == "":
        print("ERROR: the name cannot be empty.")
        return
    for p in w["attendees"]:
        if p.lower() == person.lower():
            print("This name is already booked.")
            return
    w["attendees"].append(person)
    save()
    print("Booking confirmed for", person)


def cancel_booking():
    w = find_workshop(ask("Workshop name: "))
    if w is None:
        print("ERROR: workshop not found.")
        return
    person = ask("Your name: ")
    for p in w["attendees"]:
        if p.lower() == person.lower():
            w["attendees"].remove(p)
            save()
            print("Booking cancelled.")
            return
    print("Booking not found.")


def main():
    load()
    while True:
        print("\n===== Workshop Booking System =====")
        print("1. Add hall")
        print("2. Add workshop")
        print("3. Show workshops")
        print("4. Book a seat")
        print("5. Cancel booking")
        print("6. Organizer schedule")
        print("0. Exit")
        choice = ask("Choose: ")
        if choice == "1":
            add_hall()
        elif choice == "2":
            add_workshop()
        elif choice == "3":
            show_workshops()
        elif choice == "4":
            book_seat()
        elif choice == "5":
            cancel_booking()
        elif choice == "6":
            show_organizer_schedule()
        elif choice == "0":
            print("Goodbye!")
            break
        else:
            print("Invalid choice.")


main()
