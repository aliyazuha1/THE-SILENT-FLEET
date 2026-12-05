"""Shared constants for The Silent Fleet pipeline. Originals are only READ."""
import os
import pandas as pd
import polars as pl

ROOT = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON"
D = os.path.join(ROOT, "silent_fleet_data")
W = os.path.join(ROOT, "work")
OUT = os.path.join(ROOT, "deliverables")

START, END = pl.datetime(2025, 5, 1), pl.datetime(2026, 5, 1)   # stated export window (IST)

NUM = ["grid_voltage_v", "grid_power_w", "pv_power_w", "load_power_w", "battery_voltage_v", "battery_current_a",
       "battery_soc_pct", "battery_soh_pct", "battery_temp_c", "cell_imbalance_mv", "cycle_count"]

# fw 1.x -> fw 2.x column names (from Arjun's P.S. in the brief)
OLD_MAP = {"ts": "timestamp", "unit": "device_id", "state": "battery_status", "soc": "battery_soc_pct",
           "vbat": "battery_voltage_v", "ibat": "battery_current_a", "tbat": "battery_temp_c",
           "vac_in": "grid_voltage_v", "p_out": "load_power_w", "p_grid": "grid_power_w", "p_pv": "pv_power_w",
           "soh": "battery_soh_pct", "dv_cell": "cell_imbalance_mv", "err": "fault_code", "cyc": "cycle_count"}
STATE_MAP = {"CHG": "charging", "DSG": "discharging", "IDLE": "idle"}

CANON = ["device_id", "timestamp", "grid_voltage_v", "grid_power_w", "pv_power_w", "load_power_w",
         "battery_voltage_v", "battery_current_a", "battery_soc_pct", "battery_soh_pct", "battery_temp_c",
         "cell_imbalance_mv", "battery_status", "fault_code", "fault_raw", "cycle_count"]


def load_devices() -> pd.DataFrame:
    dev = pd.read_csv(os.path.join(D, "devices.csv"))
    dev["fw_major"] = dev.gateway_fw.astype(str).str.split(".").str[0]
    return dev
