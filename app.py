import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from physics import EVSpec, MODE_SPEEDS_KMH, calculate_trip, compare_modes

st.set_page_config(page_title="EV Motorway Energy Analyzer", layout="wide")

ACCENT = "#14b8a6"
ACCENT_SOFT = "rgba(20, 184, 166, 0.22)"
MUTED = "#64748b"
WARN = "#f59e0b"
TEXT = "#e6edf3"
GRID = "rgba(148, 163, 184, 0.16)"

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.5rem; padding-bottom: 2rem; }
    .hero-subtitle { color: #94a3b8; font-size: 0.95rem; margin-top: -0.4rem; margin-bottom: 0.9rem; }
    div[data-testid="stMetricValue"] { font-size: 1.65rem; font-weight: 600; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def load_cars() -> pd.DataFrame:
    return pd.read_csv("ev_dataset.csv")


df_cars = load_cars()
car_models = df_cars["model"].tolist()
mode_options = list(MODE_SPEEDS_KMH.keys())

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


def _sync_widget_keys_from_defaults() -> None:
    st.session_state["input_car"] = car_models[DEFAULTS["car_idx"]]
    st.session_state["input_mode"] = DEFAULTS["mode"]
    st.session_state["input_distance_km"] = DEFAULTS["distance_km"]
    st.session_state["input_load_kg"] = DEFAULTS["load_kg"]
    st.session_state["input_max_time_h"] = DEFAULTS["max_time_h"]
    st.session_state["input_soc_init"] = DEFAULTS["soc_init"]
    st.session_state["input_soc_min"] = DEFAULTS["soc_min"]
    st.session_state["input_wind_ms"] = DEFAULTS["wind_ms"]
    st.session_state["input_heating_on"] = DEFAULTS["heating_on"]


# Sidebar Inputs
with st.sidebar:
    st.markdown("### Vehicle")
    with st.container(border=True):
        car_name = st.selectbox(
            "EV Model",
            options=car_models,
            index=st.session_state.car_idx,
            key="input_car",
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
            options=mode_options,
            index=mode_options.index(st.session_state.mode),
            horizontal=True,
            key="input_mode",
        )

    st.markdown("### Trip")
    with st.container(border=True):
        distance_km = st.number_input(
            "Journey Distance (km)",
            min_value=10.0,
            max_value=1500.0,
            value=st.session_state.distance_km,
            step=10.0,
            key="input_distance_km",
        )
        load_kg = st.number_input(
            "Passenger / Luggage Mass (kg)",
            min_value=0.0,
            max_value=800.0,
            value=st.session_state.load_kg,
            step=25.0,
            key="input_load_kg",
        )
        max_time_h = st.number_input(
            "Max Journey Time (hours)",
            min_value=0.5,
            max_value=24.0,
            value=st.session_state.max_time_h,
            step=0.25,
            key="input_max_time_h",
        )

    st.markdown("### Battery")
    with st.container(border=True):
        soc_init = st.slider(
            "Initial Battery SOC (%)",
            min_value=10.0,
            max_value=100.0,
            value=st.session_state.soc_init,
            step=1.0,
            key="input_soc_init",
        )
        soc_min = st.slider(
            "Minimum Arrival SOC (%)",
            min_value=0.0,
            max_value=50.0,
            value=st.session_state.soc_min,
            step=1.0,
            key="input_soc_min",
        )

    st.markdown("### Conditions")
    with st.container(border=True):
        wind_ms = st.slider(
            "Wind Speed (m/s) [headwind < 0, tailwind > 0]",
            min_value=-15.0,
            max_value=15.0,
            value=st.session_state.wind_ms,
            step=0.5,
            key="input_wind_ms",
        )
        heating_on = st.checkbox(
            "Cabin heating",
            value=st.session_state.heating_on,
            help="Draws 1000 W when enabled vs. 210 W baseline auxiliary load when off.",
            key="input_heating_on",
        )

    st.divider()
    b_calc, b_reset = st.columns(2)
    with b_calc:
        if st.button("Calculate", type="primary", use_container_width=True):
            st.session_state.car_idx = car_models.index(car_name)
            st.session_state.mode = mode
            st.session_state.distance_km = distance_km
            st.session_state.load_kg = load_kg
            st.session_state.max_time_h = max_time_h
            st.session_state.soc_init = soc_init
            st.session_state.wind_ms = wind_ms
            st.session_state.soc_min = soc_min
            st.session_state.heating_on = heating_on
            st.session_state.run_calc = True
    with b_reset:
        if st.button("Reset", use_container_width=True):
            for k, v in DEFAULTS.items():
                st.session_state[k] = v
            _sync_widget_keys_from_defaults()
            st.rerun()

    st.divider()
    st.markdown(
        """
        <div style="
            background-color: #121b24;
            border: 1px solid rgba(148, 163, 184, 0.22);
            border-radius: 12px;
            padding: 16px 18px;
            margin-top: 8px;
            font-family: sans-serif;
        ">
            <div style="
                color: #14b8a6;
                font-size: 0.78rem;
                font-weight: 700;
                letter-spacing: 0.08em;
                text-transform: uppercase;
                margin-bottom: 10px;
                padding-bottom: 8px;
                border-bottom: 1px solid rgba(148, 163, 184, 0.18);
            ">
                Project Information
            </div>

            <div style="color: #94a3b8; font-size: 0.7rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase;">
                Developed By
            </div>
            <div style="color: #e6edf3; font-size: 0.95rem; font-weight: 700; margin-bottom: 10px;">
                Hadia Iqbal
            </div>

            <div style="color: #94a3b8; font-size: 0.7rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase;">
                Reg. No.
            </div>
            <div style="color: #e6edf3; font-size: 0.95rem; font-weight: 700; margin-bottom: 10px;">
                2025-AU-03
            </div>

            <div style="color: #94a3b8; font-size: 0.7rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase;">
                Submitted To
            </div>
            <div style="color: #e6edf3; font-size: 0.95rem; font-weight: 700; margin-bottom: 10px;">
                Mr. Usman Sheikh
            </div>

            <div style="color: #94a3b8; font-size: 0.7rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase;">
                Course
            </div>
            <div style="color: #e6edf3; font-size: 0.95rem; font-weight: 700; margin-bottom: 10px; padding-bottom: 10px; border-bottom: 1px solid rgba(148, 163, 184, 0.18);">
                ICP for Data Science
            </div>

            <div style="color: #e6edf3; font-size: 0.88rem; font-weight: 700; line-height: 1.35;">
                University of Engineering &amp; Technology
            </div>
            <div style="color: #94a3b8; font-size: 0.8rem; margin-top: 2px;">
                Lahore, Pakistan
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# Calculations (untouched)
res = calculate_trip(ev, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
mode_rows = compare_modes(ev, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
df_modes = pd.DataFrame(mode_rows)

feasible_modes = [r for r in mode_rows if r["feasible"]]
if feasible_modes:
    best = min(feasible_modes, key=lambda x: x["energy_trip_kwh"])
    rec_text = (
        f"**Recommended Strategy (lowest trip energy among feasible options):** Use **{best['mode']}** "
        f"({best['speed_kmh']:.0f} km/h) — {best['energy_trip_kwh']:.2f} kWh, "
        f"{best['soc_final']:.1f}% arrival SOC, {best['time_h']:.2f} h."
    )
else:
    rec_text = (
        "**Recommended Strategy:** No mode is feasible under these constraints. "
        "Reduce journey distance, lower passenger load, increase initial SOC, turn off cabin heating, "
        "or raise the max journey time / lower min SOC."
    )

# Top Header
st.title("EV Motorway Energy Analyzer")
st.markdown(
    '<div class="hero-subtitle">Motorway energy consumption, range, and trip feasibility analysis.</div>',
    unsafe_allow_html=True,
)

status_col, rec_col = st.columns([1, 2])
with status_col:
    if res["feasible"]:
        st.success("Feasible: Meets both minimum arrival SOC and maximum journey time.")
    else:
        st.error(f"Not Feasible: {res['reason']}")
with rec_col:
    if feasible_modes:
        st.info(rec_text)
    else:
        st.warning(rec_text)


# Shared Plotly styling helper
def style_fig(fig: go.Figure, title: str, x_title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": TEXT}},
        template="plotly_dark",
        height=340,
        margin=dict(l=52, r=24, t=48, b=48),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(18,27,36,0.65)",
        font=dict(color=TEXT, size=12),
        showlegend=False,
        xaxis=dict(title=x_title, gridcolor=GRID, zeroline=False),
        yaxis=dict(title=y_title, gridcolor=GRID, zeroline=False),
    )
    return fig


def fmt_feasible(val: bool) -> str:
    return "✅ Feasible" if val else "❌ Not feasible"


# Tabs
tab_overview, tab_charts, tab_scenarios, tab_vehicles = st.tabs(
    ["Overview", "Charts", "Scenarios", "Vehicle Comparison"]
)

with tab_overview:
    with st.container(border=True):
        m_final, m_range, m_energy, m_time = st.columns(4)
        m_final.metric("Final SOC (%)", f"{res['soc_final']:.1f}")
        m_range.metric("Est. Range (km)", f"{res['range_km']:.1f}")
        m_energy.metric("Trip Energy (kWh)", f"{res['energy_trip_kwh']:.2f}")
        m_time.metric("Journey Time (h)", f"{res['time_h']:.2f}")

    with st.container(border=True):
        s1, s2, s3, s4, s5 = st.columns(5)
        s1.metric("Rolling Force (N)", f"{res['f_roll_n']:.0f}")
        s2.metric("Aero Drag Force (N)", f"{res['f_aero_n']:.0f}")
        s3.metric("Battery Power (kW)", f"{res['p_bat_kw']:.2f}")
        s4.metric("Consumption (kWh/100 km)", f"{res['energy_per_100_kwh']:.2f}")
        s5.metric("Usable Range (km)", f"{res['usable_range_km']:.1f}")

with tab_charts:
    speeds = [40, 60, 80, 100, 120]
    selected_speed = MODE_SPEEDS_KMH[mode]
    e100_curve, range_curve = [], []
    for s in speeds:
        v_ms = s / 3.6
        mass = ev.curb_mass_kg + load_kg
        f_r = ev.f_roll * mass * 9.81
        f_a = 0.5 * 1.2 * ev.cd * ev.frontal_area_m2 * (max(0.0, v_ms - wind_ms) ** 2)
        p_aux = 1000.0 if heating_on else 210.0
        p_kw = ((f_r + f_a) * v_ms / 0.95 + p_aux) / 1000.0
        e100 = (p_kw / s) * 100.0
        e100_curve.append(e100)
        range_curve.append((ev.battery_kwh * (soc_init / 100.0) / e100) * 100.0)

    speed_colors = [ACCENT if abs(s - selected_speed) < 1e-6 else MUTED for s in speeds]
    mode_colors = [ACCENT if m == mode else MUTED for m in df_modes["mode"]]

    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        with st.container(border=True):
            fig_e = go.Figure()
            fig_e.add_trace(
                go.Scatter(
                    x=speeds,
                    y=e100_curve,
                    mode="lines+markers",
                    line=dict(color=ACCENT, width=2.5),
                    marker=dict(size=9, color=speed_colors, line=dict(color=TEXT, width=1)),
                )
            )
            fig_e.add_vline(x=selected_speed, line_dash="dot", line_color=ACCENT, opacity=0.6)
            style_fig(fig_e, "Energy Consumption vs. Speed", "Speed (km/h)", "Consumption (kWh/100 km)")
            st.plotly_chart(fig_e, use_container_width=True)

    with r1_c2:
        with st.container(border=True):
            fig_r = go.Figure()
            fig_r.add_trace(
                go.Scatter(
                    x=speeds,
                    y=range_curve,
                    mode="lines+markers",
                    line=dict(color=ACCENT, width=2.5),
                    marker=dict(size=9, color=speed_colors, line=dict(color=TEXT, width=1)),
                )
            )
            fig_r.add_vline(x=selected_speed, line_dash="dot", line_color=ACCENT, opacity=0.6)
            style_fig(fig_r, "Estimated Range vs. Speed", "Speed (km/h)", "Range (km)")
            st.plotly_chart(fig_r, use_container_width=True)

    r2_c1, r2_c2 = st.columns(2)
    with r2_c1:
        with st.container(border=True):
            dists = [0, distance_km * 0.25, distance_km * 0.5, distance_km * 0.75, distance_km]
            soc_line = [soc_init - (res["energy_trip_kwh"] * (d / distance_km) / ev.battery_kwh) * 100.0 for d in dists]
            fig_s = go.Figure()
            fig_s.add_trace(
                go.Scatter(
                    x=dists,
                    y=soc_line,
                    mode="lines+markers",
                    line=dict(color=ACCENT, width=2.5),
                    marker=dict(size=8, color=ACCENT),
                    fill="tozeroy",
                    fillcolor=ACCENT_SOFT,
                )
            )
            fig_s.add_hline(
                y=soc_min,
                line_dash="dash",
                line_color=WARN,
                annotation_text=f"Minimum Arrival SOC ({soc_min:.0f}%)",
                annotation_position="top right",
                annotation_font_color=WARN,
            )
            style_fig(fig_s, "SOC vs. Distance", "Distance (km)", "Battery SOC (%)")
            st.plotly_chart(fig_s, use_container_width=True)

    with r2_c2:
        with st.container(border=True):
            fig_te = go.Figure()
            fig_te.add_trace(
                go.Bar(
                    x=df_modes["mode"],
                    y=df_modes["energy_trip_kwh"],
                    marker_color=mode_colors,
                    text=[f"{v:.2f}" for v in df_modes["energy_trip_kwh"]],
                    textposition="outside",
                )
            )
            style_fig(fig_te, "Trip Energy by Mode", "Driving Mode", "Trip Energy (kWh)")
            st.plotly_chart(fig_te, use_container_width=True)

    r3_c1, _ = st.columns(2)
    with r3_c1:
        with st.container(border=True):
            fig_th = go.Figure()
            fig_th.add_trace(
                go.Bar(
                    x=df_modes["mode"],
                    y=df_modes["time_h"],
                    marker_color=mode_colors,
                    text=[f"{v:.2f}" for v in df_modes["time_h"]],
                    textposition="outside",
                )
            )
            fig_th.add_hline(
                y=max_time_h,
                line_dash="dash",
                line_color=WARN,
                annotation_text=f"Max Time ({max_time_h:.2f} h)",
                annotation_position="top right",
                annotation_font_color=WARN,
            )
            style_fig(fig_th, "Journey Time by Mode", "Driving Mode", "Journey Time (h)")
            st.plotly_chart(fig_th, use_container_width=True)

with tab_scenarios:
    with st.container(border=True):
        st.subheader("Scenario Comparison & Recommendation")
        scenario_df = pd.DataFrame(
            {
                "Mode": df_modes["mode"],
                "Speed (km/h)": df_modes["speed_kmh"].map(lambda v: f"{v:.0f}"),
                "Consumption (kWh/100 km)": df_modes["energy_per_100_kwh"].map(lambda v: f"{v:.2f}"),
                "Trip Energy (kWh)": df_modes["energy_trip_kwh"].map(lambda v: f"{v:.2f}"),
                "Journey Time (h)": df_modes["time_h"].map(lambda v: f"{v:.2f}"),
                "Final SOC (%)": df_modes["soc_final"].map(lambda v: f"{v:.1f}"),
                "Feasibility": df_modes["feasible"].map(fmt_feasible),
                "Notes": df_modes["reason"],
            }
        )
        st.dataframe(scenario_df, use_container_width=True, hide_index=True)

        if feasible_modes:
            st.info(rec_text)
        else:
            st.warning(rec_text)

with tab_vehicles:
    with st.container(border=True):
        st.subheader("Vehicle Comparison (Current Mode & Conditions)")

        default_compare = [
            m for m in [car_name, "Tesla Model 3 RWD", "BYD Seal RWD"] if m in car_models
        ]
        selected_compare = st.multiselect(
            "Select vehicles to compare",
            options=car_models,
            default=default_compare,
            key="compare_vehicles_multiselect",
        )

        df_compare = df_cars[df_cars["model"].isin(selected_compare)] if selected_compare else df_cars.iloc[0:0]

        veh_comp = []
        for _, r in df_compare.iterrows():
            ev_other = EVSpec(
                r["model"],
                float(r["curb_mass_kg"]),
                float(r["battery_kwh"]),
                float(r["cd"]),
                float(r["frontal_area_m2"]),
                float(r["f_roll"]),
            )
            out = calculate_trip(ev_other, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
            veh_comp.append(
                {
                    "Model": r["model"],
                    "Consumption (kWh/100 km)": f"{out['energy_per_100_kwh']:.2f}",
                    "Est. Range (km)": f"{out['range_km']:.1f}",
                    "Final SOC (%)": f"{out['soc_final']:.1f}",
                    "Feasibility": fmt_feasible(out["feasible"]),
                }
            )

        if veh_comp:
            st.dataframe(pd.DataFrame(veh_comp), use_container_width=True, hide_index=True)
        else:
            st.info("Select at least one vehicle above to view the comparison table.")
