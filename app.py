import base64
from pathlib import Path
import re

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from physics import EVSpec, MODE_SPEEDS_KMH, calculate_trip, compare_modes
from references_view import render_references_tab

st.set_page_config(
    page_title="EV Motorway Energy Analyzer",
    layout="wide",
    initial_sidebar_state="auto",
)

TEAL = "#0F766E"
TEAL_FILL = "rgba(15, 118, 110, 0.10)"
SLATE = "#64748B"
AMBER = "#D97706"
TEXT = "#0F172A"
MUTED = "#475569"
GRID = "#E2E8F0"

BASE_DIR = Path(__file__).resolve().parent
LOGO_DIR = BASE_DIR / "assets" / "logos"
CAR_IMAGE_DIR = BASE_DIR / "assets" / "cars"

CAR_KEY_ORDER = (
    "byd_seal_rwd",
    "tesla_model_3_rwd",
    "byd_dolphin",
)

MIME_BY_EXT = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".jfif": "image/jpeg",
}


def _normalize_text(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(value).lower()).strip()


def _match_car_key(value: str) -> str | None:
    norm = _normalize_text(value)
    tokens = set(norm.split())
    if "seal" in tokens:
        return "byd_seal_rwd"
    if "dolphin" in tokens:
        return "byd_dolphin"
    if "model 3" in norm or "model3" in tokens or ("tesla" in tokens and "3" in tokens):
        return "tesla_model_3_rwd"
    return None


def _file_to_data_uri(path: Path) -> str | None:
    if not path.exists():
        return None
    mime = MIME_BY_EXT.get(path.suffix.lower(), "image/jpeg")
    encoded = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{encoded}"


def _find_logo_path(stem: str) -> Path | None:
    if not LOGO_DIR.exists():
        return None
    for ext in MIME_BY_EXT:
        candidate = LOGO_DIR / f"{stem}{ext}"
        if candidate.exists():
            return candidate
    return None


@st.cache_data
def load_cars() -> pd.DataFrame:
    df = pd.read_csv(BASE_DIR / "ev_dataset.csv")
    df["_car_key"] = df["model"].astype(str).map(_match_car_key)
    filtered = df[df["_car_key"].isin(CAR_KEY_ORDER)].copy()
    order_map = {key: idx for idx, key in enumerate(CAR_KEY_ORDER)}
    filtered["_order"] = filtered["_car_key"].map(order_map)
    filtered = filtered.sort_values("_order").drop_duplicates(subset=["_car_key"], keep="first")
    return filtered.drop(columns=["_car_key", "_order"]).reset_index(drop=True)


def get_car_image_path(model_name: str) -> Path | None:
    if not CAR_IMAGE_DIR.exists():
        return None

    slug = re.sub(r"[^a-z0-9]+", "_", model_name.lower()).strip("_")
    for ext in MIME_BY_EXT:
        candidate = CAR_IMAGE_DIR / f"{slug}{ext}"
        if candidate.exists():
            return candidate

    target_key = _match_car_key(model_name)
    image_files = sorted(
        p for p in CAR_IMAGE_DIR.iterdir()
        if p.is_file() and p.suffix.lower() in MIME_BY_EXT
    )

    if target_key:
        for path in image_files:
            if _match_car_key(path.stem) == target_key:
                return path

    model_tokens = set(_normalize_text(model_name).split())
    for path in image_files:
        stem_tokens = set(_normalize_text(path.stem).split())
        if model_tokens and model_tokens.issubset(stem_tokens):
            return path

    return None


def get_car_image(model_name: str) -> str | None:
    path = get_car_image_path(model_name)
    return _file_to_data_uri(path) if path is not None else None


def fmt_feasible(val: bool) -> str:
    return "Feasible" if val else "Not feasible"


PLOTLY_CONFIG = {
    "displayModeBar": False,
    "responsive": True,
}


