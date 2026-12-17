"""Plotly figure builders: line, area, histogram, bar, barh, scatter, heatmap."""
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from .processing import frequency, crosstab
from .xlsform import get_schema

# Validated categorical palette (fixed order, never cycled) and blue sequential ramp
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"]
BLUE_RAMP = ["#e8f1fc", "#b6d5f8", "#84b9f3", "#519ced", "#257de0", "#1b64be", "#0f4a96", "#0e3d7e"]
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
FONT = "Inter, Segoe UI, Arial, sans-serif"


def _style(fig, title=None, height=380, legend=True):
    if title and len(title) > 70:
        title = title[:67] + "…"
    top = (40 if title else 10) + (55 if legend else 10)
    fig.update_layout(
        title=dict(text=title, x=0, xref="paper", y=1, yref="container", yanchor="top", pad=dict(t=12),
                   font=dict(size=15, color=INK)) if title else None,
        height=height, margin=dict(l=10, r=10, t=top, b=10),
        paper_bgcolor="#ffffff", plot_bgcolor="#ffffff",
        font=dict(family=FONT, size=12, color=INK2),
        showlegend=legend,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0, title=None),
        hoverlabel=dict(bgcolor="#ffffff", font=dict(color=INK, family=FONT)),
        bargap=0.25,
    )
    fig.update_xaxes(showgrid=False, linecolor=AXIS, ticks="", title_font=dict(color=INK2))
    fig.update_yaxes(gridcolor=GRID, zeroline=False, linecolor=AXIS, title_font=dict(color=INK2))
    return fig


def empty(msg="No data for the current filters"):
    fig = go.Figure()
    fig.add_annotation(text=msg, showarrow=False, font=dict(size=14, color=INK2))
    fig.update_xaxes(visible=False); fig.update_yaxes(visible=False)
    return _style(fig, legend=False, height=300)


def _group_col(df, field):
    return f"{field}_label" if f"{field}_label" in df else field


def color_map(df, field):
    """Same option always gets the same colour, whatever the filter (form order)."""
    s = get_schema()
    order = [lbl for _, lbl in s.options(field)] or sorted(df[_group_col(df, field)].dropna().unique())
    return {lbl: SERIES[i % len(SERIES)] for i, lbl in enumerate(order[: len(SERIES)])}, order


# ---------------------------------------------------------------- line
def line_submissions(df, by=None, freq="M"):
    if df.empty:
        return empty()
    d = df.dropna(subset=["date"]).copy()
    d["period"] = d["date"].dt.to_period(freq).dt.to_timestamp()
    if by:
        g = _group_col(d, by)
        t = d.groupby(["period", g]).size().reset_index(name="submissions")
        cmap, order = color_map(d, by)
        fig = px.line(t, x="period", y="submissions", color=g, markers=True,
                      color_discrete_map=cmap, category_orders={g: order})
    else:
        t = d.groupby("period").size().reset_index(name="submissions")
        fig = px.line(t, x="period", y="submissions", markers=True, color_discrete_sequence=SERIES)
    fig.update_traces(line=dict(width=2), marker=dict(size=8, line=dict(width=2, color="#fff")),
                      hovertemplate="%{x|%b %Y}<br>%{y} submissions<extra>%{fullData.name}</extra>")
    fig.update_layout(hovermode="x unified")
    return _style(fig, "Submissions over time", legend=bool(by)).update_yaxes(title="Submissions").update_xaxes(title=None)


# ---------------------------------------------------------------- area
def area_cumulative(df, value="farmers_reached", by="region"):
    s = get_schema()
    if df.empty or value not in df:
        return empty()
    g = _group_col(df, by)
    t = (df.dropna(subset=["month"]).groupby(["month", g])[value].sum()
         .unstack(fill_value=0).sort_index().cumsum())
    t = t.stack().rename(value).reset_index()
    cmap, order = color_map(df, by)
    fig = px.area(t, x="month", y=value, color=g, color_discrete_map=cmap,
                  category_orders={g: [o for o in order if o in t[g].unique()]})
    fig.update_traces(line=dict(width=1),
                      hovertemplate="%{x|%b %Y}<br>%{y:,.0f}<extra>%{fullData.name}</extra>")
    fig.update_layout(hovermode="x unified")
    return _style(fig, f"Cumulative {s.label(value).lower()} by {s.label(by).lower()}") \
        .update_yaxes(title=s.label(value)).update_xaxes(title=None)


# ---------------------------------------------------------------- histogram
def histogram(df, field, bins=20, log_x=False):
    s = get_schema()
    if df.empty or field not in df or df[field].dropna().empty:
        return empty()
    x = df[field].dropna()
    fig = px.histogram(x=x, nbins=bins, log_x=log_x, color_discrete_sequence=[SERIES[0]])
    fig.update_traces(marker_line=dict(width=2, color="#fff"),
                      hovertemplate="%{x}<br>%{y} respondents<extra></extra>")
    fig.add_vline(x=x.median(), line=dict(color=INK, width=1, dash="dot"),
                  annotation_text=f"median {x.median():,.1f}", annotation_position="top right",
                  annotation_font=dict(color=INK2, size=11))
    return _style(fig, f"Distribution: {s.label(field)}", legend=False) \
        .update_xaxes(title=s.label(field)).update_yaxes(title="Respondents")


