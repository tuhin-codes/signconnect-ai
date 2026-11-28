"""Temporal feature contract mirrored by src/sign/temporal.js."""
import numpy as np

JOINTS = (0, 4, 5, 8, 9, 12, 13, 16, 17, 20)
STEPS = 10


def active_bounds(times, masks):
    active = np.flatnonzero(masks.any(axis=1))
    if len(active) < 5 or times[active[-1]] - times[active[0]] < 250:
        return None
    return max(times[0], times[active[0]] - 80), min(times[-1], times[active[-1]] + 80)


def vector(times, frames, representation, modality, jitter=(0, 0), anchor_weight=1):
    times = np.asarray(times)
    frames = np.asarray(frames, dtype=np.float64)
    if len(times) < 5:
        return None
    hand = frames[:, :128].reshape(-1, 2, 64)
    masks = hand[:, :, 0] > 0
    bounds = active_bounds(times, masks)
    if bounds is None:
        return None
    start, end = bounds
    interval = end - start
    start += interval*jitter[0]
    end += interval*jitter[1]
    keep = (times >= start) & (times <= end)
    wrists = hand[:, :, 1:4]
    palm_dist = np.linalg.norm(hand[:, :, 28:30] - wrists[:, :, :2], axis=2)
    center = np.median(wrists[keep][masks[keep]][:, :2], axis=0)
    scale = max(np.median(palm_dist[keep][masks[keep]]), .025)
    if not np.isfinite(scale):
        return None
    sample_times = np.linspace(start, end, STEPS)
    step_rows = []
    extra_dim = {'hand': 0, 'pose': 27, 'face': 78}[modality]
    for time in sample_times:
        nearest = np.searchsorted(times, time)
        nearest = min(nearest, len(times) - 1)
        if nearest and abs(time-times[nearest-1]) <= abs(time-times[nearest]):
            nearest -= 1
        row = []
        for side in range(2):
            seen = np.flatnonzero(masks[:, side])
            if not len(seen):
                row.extend([0]*34)
                continue
            chosen = min(seen, key=lambda index: abs(times[index]-time))
            if abs(times[chosen]-time) > 175:
                row.extend([0]*34)
                continue
            p = hand[chosen, side, 1:].reshape(21, 3)
            relative = ((p[list(JOINTS)] - p[0]) / scale).ravel()
            row.extend((1, *((p[0, :2]-center)/scale), p[0, 1]*anchor_weight, *relative))
        if extra_dim:
            extra = frames[nearest, 128:128+extra_dim].reshape(-1, 3).copy()
            valid = np.any(extra != 0, axis=1)
            extra[valid, :2] = (extra[valid, :2] - center) / scale
            extra[valid, 2] /= scale
            row.extend(extra.ravel())
        step_rows.append(row)
    rows = np.array(step_rows)
    pooled = np.concatenate((rows.mean(axis=0), rows.std(axis=0), rows.max(axis=0)-rows.min(axis=0)))
    return pooled if representation == 'pooled' else np.concatenate((rows.ravel(), pooled))