def style_fig(fig: go.Figure, title: str, x_title: str, y_title: str) -> go.Figure:
    fig.update_layout(
        title=dict(
            text=title,
            font=dict(size=14, color=TEXT, family="Inter, Segoe UI, sans-serif"),
            x=0,
            xanchor="left",
        ),
        template="plotly_white",
        height=310,
        margin=dict(l=40, r=16, t=44, b=44),
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color=TEXT, size=12, family="Inter, Segoe UI, sans-serif"),
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=GRID, font=dict(color=TEXT, size=12)),
        showlegend=False,
        xaxis=dict(
            title=dict(text=x_title, font=dict(color=MUTED, size=12)),
            tickfont=dict(color=MUTED, size=11),
            gridcolor=GRID,
            gridwidth=1,
            zeroline=False,
            linecolor=GRID,
            fixedrange=True,
        ),
        yaxis=dict(
            title=dict(text=y_title, font=dict(color=MUTED, size=12)),
            tickfont=dict(color=MUTED, size=11),
            gridcolor=GRID,
            gridwidth=1,
            zeroline=False,
            linecolor=GRID,
            fixedrange=True,
        ),
    )
    return fig


df_cars = load_cars()
car_models = df_cars["model"].tolist()
mode_options = list(MODE_SPEEDS_KMH.keys())

WIDGET_DEFAULTS = {
    "input_car": car_models[0],
    "input_mode": "Normal",
    "input_distance_km": 250.0,
    "input_load_kg": 150.0,
    "input_max_time_h": 4.0,
    "input_soc_init": 80.0,
    "input_soc_min": 10.0,
    "input_wind_ms": 0.0,
    "input_heating_on": False,
}

for key, value in WIDGET_DEFAULTS.items():
    if key not in st.session_state:
        st.session_state[key] = value

if "last_valid_mode" not in st.session_state:
    st.session_state["last_valid_mode"] = WIDGET_DEFAULTS["input_mode"]


def _reset_inputs() -> None:
    for key, value in WIDGET_DEFAULTS.items():
        st.session_state[key] = value
    st.session_state["last_valid_mode"] = WIDGET_DEFAULTS["input_mode"]


