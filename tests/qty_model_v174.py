# Python mirror of the v174 swipe-up 件數 mapping in app.js (qtySwipeValue).
import math
def _floor(x): return math.floor(x + 1e-9)
def qty_v174(start_y, up):
    S, MAX, MARGIN, TH = 24.0, 30, 4, 40.0
    up = max(0.0, up)
    clamp = lambda n: max(1, min(MAX, n))
    if up < TH: return 1
    room = max(TH + 1, (start_y or 0) - MARGIN)
    E, base = TH + 2 * S, 4
    for k in (4, 3):
        cand, b = TH + k * S, 2 + k
        if room - cand >= (MAX - b) * 1.0:
            E, base = cand, b; break
    if up < E: return clamp(2 + _floor((up - TH) / S))
    M = MAX - base
    R = room - E
    u = min(up, room) - E
    a = 1 / S
    if a * R >= M: c = u / S
    elif 1 / (2 * M / R - a) >= 1.5:
        b = (M - a * R) / (R * R)
        c = a * u + b * u * u
    else: c = M * u / R
    return clamp(int(base) + _floor(c))
