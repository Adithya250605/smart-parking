# Smart Parking Finder (Hackathon Prototype)

A lightweight Flask app that simulates real-time parking availability across zones. Click any slot to toggle its status or enable auto simulation for a live demo.

## Quick start

```bash
python -m venv .venv
. .venv/Scripts/activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000.
Admin tools live at http://127.0.0.1:5000/admin.

## Features

- Live availability counts by zone
- Click-to-toggle simulated slots
- Randomize occupancy with adjustable density
- Auto simulation for hands-free demos
- Map-style view toggle
- Admin panel for bulk actions
- SQLite persistence (keeps state across restarts)

## Notes

- State is stored in a local SQLite database file named `parking.db`.
- This is intended for hackathon demos, not production use.
