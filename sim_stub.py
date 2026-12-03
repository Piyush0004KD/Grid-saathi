"""STUB versions of the three agreed functions, so the dashboard runs today.

Who replaces what:
  A: build_neighbourhood and run_30_days (data, Open-Meteo, the 30-day loop)
  B: run_evening and its picking rules (fair mode and naive mode)
  D: draft_message (LLM, with these templates as the fallback)

Keep the return shapes the same and app.py needs no changes.
"""
import math
import random

STEP_MIN = 10            # minutes per time step
START_MIN = 18 * 60      # 18:00
MAX_DURATION_HOURS = 3.0
N_STEPS = int(MAX_DURATION_HOURS * 60 / STEP_MIN)
MONTHLY_CAP = 2          # most pauses one household can be asked for in a month
# Calibrated to published figures (see SOURCES): a two-wheeler swap pack is ~1 to 1.5 kWh and a kiosk holds
# 12 to 15 packs (NITI Aayog), so a station of ~4 kiosks holds ~60 packs = ~75 kWh. Keeping half in reserve for
# riders and discharging over ~1.5 h gives roughly 20 to 35 kW per station. These are assumptions, not measurements.
STATION_CAPACITY_KW = [35, 25, 20, 30]
STATION_ENERGY_HOURS = 1.5  # assumed usable battery energy at full station output
# Typical flexible loads (kW) a household or shop could pause. Appliance ratings are typical values (assumed).
PAUSE_KW = {"home": ([0.5, 0.75, 1.0, 1.5], [3, 4, 2, 1]),   # iron/washer, 1 HP water pump, heater, AC
            "shop": ([0.3, 0.5, 1.5], [4, 3, 1])}             # signboard, display lights, AC
SOURCES = [
    ("Evening shortfall shape", "Karnataka demand peaks in the early evening just as solar output collapses; "
     "about 492 hours of unmet demand a year, mostly March and April.", "Down To Earth (resource adequacy assessment)",
     "https://www.downtoearth.org.in/energy/karnatakas-renewable-surge-meets-a-reliability-wall-why-a-power-rich-state-still-faces-500-hours-of-shortage"),
    ("Household load", "Urban Indian homes use about 1,937 kWh a year (about 160 kWh a month); cooling is 40% of use. "
     "The evening load per home (about 0.55 kW) is our estimate from this.", "Down To Earth (residential energy survey)",
     "https://www.downtoearth.org.in/energy/cooling-appliances-now-drive-indias-household-electricity-use"),
    ("Swap station size", "Swap packs are about 1 to 1.5 kWh; a kiosk holds 12 to 15 packs; operators keep 30 to 70% "
     "more packs than are in circulation.", "NITI Aayog battery swapping report",
     "https://www.niti.gov.in/sites/default/files/2022-05/Battery_swapping_report_09052022.pdf"),
    ("Bengaluru demand growth", "Residential use in Bengaluru grew 28% from 2019-20 to 2024-25, with about 19% more consumers.",
     "Deccan Herald", "https://www.deccanherald.com/india/karnataka/bengaluru/bengaluru-homes-see-28-rise-in-power-use-in-six-years-3876762"),
]

# Kumaraswamy Layout, Bengaluru (approximate centre). Households and stations are simulated.
CENTER = (12.9078, 77.5658)
STATION_OFFSETS = [(0.0035, -0.0030), (0.0030, 0.0040), (-0.0035, -0.0035), (-0.0030, 0.0038)]


def _hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _step_count(duration_hours):
    return max(1, min(N_STEPS, round(float(duration_hours) * 60 / STEP_MIN)))


