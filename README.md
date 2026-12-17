# DCA Survey Dashboard

A Python web app built with Dash that pulls submissions of the **Digital Climate Advisory Pilot Survey** from **KoboToolbox** or **ODK Central** and shows them for descriptive analysis: line, area, histogram, bar, horizontal bar, scatter and heatmap charts, plus tables.

It ships with a **demo mode** that generates realistic fake submissions, so you can run it before connecting a server.

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
python app.py
```

Open <http://127.0.0.1:8050>. By default it runs on demo data.

## Connecting to your server

Edit `.env`, set `DATA_SOURCE`, then restart the app (or click **Refresh data**).

### KoboToolbox

| Variable | Where to find it |
|---|---|
| `KOBO_URL` | `https://kf.kobotoolbox.org` (global), `https://eu.kobotoolbox.org` (EU) or your own server |
| `KOBO_TOKEN` | *Account settings → Security → API key* |
| `KOBO_ASSET_UID` | The form's ID in its URL: `…/#/forms/<ASSET_UID>/summary` |

Data comes from `GET /api/v2/assets/<uid>/data/` and all pages are fetched.

### ODK Central

| Variable | Value |
|---|---|
| `ODK_URL` | Your Central server, e.g. `https://central.example.org` |
| `ODK_EMAIL`, `ODK_PASSWORD` | A Central web user with at least *Data Collector/Viewer* role on the project |
| `ODK_PROJECT_ID` | The number in the project URL |
| `ODK_FORM_ID` | `dca_pilot_survey` (the form_id from the XLSForm settings) |

The app opens a session (`POST /v1/sessions`) and reads the OData feed `…/forms/<id>.svc/Submissions`, page by page.

> Never commit `.env`: it holds your credentials and is listed in `.gitignore`.

## What the dashboard shows

**Filters** (apply to everything): region, country (follows the region), survey round, interview date range.

**Headline figures:** submissions, countries, total farmers reached, median share of women, % of programs evaluated, median cost per farmer.

| Chart | Default | What you can change |
|---|---|---|
| **Line** | Submissions per month by survey round | Grouping, weekly / monthly / quarterly |
| **Area** | Cumulative farmers reached, stacked by region | Value, grouping |
| **Histogram** | Cost per farmer, with median line | Any numeric question, log scale |
| **Bar** | Program status | Any single-choice question |
| **Horizontal bar** | Delivery channels | Any multiple- or single-choice question |
| **Scatter** | Farmers reached vs cost per farmer, coloured by "evaluated" | X, Y, colour, log axes |
| **Heatmap** | Region × advisory type | Any two categorical questions, counts or row % |
| **Tables** | Descriptive statistics, frequency table, submissions list | Sort, filter, export to CSV |

Every chart has hover tooltips and can be zoomed, panned and downloaded as PNG from its toolbar.

For multiple-choice questions, percentages are of respondents, so they can add up to more than 100%. A scatter plot shows at most three colours, and the remaining categories are grouped into "Other" so the points stay easy to tell apart.

## How it works

```
app.py                     Layout and callbacks (filters, charts, tables)
dca_dashboard/
  config.py                Settings from .env
  connectors.py            KoboToolbox and ODK Central API clients, demo source, cache
  demo.py                  Fake submissions shaped like a Kobo export
  processing.py            Flattening, type conversion, labels, frequencies, cross-tabs
  xlsform.py               Reads the XLSForm: question types, labels, choice labels
  charts.py                Plotly figure builders and the colour palette
  form/                    The XLSForm used for labels
assets/                    CSS (Bootstrap 5.3 bundled locally, custom styles)
```

- **The XLSForm is the codebook.** Question labels and choice labels come from `dca_dashboard/form/…xlsx`. When you change the form, replace this file and the dashboard picks up the new labels and options.
- **Group paths are removed.** Kobo returns `g_main/g_map/channels` and ODK returns nested groups; both become `channels`.
- **Caching:** API data is kept for `CACHE_TTL` seconds (default 10 minutes). **Refresh data** forces a new download.
- Only submissions with consent = yes are analysed.

## Adapting to another form

1. Put your XLSForm in `dca_dashboard/form/` (or set `XLSFORM_PATH`).
2. In `app.py`, edit `NUMERIC`, `GROUP_BY`, `RAW_COLS` and the default dropdown values to use your field names.
3. The filters expect `region`, `country` and `survey_round` fields. Rename them in `filtered()` if your form uses others.

## Deployment

```bash
gunicorn app:server -b 0.0.0.0:8050 --workers 1
```

Use **one worker**: loaded data is kept in memory per process. Put the app behind HTTPS and an access control layer (VPN, reverse proxy with login) before exposing it, because it shows respondent-level data.

## Troubleshooting

| Message | Fix |
|---|---|
| `KoboToolbox refused the token (401)` | Check `KOBO_TOKEN` and that the account can view the form |
| `Form not found (404)` | Check `KOBO_URL` (global vs EU server) and `KOBO_ASSET_UID`, or the ODK project/form IDs |
| Charts empty | Check the filters; with real data, confirm the field names match the XLSForm |
| Labels show codes | The XLSForm in `form/` doesn't match the deployed form version |
