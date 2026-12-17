"""DCA Survey Dashboard – descriptive analysis of KoboToolbox / ODK submissions.

Run:  python app.py       then open http://127.0.0.1:8050
"""
import logging
from datetime import datetime

import dash_bootstrap_components as dbc
import pandas as pd
from dash import Dash, Input, Output, State, dash_table, dcc, html, no_update

from dca_dashboard import charts, config
from dca_dashboard.connectors import ConnectorError, fetch
from dca_dashboard.processing import describe_numeric, frequency, to_dataframe
from dca_dashboard.xlsform import get_schema

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("dca")
S = get_schema()

# ----------------------------------------------------------------- data state
STATE = {"df": pd.DataFrame(), "loaded": None, "error": None}


def load(force=False):
    try:
        STATE["df"] = to_dataframe(fetch(force=force))
        STATE["error"] = None
    except (ConnectorError, Exception) as e:  # keep the app alive on network errors
        log.exception("Data load failed")
        STATE["error"] = str(e)
    STATE["loaded"] = datetime.now()


load()


def filtered(region, country, rnd, start, end):
    df = STATE["df"]
    if df.empty:
        return df
    m = pd.Series(True, index=df.index)
    if region:
        m &= df["region"].isin(region)
    if country:
        m &= df["country"].isin(country)
    if rnd and "survey_round" in df:
        m &= df["survey_round"].isin(rnd)
    if start:
        m &= df["date"] >= pd.to_datetime(start)
    if end:
        m &= df["date"] <= pd.to_datetime(end)
    return df[m]


# ----------------------------------------------------------------- options
def opts(fields):
    return [{"label": S.label(f), "value": f} for f in fields]


NUMERIC = [f for f in S.numeric if f in ("farmers_reached", "pct_women", "cost_per_farmer", "start_year",
                                         "potential_sample", "funding_gap", "n_field_staff", "n_ra",
                                         "survey_duration_min", "attrition_rate", "potential_clusters")]
CATEG = [f for f in S.select_one if f not in ("consent", "country")] + ["country"]
MULTI = S.select_multiple
ALL_CAT = CATEG + MULTI
GROUP_BY = ["survey_round", "region", "program_status", "org_type", "interview_mode", "funding_status"]
FILTER_IDS = [Input("f-region", "value"), Input("f-country", "value"), Input("f-round", "value"),
              Input("f-dates", "start_date"), Input("f-dates", "end_date"), Input("data-version", "data")]


def dd(id, options, value, multi=False, clearable=False, **kw):
    return dcc.Dropdown(id=id, options=options, value=value, multi=multi, clearable=clearable, **kw)


def card(title, controls, graph_id, width=6):
    return dbc.Col(dbc.Card([
        dbc.CardHeader(html.Span(title, className="card-kicker")),
        dbc.CardBody([dbc.Row([dbc.Col(c, md=True) for c in controls], className="g-2 mb-2") if controls else None,
                      dcc.Loading(dcc.Graph(id=graph_id, config={"displaylogo": False}), type="dot")]),
    ], className="h-100 shadow-sm"), lg=width, className="mb-4")


def kpi(id, label):
    return dbc.Col(dbc.Card(dbc.CardBody([html.Div(id=id, className="kpi-value"),
                                          html.Div(label, className="kpi-label")]),
                            className="shadow-sm h-100"), xs=6, md=4, xl=2, className="mb-3")


# ----------------------------------------------------------------- layout
app = Dash(__name__, title="DCA Survey Dashboard",
           suppress_callback_exceptions=True)
server = app.server  # for gunicorn
# Bootstrap 5.3 CSS is served from assets/00_bootstrap.min.css (works offline)

header = dbc.Navbar(dbc.Container([
    html.Div([html.H4("Digital Climate Advisory – Survey Dashboard", className="mb-0 text-white"),
              html.Small("Pilot mapping, design & monitoring · descriptive analysis", className="text-white-50")]),
    html.Div([html.Span(id="source-badge", className="badge bg-light text-dark me-2"),
              dbc.Button("Refresh data", id="btn-refresh", color="light", size="sm", outline=True)]),
], fluid=True), color="#0f4a96", dark=True, className="mb-4")