def _curve(peak_kw, duration_hours=MAX_DURATION_HOURS):
    """A smooth evening shortfall profile lasting the requested number of hours."""
    steps = _step_count(duration_hours)
    if peak_kw <= 0:
        return [0.0] * steps

    peak_i = min(steps - 1, round((steps - 1) / 3))
    values = []
    for i in range(steps):
        if steps == 1:
            shape = 1.0
        elif i <= peak_i:
            rise = max(1, peak_i)
            shape = math.sin(math.pi * i / (2 * rise))
        else:
            fall = max(1, steps - 1 - peak_i)
            shape = math.cos(math.pi * (i - peak_i) / (2 * fall))
        values.append(round(peak_kw * max(0.0, shape), 1))
    return values


def _battery_power_limit(state):
    """Limit station output by availability and the assumed 90-minute energy reserve."""
    available_kw = sum(s["available_kw"] for s in state["stations"])
    duration = max(float(state.get("shortage_duration_hours", MAX_DURATION_HOURS)), 0.01)
    energy_limited_kw = available_kw * min(1.0, STATION_ENERGY_HOURS / duration)
    return round(energy_limited_kw, 1)


def build_neighbourhood(seed=0, n_households=1000, battery_availability=0.6, peak_shortfall_kw=110,
                        shortage_duration_hours=MAX_DURATION_HOURS):
    """Stations, households and tonight's shortfall curve. All values are fake."""
    rng = random.Random(seed)
    geo = random.Random(seed + 99)  # separate generator so map positions never change the other data
    stations = [
        {"id": f"S{i + 1}", "capacity_kw": cap, "available_kw": round(cap * battery_availability),
         "lat": CENTER[0] + STATION_OFFSETS[i][0], "lon": CENTER[1] + STATION_OFFSETS[i][1]}
        for i, cap in enumerate(STATION_CAPACITY_KW)
    ]
    households = []
    for i in range(n_households):
        kind = "shop" if rng.random() < 0.2 else "home"
        households.append({
            "id": f"H{i + 1:04d}",
            "kind": kind,
            "agreed": rng.random() < 0.7,          # opted in by phone
            "critical": rng.random() < 0.06,       # medical or other critical load
            "smart_plug": rng.random() < 0.15,     # Tier 1 (automatic)
            "channel": rng.choice(["sms", "ivr"]),  # Tier 2 (asked by message or call)
            "lang": rng.choice(["en", "hi"]),
            "can_pause_kw": rng.choices(PAUSE_KW[kind][0], PAUSE_KW[kind][1])[0],
            "pauses_this_month": 0,
            "last_paused": -1,
            "lat": CENTER[0] + geo.gauss(0, 0.0032),
            "lon": CENTER[1] + geo.gauss(0, 0.0036),
        })
    return {
        "seed": seed,
        "day": 0,
        "stations": stations,
        "households": households,
        "shortage_duration_hours": float(shortage_duration_hours),
        "shortfall_kw": _curve(peak_shortfall_kw, shortage_duration_hours),
    }


def _pick(state, mode, need_kw):
    """Choose households to ask. 'fair' follows the rules; 'naive' is a random pick."""
    if need_kw <= 0:
        return []
    opted_in = [h for h in state["households"] if h["agreed"]]
    if mode == "naive":
        # Baseline for comparison: random opted-in homes, no critical check, no cap.
        random.Random(state["seed"] * 1000 + state["day"]).shuffle(opted_in)
        pool = opted_in
    else:
        pool = [h for h in opted_in if not h["critical"] and h["pauses_this_month"] < MONTHLY_CAP]
        random.Random(state["seed"] * 1000 + state["day"] + 7).shuffle(pool)  # random tie-break
        pool.sort(key=lambda h: (h["pauses_this_month"], h["last_paused"]))  # least-asked first
    chosen, covered = [], 0.0
    for h in pool:
        if covered >= need_kw:
            break
        chosen.append(h)
        covered += h["can_pause_kw"]
    return chosen


