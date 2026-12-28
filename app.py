import base64
from pathlib import Path
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from physics import EVSpec, MODE_SPEEDS_KMH, calculate_trip, compare_modes
from references_view import render_references_tab

st.set_page_config(page_title="EV Motorway Energy Analyzer", layout="wide")

TEAL = "#0F766E"
TEAL_SOFT = "rgba(15, 118, 110, 0.16)"
ORANGE = "#EA580C"
SLATE = "#64748B"
TEXT = "#0F172A"
MUTED_TEXT = "#475569"
BORDER = "#CBD5E1"
GRID = "rgba(100, 116, 139, 0.22)"

ALLOWED_MODELS = (
    "byd seal rwd",
    "tesla model 3 rwd",
    "byd dolphin",
)

st.markdown(
    """
    <style>
    .block-container { padding-top: 1.4rem; padding-bottom: 2rem; }
    .header-card {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 12px;
        padding: 14px 20px;
        margin-bottom: 14px;
    }
    .hero-title {
        color: #0F766E;
        font-size: 1.85rem;
        font-weight: 700;
        line-height: 1.2;
        margin: 0;
        text-align: center;
    }
    .hero-subtitle {
        color: #475569;
        font-size: 0.95rem;
        margin-top: 4px;
        margin-bottom: 0;
        text-align: center;
    }
    .section-heading {
        color: #0F766E;
        font-size: 1.05rem;
        font-weight: 700;
        letter-spacing: 0.02em;
        margin: 12px 0 8px 0;
        padding-bottom: 4px;
        border-bottom: 1px solid #CBD5E1;
    }
    .rec-banner {
        background-color: #FFF7ED;
        border: 1px solid #EA580C;
        border-left: 5px solid #EA580C;
        border-radius: 10px;
        padding: 12px 16px;
        color: #0F172A;
        font-size: 0.95rem;
    }
    .status-feasible {
        background-color: #F0FDF4;
        border: 1px solid #16A34A;
        border-left: 5px solid #16A34A;
        border-radius: 10px;
        padding: 12px 16px;
        color: #14532D;
        font-weight: 600;
        font-size: 0.95rem;
    }
    .status-not-feasible {
        background-color: #FEF2F2;
        border: 1px solid #DC2626;
        border-left: 5px solid #DC2626;
        border-radius: 10px;
        padding: 12px 16px;
        color: #7F1D1D;
        font-weight: 600;
        font-size: 0.95rem;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 12px;
        padding: 14px 16px;
    }
    div[data-testid="stMetricLabel"] > div {
        color: #475569;
        font-weight: 600;
    }
    div[data-testid="stMetricValue"] {
        color: #0F172A;
        font-size: 1.55rem;
        font-weight: 700;
    }
    .project-card {
        background-color: #FFFFFF;
        border: 1px solid #CBD5E1;
        border-radius: 12px;
        padding: 16px 18px;
        margin-top: 8px;
        color: #0F172A;
    }
    .project-card-title {
        color: #0F766E;
        font-size: 0.8rem;
        font-weight: 700;
        letter-spacing: 0.08em;
        text-transform: uppercase;
        margin-bottom: 10px;
        padding-bottom: 8px;
        border-bottom: 1px solid #CBD5E1;
    }
    .project-label {
        color: #475569;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.05em;
        text-transform: uppercase;
    }
    .project-value {
        color: #0F172A;
        font-size: 0.95rem;
        font-weight: 600;
        margin-bottom: 10px;
    }
    .stButton > button[kind="primary"] {
        background-color: #0F766E;
        border-color: #0F766E;
        color: #FFFFFF;
    }
    .stButton > button[kind="primary"]:hover {
        background-color: #115E59;
        border-color: #115E59;
        color: #FFFFFF;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

MIME_BY_EXT = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".jfif": "image/jpeg",
}


def _file_to_data_uri(path: Path) -> str | None:
    if not path.exists():
        return None
    mime = MIME_BY_EXT.get(path.suffix.lower(), "image/jpeg")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _find_logo_uri(stem: str) -> str | None:
    logo_dir = Path("assets/logos")
    for ext in MIME_BY_EXT:
        candidate = logo_dir / f"{stem}{ext}"
        if candidate.exists():
            return _file_to_data_uri(candidate)
    return None


@st.cache_data
def load_cars() -> pd.DataFrame:
    df = pd.read_csv("ev_dataset.csv")
    filtered = df[df["model"].astype(str).str.strip().str.lower().isin(ALLOWED_MODELS)].copy()
    return filtered.reset_index(drop=True)


CAR_IMAGE_DIR = Path("assets/cars")


def get_car_image(model_name: str) -> str | None:
    slug = re.sub(r"[^a-z0-9]+", "_", model_name.lower()).strip("_")
    for ext in MIME_BY_EXT:
        candidate = CAR_IMAGE_DIR / f"{slug}{ext}"
        if candidate.exists():
            return _file_to_data_uri(candidate)
    return None


df_cars = load_cars()
car_models = df_cars["model"].tolist()
mode_options = list(MODE_SPEEDS_KMH.keys())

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
    st.markdown('<div class="section-heading">Vehicle</div>', unsafe_allow_html=True)
    with st.container(border=True):
        car_name = st.selectbox(
            "EV Model",
            options=car_models,
            index=min(st.session_state.car_idx, max(len(car_models) - 1, 0)),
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

    st.markdown('<div class="section-heading">Trip</div>', unsafe_allow_html=True)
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

    st.markdown('<div class="section-heading">Battery</div>', unsafe_allow_html=True)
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

    st.markdown('<div class="section-heading">Conditions</div>', unsafe_allow_html=True)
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
    project_info_html = (
        '<div class="project-card">'
        '<div class="project-card-title">Project Information</div>'
        '<div class="project-label">Developed By</div>'
        '<div class="project-value">Hadia Iqbal</div>'
        '<div class="project-label">Reg. No.</div>'
        '<div class="project-value">2025-AU-03</div>'
        '<div class="project-label">Submitted To</div>'
        '<div class="project-value">Mr. Usman Sheikh</div>'
        '<div class="project-label">Course</div>'
        '<div class="project-value" style="padding-bottom:10px;border-bottom:1px solid #CBD5E1;">'
        'ICP for Data Science</div>'
        '<div style="color:#0F172A;font-size:0.88rem;font-weight:700;line-height:1.35;">'
        'University of Engineering &amp; Technology</div>'
        '<div style="color:#475569;font-size:0.8rem;margin-top:2px;">Lahore, Pakistan</div>'
        '</div>'
    )
    st.markdown(project_info_html, unsafe_allow_html=True)

# Calculations (untouched)
res = calculate_trip(ev, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
mode_rows = compare_modes(ev, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
df_modes = pd.DataFrame(mode_rows)

feasible_modes = [r for r in mode_rows if r["feasible"]]
if feasible_modes:
    best = min(feasible_modes, key=lambda x: x["energy_trip_kwh"])
    rec_text = (
        f"<strong>Recommended Strategy (lowest trip energy among feasible options):</strong> "
        f"Use <strong style='color:#EA580C;'>{best['mode']}</strong> "
        f"({best['speed_kmh']:.0f} km/h) — {best['energy_trip_kwh']:.2f} kWh, "
        f"{best['soc_final']:.1f}% arrival SOC, {best['time_h']:.2f} h."
    )
else:
    rec_text = (
        "<strong>Recommended Strategy:</strong> No mode is feasible under these constraints. "
        "Reduce journey distance, lower passenger load, increase initial SOC, turn off cabin heating, "
        "or raise the max journey time / lower min SOC."
    )

# Top Header with Logos
uet_logo_uri = _find_logo_uri("uet_logo")
course_logo_uri = _find_logo_uri("course_logo")

with st.container(border=True):
    h_left, h_center, h_right = st.columns([1.2, 6.6, 1.2], vertical_alignment="center")
    with h_left:
        if uet_logo_uri:
            st.markdown(
                f'<div style="text-align:center;"><img src="{uet_logo_uri}" alt="UET Lahore Logo" '
                f'style="max-height:76px;width:auto;object-fit:contain;" /></div>',
                unsafe_allow_html=True,
            )
    with h_center:
        st.markdown(
            '<h1 class="hero-title">EV Motorway Energy Analyzer</h1>'
            '<p class="hero-subtitle">Motorway energy consumption, range, and trip feasibility analysis.</p>',
            unsafe_allow_html=True,
        )
    with h_right:
        if course_logo_uri:
            st.markdown(
                f'<div style="text-align:center;"><img src="{course_logo_uri}" alt="ICP Course Logo" '
                f'style="max-height:76px;width:auto;object-fit:contain;" /></div>',
                unsafe_allow_html=True,
            )

status_col, rec_col = st.columns([1, 2])
with status_col:
    if res["feasible"]:
        st.markdown(
            '<div class="status-feasible">✅ Feasible: Meets both minimum arrival SOC and maximum journey time.</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            f'<div class="status-not-feasible">❌ Not Feasible: {res["reason"]}</div>',
            unsafe_allow_html=True,
        )
with rec_col:
    st.markdown(f'<div class="rec-banner">💡 {rec_text}</div>', unsafe_allow_html=True)


def style_fig(fig: go.Figure, title: str, x_title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title={"text": title, "font": {"size": 15, "color": TEAL}},
        template="plotly_white",
        height=340,
        margin=dict(l=54, r=24, t=48, b=50),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color=TEXT, size=12),
        showlegend=True,
        legend=dict(font=dict(color=TEXT, size=11), orientation="h", yanchor="bottom", y=1.02, x=0),
        xaxis=dict(title=dict(text=x_title, font=dict(color=TEXT)), tickfont=dict(color=TEXT), gridcolor=GRID, zeroline=False),
        yaxis=dict(title=dict(text=y_title, font=dict(color=TEXT)), tickfont=dict(color=TEXT), gridcolor=GRID, zeroline=False),
    )
    return fig


def fmt_feasible(val: bool) -> str:
    return "✅ Feasible" if val else "❌ Not feasible"


# Four clearly separated sections (A, B, C, D) + References (E)
tab_a, tab_b, tab_c, tab_d, tab_e = st.tabs(
    [
        "A. Overview",
        "B. Charts",
        "C. Scenarios",
        "D. Vehicle Comparison",
        "E. References",
    ]
)

with tab_a:
    st.markdown('<div class="section-heading">Section A — Trip Overview &amp; Forces</div>', unsafe_allow_html=True)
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

with tab_b:
    st.markdown('<div class="section-heading">Section B — Physics &amp; Mode Charts</div>', unsafe_allow_html=True)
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

    speed_colors = [ORANGE if abs(s - selected_speed) < 1e-6 else SLATE for s in speeds]
    mode_colors = [ORANGE if m == mode else TEAL for m in df_modes["mode"]]

    r1_c1, r1_c2 = st.columns(2)
    with r1_c1:
        with st.container(border=True):
            fig_e = go.Figure()
            fig_e.add_trace(
                go.Scatter(
                    x=speeds,
                    y=e100_curve,
                    name="Energy Curve",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2.5),
                    marker=dict(size=9, color=speed_colors, line=dict(color=TEXT, width=1)),
                )
            )
            fig_e.add_vline(x=selected_speed, line_dash="dot", line_color=ORANGE, opacity=0.8)
            style_fig(fig_e, "Energy Consumption vs. Speed", "Speed (km/h)", "Consumption (kWh/100 km)")
            st.plotly_chart(fig_e, use_container_width=True)

    with r1_c2:
        with st.container(border=True):
            fig_r = go.Figure()
            fig_r.add_trace(
                go.Scatter(
                    x=speeds,
                    y=range_curve,
                    name="Range Curve",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2.5),
                    marker=dict(size=9, color=speed_colors, line=dict(color=TEXT, width=1)),
                )
            )
            fig_r.add_vline(x=selected_speed, line_dash="dot", line_color=ORANGE, opacity=0.8)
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
                    name="Projected SOC",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2.5),
                    marker=dict(size=8, color=TEAL),
                    fill="tozeroy",
                    fillcolor=TEAL_SOFT,
                )
            )
            fig_s.add_hline(
                y=soc_min,
                line_dash="dash",
                line_color=ORANGE,
                annotation_text=f"Minimum Arrival SOC ({soc_min:.0f}%)",
                annotation_position="top right",
                annotation_font_color=ORANGE,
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
                    name=f"Selected: {mode}",
                    marker_color=mode_colors,
                    text=[f"{v:.2f}" for v in df_modes["energy_trip_kwh"]],
                    textposition="outside",
                    textfont=dict(color=TEXT),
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
                    name=f"Selected: {mode}",
                    marker_color=mode_colors,
                    text=[f"{v:.2f}" for v in df_modes["time_h"]],
                    textposition="outside",
                    textfont=dict(color=TEXT),
                )
            )
            fig_th.add_hline(
                y=max_time_h,
                line_dash="dash",
                line_color=ORANGE,
                annotation_text=f"Max Time ({max_time_h:.2f} h)",
                annotation_position="top right",
                annotation_font_color=ORANGE,
            )
            style_fig(fig_th, "Journey Time by Mode", "Driving Mode", "Journey Time (h)")
            st.plotly_chart(fig_th, use_container_width=True)

with tab_c:
    st.markdown('<div class="section-heading">Section C — Scenario Comparison &amp; Recommendation</div>', unsafe_allow_html=True)
    with st.container(border=True):
        scenario_df = pd.DataFrame({
            "Mode": df_modes["mode"],
            "Speed (km/h)": df_modes["speed_kmh"].map(lambda v: f"{v:.0f}"),
            "Consumption (kWh/100 km)": df_modes["energy_per_100_kwh"].map(lambda v: f"{v:.2f}"),
            "Trip Energy (kWh)": df_modes["energy_trip_kwh"].map(lambda v: f"{v:.2f}"),
            "Journey Time (h)": df_modes["time_h"].map(lambda v: f"{v:.2f}"),
            "Final SOC (%)": df_modes["soc_final"].map(lambda v: f"{v:.1f}"),
            "Feasibility": df_modes["feasible"].map(fmt_feasible),
            "Notes": df_modes["reason"],
        })
        st.dataframe(scenario_df, use_container_width=True, hide_index=True)

        st.markdown(f'<div class="rec-banner">💡 {rec_text}</div>', unsafe_allow_html=True)

with tab_d:
    st.markdown('<div class="section-heading">Section D — Vehicle Comparison</div>', unsafe_allow_html=True)
    with st.container(border=True):
        st.subheader("Vehicle Comparison (Current Mode & Conditions)")

        default_compare = list(car_models)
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
            out = calculate_trip(
                ev_other, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on
            )
            veh_comp.append(
                {
                    "Photo": get_car_image(r["model"]),
                    "Model": r["model"],
                    "Consumption (kWh/100 km)": f"{out['energy_per_100_kwh']:.2f}",
                    "Est. Range (km)": f"{out['range_km']:.1f}",
                    "Final SOC (%)": f"{out['soc_final']:.1f}",
                    "Feasibility": fmt_feasible(out["feasible"]),
                }
            )

        if veh_comp:
            st.dataframe(
                pd.DataFrame(veh_comp),
                use_container_width=True,
                hide_index=True,
                column_config={
                    "Photo": st.column_config.ImageColumn("Photo", width="small"),
                },
            )
        else:
            st.info("Select at least one vehicle above to view the comparison table.")

with tab_e:
    render_references_tab()
