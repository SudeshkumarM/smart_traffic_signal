from flask import Flask, render_template, jsonify, request, redirect, url_for
import threading, time
from traffic_logic import compute_green_time, get_priorities
try:
    from sensors.fake_ir_sensor import read_fake_ir_data
except Exception:
    # fallback tiny sensor if import fails
    import random
    def read_fake_ir_data():
        arrivals = {s: random.randint(0, 2) for s in ["North","South","East","West"]}
        # no emergency in fallback
        return arrivals, {s: False for s in arrivals}

app = Flask(__name__)

# ---------------- Shared state ----------------
state_lock = threading.Lock()
state = {
    "mode": "automatic",   # 'automatic' or 'manual'
    "counts": {"North": 10, "South": 8, "East": 12, "West": 6},   # current queue
    "incoming": {"North": 0, "South": 0, "East": 0, "West": 0},   # buffer arrivals
    "emergency": {"North": False, "South": False, "East": False, "West": False},
    "priority_cycle": [],   # snapshot for round: list of (side, count, reason, green_time)
    "active_index": 0,
    "timer": 0,
    "completed": False,
    "last_served": None
}

# Parameters
PASS_RATE_PER_SEC = 1
SENSOR_INTERVAL = 1
PAUSE_BETWEEN_ROUNDS = 1

# ---------------- Sensor thread ----------------
def sensor_thread():
    """When in automatic mode, read fake sensor arrivals and set incoming + emergency flags."""
    while True:
        with state_lock:
            mode = state["mode"]
        if mode == "automatic":
            arrivals, emerg = read_fake_ir_data()
            with state_lock:
                for s, a in arrivals.items():
                    state["incoming"][s] += int(a)
                # set emergency flags if found (do not clear them here)
                for s, e in emerg.items():
                    if e:
                        state["emergency"][s] = e
        time.sleep(SENSOR_INTERVAL)

# ---------------- Priority snapshot ----------------
def make_priority_snapshot():
    """Snapshot counts + emergency into priority_cycle used for full round."""
    with state_lock:
        counts_copy = dict(state["counts"])
        emerg_copy = dict(state["emergency"])
        last_served = state["last_served"]

    prios = get_priorities(counts_copy, emerg_copy)  # returns list (side, count, reason)

    # rotate to avoid serving same side twice consecutively if possible
    if last_served and prios and prios[0][0] == last_served and len(prios) > 1:
        prios = prios[1:] + prios[:1]

    cycle = []
    for side, cnt, reason in prios:
        emergency_flag = bool(emerg_copy.get(side))
        green = compute_green_time(cnt, emergency_flag)
        cycle.append((side, cnt, reason, green))

    with state_lock:
        state["priority_cycle"] = cycle
        state["completed"] = False

# ---------------- Run one round ----------------
def run_round():
    """Execute the snapshot cycle once: green each side in order."""
    with state_lock:
        cycle = list(state["priority_cycle"])
    if not cycle:
        return

    with state_lock:
        state["completed"] = False

    for idx, (side, snap_cnt, reason, green_time) in enumerate(cycle):
        # If during the round an emergency appears on a different side, prefer to end this round early
        with state_lock:
            if any(state["emergency"].values()):
                emerg_sides = [s for s, v in state["emergency"].items() if v]
                # if emergency exists and is not the current side, break to resnapshot
                if any(es != side for es in emerg_sides):
                    return

        # set active
        with state_lock:
            state["active_index"] = idx

        # green countdown
        for t in range(green_time, -1, -1):
            with state_lock:
                state["timer"] = t
                # vehicles pass on green side
                passed = min(state["counts"].get(side, 0), PASS_RATE_PER_SEC)
                state["counts"][side] = max(0, state["counts"].get(side, 0) - passed)

                # apply small arrivals from incoming to non-green sides (simulate arrival while red)
                for s in state["counts"].keys():
                    if s != side:
                        incoming = state["incoming"].get(s, 0)
                        if incoming > 0:
                            applied = min(incoming, 1)
                            state["counts"][s] = state["counts"].get(s, 0) + applied
                            state["incoming"][s] = state["incoming"].get(s, 0) - applied
            time.sleep(1)

        # after serving side, clear emergency if it was served
        with state_lock:
            state["last_served"] = side
            if state["emergency"].get(side):
                state["emergency"][side] = False

    # mark completed
    with state_lock:
        state["completed"] = True
        state["timer"] = 0
        state["active_index"] = 0

# ---------------- Controller loop ----------------
def controller_thread():
    """Main controller: snapshot priorities -> run round -> pause -> repeat."""
    while True:
        with state_lock:
            mode = state["mode"]
        # If manual, snapshot is based on current user-provided counts & emergency but we still run round.
        make_priority_snapshot()
        run_round()
        time.sleep(PAUSE_BETWEEN_ROUNDS)

# ---------------- Flask routes ----------------
@app.route("/")
def index():
    # Show simple selection UI (automatic / manual)
    with state_lock:
        ctx = {
            "mode": state["mode"],
            "counts": dict(state["counts"]),
            "emergency": dict(state["emergency"])
        }
    return render_template("index.html", **ctx)

@app.route("/set_mode", methods=["POST"])
def set_mode():
    mode = request.form.get("mode", "automatic")
    with state_lock:
        state["mode"] = mode
    return redirect(url_for("index"))

@app.route("/set_manual", methods=["POST"])
def set_manual():
    """Accept manual counts and emergency flags from form and apply them immediately."""
    # Expect form fields North_count, South_count, East_count, West_count and emergency checkboxes
    for side in ["North","South","East","West"]:
        try:
            v = int(request.form.get(f"{side}_count", 0))
            if v < 0: v = 0
        except Exception:
            v = 0
        with state_lock:
            state["counts"][side] = v
            # reset incoming buffer to 0 for manual entry clarity
            state["incoming"][side] = 0

    # emergencies
    for side in ["North","South","East","West"]:
        em = request.form.get(f"{side}_em", "")
        with state_lock:
            state["emergency"][side] = em if em else False

    return redirect(url_for("index"))

@app.route("/data")
def data():
    with state_lock:
        return jsonify({
            "mode": state["mode"],
            "counts": dict(state["counts"]),
            "incoming": dict(state["incoming"]),
            "emergency": dict(state["emergency"]),
            "priority": list(state["priority_cycle"]),
            "active_index": state["active_index"],
            "timer": state["timer"],
            "completed": state["completed"]
        })

# ---------------- Start threads & app ----------------
if __name__ == "__main__":
    # Start background threads
    threading.Thread(target=sensor_thread, daemon=True).start()
    threading.Thread(target=controller_thread, daemon=True).start()
    print("🚦 Traffic Signal Optimization Running at http://127.0.0.1:5000")
    app.run(debug=True)