def run_evening(state, mode="fair"):
    """Batteries first, then households. Updates pause counts inside state."""
    shortfall = state["shortfall_kw"]
    battery_total = _battery_power_limit(state)
    battery = [min(s, battery_total) for s in shortfall]
    remaining = [round(s - b, 1) for s, b in zip(shortfall, battery)]

    chosen = _pick(state, mode, max(remaining))
    chosen_kw = sum(h["can_pause_kw"] for h in chosen)
    household = [round(min(r, chosen_kw), 1) for r in remaining]
    unserved = [round(r - h, 1) for r, h in zip(remaining, household)]

    for h in chosen:
        h["pauses_this_month"] += 1
        h["last_paused"] = state["day"]

    active = [i for i, v in enumerate(household) if v > 0]
    window = None
    if active:
        window = (START_MIN + active[0] * STEP_MIN, START_MIN + (active[-1] + 1) * STEP_MIN)

    return {
        "mode": mode,
        "day": state["day"],
        "step_min": STEP_MIN,
        "times": [START_MIN + i * STEP_MIN for i in range(len(shortfall))],
        "shortfall_kw": shortfall,
        "battery_kw": battery,
        "household_kw": household,
        "unserved_kw": unserved,
        "window": window,
        "asked": [
            {
                "id": h["id"], "kind": h["kind"], "kw": h["can_pause_kw"],
                "channel": h["channel"], "lang": h["lang"], "smart_plug": h["smart_plug"],
                "critical": h["critical"], "pauses": h["pauses_this_month"],
                "lat": h["lat"], "lon": h["lon"],
            }
            for h in chosen
        ],
    }


def _gini(values):
    xs = sorted(values)
    n, total = len(xs), sum(xs)
    if n == 0 or total == 0:
        return 0.0
    weighted = sum((i + 1) * x for i, x in enumerate(xs))
    return (2 * weighted) / (n * total) - (n + 1) / n


def run_30_days(mode="fair", seed=0, n_households=1000, battery_availability=0.6, peak_shortfall_kw=110,
                shortage_duration_hours=MAX_DURATION_HOURS):
    """Run 30 evenings with varying shortfalls and report the fairness numbers."""
    rng = random.Random(seed + 1)
    state = build_neighbourhood(seed, n_households, battery_availability, peak_shortfall_kw,
                                shortage_duration_hours)
    days = []
    for day in range(30):
        state["day"] = day
        peak = round(peak_shortfall_kw * rng.uniform(0.4, 1.1), 1)
        state["shortfall_kw"] = _curve(peak, shortage_duration_hours)
        r = run_evening(state, mode)
        days.append({
            "day": day + 1,
            "peak_shortfall_kw": peak,
            "homes_asked": len(r["asked"]),
            "peak_unserved_kw": max(r["unserved_kw"]),
        })

    homes = state["households"]
    counts = [h["pauses_this_month"] for h in homes]
    eligible = [h["pauses_this_month"] for h in homes if h["agreed"] and not h["critical"]]
    return {
        "mode": mode,
        "days": days,
        "pauses": {h["id"]: h["pauses_this_month"] for h in homes if h["agreed"]},
        "metrics": {
            "critical_homes_paused": sum(1 for h in homes if h["critical"] and h["pauses_this_month"] > 0),
            "max_pauses_one_home": max(counts),
            "homes_ever_paused": sum(1 for c in counts if c > 0),
            "homes_over_cap": sum(1 for c in counts if c > MONTHLY_CAP),
            "evenness_gini": round(_gini(eligible), 2),
            "nights_with_gap_left": sum(1 for d in days if d["peak_unserved_kw"] > 0),
        },
    }


