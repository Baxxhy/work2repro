"""Measure public projection behavior on benign in-memory SQLite rows."""
from itertools import product
import json
import sqlite3

import django
from django.conf import settings

settings.configure(INSTALLED_APPS=[], DATABASES={"default": {
    "ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}})
django.setup()

from django.db import connection, models
from django.db.models import Value


class Reading(models.Model):
    alpha = models.IntegerField()
    beta = models.IntegerField()

    class Meta:
        app_label = "acceptance_fixture"


ORDERS = {
    "fields": (("alpha", "beta"), ("beta", "alpha")),
    "repeat_field": (("alpha", "alpha"), ("beta", "beta")),
    "mixed_front": (("stamp", "alpha"), ("beta", "stamp")),
    "mixed_back": (("alpha", "stamp"), ("stamp", "beta")),
    "mixed_repeat": (("stamp", "alpha", "alpha"), ("beta", "stamp", "stamp")),
    "repeat_annotation": (("stamp", "alpha", "stamp"), ("beta", "stamp", "beta")),
}


def evaluate(join, order):
    cols_left, cols_right = ORDERS[order]
    left = Reading.objects.filter(alpha=11).annotate(stamp=Value(101)).values_list(*cols_left)
    right = Reading.objects.filter(alpha=13).annotate(stamp=Value(201)).values_list(*cols_right)
    values_left = {"alpha": 11, "beta": 29, "stamp": 101}
    values_right = {"alpha": 13, "beta": 41, "stamp": 201}
    expected = [list(values_left[c] for c in cols_left)]
    if join != "single":
        expected.append([values_right[c] for c in cols_right])
    query = left if join == "single" else left.union(right, all=join == "union_all")
    try:
        rows = sorted(list(item) for item in query)
        observed = {"success": True, "rows": rows}
    except (TypeError, ValueError, AssertionError, django.db.Error) as err:
        observed = {"success": False, "rows": None, "error": type(err).__name__}
    return {"input": {"join": join, "order": order}, "observed": observed,
            "expected": {"success": True, "rows": sorted(expected)}}


def main():
    with connection.schema_editor() as editor:
        editor.create_model(Reading)
    Reading.objects.bulk_create([Reading(alpha=11, beta=29), Reading(alpha=13, beta=41)])
    print(json.dumps({"version": django.get_version(), "sqlite": sqlite3.sqlite_version,
                      "rows": [evaluate(join, order) for join, order in
                               product(("single", "union", "union_all"), ORDERS)]}, indent=2))


if __name__ == "__main__":
    main()
