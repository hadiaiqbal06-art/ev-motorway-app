import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from physics import EVSpec, MODE_SPEEDS_KMH, calculate_trip, compare_modes

st.set_page_config(page_title="EV Motorway Energy Analyzer", layout="wide")


@st.cache_data
def load_cars() -> pd.DataFrame:
    return pd.read_csv("ev_dataset.csv")


df_cars = load_cars()

st.title("EV Motorway Energy Consumption & Range Analyzer")

# Defaults (easy Reset button)
DEFAULTS = {
    "car_idx": 0,
    "mode": "Normal",
    "distance_km": 250.0,
    "load_kg": 150.0,
    "max_time_h": 4.0,
    "soc_init": 80.0,
    "wind_ms": 0.0,
    "soc_min": 10.0,
    "heating_on": False,
}

for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v

if "run_calc" not in st.session_state:
    st.session_state.run_calc = True

# Section A: Inputs
st.header("A. Vehicle & Operating Inputs")
col1, col2, col3 = st.columns(3)

with col1:
    car_name = st.selectbox(
        "Select EV Model",
        options=df_cars["model"].tolist(),
        index=st.session_state.car_idx,
    )
    row = df_cars[df_cars["model"] == car_name].iloc[0]
    ev = EVSpec(
        model=row["model"],
        curb_mass_kg=float(row["curb_mass_kg"]),
        battery_kwh=float(row["battery_kwh"]),
        cd=float(row["cd"]),
        frontal_area_m2=float(row["frontal_area_m2"]),
        f_roll=float(row["f_roll"]),
    )
    st.caption(
        f"Battery: {ev.battery_kwh} kWh | Curb: {ev.curb_mass_kg} kg | "
        f"Cd: {ev.cd} | Area: {ev.frontal_area_m2} m²"
    )
    mode = st.radio(
        "Driving Mode",
        options=list(MODE_SPEEDS_KMH.keys()),
        index=list(MODE_SPEEDS_KMH.keys()).index(st.session_state.mode),
        horizontal=True,
    )

with col2:
    distance_km = st.number_input("Journey Distance (km)", min_value=10.0, max_value=1500.0, value=st.session_state.distance_km, step=10.0)
    load_kg = st.number_input("Passenger / Luggage Mass (kg)", min_value=0.0, max_value=800.0, value=st.session_state.load_kg, step=25.0)
    max_time_h = st.number_input("Max Journey Time (hours)", min_value=0.5, max_value=24.0, value=st.session_state.max_time_h, step=0.25)

with col3:
    soc_init = st.slider("Initial Battery SOC (%)", min_value=10.0, max_value=100.0, value=st.session_state.soc_init, step=1.0)
    wind_ms = st.slider("Wind Speed (m/s) [headwind < 0, tailwind > 0]", min_value=-15.0, max_value=15.0, value=st.session_state.wind_ms, step=0.5)
    soc_min = st.slider("Minimum Arrival SOC (%)", min_value=0.0, max_value=50.0, value=st.session_state.soc_min, step=1.0)
    heating_on = st.checkbox("Cabin Heating On (1000 W vs 210 W)", value=st.session_state.heating_on)

btn_calc, btn_reset = st.columns([1, 5])
with btn_calc:
    if st.button("Calculate", type="primary"):
        st.session_state.car_idx = df_cars["model"].tolist().index(car_name)
        st.session_state.mode = mode
        st.session_state.distance_km = distance_km
        st.session_state.load_kg = load_kg
        st.session_state.max_time_h = max_time_h
        st.session_state.soc_init = soc_init
        st.session_state.wind_ms = wind_ms
        st.session_state.soc_min = soc_min
        st.session_state.heating_on = heating_on
        st.session_state.run_calc = True
with btn_reset:
    if st.button("Reset"):
        for k, v in DEFAULTS.items():
            st.session_state[k] = v
        st.rerun()

