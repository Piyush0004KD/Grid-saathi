"""Grid-Saathi dashboard (Streamlit). Run with:  streamlit run app.py

It calls the three agreed functions through `sim`. To use the real code, change the
import below to the real module; nothing else here needs to change.
"""
from collections import Counter

import altair as alt
import pandas as pd
import pydeck as pdk
import streamlit as st

import sim_stub as sim  # swap for the real module once A and B finish
import weather

GREEN, AMBER, RED, BLUE, PURPLE, GREY = "#1B7A5A", "#F2B134", "#D9534F", "#2F6FDE", "#7B4FD6", "#9AA8A0"


def time_axis(times):
    start = times[0]
    end = times[-1] + sim.STEP_MIN
    values = list(range(start, end + 1, 30))
    if values[-1] != end:
        values.append(end)
    return alt.Axis(
        values=values,
        labelExpr="floor(datum.value / 60) + ':' + (datum.value % 60 < 10 ? '0' : '') + (datum.value % 60)",
        title="Time (evening)",
    )

st.set_page_config(page_title="Grid-Saathi", page_icon="⚡", layout="wide")

st.markdown(f"""
<style>
.block-container {{ padding-top: 3.2rem; max-width: 1250px; }}
#MainMenu, footer {{ visibility: hidden; }}
.hero {{ background: linear-gradient(120deg,#0F4D39 0%,{GREEN} 55%,#2FA97F 100%); color:#fff;
  border-radius:18px; padding:26px 32px; margin-bottom:18px; box-shadow:0 6px 18px rgba(27,122,90,.25); }}
.hero h1 {{ margin:0; font-size:2.1rem; color:#fff; padding:0; }}
.hero p {{ margin:6px 0 14px; opacity:.92; font-size:1.02rem; }}
.chip {{ display:inline-block; background:rgba(255,255,255,.18); border:1px solid rgba(255,255,255,.35);
  padding:3px 12px; border-radius:999px; font-size:.82rem; margin-right:8px; }}
.kpi {{ border-radius:16px; padding:16px 20px; color:#fff; box-shadow:0 4px 12px rgba(0,0,0,.10); }}
.kpi .lab {{ font-size:.85rem; opacity:.92; }}
.kpi .val {{ font-size:2.1rem; font-weight:700; line-height:1.15; }}
.kpi .sub {{ font-size:.78rem; opacity:.85; }}
.k-blue {{ background:linear-gradient(135deg,#2F6FDE,#5C93F0); }}
.k-green {{ background:linear-gradient(135deg,#1B7A5A,#37A87F); }}
.k-amber {{ background:linear-gradient(135deg,#E39A0B,#F5C04A); color:#2B1D00; }}
.k-red {{ background:linear-gradient(135deg,#C0392B,#E5675B); }}
.banner {{ border-radius:14px; padding:14px 20px; margin-bottom:16px; font-size:1.05rem; display:flex; gap:14px; align-items:center; }}
.b-ok {{ background:#E3F4EC; border:1.5px solid {GREEN}; color:#0F4D39; }}
.b-warn {{ background:#FFF1D6; border:1.5px solid #D68F00; color:#6B4300; }}
.banner b {{ font-size:1.15rem; }}
.chk {{ width:100%; border-collapse:collapse; background:#fff; border-radius:12px; overflow:hidden; box-shadow:0 2px 8px rgba(0,0,0,.06); }}
.chk th {{ background:{BLUE}; color:#fff; text-align:left; padding:9px 14px; font-size:.85rem; }}
.chk td {{ padding:9px 14px; border-top:1px solid #E5ECE8; font-size:.92rem; }}
.pass {{ color:{GREEN}; font-weight:700; }} .fail {{ color:{RED}; font-weight:700; }}
.why {{ background:#FFF8E6; border-left:6px solid #D68F00; border-radius:12px; padding:12px 18px; margin-top:12px; }}
.why li {{ margin:3px 0; }}
.sec {{ border-radius:14px; padding:10px 18px; color:#fff; font-weight:700; font-size:1.05rem;
  margin:26px 0 10px; display:flex; justify-content:space-between; align-items:center; }}
.sec small {{ font-weight:400; opacity:.9; font-size:.85rem; }}
.s-green {{ background:{GREEN}; }} .s-amber {{ background:#D68F00; }}
.s-teal {{ background:#0E7C86; }} .s-red {{ background:#B03A48; }} .s-blue {{ background:{BLUE}; }} .s-purple {{ background:{PURPLE}; }}
.cmp {{ background:#fff; border-radius:14px; padding:12px 16px; border-left:6px solid {BLUE};
  box-shadow:0 2px 8px rgba(0,0,0,.06); margin-bottom:10px; }}
.cmp .lab {{ font-size:.82rem; color:#5B6B63; }}
.cmp .row {{ display:flex; gap:22px; align-items:baseline; }}
.good {{ color:{GREEN}; font-weight:700; font-size:1.5rem; }}
.bad {{ color:{RED}; font-weight:700; font-size:1.5rem; }}
.tag {{ font-size:.75rem; color:#5B6B63; }}
section[data-testid="stSidebar"] {{ background:#E6EEE9; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ background:#fff; border-radius:14px; }}
</style>
""", unsafe_allow_html=True)


