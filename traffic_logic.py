def compute_green_time(vehicle_count, emergency=False):
    """
    Compute green time:
      - 1 vehicle = 1 second
      - Minimum 5 seconds, maximum 60 seconds
      - Emergency: at least 20 seconds (or vehicle_count if larger up to 60)
    """
    try:
        vc = int(vehicle_count)
    except Exception:
        vc = 5

    if emergency:
        # emergency gets at least 20s (or more if vc > 20) but not exceed 60
        return max(20, min(vc, 60))

    # normal
    g = vc
    if g < 5:
        g = 5
    if g > 60:
        g = 60
    return g


def get_priorities(counts, emergencies):
    """
    Build priority list:
     - All emergency sides first (in the order found)
     - Then remaining sides sorted by vehicle count (descending)
    Returns list of tuples: (side, vehicle_count, reason)
    """
    priorities = []
    # emergency first
    for side, flag in emergencies.items():
        if flag:
            reason = f"Emergency - {flag}" if flag is not True else "Emergency"
            priorities.append((side, counts.get(side, 0), reason))

    # remaining by count
    remaining = [(s, counts.get(s, 0)) for s in counts.keys() if s not in [p[0] for p in priorities]]
    remaining.sort(key=lambda x: x[1], reverse=True)
    for s, cnt in remaining:
        priorities.append((s, cnt, "High vehicle density"))
    return priorities
