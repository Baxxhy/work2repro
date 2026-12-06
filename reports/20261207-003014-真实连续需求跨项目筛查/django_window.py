"""Check full-partition sums with frame exclusion and historical ordering forms."""

from itertools import product
import json
import sqlite3

import django
from django.conf import settings


settings.configure(INSTALLED_APPS=[], DATABASES={"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}})
django.setup()

from django.db import connection, models  # noqa: E402
from django.db.models import Sum, Window  # noqa: E402
from django.db.models import expressions  # noqa: E402


class Sale(models.Model):
    group = models.CharField(max_length=1)
    amount = models.IntegerField()

    class Meta:
        app_label = "acceptance_fixture"


DATA = [("a", 2), ("b", 3), ("a", 4), ("a", 7), ("b", 5)]
ORDERING = {"omitted": None, "empty_list": [], "empty_tuple": (), "amount": ["amount"]}


def evaluate(ordering, exclude_current):
    if exclude_current and not getattr(expressions, "WindowFrameExclusion", None):
        return {"accepts": False, "outcome": "unsupported_exclusion", "values": None}
    exclusion = {"exclusion": expressions.WindowFrameExclusion.CURRENT_ROW} if exclude_current else {}
    try:
        expression = Window(Sum("amount"), partition_by="group", order_by=ORDERING[ordering],
                            frame=expressions.RowRange(start=None, end=None, **exclusion))
        values = list(Sale.objects.annotate(total=expression).order_by("pk").values_list("total", flat=True))
    except (ValueError, TypeError) as exc:
        return {"accepts": False, "outcome": type(exc).__name__, "values": None,
                "diagnostic": str(exc)}
    expected = [sum(value for tag, value in DATA if tag == group) - (amount if exclude_current else 0)
                for group, amount in DATA]
    return {"accepts": True, "outcome": "accepted", "values": values, "agrees": values == expected}


def main():
    with connection.schema_editor() as editor:
        editor.create_model(Sale)
    Sale.objects.bulk_create(Sale(group=group, amount=amount) for group, amount in DATA)
    rows = [{"ordering": order, "exclude_current": exclusion, **evaluate(order, exclusion)}
            for order, exclusion in product(ORDERING, (False, True))]
    print(json.dumps({"django": django.get_version(), "sqlite": sqlite3.sqlite_version, "rows": rows}, indent=2))


if __name__ == "__main__":
    main()