res = calculate_trip(ev, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
mode_rows = compare_modes(ev, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
df_modes = pd.DataFrame(mode_rows)

# Section B: Results
st.header("B. Calculation Results")
if res["feasible"]:
    st.success("Feasible: Meets both minimum arrival SOC and maximum journey time.")
else:
    st.error(f"Not Feasible: {res['reason']}")

m1, m2, m3, m4, m5 = st.columns(5)
m1.metric("Rolling Force", f"{res['f_roll_n']:.0f} N")
m2.metric("Aero Drag Force", f"{res['f_aero_n']:.0f} N")
m3.metric("Battery Power", f"{res['p_bat_kw']:.2f} kW")
m4.metric("Consumption", f"{res['energy_per_100_kwh']:.2f} kWh/100km")
m5.metric("Trip Energy", f"{res['energy_trip_kwh']:.2f} kWh")

m6, m7, m8, m9 = st.columns(4)
m6.metric("Est. Range", f"{res['range_km']:.1f} km")
m7.metric("Journey Time", f"{res['time_h']:.2f} h")
m8.metric("Final SOC", f"{res['soc_final']:.1f} %")
m9.metric("Usable Range", f"{res['usable_range_km']:.1f} km")

# Section C: Visualizations
st.header("C. Interactive Visualizations")
c1, c2 = st.columns(2)

speeds = [40, 60, 80, 100, 120]
e100_curve, range_curve = [], []
for s in speeds:
    # Quick curve evaluation using mode-equivalent speed
    temp_mode = "Eco" if s <= 60 else ("Normal" if s <= 80 else "Sport")
    r_temp = calculate_trip(ev, temp_mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
    # Recompute exact speed curve
    v_ms = s / 3.6
    mass = ev.curb_mass_kg + load_kg
    f_r = ev.f_roll * mass * 9.81
    f_a = 0.5 * 1.2 * ev.cd * ev.frontal_area_m2 * (max(0.0, v_ms - wind_ms) ** 2)
    p_aux = 1000.0 if heating_on else 210.0
    p_kw = ((f_r + f_a) * v_ms / 0.95 + p_aux) / 1000.0
    e100 = (p_kw / s) * 100.0
    e100_curve.append(e100)
    range_curve.append((ev.battery_kwh * (soc_init / 100.0) / e100) * 100.0)

with c1:
    fig_e = go.Figure()
    fig_e.add_trace(go.Scatter(x=speeds, y=e100_curve, mode="lines+markers", name="kWh/100km"))
    fig_e.update_layout(title="Energy Consumption vs. Speed", xaxis_title="Speed (km/h)", yaxis_title="kWh / 100 km")
    st.plotly_chart(fig_e, use_container_width=True)

with c2:
    fig_r = go.Figure()
    fig_r.add_trace(go.Scatter(x=speeds, y=range_curve, mode="lines+markers", name="Range (km)"))
    fig_r.update_layout(title="Estimated Range vs. Speed", xaxis_title="Speed (km/h)", yaxis_title="Range (km)")
    st.plotly_chart(fig_r, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    dists = [0, distance_km * 0.25, distance_km * 0.5, distance_km * 0.75, distance_km]
    soc_line = [soc_init - (res["energy_trip_kwh"] * (d / distance_km) / ev.battery_kwh) * 100.0 for d in dists]
    fig_s = go.Figure()
    fig_s.add_trace(go.Scatter(x=dists, y=soc_line, mode="lines+markers", name="SOC (%)"))
    fig_s.add_hline(y=soc_min, line_dash="dash", annotation_text="Min SOC")
    fig_s.update_layout(title="SOC vs. Distance", xaxis_title="Distance (km)", yaxis_title="SOC (%)")
    st.plotly_chart(fig_s, use_container_width=True)

with c4:
    fig_m = go.Figure()
    fig_m.add_trace(go.Bar(x=df_modes["mode"], y=df_modes["energy_trip_kwh"], name="Trip Energy (kWh)"))
    fig_m.add_trace(go.Bar(x=df_modes["mode"], y=df_modes["time_h"], name="Time (h)"))
    fig_m.update_layout(title="Eco vs. Normal vs. Sport", barmode="group")
    st.plotly_chart(fig_m, use_container_width=True)

# Vehicle comparison table
veh_comp = []
for _, r in df_cars.iterrows():
    ev_other = EVSpec(r["model"], float(r["curb_mass_kg"]), float(r["battery_kwh"]), float(r["cd"]), float(r["frontal_area_m2"]), float(r["f_roll"]))
    out = calculate_trip(ev_other, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
    veh_comp.append({
        "Model": r["model"],
        "kWh/100km": round(out["energy_per_100_kwh"], 2),
        "Range (km)": round(out["range_km"], 1),
        "Final SOC (%)": round(out["soc_final"], 1),
        "Feasible": out["feasible"],
    })
st.subheader("Vehicle Comparison (Current Mode & Conditions)")
st.dataframe(pd.DataFrame(veh_comp), use_container_width=True)

# Section D: Recommendation
st.header("D. Scenario Comparison & Recommendation")
st.dataframe(
    df_modes[["mode", "speed_kmh", "energy_per_100_kwh", "energy_trip_kwh", "time_h", "soc_final", "feasible", "reason"]].round(2),
    use_container_width=True,
)

feasible_modes = [r for r in mode_rows if r["feasible"]]
if feasible_modes:
    best = min(feasible_modes, key=lambda x: x["energy_trip_kwh"])
    st.info(
        f"**Recommended Strategy:** Use **{best['mode']}** ({best['speed_kmh']:.0f} km/h). "
        f"It satisfies your time and SOC limits with the lowest trip energy ({best['energy_trip_kwh']:.2f} kWh) "
        f"and arrives at **{best['soc_final']:.1f}% SOC** in **{best['time_h']:.2f} hours**."
    )
else:
    st.warning(
        "**No mode is feasible under these constraints.** Reduce journey distance, lower passenger load, "
        "increase initial SOC, turn off cabin heating, or raise the max journey time/lower min SOC."
    )