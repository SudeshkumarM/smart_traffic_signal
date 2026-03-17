import random

def read_fake_ir_data():
    """
    Simulate per-second arrivals and occasional emergency.
    Returns:
      arrivals: dict side->int (new vehicles arriving this second)
      emergency: dict side->False or str ("Ambulance" / "Fire Engine")
    """
    arrivals = {
        "North": random.randint(0, 3),
        "South": random.randint(0, 3),
        "East":  random.randint(0, 3),
        "West":  random.randint(0, 3)
    }
    emergency = {k: False for k in arrivals.keys()}
    if random.random() < 0.10:  # 10% chance per cycle
        side = random.choice(list(arrivals.keys()))
        emergency[side] = random.choice(["Ambulance", "Fire Engine"])
    return arrivals, emergency
