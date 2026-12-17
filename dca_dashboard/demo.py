"""Generate fake submissions shaped like a KoboToolbox export of the DCA form.

Keys use Kobo's group paths (e.g. "g_main/g_map/channels") so the same
processing code is exercised as with real data. Demo data is fictitious.
"""
import random
from datetime import datetime, timedelta

from .xlsform import get_schema

GROUP = {
    "enumerator": "g_admin", "survey_round": "g_admin", "interview_date": "g_admin", "interview_mode": "g_admin",
    "consent": "g_consent",
    "org_type": "g_main/g_resp", "stakeholder_role": "g_main/g_resp", "resp_gender": "g_main/g_resp",
    "region": "g_main/g_loc", "country": "g_main/g_loc", "geo_coverage": "g_main/g_loc", "gps": "g_main/g_loc",
    "program_status": "g_main/g_map", "start_year": "g_main/g_map", "advisory_type": "g_main/g_map",
    "channels": "g_main/g_map", "value_chains": "g_main/g_map", "target_groups": "g_main/g_map",
    "two_way": "g_main/g_map", "personalised": "g_main/g_map", "farmers_reached": "g_main/g_map",
    "pct_women": "g_main/g_map", "cost_per_farmer": "g_main/g_map",
    "evaluated": "g_main/g_evid", "eval_design": "g_main/g_evid", "findings": "g_main/g_evid",
    "agriconnect_link": "g_main/g_evid",
    "pilot_interest": "g_main/g_pilot", "randomisation_feasible": "g_main/g_pilot",
    "potential_sample": "g_main/g_pilot",
    "impl_status": "g_main/g_monitor", "fidelity_rating": "g_main/g_monitor",
    "contamination": "g_main/g_monitor", "protocol_deviation": "g_main/g_monitor",
    "common_indicators": "g_main/g_data", "qa_measures": "g_main/g_data",
    "n_field_staff": "g_main/g_coord", "n_ra": "g_main/g_coord", "coord_rating": "g_main/g_coord",
    "funding_status": "g_main/g_fund", "funding_gap": "g_main/g_fund", "funding_sources": "g_main/g_fund",
    "interviewer_assessment": "g_main/g_close", "survey_duration_min": "g_main/g_close",
}

CENTROIDS = {"afr_e": (-3, 34), "afr_w": (10, 0), "sar": (23, 80), "eap": (12, 105),
             "lac": (5, -75), "mena": (30, 10), "eca": (41, 65)}


def _codes(schema, field, drop=("other",)):
    return [c for c, _ in schema.options(field) if c not in drop]