# ---------------------------------------------------------------- bar / barh
def bar(df, field, horizontal=False, top=15):
    s = get_schema()
    if df.empty or field not in df:
        return empty()
    f = frequency(df, field).head(top)
    if f.empty:
        return empty()
    multi = s.field_type.get(field) == "select_multiple"
    note = " (multiple answers: % of respondents)" if multi else ""
    common = dict(color_discrete_sequence=[SERIES[0]], text="percent")
    if horizontal:
        f = f.iloc[::-1]
        fig = px.bar(f, x="count", y="option", orientation="h", **common)
        fig.update_traces(hovertemplate="%{y}<br>%{x} respondents (%{text}%)<extra></extra>")
    else:
        fig = px.bar(f, x="option", y="count", **common)
        fig.update_traces(hovertemplate="%{x}<br>%{y} respondents (%{text}%)<extra></extra>")
    fig.update_traces(texttemplate="%{text}%", textposition="outside", cliponaxis=False,
                      textfont=dict(color=INK2, size=11), marker_line=dict(width=0))
    fig = _style(fig, s.label(field) + note, legend=False,
                 height=max(380, 28 * len(f) + 120) if horizontal else 400)
    if horizontal:
        fig.update_xaxes(title="Respondents", showgrid=True, gridcolor=GRID).update_yaxes(title=None, showgrid=False)
    else:
        fig.update_xaxes(title=None, tickangle=-30).update_yaxes(title="Respondents")
    return fig


# ---------------------------------------------------------------- scatter
def scatter(df, x, y, color=None, log_x=False, log_y=False):
    s = get_schema()
    if df.empty or x not in df or y not in df:
        return empty()
    d = df.dropna(subset=[x, y]).copy()
    if d.empty:
        return empty()
    kw = {}
    if color:
        g = _group_col(d, color)
        cmap, order = color_map(d, color)
        present = [o for o in order if o in set(d[g])]
        # More than 3 colours in one scatter can't be told apart: fold the rest into "Other"
        if len(present) > 3:
            top = d[g].value_counts().index[:3].tolist()
            d[g] = d[g].where(d[g].isin(top), "Other")
            present = [o for o in present if o in top] + ["Other"]
            cmap = {o: SERIES[i] for i, o in enumerate(present[:3])}; cmap["Other"] = "#9c9c9c"
        kw = dict(color=g, color_discrete_map=cmap, category_orders={g: present})
    else:
        kw = dict(color_discrete_sequence=[SERIES[0]])
    hover = [c for c in ("org_name", "country_label", "program_name") if c in d]
    fig = px.scatter(d, x=x, y=y, log_x=log_x, log_y=log_y, hover_data=hover, opacity=0.85, **kw)
    fig.update_traces(marker=dict(size=9, line=dict(width=1.5, color="#fff")))
    return _style(fig, f"{s.label(y)} vs {s.label(x)}", legend=bool(color)) \
        .update_xaxes(title=s.label(x), showgrid=True, gridcolor=GRID).update_yaxes(title=s.label(y))


# ---------------------------------------------------------------- heatmap
def heatmap(df, rows, cols, normalize=False):
    s = get_schema()
    if df.empty or rows not in df or cols not in df:
        return empty()
    t = crosstab(df, rows, cols)
    if t.empty:
        return empty()
    # keep the option order of the form rather than alphabetical
    def order(field, present):
        lbls = [l for _, l in s.options(field)]
        return [l for l in lbls if l in present] + [p for p in present if p not in lbls]
    t = t.reindex(index=order(rows, list(t.index)), columns=order(cols, list(t.columns)))
    z = (t.div(t.sum(axis=1), axis=0) * 100).round(1) if normalize else t
    unit = "% of row" if normalize else "respondents"
    fig = go.Figure(go.Heatmap(
        z=z.values, x=[str(c) for c in z.columns], y=[str(i) for i in z.index],
        colorscale=[[i / (len(BLUE_RAMP) - 1), c] for i, c in enumerate(BLUE_RAMP)],
        xgap=2, ygap=2, colorbar=dict(title=unit, thickness=12, outlinewidth=0),
        hovertemplate="%{y} × %{x}<br>%{z} " + unit + "<extra></extra>",
        texttemplate="%{z}", textfont=dict(size=10),
    ))
    fig = _style(fig, f"{s.label(rows)} × {s.label(cols)}", legend=False,
                 height=max(380, 30 * len(z.index) + 160))
    return fig.update_xaxes(tickangle=-35, showgrid=False).update_yaxes(showgrid=False, autorange="reversed")
