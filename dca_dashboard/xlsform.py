"""Read the XLSForm to know question types, labels and choice labels."""
from functools import lru_cache
import re
import pandas as pd

from . import config


class FormSchema:
    def __init__(self, path=config.XLSFORM_PATH):
        survey = pd.read_excel(path, sheet_name="survey", dtype=str).fillna("")
        choices = pd.read_excel(path, sheet_name="choices", dtype=str).fillna("")
        self.survey = survey
        self.choices = choices

        self.field_type = {}       # name -> base type (select_one, integer, ...)
        self.field_list = {}       # name -> choice list name
        self.field_label = {}      # name -> question label
        for _, r in survey.iterrows():
            parts = r["type"].split()
            if not parts or not r["name"]:
                continue
            self.field_type[r["name"]] = parts[0]
            if len(parts) > 1:
                self.field_list[r["name"]] = parts[1]
            # drop the "E5." style numbering for nicer axis titles
            self.field_label[r["name"]] = re.sub(r"^[A-Z]\d+[a-z]?\.\s*", "", r["label"]) or r["name"]

        self.choice_label = {}     # (list_name, code) -> label
        for _, r in choices.iterrows():
            self.choice_label[(r["list_name"], r["name"])] = r["label"]

    # ---- helpers -------------------------------------------------------
    def fields_of_type(self, *types):
        return [n for n, t in self.field_type.items() if t in types]

    @property
    def select_one(self):
        return self.fields_of_type("select_one")

    @property
    def select_multiple(self):
        return self.fields_of_type("select_multiple")

    @property
    def numeric(self):
        return self.fields_of_type("integer", "decimal", "calculate")

    @property
    def dates(self):
        return self.fields_of_type("date", "start", "end", "today")

    EXTRA_LABELS = {"survey_duration_min": "Interview duration (minutes)"}

    def label(self, field):
        return self.EXTRA_LABELS.get(field) or self.field_label.get(field) or field

    def choice(self, field, code):
        lst = self.field_list.get(field)
        return self.choice_label.get((lst, str(code)), str(code))

    def options(self, field):
        """(code, label) pairs in form order."""
        lst = self.field_list.get(field)
        df = self.choices[self.choices["list_name"] == lst]
        seen, out = set(), []
        for _, r in df.iterrows():
            if r["name"] not in seen:
                seen.add(r["name"])
                out.append((r["name"], r["label"]))
        return out


@lru_cache(maxsize=1)
def get_schema():
    return FormSchema()