def draft_message(household, window, lang=None):
    """Template request message. D replaces this with the LLM version.
    The Hindi text should be checked by a Hindi speaker before the demo."""
    lang = lang or household["lang"]
    start, end = _hhmm(window[0]), _hhmm(window[1])
    shop = household["kind"] == "shop"
    if household["smart_plug"]:
        if lang == "hi":
            return f"ग्रिड-साथी: आपका स्मार्ट प्लग {start} से {end} तक बंद किया गया है। रोकने के लिए STOP लिखें।"
        return f"Grid-Saathi: your smart plug is paused from {start} to {end}. Reply STOP to opt out."
    if lang == "hi":
        load = "दुकान के साइनबोर्ड की लाइट" if shop else "पानी का पंप"
        return (f"ग्रिड-साथी: मोहल्ले में बिजली कम पड़ रही है। कृपया {start} से {end} के बीच "
                f"{load} बंद रखें। भाग न लेने के लिए STOP लिखें।")
    load = "signboard lights" if shop else "water pump"
    return (f"Grid-Saathi: the neighbourhood is short of power. Please pause your {load} "
            f"between {start} and {end}. Reply STOP to opt out.")


# ------------------------------------------------------------------
# Confirm-and-replace loop and relay handoff (B owns this in the real code)
# ------------------------------------------------------------------
RELAY_STEPS = 2      # a helper pauses for about 20 minutes, then hands off to the next home
COMPLIANCE = 0.9     # message-based helpers deliver ~90% of the promised kW (assumption)


def _queue(state, rng):
    """Eligible homes in fair order: opted in, not critical, under the cap, fewest pauses, least recent."""
    pool = [h for h in state["households"] if h["agreed"] and not h["critical"] and h["pauses_this_month"] < MONTHLY_CAP]
    rng.shuffle(pool)  # random tie-break
    pool.sort(key=lambda h: (h["pauses_this_month"], h["last_paused"]))
    return pool


def draft_handoff_message(household, end_min, lang=None):
    """Thank-you sent to a home whose turn is ending. D replaces this with the LLM version.
    The Hindi text should be checked by a Hindi speaker before the demo."""
    lang = lang or household["lang"]
    end = _hhmm(end_min)
    if lang == "hi":
        return f"ग्रिड-साथी: मदद के लिए धन्यवाद। आपका विराम {end} पर समाप्त होता है, आप सामान्य रूप से उपयोग कर सकते हैं।"
    return f"Grid-Saathi: thank you for helping. Your pause ends at {end}; you can switch back on."


