"""Turn raw submissions into a clean pandas DataFrame and tidy summary tables."""
import pandas as pd

from .xlsform import get_schema

META_RENAME = {
    "__id": "_uuid", "__system/submissionDate": "_submission_time",
    "__system/submitterName": "_submitted_by", "__system/reviewState": "_review_state",
}


def _short(col):
    """'g_main/g_map/channels' -> 'channels'  (keeps Kobo '_id' style meta)."""
    col = META_RENAME.get(col, col)
    return col.rsplit("/", 1)[-1] if not col.startswith("_") else col


def to_dataframe(records):
    s = get_schema()
    if not records:
        return pd.DataFrame()

    # ODK returns nested groups as dicts; Kobo returns "group/field" keys.
    df = pd.json_normalize(records, sep="/")
    df.columns = [_short(c) for c in df.columns]
    df = df.loc[:, ~df.columns.duplicated()]

    # Repeated groups / attachment arrays are not used by this dashboard
    df = df.drop(columns=[c for c in df.columns if c in ("_attachments", "_geolocation", "_tags",
                                                         "_notes", "_validation_status")], errors="ignore")

    for c in s.numeric:
        if c in df:
            df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in s.dates + ["_submission_time"]:
        if c in df:
            df[c] = pd.to_datetime(df[c], errors="coerce", utc=True).dt.tz_localize(None)

    if "gps" in df:
        parts = df["gps"].astype(str).str.split(" ", expand=True)
        if parts.shape[1] >= 2:
            df["latitude"] = pd.to_numeric(parts[0], errors="coerce")
            df["longitude"] = pd.to_numeric(parts[1], errors="coerce")

    # Readable labels for select_one fields, kept beside the codes
    for c in s.select_one:
        if c in df:
            df[f"{c}_label"] = df[c].map(lambda v: s.choice(c, v) if pd.notna(v) else None)

    # Use interview date, falling back to submission time
    date = df["interview_date"] if "interview_date" in df else pd.Series(pd.NaT, index=df.index)
    if "_submission_time" in df:
        date = date.fillna(df["_submission_time"])
    df["date"] = pd.to_datetime(date).dt.normalize()
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()

    if "consent" in df:
        df = df[df["consent"].fillna("yes") == "yes"]
    return df.reset_index(drop=True)


def explode_multi(df, field):
    """One row per selected option of a select_multiple field, with labels."""
    s = get_schema()
    if field not in df:
        return pd.DataFrame(columns=["_row", "code", "option"])
    ex = (df[field].dropna().astype(str).str.split().explode()
          .rename("code").reset_index().rename(columns={"index": "_row"}))
    ex["option"] = ex["code"].map(lambda v: s.choice(field, v))
    return ex


def frequency(df, field):
    """Count and % of respondents for a select_one or select_multiple field."""
    s = get_schema()
    n = len(df)
    if s.field_type.get(field) == "select_multiple":
        counts = explode_multi(df, field)["option"].value_counts()
    else:
        col = f"{field}_label" if f"{field}_label" in df else field
        counts = df[col].dropna().value_counts()
    out = counts.rename_axis("option").reset_index(name="count")
    out["percent"] = (out["count"] / n * 100).round(1) if n else 0
    return out


def describe_numeric(df, fields):
    s = get_schema()
    rows = []
    for f in fields:
        if f not in df:
            continue
        x = df[f].dropna()
        rows.append({
            "variable": s.label(f), "n": int(x.count()),
            "missing": int(df[f].isna().sum()),
            "mean": x.mean(), "std": x.std(), "min": x.min(),
            "p25": x.quantile(.25), "median": x.median(), "p75": x.quantile(.75), "max": x.max(),
        })
    out = pd.DataFrame(rows)
    num = out.select_dtypes("number").columns.difference(["n", "missing"])
    out[num] = out[num].round(2)
    return out


def crosstab(df, row_field, col_field):
    """Counts of respondents for row × column; either can be select_multiple."""
    s = get_schema()

    def long(field):
        if s.field_type.get(field) == "select_multiple":
            return explode_multi(df, field).set_index("_row")["option"].rename(field)
        col = f"{field}_label" if f"{field}_label" in df else field
        return df[col].rename(field)

    a, b = long(row_field), long(col_field)
    joined = pd.merge(a, b, left_index=True, right_index=True, suffixes=("_r", "_c")) \
        if row_field != col_field else pd.DataFrame({f"{row_field}_r": a, f"{col_field}_c": a})
    rcol = row_field if row_field in joined else f"{row_field}_r"
    ccol = col_field if col_field in joined else f"{col_field}_c"
    joined = joined.reset_index(drop=True)
    return pd.crosstab(joined[rcol].rename(row_field), joined[ccol].rename(col_field))