# Sidebar Controls
with st.sidebar:
    st.subheader("Vehicle", anchor=False)
    car_name = st.selectbox(
        "EV Model",
        options=car_models,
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

    car_img_path = get_car_image_path(car_name)
    if car_img_path is not None:
        st.image(str(car_img_path), width="stretch")

    spec_c1, spec_c2 = st.columns(2)
    with spec_c1:
        st.caption(f"Battery  \n**{ev.battery_kwh:.1f} kWh**")
        st.caption(f"Drag (Cd)  \n**{ev.cd:.3f}**")
    with spec_c2:
        st.caption(f"Curb Mass  \n**{ev.curb_mass_kg:.0f} kg**")
        st.caption(f"Frontal Area  \n**{ev.frontal_area_m2:.2f} m²**")

    if hasattr(st, "segmented_control"):
        selected_mode = st.segmented_control(
            "Driving Mode",
            options=mode_options,
            selection_mode="single",
            key="input_mode",
            width="stretch",
        )
        if selected_mode is None:
            mode = st.session_state["last_valid_mode"]
        else:
            mode = selected_mode
            st.session_state["last_valid_mode"] = mode
    else:
        mode = st.radio(
            "Driving Mode",
            options=mode_options,
            horizontal=True,
            key="input_mode",
        )

    st.divider()
    st.subheader("Trip", anchor=False)
    distance_km = st.number_input(
        "Journey Distance (km)",
        min_value=10.0,
        max_value=1500.0,
        step=10.0,
        key="input_distance_km",
    )
    load_kg = st.number_input(
        "Passenger / Luggage Mass (kg)",
        min_value=0.0,
        max_value=800.0,
        step=25.0,
        key="input_load_kg",
    )
    max_time_h = st.number_input(
        "Max Journey Time (hours)",
        min_value=0.5,
        max_value=24.0,
        step=0.25,
        key="input_max_time_h",
    )

    st.divider()
    st.subheader("Battery", anchor=False)
    soc_init = st.slider(
        "Initial Battery SOC (%)",
        min_value=10.0,
        max_value=100.0,
        step=1.0,
        key="input_soc_init",
    )
    soc_min = st.slider(
        "Minimum Arrival SOC (%)",
        min_value=0.0,
        max_value=50.0,
        step=1.0,
        key="input_soc_min",
    )

    st.divider()
    st.subheader("Conditions", anchor=False)
    wind_ms = st.slider(
        "Wind Speed (m/s)",
        min_value=-15.0,
        max_value=15.0,
        step=0.5,
        help="Negative values represent headwind; positive values represent tailwind.",
        key="input_wind_ms",
    )
    heating_on = st.toggle(
        "Cabin heating",
        help="Draws 1000 W when enabled vs. 210 W baseline auxiliary load when off.",
        key="input_heating_on",
    )

    st.button("Reset defaults", on_click=_reset_inputs, width="stretch")

    st.divider()
    with st.container(border=True):
        st.caption("PROJECT INFORMATION")
        st.markdown(
            "**Developed By**  \nHadia Iqbal  \n\n"
            "**Reg. No.**  \n2025-AU-03  \n\n"
            "**Submitted To**  \nMr. Usman Sheikh  \n\n"
            "**Course**  \nICP for Data Science"
        )
        st.divider()
        st.caption("University of Engineering & Technology  \nLahore, Pakistan")


# Physics Calculations (untouched)
res = calculate_trip(ev, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
mode_rows = compare_modes(ev, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
df_modes = pd.DataFrame(mode_rows)

feasible_modes = [r for r in mode_rows if r["feasible"]]
if feasible_modes:
    best = min(feasible_modes, key=lambda x: x["energy_trip_kwh"])
    rec_line = (
        f"Best feasible mode: **{best['mode']}** ({best['speed_kmh']:.0f} km/h) · "
        f"{best['energy_trip_kwh']:.2f} kWh · {best['soc_final']:.1f}% arrival SOC · "
        f"{best['time_h']:.2f} h"
    )
else:
    rec_line = (
        "No driving mode is feasible under the current trip, battery, and time constraints."
    )


# Main Header
uet_logo_path = _find_logo_path("uet_logo")
course_logo_path = _find_logo_path("course_logo")

h_left, h_center, h_right = st.columns([1, 6, 1], vertical_alignment="center")
with h_left:
    if uet_logo_path is not None:
        st.image(str(uet_logo_path), width=56)
with h_center:
    st.title("EV Motorway Energy Analyzer", anchor=False)
    st.caption("Motorway energy consumption, range, and trip feasibility analysis.")
with h_right:
    if course_logo_path is not None:
        st.image(str(course_logo_path), width=56)

# Compact Status Strip (includes active vehicle & mode for mobile when sidebar is collapsed)
with st.container(border=True):
    st_left, st_right = st.columns([2.6, 4.4], vertical_alignment="center")
    with st_left:
        st.markdown(f"**{ev.model}** · {mode} ({res['speed_kmh']:.0f} km/h)")
        if res["feasible"]:
            st.badge("Feasible", color="green")
        else:
            st.badge("Not Feasible", color="red")
    with st_right:
        st.markdown(rec_line)
        if not res["feasible"]:
            st.caption(res["reason"])


# Tabs
tab_overview, tab_charts, tab_scenarios, tab_compare, tab_refs = st.tabs(
    [
        "Overview",
        "Charts",
        "Scenarios",
        "Compare",
        "References",
    ]
)

with tab_overview:
    kpi_r1_c1, kpi_r1_c2 = st.columns(2)
    kpi_r1_c1.metric("Final SOC (%)", f"{res['soc_final']:.1f}", border=True)
    kpi_r1_c2.metric("Est. Range (km)", f"{res['range_km']:.1f}", border=True)

    kpi_r2_c1, kpi_r2_c2 = st.columns(2)
    kpi_r2_c1.metric("Trip Energy (kWh)", f"{res['energy_trip_kwh']:.2f}", border=True)
    kpi_r2_c2.metric("Journey Time (h)", f"{res['time_h']:.2f}", border=True)

    st.caption("Forces & Power Breakdown")
    fp_r1_c1, fp_r1_c2, fp_r1_c3 = st.columns(3)
    fp_r1_c1.metric("Rolling Force (N)", f"{res['f_roll_n']:.0f}", border=True)
    fp_r1_c2.metric("Aero Drag (N)", f"{res['f_aero_n']:.0f}", border=True)
    fp_r1_c3.metric("Battery Power (kW)", f"{res['p_bat_kw']:.2f}", border=True)

    fp_r2_c1, fp_r2_c2 = st.columns(2)
    fp_r2_c1.metric("Consumption (kWh/100 km)", f"{res['energy_per_100_kwh']:.2f}", border=True)
    fp_r2_c2.metric("Usable Range (km)", f"{res['usable_range_km']:.1f}", border=True)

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

    speed_colors = [AMBER if abs(s - selected_speed) < 1e-6 else SLATE for s in speeds]
    mode_colors = [AMBER if m == mode else TEAL for m in df_modes["mode"]]

    r1_c1, r1_c2 = st.columns(2, gap="medium")
    with r1_c1:
        with st.container(border=True):
            fig_e = go.Figure()
            fig_e.add_trace(
                go.Scatter(
                    x=speeds,
                    y=e100_curve,
                    name="Consumption",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2.5),
                    marker=dict(size=8, color=speed_colors, line=dict(color="#FFFFFF", width=1.5)),
                    hovertemplate="%{y:.2f} kWh/100 km",
                )
            )
            fig_e.add_vline(
                x=selected_speed,
                line_dash="dot",
                line_color=AMBER,
                line_width=1.5,
                annotation_text=f"{mode} ({selected_speed:.0f} km/h)",
                annotation_position="top right",
                annotation_font=dict(color=AMBER, size=11),
            )
            style_fig(fig_e, "Energy Consumption vs. Speed", "Speed (km/h)", "kWh/100 km")
            st.plotly_chart(fig_e, width="stretch", theme=None, config=PLOTLY_CONFIG)

    with r1_c2:
        with st.container(border=True):
            fig_r = go.Figure()
            fig_r.add_trace(
                go.Scatter(
                    x=speeds,
                    y=range_curve,
                    name="Estimated Range",
                    mode="lines+markers",
                    line=dict(color=TEAL, width=2.5),
                    marker=dict(size=8, color=speed_colors, line=dict(color="#FFFFFF", width=1.5)),
                    hovertemplate="%{y:.1f} km",
                )
            )
            fig_r.add_vline(
                x=selected_speed,
                line_dash="dot",
                line_color=AMBER,
                line_width=1.5,
                annotation_text=f"{mode} ({selected_speed:.0f} km/h)",
                annotation_position="top right",
                annotation_font=dict(color=AMBER, size=11),
            )
            style_fig(fig_r, "Estimated Range vs. Speed", "Speed (km/h)", "Range (km)")
            st.plotly_chart(fig_r, width="stretch", theme=None, config=PLOTLY_CONFIG)

    r2_c1, r2_c2 = st.columns(2, gap="medium")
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
                    marker=dict(size=7, color=TEAL, line=dict(color="#FFFFFF", width=1.5)),
                    fill="tozeroy",
                    fillcolor=TEAL_FILL,
                    hovertemplate="%{y:.1f}%",
                )
            )
            fig_s.add_hline(
                y=soc_min,
                line_dash="dash",
                line_color=AMBER,
                line_width=1.5,
                annotation_text=f"Min SOC ({soc_min:.0f}%)",
                annotation_position="top right",
                annotation_font=dict(color=AMBER, size=11),
            )
            style_fig(fig_s, "Battery SOC vs. Distance", "Distance (km)", "SOC (%)")
            st.plotly_chart(fig_s, width="stretch", theme=None, config=PLOTLY_CONFIG)

    with r2_c2:
        with st.container(border=True):
            max_energy = float(df_modes["energy_trip_kwh"].max())
            fig_te = go.Figure()
            fig_te.add_trace(
                go.Bar(
                    x=df_modes["mode"],
                    y=df_modes["energy_trip_kwh"],
                    name=f"Active: {mode}",
                    marker_color=mode_colors,
                    text=[f"{v:.2f}" for v in df_modes["energy_trip_kwh"]],
                    textposition="outside",
                    textfont=dict(color=TEXT, size=11),
                    cliponaxis=False,
                    hovertemplate="%{y:.2f} kWh",
                )
            )
            style_fig(fig_te, "Trip Energy by Mode", "Mode", "Energy (kWh)")
            fig_te.update_yaxes(range=[0, max_energy * 1.18 if max_energy > 0 else 1])
            st.plotly_chart(fig_te, width="stretch", theme=None, config=PLOTLY_CONFIG)

    r3_c1, _ = st.columns(2, gap="medium")
    with r3_c1:
        with st.container(border=True):
            max_time_plot = max(float(df_modes["time_h"].max()), max_time_h)
            fig_th = go.Figure()
            fig_th.add_trace(
                go.Bar(
                    x=df_modes["mode"],
                    y=df_modes["time_h"],
                    name=f"Active: {mode}",
                    marker_color=mode_colors,
                    text=[f"{v:.2f}" for v in df_modes["time_h"]],
                    textposition="outside",
                    textfont=dict(color=TEXT, size=11),
                    cliponaxis=False,
                    hovertemplate="%{y:.2f} h",
                )
            )
            fig_th.add_hline(
                y=max_time_h,
                line_dash="dash",
                line_color=AMBER,
                line_width=1.5,
                annotation_text=f"Max Time ({max_time_h:.2f} h)",
                annotation_position="top right",
                annotation_font=dict(color=AMBER, size=11),
            )
            style_fig(fig_th, "Journey Time by Mode", "Mode", "Time (h)")
            fig_th.update_yaxes(range=[0, max_time_plot * 1.18 if max_time_plot > 0 else 1])
            st.plotly_chart(fig_th, width="stretch", theme=None, config=PLOTLY_CONFIG)