def hhmm(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def section(cls, title, note=""):
    st.markdown(f'<div class="sec {cls}"><span>{title}</span><small>{note}</small></div>', unsafe_allow_html=True)


def kpi(col, cls, label, value, sub=""):
    col.markdown(f'<div class="kpi {cls}"><div class="lab">{label}</div><div class="val">{value}</div>'
                 f'<div class="sub">{sub}</div></div>', unsafe_allow_html=True)


@st.cache_data(show_spinner=False)
def tonight(mode, seed, n_households, availability, peak, duration):
    state = sim.build_neighbourhood(
        seed, n_households=n_households, battery_availability=availability, peak_shortfall_kw=peak,
        shortage_duration_hours=duration,
    )
    return sim.run_evening(state, mode)


@st.cache_data(show_spinner=False)
def month(mode, seed, n_households, availability, peak, duration):
    return sim.run_30_days(
        mode, seed=seed, n_households=n_households,
        battery_availability=availability, peak_shortfall_kw=peak, shortage_duration_hours=duration,
    )


# ---------------------------------------------------------------- sidebar
with st.sidebar:
    st.markdown("### ⚡ Grid-Saathi controls")
    with st.form("controls"):
        demand = st.slider("Electricity demand (kW)", 0, 2000, 1000, 25)
        solar = st.slider("Solar generation (kW)", 0, 1000, 275, 25)
        grid_supply = st.slider("Grid supply (kW)", 0, 1000, 75, 25)
        availability = st.slider("Battery availability (%)", 0, 100, 20, 5)
        duration = st.slider("Shortage duration (hours)", 0.5, 3.0, 1.5, 0.5)
        n_homes = st.slider("Households on this feeder", 200, 2000, 1000, 100)
        seed = st.number_input("Random seed", 0, 999, 0)
        live = st.checkbox("Use live weather for tonight (Open-Meteo)")
        city = st.selectbox("City", list(weather.CITIES))
        st.form_submit_button("Run Grid-Saathi", type="primary", width="stretch")
    st.caption(
        "All data is simulated. The software only sends commands to equipment "
        "assumed to exist. Currently running on stub code (sim_stub.py)."
    )

base_peak = max(0.0, float(demand - solar - grid_supply))
weather_note = None
if live:
    peak, weather_note = weather.tonight_peak(city, base_peak)
else:
    peak = base_peak
params = dict(seed=int(seed), n_households=int(n_homes), availability=availability / 100,
              peak=float(peak), duration=float(duration))
with st.sidebar:
    st.caption(f"Net shortfall from demand, solar and grid supply: {peak:.0f} kW.")

fair = tonight("fair", **params)
step = fair["step_min"]


def kwh(series):
    return sum(series) * step / 60


# ---------------------------------------------------------------- header
st.markdown(f"""
<div class="hero">
  <h1>⚡ Grid-Saathi</h1>
  <p>Keeping neighbourhood power on, fairly. Batteries first. Opted-in homes pause something that
  can wait only if the batteries cannot cover the gap.</p>
  <span class="chip">Simulated data</span>
  <span class="chip">{n_homes} households</span>
  <span class="chip">Batteries {availability}% available</span>
  <span class="chip">{'Live weather: ' + city if live else 'Net shortfall ' + str(round(peak)) + ' kW'}</span>
</div>
""", unsafe_allow_html=True)
if weather_note:
    st.info(f"Peak shortfall set to {peak:.0f} kW. Source: {weather_note}.")

# ---------------------------------------------------------------- verdict banner
gap_kwh = kwh(fair["unserved_kw"])
max_p = max((h["pauses"] for h in fair["asked"]), default=0)
crit_touched = sum(1 for h in fair["asked"] if h["critical"])
if gap_kwh <= 0:
    st.markdown(
        f'<div class="banner b-ok"><span style="font-size:1.6rem">✅</span><div><b>Tonight: shortfall covered.</b> '
        f'{len(fair["asked"])} homes and shops asked, {crit_touched} critical homes touched, '
        f'no home asked more than {max(max_p, 0)} time(s) this month.</div></div>', unsafe_allow_html=True)
else:
    st.markdown(
        f'<div class="banner b-warn"><span style="font-size:1.6rem">⚠️</span><div><b>Tonight: a gap of {gap_kwh:.0f} kWh remains.</b> '
        f'Grid-Saathi will not pause critical homes or go over the monthly cap, so this is left for the utility. '
        f'{len(fair["asked"])} homes asked.</div></div>', unsafe_allow_html=True)

# ---------------------------------------------------------------- KPIs
k1, k2, k3, k4 = st.columns(4)
kpi(k1, "k-blue", "Peak shortfall", f"{max(fair['shortfall_kw']):.0f} kW", "without Grid-Saathi")
kpi(k2, "k-green", "Covered by batteries", f"{kwh(fair['battery_kw']):.0f} kWh", "used first")
kpi(k3, "k-amber", "Homes and shops asked", len(fair["asked"]), "to pause for 15-20 min")
kpi(k4, "k-red", "Still unserved", f"{kwh(fair['unserved_kw']):.0f} kWh", "gap left after both")

# ---------------------------------------------------------------- tonight chart
section("s-green", "🔋 Tonight: how the gap gets closed",
        f"{hhmm(fair['times'][0])} to {hhmm(fair['times'][-1] + step)}")
with st.container(border=True):
    layers = ["From batteries", "From paused homes", "Still short"]
    df = pd.DataFrame({
        "minute": fair["times"],
        layers[0]: fair["battery_kw"],
        layers[1]: fair["household_kw"],
        layers[2]: fair["unserved_kw"],
    })
    long = df.melt("minute", var_name="source", value_name="kW")
    long["rank"] = long["source"].map({name: i for i, name in enumerate(layers)})
    chart = (
        alt.Chart(long)
        .mark_area(opacity=0.92)
        .encode(
            x=alt.X("minute:Q", axis=time_axis(fair["times"]),
                    scale=alt.Scale(domain=[fair["times"][0], fair["times"][-1] + step])),
            y=alt.Y("kW:Q", stack="zero", title="Shortfall (kW)"),
            color=alt.Color(
                "source:N",
                scale=alt.Scale(domain=layers, range=[GREEN, AMBER, RED]),
                legend=alt.Legend(title=None, orient="top"),
            ),
            order=alt.Order("rank:Q"),
            tooltip=["source:N", "kW:Q"],
        )
        .properties(height=300)
    )
    st.altair_chart(chart, use_container_width=True)
    st.caption("Full height = shortfall without Grid-Saathi. Green: batteries. Amber: paused homes. Red: still short.")

# ---------------------------------------------------------------- map
def rgb(hex_):
    return [int(hex_[i:i + 2], 16) for i in (1, 3, 5)]


@st.cache_data(show_spinner=False)
def neighbourhood(seed, n_households, availability, peak, duration):
    return sim.build_neighbourhood(seed, n_households=n_households, battery_availability=availability,
                                   peak_shortfall_kw=peak, shortage_duration_hours=duration)


def view():
    return pdk.ViewState(latitude=sim.CENTER[0], longitude=sim.CENTER[1], zoom=15.3, pitch=0)


section("s-teal", "🗺️ Map: Kumaraswamy Layout, Bengaluru", "area is real, stations and homes are simulated")
nb = neighbourhood(**params)
with st.container(border=True):
    labels = [hhmm(t) for t in fair["times"]]
    peak_i = fair["shortfall_kw"].index(max(fair["shortfall_kw"]))
    when = st.select_slider("Time tonight", options=labels, value=labels[peak_i])
    i = labels.index(when)

    # Which asked homes are paused at this time: add homes until their kW covers what batteries leave over.
    active_ids, run = set(), 0.0
    for h in fair["asked"]:
        if run >= fair["household_kw"][i] - 1e-9:
            break
        active_ids.add(h["id"])
        run += h["kw"]

    total_avail = sum(s["available_kw"] for s in nb["stations"]) or 1
    stn = pd.DataFrame([{
        "lat": s["lat"], "lon": s["lon"], "name": f"Station {s['id']}", "id": "",
        "kw": round(fair["battery_kw"][i] * s["available_kw"] / total_avail),
        "can_pause_kw": s["available_kw"], "kind": "Battery station",
        "radius": 40 + 70 * (fair["battery_kw"][i] * s["available_kw"] / total_avail) / 150,
    } for s in nb["stations"]])
    stn["state"] = "Supplying " + stn["kw"].astype(str) + " kW"
    stn["label"] = stn["name"] + ": " + stn["kw"].astype(str) + " kW"
    lines = pd.DataFrame([{"a": [s.lon, s.lat], "b": [sim.CENTER[1], sim.CENTER[0]], "w": 2 + s.kw / 25}
                          for s in stn.itertuples()])

    homes = pd.DataFrame(nb["households"])
    homes = homes[homes["agreed"]].copy()
    homes["name"] = ""
    homes["state"] = homes.apply(
        lambda r: "Paused now" if r["id"] in active_ids else ("Critical (never paused)" if r["critical"] else "Opted in"), axis=1)
    palette = {"Paused now": rgb(AMBER) + [235], "Opted in": rgb(GREY) + [150], "Critical (never paused)": rgb(RED) + [230]}
    homes["color"] = homes["state"].map(palette)
    homes["radius"] = homes["state"].map({"Paused now": 11, "Opted in": 6, "Critical (never paused)": 9})

    layers_map = [
        pdk.Layer("LineLayer", lines, get_source_position="a", get_target_position="b",
                  get_width="w", get_color=rgb(GREEN) + [110]),
        pdk.Layer("ScatterplotLayer", homes, get_position="[lon, lat]", get_fill_color="color",
                  get_radius="radius", pickable=True),
        pdk.Layer("ScatterplotLayer", stn, get_position="[lon, lat]", get_fill_color=rgb(GREEN) + [240],
                  get_line_color=[255, 255, 255], stroked=True, line_width_min_pixels=2,
                  get_radius="radius", pickable=True),
        pdk.Layer("TextLayer", stn, get_position="[lon, lat]", get_text="label", get_size=14,
                  get_color=[20, 40, 30], get_pixel_offset=[0, -26]),
    ]
    tip = {"html": "<b>{name}{id}</b><br/>{state}<br/>Can pause: {can_pause_kw} kW<br/>Type: {kind}",
           "style": {"color": "white"}}
    st.pydeck_chart(pdk.Deck(layers=layers_map, initial_view_state=view(), tooltip=tip,
                             map_style="light"), height=480)
    st.caption(
        f"At {when}: batteries supply {fair['battery_kw'][i]:.0f} kW (green, line thickness shows output), "
        f"{len(active_ids)} homes and shops are paused (amber). Grey: opted in. Red: critical, never paused. "
        "Positions are simulated. Map tiles need an internet connection."
    )

# ---------------------------------------------------------------- who was asked
section("s-amber", "🏠 Who was asked tonight", f"{len(fair['asked'])} homes and shops")
with st.container(border=True):
    if fair["asked"]:
        asked = pd.DataFrame(fair["asked"])
        asked["how"] = asked["smart_plug"].map({True: "Smart plug (automatic)", False: "Message or call"})
        st.dataframe(
            asked[["id", "kind", "kw", "how", "pauses"]].rename(columns={
                "id": "Home", "kind": "Type", "kw": "Pause (kW)",
                "how": "How asked", "pauses": "Pauses so far this month",
            }),
            hide_index=True, width="stretch", height=260,
        )
        pick = st.selectbox("Why was this home asked?", [h["id"] for h in fair["asked"]])
        h = next(x for x in fair["asked"] if x["id"] == pick)
        before = h["pauses"] - 1
        how = "automatic smart-plug command" if h["smart_plug"] else ("SMS" if h["channel"] == "sms" else "voice call") + (" in Hindi" if h["lang"] == "hi" else " in English")
        st.markdown(
            f'<div class="why"><b>{h["id"]} ({h["kind"]}) was chosen because:</b><ul>'
            f'<li>It opted in by phone, so it may be asked.</li>'
            f'<li>It has no critical load ({"confirmed" if not h["critical"] else "FLAG"}).</li>'
            f'<li>It had been paused {before} time(s) this month, under the cap of {sim.MONTHLY_CAP}.</li>'
            f'<li>Homes asked fewer times are picked first, so the burden rotates.</li>'
            f'<li>It can pause {h["kw"]} kW of flexible load. It is told by {how}.</li></ul></div>',
            unsafe_allow_html=True)
    else:
        st.info("The batteries covered the whole gap, so nobody was asked to pause.")

# ---------------------------------------------------------------- 30 days
section("s-blue", "⚖️ Fairness over 30 evenings", "Grid-Saathi rules vs a random pick")
fair_m, naive_m = month("fair", **params), month("naive", **params)
fm, nm = fair_m["metrics"], naive_m["metrics"]

cards = [
    ("Critical homes paused", "critical_homes_paused"),
    ("Most pauses on one home", "max_pauses_one_home"),
    ("Homes over the monthly cap", "homes_over_cap"),
    ("Unevenness (0 = equal, 1 = one home takes all)", "evenness_gini"),
]
cols = st.columns(4)
for col, (label, key) in zip(cols, cards):
    col.markdown(
        f'<div class="cmp"><div class="lab">{label}</div><div class="row">'
        f'<div><div class="good">{fm[key]}</div><div class="tag">Grid-Saathi</div></div>'
        f'<div><div class="bad">{nm[key]}</div><div class="tag">Random pick</div></div></div></div>',
        unsafe_allow_html=True,
    )

def mark(ok):
    return '<span class="pass">✓ Yes</span>' if ok else '<span class="fail">✗ No</span>'


checks = [
    ("Only homes that opted in are asked", True, True),
    ("No critical home is ever paused", fm["critical_homes_paused"] == 0, nm["critical_homes_paused"] == 0),
    (f"Nobody is paused more than {sim.MONTHLY_CAP} times a month", fm["homes_over_cap"] == 0, nm["homes_over_cap"] == 0),
    ("Pauses are spread evenly (unevenness 0.2 or less)", fm["evenness_gini"] <= 0.2, nm["evenness_gini"] <= 0.2),
]
rows_html = "".join(f"<tr><td>{t}</td><td>{mark(f)}</td><td>{mark(n)}</td></tr>" for t, f, n in checks)
st.markdown(f'<table class="chk"><tr><th>Fairness guarantee</th><th>Grid-Saathi</th><th>Random pick</th></tr>{rows_html}</table>',
            unsafe_allow_html=True)
st.write("")

with st.container(border=True):
    modes = [("Grid-Saathi", fair_m), ("Random pick", naive_m)]
    hist = pd.DataFrame([
        {"mode": name, "pauses": pauses, "homes": homes}
        for name, m in modes
        for pauses, homes in sorted(Counter(m["pauses"].values()).items())
    ])
    hist_chart = (
        alt.Chart(hist)
        .mark_bar()
        .encode(
            x=alt.X("pauses:O", title="Pauses in 30 days"),
            y=alt.Y("homes:Q", title="Opted-in homes"),
            color=alt.Color("mode:N", scale=alt.Scale(domain=[n for n, _ in modes], range=[GREEN, RED]), legend=None),
            column=alt.Column("mode:N", title=None),
            tooltip=["mode:N", "pauses:O", "homes:Q"],
        )
        .properties(width=360, height=220)
    )
    st.altair_chart(hist_chart)

    st.markdown("**Where the pauses landed over 30 evenings** (darker = paused more often)")
    mcols = st.columns(2)
    base = pd.DataFrame(nb["households"])[["id", "lat", "lon", "kind", "can_pause_kw"]]
    count_color = {0: rgb(GREY) + [120], 1: [250, 215, 120, 220], 2: rgb(AMBER) + [240]}
    for col, (name, m) in zip(mcols, modes):
        d = base[base["id"].isin(m["pauses"])].copy()
        d["n"] = d["id"].map(m["pauses"])
        d["color"] = d["n"].map(lambda n: count_color.get(n, rgb(RED) + [250]))
        d["radius"] = d["n"].map(lambda n: 6 + 3 * min(n, 5))
        d["state"] = d["n"].astype(str) + " pauses in 30 days"
        d["name"] = ""
        col.markdown(f"**{name}**")
        col.pydeck_chart(pdk.Deck(
            layers=[pdk.Layer("ScatterplotLayer", d, get_position="[lon, lat]", get_fill_color="color",
                              get_radius="radius", pickable=True)],
            initial_view_state=view(), tooltip=tip, map_style="light"), height=330)
    st.caption(
        f"Random pick = no critical-load check and no monthly cap of {sim.MONTHLY_CAP}. "
        f"Nights with a gap left: Grid-Saathi {fm['nights_with_gap_left']}, random pick {nm['nights_with_gap_left']}. "
        "Fair mode can leave a gap on bad nights because it will not pause critical homes or exceed the cap."
    )

# ---------------------------------------------------------------- gap nights vs batteries
@st.cache_data(show_spinner=False)
def gap_curve(seed, n_households, peak, duration):
    out = []
    for av in range(0, 101, 10):
        r = sim.run_30_days("fair", seed=seed, n_households=n_households,
                            battery_availability=av / 100, peak_shortfall_kw=peak,
                            shortage_duration_hours=duration)
        out.append({"Battery availability (%)": av, "Nights with a gap": r["metrics"]["nights_with_gap_left"]})
    return pd.DataFrame(out)


section("s-amber", "🔋 How many batteries do we need?", "the honest trade-off of fair rules")
gc = gap_curve(params["seed"], params["n_households"], params["peak"], params["duration"])
with st.container(border=True):
    ok = gc[gc["Nights with a gap"] == 0]
    if len(ok):
        st.markdown(f"**With about {int(ok.iloc[0, 0])}% of battery capacity available, Grid-Saathi leaves no gap on any of the 30 evenings.**")
    else:
        st.markdown("**Even at full battery availability some evenings keep a gap. Raise the stations' capacity or add stations.**")
    gap_chart = (
        alt.Chart(gc).mark_bar(color="#D68F00")
        .encode(x=alt.X("Battery availability (%):O"), y=alt.Y("Nights with a gap:Q", scale=alt.Scale(domain=[0, 30])),
                tooltip=["Battery availability (%):O", "Nights with a gap:Q"])
        .properties(height=240)
    )
    st.altair_chart(gap_chart, use_container_width=True)
    st.caption("Fair rules never pause critical homes or go over the cap, so on bad evenings with little battery a gap can remain. "
               "This chart shows how much battery capacity closes it. Simulated numbers.")

# ---------------------------------------------------------------- confirm and replace
@st.cache_data(show_spinner=False)
def live_night(seed, n_households, availability, peak, rate, replace, duration):
    state = sim.build_neighbourhood(seed, n_households=n_households, battery_availability=availability,
                                    peak_shortfall_kw=peak, shortage_duration_hours=duration)
    return sim.run_evening_live(state, rate, replace)


@st.cache_data(show_spinner=False)
def live_curve(seed, n_households, availability, peak, duration):
    rows = []
    for rate in range(50, 101, 10):
        for replace in (True, False):
            r = sim.run_30_days_live(rate / 100, replace, seed=seed, n_households=n_households,
                                     battery_availability=availability, peak_shortfall_kw=peak,
                                     shortage_duration_hours=duration)
            rows.append({"Share of homes that reply (%)": rate, "Nights with a gap": r["nights_with_gap_left"],
                         "Plan": "With confirm-and-replace" if replace else "Ask once and hope"})
    return pd.DataFrame(rows)


section("s-red", "🔁 Confirm, replace and hand off", "what happens when people do not reply")
rate = st.slider("Share of homes that reply YES when asked (%)", 30, 100, 70, 5) / 100
lv = live_night(params["seed"], params["n_households"], params["availability"], params["peak"], rate, True,
                params["duration"])
nl = live_night(params["seed"], params["n_households"], params["availability"], params["peak"], rate, False,
                params["duration"])
ls = lv["stats"]
c1, c2, c3, c4 = st.columns(4)
kpi(c1, "k-blue", "Homes asked", ls["asked"], f"{ls['replied']} said yes")
kpi(c2, "k-red", "No reply", ls["no_reply"], "caught and replaced")
kpi(c3, "k-amber", "Handoffs", ls["handoffs"], "thank-you plus next home asked")
kpi(c4, "k-green", "Gap left tonight", f"{kwh(lv['unserved_kw']):.0f} kWh",
    f"without the loop: {kwh(nl['unserved_kw']):.0f} kWh")
st.write("")

with st.container(border=True):
    st.markdown("**Relay timeline: each bar is one home pausing, handing over to the next**")
    hp = pd.DataFrame(lv["helpers"])
    if len(hp):
        hp = hp.sort_values(["start", "id"]).reset_index(drop=True)
        hp["row"] = hp.index
        hp["how"] = hp["smart_plug"].map({True: "Smart plug (automatic)", False: "Replied YES to message or call"})
        gantt = (
            alt.Chart(hp).mark_bar(height=4)
            .encode(
                x=alt.X("start:Q", axis=time_axis(lv["times"]),
                        scale=alt.Scale(domain=[lv["times"][0], lv["times"][-1] + step])), x2="end:Q",
                y=alt.Y("id:N", sort=list(hp["id"]), axis=alt.Axis(labels=False, ticks=False, title="Homes, in the order they were asked")),
                color=alt.Color("how:N", scale=alt.Scale(domain=["Smart plug (automatic)", "Replied YES to message or call"],
                                                         range=[BLUE, AMBER]), legend=alt.Legend(title=None, orient="top")),
                tooltip=["id:N", "kind:N", "kw:Q", "how:N"],
            ).properties(height=min(520, 80 + 6 * len(hp)))
        )
        st.altair_chart(gantt, use_container_width=True)
    else:
        st.info("Batteries covered everything tonight, so no one was asked.")
    st.caption(f"Each home pauses for about {sim.RELAY_STEPS * lv['step_min']} minutes, then gets a thank-you and the next fair home is asked. "
               f"Message-based homes are assumed to deliver {int(sim.COMPLIANCE * 100)}% of what they promise; the loop notices and tops up.")

with st.container(border=True):
    st.markdown("**With the loop, the gap stays closed even when many homes do not reply**")
    lc = live_curve(params["seed"], params["n_households"], params["availability"], params["peak"],
                    params["duration"])
    loop_chart = (
        alt.Chart(lc).mark_line(point=True, strokeWidth=3)
        .encode(x=alt.X("Share of homes that reply (%):Q", scale=alt.Scale(domain=[50, 100])),
                y=alt.Y("Nights with a gap:Q", scale=alt.Scale(domain=[0, 30])),
                color=alt.Color("Plan:N", scale=alt.Scale(domain=["With confirm-and-replace", "Ask once and hope"], range=[GREEN, RED]),
                                legend=alt.Legend(title=None, orient="top")),
                tooltip=["Plan:N", "Share of homes that reply (%):Q", "Nights with a gap:Q"])
        .properties(height=260)
    )
    st.altair_chart(loop_chart, use_container_width=True)
    st.caption("Nights with a gap out of 30. 'Ask once and hope' asks enough homes once and cannot fix no-replies or short delivery. "
               "Reply rates and delivery are assumptions in this simulation, not measurements.")

with st.expander("Event log for tonight (asks, replies, replacements, handoffs)"):
    ev = pd.DataFrame(lv["events"])
    if len(ev):
        ev["time"] = ev["time"].map(hhmm)
        st.dataframe(ev.rename(columns={"time": "Time", "home": "Home", "event": "Event", "channel": "Channel", "message": "Message"}),
                     hide_index=True, width="stretch", height=320,
                     column_config={"Message": st.column_config.TextColumn(width="large")})

# ---------------------------------------------------------------- message log
section("s-purple", "💬 Mock message log", "nothing is actually sent")
with st.container(border=True):
    if not fair["asked"] or not fair["window"]:
        st.info("The batteries covered the whole gap, so no messages were needed.")
    else:
        channel_names = {"sms": "SMS", "ivr": "Voice call (IVR)"}
        sent_at = hhmm(fair["window"][0] - 15)
        rows = [{
            "Sent at": sent_at,
            "Home": h["id"],
            "Channel": "Smart plug (automatic)" if h["smart_plug"] else channel_names[h["channel"]],
            "Language": "Hindi" if h["lang"] == "hi" else "English",
            "Message": sim.draft_message(h, fair["window"]),
        } for h in fair["asked"]]
        st.dataframe(
            pd.DataFrame(rows[:25]), hide_index=True, width="stretch", height=300,
            column_config={"Message": st.column_config.TextColumn(width="large")},
        )
        if len(rows) > 25:
            st.caption(f"Showing the first 25 of {len(rows)} messages. The LLM version replaces these templates.")

# ---------------------------------------------------------------- data sources
with st.expander("Where the numbers come from"):
    st.markdown(
        "The households, stations and shortfall are **generated by code**, but their sizes are set from published figures "
        "so they are realistic. Estimates and assumptions are marked as such."
    )
    for what, fact, who, url in sim.SOURCES:
        st.markdown(f"**{what}.** {fact} Source: [{who}]({url}).")
    st.markdown(
        "**Our own assumptions (not from a source):** 70% of homes opt in, 6% have a critical load, 15% have a smart plug, "
        "appliance ratings, and default feeder inputs of 1,000 kW demand, 275 kW solar and 75 kW grid supply."
    )

# ---------------------------------------------------------------- assumptions
with st.expander("What is simulated and what is assumed"):
    st.markdown(
        "- **Simulated:** all households, shops, stations, shortfall curves and the 30 evenings. Only the area (Kumaraswamy Layout) is real.\n"
        "- **Battery assumption:** usable station energy supports about 1.5 hours at rated output; longer shortages lower sustained battery kW.\n"
        "- **Assumed to exist:** grid-export inverters at the swap stations, and access to the utility's feeder data and control APIs.\n"
        "- **Not built:** real SMS or calls (the log is a mock), real smart-plug control, any payment or reward for taking part.\n"
        "- **Real input:** Open-Meteo weather, only when the live option is on.\n"
        "- The fairness results are outcomes of this simulation under these assumptions, not proof from a real deployment."
    )