filters = dbc.Card(dbc.CardBody(dbc.Row([
    dbc.Col([dbc.Label("Region"), dd("f-region", [], None, multi=True, clearable=True, placeholder="All regions")], md=3),
    dbc.Col([dbc.Label("Country"), dd("f-country", [], None, multi=True, clearable=True, placeholder="All countries")], md=3),
    dbc.Col([dbc.Label("Survey round"), dd("f-round", [{"label": l, "value": c} for c, l in S.options("survey_round")],
                                           None, multi=True, clearable=True, placeholder="All rounds")], md=3),
    dbc.Col([dbc.Label("Interview date"), html.Br(),
             dcc.DatePickerRange(id="f-dates", display_format="DD MMM YYYY", clearable=True)], md=3),
], className="g-3")), className="mb-4 shadow-sm filters")

app.layout = html.Div([
    dcc.Store(id="data-version"),
    header,
    dbc.Container([
        html.Div(id="alert"),
        filters,
        dbc.Row([kpi("k-n", "Submissions"), kpi("k-countries", "Countries"), kpi("k-farmers", "Farmers reached"),
                 kpi("k-women", "Median share of women"), kpi("k-eval", "Programs evaluated"),
                 kpi("k-cost", "Median cost / farmer (USD)")]),

        dbc.Row([
            card("Line · trend", [dd("line-by", [{"label": "No grouping", "value": ""}] + opts(GROUP_BY), "survey_round"),
                                  dd("line-freq", [{"label": "Weekly", "value": "W"}, {"label": "Monthly", "value": "M"},
                                                   {"label": "Quarterly", "value": "Q"}], "M")], "g-line"),
            card("Area · cumulative", [dd("area-val", opts(["farmers_reached", "potential_sample", "funding_gap", "n_field_staff"]), "farmers_reached"),
                                       dd("area-by", opts(GROUP_BY), "region")], "g-area"),
        ]),
        dbc.Row([
            card("Histogram · distribution", [dd("hist-var", opts(NUMERIC), "cost_per_farmer"),
                                              dbc.Checklist(id="hist-log", options=[{"label": " Log scale", "value": "log"}],
                                                            value=[], switch=True)], "g-hist"),
            card("Bar · single choice", [dd("bar-var", opts(CATEG), "program_status")], "g-bar"),
        ]),
        dbc.Row([
            card("Horizontal bar · multiple choice", [dd("barh-var", opts(MULTI + CATEG), "channels")], "g-barh"),
            card("Scatter · relationship", [dd("sc-x", opts(NUMERIC), "farmers_reached"),
                                            dd("sc-y", opts(NUMERIC), "cost_per_farmer"),
                                            dd("sc-color", [{"label": "No colour", "value": ""}] + opts(CATEG), "evaluated"),
                                            dbc.Checklist(id="sc-log", options=[{"label": " Log X", "value": "x"},
                                                                                {"label": " Log Y", "value": "y"}],
                                                          value=["x"], inline=True, switch=True)], "g-scatter"),
        ]),
        dbc.Row([
            card("Heatmap · cross-tabulation", [dd("hm-rows", opts(ALL_CAT), "region"),
                                                dd("hm-cols", opts(ALL_CAT), "advisory_type"),
                                                dbc.Checklist(id="hm-norm", options=[{"label": " Row %", "value": "pct"}],
                                                              value=[], switch=True)], "g-heatmap", width=12),
        ]),

        dbc.Card([
            dbc.CardHeader(html.Span("Tables", className="card-kicker")),
            dbc.CardBody(dbc.Tabs([
                dbc.Tab(html.Div(id="t-describe", className="pt-3"), label="Descriptive statistics"),
                dbc.Tab([dbc.Row(dbc.Col(dd("freq-var", opts(ALL_CAT), "funding_status"), md=4), className="pt-3 mb-2"),
                         html.Div(id="t-freq")], label="Frequency table"),
                dbc.Tab(html.Div(id="t-raw", className="pt-3"), label="Submissions"),
            ])),
        ], className="mb-5 shadow-sm"),
        html.Footer(id="footer", className="text-muted small mb-4"),
    ], fluid=True),
])