def generate(n=180, seed=42):
    rng = random.Random(seed)
    s = get_schema()
    ch = s.choices
    countries = ch[(ch["list_name"] == "country") & ~ch["name"].str.startswith("other")]
    regions = list(countries["region"].unique())
    region_w = [3, 3, 2, 1.5, 1.2, 0.8, 0.6][: len(regions)]
    first = datetime(2025, 1, 6)
    rounds = ["mapping", "baseline", "monitoring", "endline"]

    def multi(field, k_lo=1, k_hi=4):
        opts = _codes(s, field, drop=("other", "none", "dk"))
        return " ".join(rng.sample(opts, rng.randint(k_lo, min(k_hi, len(opts)))))

    out = []
    for i in range(n):
        day = first + timedelta(days=int(rng.triangular(0, 700, 520)))
        rnd = rounds[min(3, int((day - first).days / 700 * 4 * rng.uniform(0.6, 1.2)))]
        region = rng.choices(regions, region_w)[0]
        country = rng.choice(countries[countries["region"] == region]["name"].tolist())
        status = rng.choices(_codes(s, "program_status"), [1, 3, 3, 2, 1])[0]
        reach = int(rng.lognormvariate(9.5, 1.3)) if status != "planned" else None
        cost = round(max(0.2, rng.lognormvariate(1.2, 0.7) - (reach or 1e4) / 2e5), 2)
        evaluated = rng.choices(["yes", "no", "dk"], [4, 5, 1])[0]
        pilot = rng.choices(["yes", "maybe", "no"], [5, 3, 2])[0]
        lat, lon = CENTROIDS[region]
        start = day.replace(hour=rng.randint(8, 16), minute=rng.randint(0, 59))
        dur = rng.randint(22, 65)

        r = {
            "_id": 100000 + i, "_uuid": f"demo-{i:05d}",
            "_submission_time": (start + timedelta(minutes=dur + rng.randint(5, 600))).isoformat(),
            "start": start.isoformat(), "end": (start + timedelta(minutes=dur)).isoformat(),
            "today": day.date().isoformat(),
            "enumerator": rng.choice(["A. Diallo", "M. Otieno", "S. Rahman", "L. Nguyen", "C. Mendoza", "F. Haddad"]),
            "survey_round": rnd, "interview_date": day.date().isoformat(),
            "interview_mode": rng.choices(_codes(s, "interview_mode"), [4, 3, 2, 1])[0],
            "consent": "yes",
            "org_type": rng.choice(_codes(s, "org_type")),
            "stakeholder_role": rng.choice(_codes(s, "stakeholder_role")),
            "resp_gender": rng.choices(["female", "male", "prefer_not"], [4, 5, 0.3])[0],
            "region": region, "country": country,
            "geo_coverage": rng.choice(_codes(s, "geo_coverage")),
            "gps": f"{lat + rng.uniform(-6, 6):.5f} {lon + rng.uniform(-8, 8):.5f} 0 10",
            "program_status": status,
            "start_year": None if status == "planned" else rng.randint(2012, 2026),
            "advisory_type": multi("advisory_type", 1, 5),
            "channels": multi("channels", 1, 3),
            "value_chains": multi("value_chains", 1, 3),
            "target_groups": multi("target_groups", 1, 3),
            "two_way": rng.choice(["yes", "no"]),
            "personalised": rng.choices(["yes", "no"], [2, 3])[0],
            "farmers_reached": reach,
            "pct_women": None if reach is None else round(min(90, max(5, rng.gauss(38, 14))), 1),
            "cost_per_farmer": cost,
            "evaluated": evaluated,
            "eval_design": multi("eval_design", 1, 2) if evaluated == "yes" else None,
            "findings": rng.choices(_codes(s, "findings"), [4, 3, 2, 0.4, 1.5])[0] if evaluated == "yes" else None,
            "agriconnect_link": rng.choices(["yes", "no", "dk"], [3, 4, 2])[0],
            "pilot_interest": pilot,
            "randomisation_feasible": rng.choices(["yes", "no", "dk"], [5, 3, 2])[0] if pilot != "no" else None,
            "potential_sample": rng.randint(300, 12000) if pilot != "no" else None,
            "common_indicators": rng.choices(_codes(s, "common_indicators"), [3, 4, 2, 1])[0],
            "qa_measures": multi("qa_measures", 1, 4),
            "n_field_staff": rng.randint(0, 40), "n_ra": rng.randint(0, 8),
            "coord_rating": str(rng.choices(range(1, 6), [0.5, 1.5, 3, 4, 2])[0]),
            "funding_status": rng.choices(_codes(s, "funding_status"), [2, 5, 2, 1])[0],
            "funding_sources": multi("funding_sources", 1, 3),
            "interviewer_assessment": rng.choices(["high", "medium", "low"], [6, 3, 1])[0],
            "survey_duration_min": float(dur),
        }
        if r["funding_status"] != "fully":
            r["funding_gap"] = round(rng.lognormvariate(12.5, 1.0), -3)
        if rnd != "mapping":
            r["impl_status"] = rng.choices(_codes(s, "impl_status"), [0.5, 4, 3, 1.5, 0.5])[0]
            r["fidelity_rating"] = str(rng.choices(range(1, 6), [0.3, 1, 3, 4, 2])[0])
            r["contamination"] = rng.choices(["yes", "no"], [1, 6])[0]
            r["protocol_deviation"] = rng.choices(["yes", "no"], [1, 4])[0]

        rec = {}
        for k, v in r.items():
            if v is None:
                continue
            g = GROUP.get(k)
            rec[f"{g}/{k}" if g else k] = v
        out.append(rec)
    return out
