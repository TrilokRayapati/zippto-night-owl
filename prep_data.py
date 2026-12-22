"""Builds dashboard_data.parquet from the raw files (run in a folder holding the dataset CSVs)."""
import sys, pandas as pd
src = sys.argv[1] if len(sys.argv) > 1 else "."
o = pd.read_csv(f"{src}/orders.csv")
n_raw = len(o)
o["city"] = o["city"].str.strip().str.lower().map({"bengaluru":"Bengaluru","bangalore":"Bengaluru","blr":"Bengaluru","mumbai":"Mumbai","bombay":"Mumbai","gurugram":"Gurugram","gurgaon":"Gurugram","hyderabad":"Hyderabad","hyd":"Hyderabad"})
t = pd.to_datetime(o["created_at"].str.replace("T"," ").str.replace("Z",""))
utc = o["source_system"] == "legacy_pos"
t[utc] = t[utc] + pd.Timedelta(hours=5, minutes=30)
o["created_ist"] = t
cols = [c for c in o.columns if c not in ["created_at","source_system"]]
o = o.drop_duplicates(subset=cols)
o = o[~o["is_test"]]
d = o[o.status=="DELIVERED"].copy()
r = o[o.status=="REFUNDED"].copy(); r["order_id"] = r["order_id"].str.replace("-R","")
d["refund"] = d["order_id"].map(r.groupby("order_id")["gmv"].sum()*-1).fillna(0)
d = d[d.created_ist >= "2026-09-28"].copy()               # since launch
d["hour"] = d.created_ist.dt.hour
rider = pd.read_csv(f"{src}/cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]
d["margin"] = 0.22*(d.gmv-d.discount) + d.delivery_fee - d.hour.map(rider) - 7
d["week"] = (d.created_ist - pd.Timestamp("2026-09-28")).dt.days // 7 + 1
d["period"] = d.hour.map(lambda h: "night" if h < 4 else "day")
d["band"] = d.hour.map(lambda h: ["00-04 (night)","04-08","08-12","12-16","16-20","20-24"][h//4])
# night store cost (Rs 2300 x night-enabled stores x 7 nights per week) spread over that city-week's night orders
st = pd.read_csv(f"{src}/stores.csv"); per_week = st[st.night_enabled].groupby("city").size()*2300*7
cnt = d[d.period=="night"].groupby(["city","week"]).size()
d["store_cost"] = 0.0
m = d.period=="night"
d.loc[m,"store_cost"] = [per_week[c]/cnt[(c,w)] for c,w in zip(d.loc[m,"city"], d.loc[m,"week"])]
d["margin"] -= d["store_cost"]
d["group"] = d.customer_id.map(pd.read_csv(f"{src}/experiment_assignment.csv").set_index("customer_id")["experiment_group"])
d["on_time"] = d.delivered_minutes <= d.promised_minutes
keep = ["order_id","customer_id","store_id","city","created_ist","hour","week","period","band","group","gmv","discount","delivery_fee","refund","margin","on_time"]
d[keep].to_parquet("dashboard_data.parquet", index=False)
print(len(d), d[d.period=="night"].margin.mean().round(2), d[d.period=="day"].margin.mean().round(2), d.group.isna().sum())