# ----------------------------------------------------------------- callbacks
@app.callback(Output("data-version", "data"), Output("alert", "children"), Output("source-badge", "children"),
              Input("btn-refresh", "n_clicks"))
def refresh(n):
    if n:
        load(force=True)
    src = {"kobo": "KoboToolbox", "odk": "ODK Central", "demo": "Demo data"}.get(config.DATA_SOURCE, config.DATA_SOURCE)
    alert = None
    if STATE["error"]:
        alert = dbc.Alert(f"Could not load data: {STATE['error']}", color="danger", dismissable=True)
    elif config.DATA_SOURCE == "demo":
        alert = dbc.Alert("Showing generated demo data. Set DATA_SOURCE=kobo or odk in .env to connect your server.",
                          color="info", dismissable=True, className="small py-2")
    return STATE["loaded"].isoformat(), alert, f"{src} · {len(STATE['df'])} records"


@app.callback(Output("f-region", "options"), Input("data-version", "data"))
def region_opts(_):
    df = STATE["df"]
    present = set(df["region"].dropna()) if "region" in df else set()
    return [{"label": l, "value": c} for c, l in S.options("region") if c in present]


@app.callback(Output("f-country", "options"), Input("f-region", "value"), Input("data-version", "data"))
def country_opts(region, _):
    df = STATE["df"]
    if df.empty or "country" not in df:
        return []
    d = df[df["region"].isin(region)] if region else df
    t = d[["country", "country_label"]].dropna().drop_duplicates().sort_values("country_label")
    return [{"label": r.country_label, "value": r.country} for r in t.itertuples()]


def _fmt(v, kind="int"):
    if v is None or pd.isna(v):
        return "–"
    if kind == "pct":
        return f"{v:.0f}%"
    if kind == "money":
        return f"${v:,.2f}"
    if v >= 1e6:
        return f"{v / 1e6:.1f}M"
    if v >= 1e4:
        return f"{v / 1e3:.0f}k"
    return f"{v:,.0f}"


@app.callback(Output("k-n", "children"), Output("k-countries", "children"), Output("k-farmers", "children"),
              Output("k-women", "children"), Output("k-eval", "children"), Output("k-cost", "children"),
              Output("footer", "children"), *FILTER_IDS)
def kpis(region, country, rnd, start, end, _):
    df = filtered(region, country, rnd, start, end)
    g = lambda c: df[c] if c in df else pd.Series(dtype=float)
    ev = (g("evaluated") == "yes").mean() * 100 if len(df) else None
    foot = f"Data loaded {STATE['loaded']:%d %b %Y %H:%M} · source: {config.DATA_SOURCE} · {len(df)} of {len(STATE['df'])} records after filters"
    return (_fmt(len(df)), _fmt(g("country").nunique()), _fmt(g("farmers_reached").sum() if len(df) else None),
            _fmt(g("pct_women").median(), "pct"), _fmt(ev, "pct"), _fmt(g("cost_per_farmer").median(), "money"), foot)


@app.callback(Output("g-line", "figure"), *FILTER_IDS, Input("line-by", "value"), Input("line-freq", "value"))
def g_line(region, country, rnd, start, end, _, by, freq):
    return charts.line_submissions(filtered(region, country, rnd, start, end), by or None, freq)


@app.callback(Output("g-area", "figure"), *FILTER_IDS, Input("area-val", "value"), Input("area-by", "value"))
def g_area(region, country, rnd, start, end, _, val, by):
    return charts.area_cumulative(filtered(region, country, rnd, start, end), val, by)


@app.callback(Output("g-hist", "figure"), *FILTER_IDS, Input("hist-var", "value"), Input("hist-log", "value"))
def g_hist(region, country, rnd, start, end, _, var, log_):
    return charts.histogram(filtered(region, country, rnd, start, end), var, log_x="log" in (log_ or []))


