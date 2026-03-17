# traffic_signal.py
class TrafficSignal:
    STATES = {"red": "🔴", "green": "🟢", "yellow": "🟡"}

    def __init__(self, name):
        self.name = name
        self.state = "red"
        self.duration = 0

    def set_green(self, duration):
        self.state = "green"
        self.duration = duration

    def set_red(self):
        self.state = "red"
        self.duration = 0

    def tick(self):
        if self.duration > 0:
            self.duration -= 1
            if self.duration == 0:
                self.set_red()

    def get_state(self):
        return {"name": self.name, "state": self.state, "emoji": self.STATES[self.state], "duration": self.duration}


class TrafficSignalController:
    def __init__(self, directions=None):
        if directions is None:
            directions = ["North", "East", "South", "West"]
        self.signals = {d: TrafficSignal(d) for d in directions}

    def set_active(self, active_direction, green_duration):
        for d, sig in self.signals.items():
            if d == active_direction:
                sig.set_green(green_duration)
            else:
                sig.set_red()

    def set_all_red(self):
        for sig in self.signals.values():
            sig.set_red()

    def tick_all(self):
        for sig in self.signals.values():
            sig.tick()

    def get_all_states(self):
        return {d: s.get_state() for d, s in self.signals.items()}
