import os, glob, collections, sys
import pandas as pd
sys.stdout.reconfigure(encoding="utf-8")
pd.set_option("display.width", 250); pd.set_option("display.max_columns", 50); pd.set_option("display.max_rows", 200)
D = r"c:\Users\Aliya\OneDrive\Desktop\SILENT_FLEET_HACKATHON\silent_fleet_data"

dev = pd.read_csv(os.path.join(D, "devices.csv"))
print("== devices.csv", dev.shape)
print(dev.dtypes.to_string())
print("\nnulls:\n", dev.isna().sum()[dev.isna().sum() > 0].to_string())
print("\ndup device_id:", dev.device_id.duplicated().sum(), "| full-row dups:", dev.duplicated().sum())
for c in ["system_type", "model", "wave_type", "system_voltage_v", "battery_chemistry", "battery_capacity_ah",
          "output_priority", "charger_priority", "area", "city", "area_type", "gateway_fw", "app_connected"]:
    print(f"\n-- {c}\n", dev[c].value_counts(dropna=False).to_string())
_i = pd.to_datetime(dev.install_date, errors="coerce"); _b = pd.to_datetime(dev.battery_install_date, errors="coerce")
print("\ninstall_date range:", _i.min(), _i.max(), "| unparseable:", (_i.isna() & dev.install_date.notna()).sum())
print("battery_install_date range:", _b.min(), _b.max(), "| unparseable:", (_b.isna() & dev.battery_install_date.notna()).sum())
print("battery installed BEFORE unit install:", (_b < _i).sum(), "| battery lag days describe:\n", (_b - _i).dt.days.describe().to_string())
print(dev[["rated_va", "rated_w", "pv_capacity_wp", "lat", "lon"]].describe().to_string())
dev["fw_major"] = dev.gateway_fw.astype(str).str.split(".").str[0]
print("\nsystem_type x fw_major\n", pd.crosstab(dev.system_type, dev.fw_major).to_string())
print("\nfw1 devices:\n", dev[dev.fw_major == "1"][["device_id", "system_type", "model", "gateway_fw", "city", "area"]].to_string())
print("\nsystem_type x chemistry\n", pd.crosstab(dev.system_type, dev.battery_chemistry.fillna("NaN")).to_string())

cat = pd.read_csv(os.path.join(D, "catalogue.csv"))
print("\n== catalogue.csv", cat.shape)
print("device skus not in catalogue:", sorted(set(dev.sku) - set(cat.sku)))
print("device models vs catalogue name mismatch:")
m = dev.merge(cat[["sku", "product_name", "rated_va", "rated_w", "system_voltage_v", "wave_type", "max_pv_wp"]], on="sku", how="left", suffixes=("", "_cat"))
print(" va mismatch:", (m.rated_va != m.rated_va_cat).sum(), " w mismatch:", (m.rated_w != m.rated_w_cat).sum(),
      " volt mismatch:", ((m.system_voltage_v != m.system_voltage_v_cat) & m.system_voltage_v_cat.notna()).sum(),
      " wave mismatch:", (m.wave_type != m.wave_type_cat).sum(), " model!=product_name:", (m.model != m.product_name).sum(),
      " pv>max_pv:", (m.pv_capacity_wp > m.max_pv_wp).sum())

print("\n== telemetry csv files")
files = sorted(glob.glob(os.path.join(D, "telemetry", "*.csv")))
print("n csv:", len(files))
sig = collections.defaultdict(list)
for f in files:
    with open(f, "r", encoding="utf-8", errors="replace") as fh:
        hdr = fh.readline().strip()
        first = fh.readline().strip()
    sig[hdr].append((os.path.basename(f), first))
for h, lst in sig.items():
    print(f"\nHEADER ({len(lst)} files): {h}\n  files: {[x[0] for x in lst]}\n  sample row: {lst[0][1]}")
names = {os.path.splitext(os.path.basename(f))[0] for f in files}
print("\ncsv names not in devices:", sorted(names - set(dev.device_id)))
print("devices without csv:", sorted(set(dev.device_id) - names))