@app.callback(Output("g-bar", "figure"), *FILTER_IDS, Input("bar-var", "value"))
def g_bar(region, country, rnd, start, end, _, var):
    return charts.bar(filtered(region, country, rnd, start, end), var)


@app.callback(Output("g-barh", "figure"), *FILTER_IDS, Input("barh-var", "value"))
def g_barh(region, country, rnd, start, end, _, var):
    return charts.bar(filtered(region, country, rnd, start, end), var, horizontal=True)


@app.callback(Output("g-scatter", "figure"), *FILTER_IDS, Input("sc-x", "value"), Input("sc-y", "value"),
              Input("sc-color", "value"), Input("sc-log", "value"))
def g_scatter(region, country, rnd, start, end, _, x, y, color, log_):
    log_ = log_ or []
    return charts.scatter(filtered(region, country, rnd, start, end), x, y, color or None, "x" in log_, "y" in log_)


@app.callback(Output("g-heatmap", "figure"), *FILTER_IDS, Input("hm-rows", "value"), Input("hm-cols", "value"),
              Input("hm-norm", "value"))
def g_heatmap(region, country, rnd, start, end, _, rows, cols, norm):
    return charts.heatmap(filtered(region, country, rnd, start, end), rows, cols, "pct" in (norm or []))


TABLE_STYLE = dict(
    style_table={"overflowX": "auto"},
    style_cell={"fontFamily": charts.FONT, "fontSize": 13, "padding": "6px 10px", "textAlign": "left",
                "border": "none", "borderBottom": f"1px solid {charts.GRID}", "maxWidth": 280,
                "overflow": "hidden", "textOverflow": "ellipsis"},
    style_header={"fontWeight": 600, "backgroundColor": "#f9f9f9", "color": charts.INK,
                  "borderBottom": f"2px solid {charts.AXIS}"},
    style_data_conditional=[{"if": {"row_index": "odd"}, "backgroundColor": "#fcfcfc"}],
)


def table(df, page_size=15, **kw):
    return dash_table.DataTable(
        data=df.to_dict("records"), columns=[{"name": c, "id": c} for c in df.columns],
        page_size=page_size, sort_action="native", filter_action="native", export_format="csv",
        **TABLE_STYLE, **kw)


@app.callback(Output("t-describe", "children"), *FILTER_IDS)
def t_describe(region, country, rnd, start, end, _):
    d = describe_numeric(filtered(region, country, rnd, start, end), NUMERIC)
    return table(d) if not d.empty else html.P("No numeric data.", className="text-muted")


@app.callback(Output("t-freq", "children"), *FILTER_IDS, Input("freq-var", "value"))
def t_freq(region, country, rnd, start, end, _, var):
    df = filtered(region, country, rnd, start, end)
    f = frequency(df, var) if var in df else pd.DataFrame()
    if f.empty:
        return html.P("No data.", className="text-muted")
    note = "Multiple answers allowed: percentages are of respondents and can add up to more than 100%." \
        if S.field_type.get(var) == "select_multiple" else f"n = {len(df)} respondents"
    return [html.P(note, className="text-muted small"), table(f.rename(columns={"option": S.label(var)}))]


RAW_COLS = ["_uuid", "date", "enumerator", "survey_round_label", "region_label", "country_label", "org_type_label",
            "program_status_label", "farmers_reached", "pct_women", "cost_per_farmer", "evaluated_label",
            "pilot_interest_label", "funding_status_label"]


@app.callback(Output("t-raw", "children"), *FILTER_IDS)
def t_raw(region, country, rnd, start, end, _):
    df = filtered(region, country, rnd, start, end)
    cols = [c for c in RAW_COLS if c in df]
    if df.empty:
        return html.P("No submissions.", className="text-muted")
    d = df[cols].copy()
    if "date" in d:
        d["date"] = d["date"].dt.strftime("%Y-%m-%d")
    d.columns = [c.replace("_label", "").replace("_", " ").strip().capitalize() for c in d.columns]
    return table(d, page_size=20)


if __name__ == "__main__":
    app.run(host=config.HOST, port=config.PORT, debug=config.DEBUG)