def run_evening_live(state, response_rate=0.8, replace=True, seed=None):
    """One evening with real human behaviour: some homes do not reply, some deliver less than promised.
    replace=True  : confirm-and-replace loop plus relay handoff (ask, confirm, replace, hand off).
    replace=False : ask once and hope (what a plan without the loop would do).
    Updates pause counts in state for homes that said yes."""
    rng = random.Random((state["seed"] * 1000 + state["day"] if seed is None else seed) + 31)
    shortfall = state["shortfall_kw"]
    total_batt = _battery_power_limit(state)
    battery = [min(x, total_batt) for x in shortfall]
    need = [round(x - b, 1) for x, b in zip(shortfall, battery)]
    queue = _queue(state, rng)
    t = lambda i: START_MIN + i * STEP_MIN
    helpers, events = [], []
    stats = {"asked": 0, "replied": 0, "no_reply": 0, "replacements": 0, "handoffs": 0}

    def delivered_kw(h):
        return h["can_pause_kw"] if h["smart_plug"] else round(h["can_pause_kw"] * COMPLIANCE, 2)

    def ask(h, i, end_i, replacement):
        """Ask a home to pause from step i to end_i. Returns the helper record if it says yes."""
        ask_t = max(t(i) - STEP_MIN, START_MIN)
        win = (t(i), t(end_i))
        stats["asked"] += 1
        stats["replacements"] += 1 if replacement else 0
        events.append({"time": ask_t, "home": h["id"], "event": "Replacement asked" if replacement else "Asked",
                       "channel": "Smart plug" if h["smart_plug"] else ("SMS" if h["channel"] == "sms" else "Voice call"),
                       "message": draft_message(h, win)})
        if h["smart_plug"] or rng.random() < response_rate:
            stats["replied"] += 1
            h["pauses_this_month"] += 1
            h["last_paused"] = state["day"]
            events.append({"time": ask_t + 5, "home": h["id"], "event": "Confirmed", "channel": "Reply", "message": "YES (pause confirmed)"})
            rec = {"id": h["id"], "kind": h["kind"], "kw": h["can_pause_kw"], "delivered_kw": delivered_kw(h),
                   "smart_plug": h["smart_plug"], "start": win[0], "end": win[1], "status": "Paused", "_h": h}
            helpers.append(rec)
            return rec
        stats["no_reply"] += 1
        events.append({"time": ask_t + 5, "home": h["id"], "event": "No reply", "channel": "Reply",
                       "message": "No answer in time" + ("; asking the next fair home" if replace else "")})
        return None

    n_steps = len(shortfall)
    delivered = [0.0] * n_steps
    if replace:
        active, failed_last = [], False
        for i in range(n_steps):
            for hp in [x for x in active if x["end"] <= t(i)]:
                active.remove(hp)
                stats["handoffs"] += 1
                events.append({"time": t(i) - 5, "home": hp["id"], "event": "Thank you, turn ends", "channel": "SMS",
                               "message": draft_handoff_message(hp["_h"], hp["end"])})
            if need[i] <= 0:
                for hp in active:
                    hp["end"] = t(i)
                active.clear()
                continue
            cur = sum(x["delivered_kw"] for x in active)
            while cur < need[i] - 1e-9 and queue:
                h = queue.pop(0)
                rec = ask(h, i, min(i + RELAY_STEPS, n_steps), failed_last)
                failed_last = rec is None
                if rec:
                    active.append(rec)
                    cur += rec["delivered_kw"]
            delivered[i] = round(min(cur, need[i]), 1)
    else:
        first = next((i for i, n in enumerate(need) if n > 0), None)
        if first is not None:
            last = max(i for i, n in enumerate(need) if n > 0)
            promised = 0.0
            active = []
            while promised < max(need) and queue:
                h = queue.pop(0)
                promised += h["can_pause_kw"]
                rec = ask(h, first, last + 1, False)
                if rec:
                    active.append(rec)
            cur = sum(x["delivered_kw"] for x in active)
            for i in range(n_steps):
                delivered[i] = round(min(cur, need[i]), 1) if need[i] > 0 else 0.0

    for hp in helpers:
        hp.pop("_h", None)
    events.sort(key=lambda e: e["time"])
    return {
        "response_rate": response_rate, "replace": replace, "day": state["day"], "step_min": STEP_MIN,
        "times": [t(i) for i in range(n_steps)], "shortfall_kw": shortfall, "battery_kw": battery,
        "household_kw": delivered, "unserved_kw": [round(n - d, 1) for n, d in zip(need, delivered)],
        "helpers": helpers, "events": events, "stats": stats,
    }


def run_30_days_live(response_rate=0.8, replace=True, seed=0, n_households=1000, battery_availability=0.6,
                     peak_shortfall_kw=110, shortage_duration_hours=MAX_DURATION_HOURS):
    """30 evenings with the live loop. Returns how many nights still had a gap."""
    rng = random.Random(seed + 1)
    state = build_neighbourhood(seed, n_households, battery_availability, peak_shortfall_kw,
                                shortage_duration_hours)
    gap_nights, unserved_kwh, no_replies = 0, 0.0, 0
    for day in range(30):
        state["day"] = day
        state["shortfall_kw"] = _curve(
            round(peak_shortfall_kw * rng.uniform(0.4, 1.1), 1), shortage_duration_hours
        )
        r = run_evening_live(state, response_rate, replace)
        u = sum(r["unserved_kw"]) * STEP_MIN / 60
        gap_nights += 1 if u > 0.05 else 0
        unserved_kwh += u
        no_replies += r["stats"]["no_reply"]
    return {"nights_with_gap_left": gap_nights, "unserved_kwh": round(unserved_kwh, 1), "no_replies": no_replies}
