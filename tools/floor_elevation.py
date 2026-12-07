"""Hospital campus floor elevation contract; mirrors src/FloorElevation.h."""


def anchors_for(plan, building):
    anchors = []
    for entry in plan.get('levels', []):
        if entry.get('building', 'main') != building or 'elevationCm' not in entry:
            continue
        level, elevation = entry.get('level'), entry['elevationCm']
        if type(level) is not int or type(elevation) is not int or not 0 <= level <= 31 or not 0 <= elevation <= 100000:
            raise ValueError('Invalid floor elevation')
        anchors.append((level, elevation))
    anchors.sort()
    for (a, x), (b, y) in zip(anchors, anchors[1:]):
        if a == b or y - x < 200 * (b - a):
            raise ValueError('Floor elevations must increase by at least 2m per level')
    return anchors


def base_cm(anchors, level, nominal_cm):
    if type(level) is not int or type(nominal_cm) is not int or not 0 <= level <= 32 or not 200 <= nominal_cm <= 1000:
        raise ValueError('Invalid floor elevation query')
    if not anchors:
        return (level - 1) * nominal_cm
    for i, (hi, y) in enumerate(anchors):
        if level == hi:
            return y
        if level < hi:
            if i == 0:
                return y + (level - hi) * nominal_cm
            lo, x = anchors[i - 1]
            return x + (y - x) * (level - lo) // (hi - lo)
    lo, x = anchors[-1]
    return x + (level - lo) * nominal_cm
