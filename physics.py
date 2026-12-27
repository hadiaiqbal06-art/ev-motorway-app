from dataclasses import dataclass

MODE_SPEEDS_KMH = {
    "Eco": 60.0,
    "Normal": 80.0,
    "Sport": 100.0,
}

GRAVITY = 9.81
AIR_DENSITY = 1.2
EFFICIENCY = 0.95


@dataclass
class EVSpec:
    model: str
    curb_mass_kg: float
    battery_kwh: float
    cd: float
    frontal_area_m2: float
    f_roll: float = 0.012


def calculate_trip(
    ev: EVSpec,
    mode: str,
    distance_km: float,
    load_kg: float,
    wind_ms: float,
    soc_init: float,
    soc_min: float,
    max_time_h: float,
    heating_on: bool = False,
) -> dict:
    speed_kmh = MODE_SPEEDS_KMH[mode]
    speed_ms = speed_kmh / 3.6
    total_mass = ev.curb_mass_kg + load_kg
    p_aux_w = 1000.0 if heating_on else 210.0

    f_roll_n = ev.f_roll * total_mass * GRAVITY
    relative_wind_ms = max(0.0, speed_ms - wind_ms)
    f_aero_n = 0.5 * AIR_DENSITY * ev.cd * ev.frontal_area_m2 * (relative_wind_ms ** 2)

    p_bat_w = ((f_roll_n + f_aero_n) * speed_ms) / EFFICIENCY + p_aux_w
    time_h = distance_km / speed_kmh
    energy_trip_kwh = (p_bat_w * time_h) / 1000.0
    energy_per_100_kwh = (energy_trip_kwh / distance_km) * 100.0

    energy_available_kwh = ev.battery_kwh * (soc_init / 100.0)
    range_km = (energy_available_kwh / energy_per_100_kwh) * 100.0
    usable_range_km = (ev.battery_kwh * max(0.0, soc_init - soc_min)) / energy_per_100_kwh
    soc_final = soc_init - (energy_trip_kwh / ev.battery_kwh) * 100.0

    soc_ok = soc_final >= soc_min
    time_ok = time_h <= max_time_h
    feasible = soc_ok and time_ok

    reasons = []
    if not soc_ok:
        reasons.append(f"Final SOC ({soc_final:.1f}%) is below minimum ({soc_min:.1f}%).")
    if not time_ok:
        reasons.append(f"Time ({time_h:.2f} h) exceeds max allowed ({max_time_h:.2f} h).")

    return {
        "mode": mode,
        "speed_kmh": speed_kmh,
        "total_mass_kg": total_mass,
        "f_roll_n": f_roll_n,
        "f_aero_n": f_aero_n,
        "p_bat_kw": p_bat_w / 1000.0,
        "energy_per_100_kwh": energy_per_100_kwh,
        "energy_trip_kwh": energy_trip_kwh,
        "range_km": range_km,
        "usable_range_km": usable_range_km,
        "time_h": time_h,
        "soc_final": soc_final,
        "feasible": feasible,
        "reason": "OK" if feasible else " ".join(reasons),
    }


def compare_modes(ev: EVSpec, distance_km: float, load_kg: float, wind_ms: float, soc_init: float, soc_min: float, max_time_h: float, heating_on: bool = False) -> list[dict]:
    return [
        calculate_trip(ev, mode, distance_km, load_kg, wind_ms, soc_init, soc_min, max_time_h, heating_on)
        for mode in MODE_SPEEDS_KMH
    ]