with tab_scenarios:
    scenario_df = pd.DataFrame(
        {
            "Mode": df_modes["mode"],
            "Speed (km/h)": df_modes["speed_kmh"].map(lambda v: f"{v:.0f}"),
            "kWh/100 km": df_modes["energy_per_100_kwh"].map(lambda v: f"{v:.2f}"),
            "Energy (kWh)": df_modes["energy_trip_kwh"].map(lambda v: f"{v:.2f}"),
            "Time (h)": df_modes["time_h"].map(lambda v: f"{v:.2f}"),
            "Final SOC (%)": df_modes["soc_final"].map(lambda v: f"{v:.1f}"),
            "Status": df_modes["feasible"].map(fmt_feasible),
            "Notes": df_modes["reason"],
        }
    )
    st.dataframe(scenario_df, width="stretch", hide_index=True)

    with st.container(border=True):
        st.markdown(rec_line)

with tab_compare:
    selected_compare = st.multiselect(
        "Vehicles to compare",
        options=car_models,
        default=list(car_models),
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
                "kWh/100 km": f"{out['energy_per_100_kwh']:.2f}",
                "Range (km)": f"{out['range_km']:.1f}",
                "Final SOC (%)": f"{out['soc_final']:.1f}",
                "Status": fmt_feasible(out["feasible"]),
            }
        )

    if veh_comp:
        st.dataframe(
            pd.DataFrame(veh_comp),
            width="stretch",
            hide_index=True,
            column_config={
                "Photo": st.column_config.ImageColumn("Photo", width="small"),
            },
        )
    else:
        st.info("Select at least one vehicle above to view the comparison table.")

with tab_refs:
    render_references_tab()
