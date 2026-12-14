"""Conversion between Odoo records and JSON-friendly dictionaries."""

from odoo import Command, fields

RELATIONAL_TYPES = ("many2one", "one2many", "many2many")


class PayloadError(ValueError):
    """Raised when a request body cannot be converted to ORM values."""

    def __init__(self, message, details=None):
        super().__init__(message)
        self.details = details or {}


def serialize_record(record, field_names):
    """Return a dict of ``field_names`` for ``record``.

    * many2one   -> {"id": 1, "name": "..."} or null
    * x2many     -> [{"id": 1, "name": "..."}, ...]
    * date(time) -> ISO 8601 string or null
    * False      -> null (except for boolean fields)
    """
    result = {}
    for name in field_names:
        field = record._fields[name]
        value = record[name]
        if field.type == "many2one":
            result[name] = {"id": value.id, "name": value.display_name} if value else None
        elif field.type in ("one2many", "many2many"):
            result[name] = [{"id": rec.id, "name": rec.display_name} for rec in value]
        elif field.type == "datetime":
            result[name] = value.isoformat() + "Z" if value else None
        elif field.type == "date":
            result[name] = value.isoformat() if value else None
        elif field.type == "boolean":
            result[name] = bool(value)
        elif field.type in ("html", "text", "char", "selection") and value is False:
            result[name] = None
        else:
            result[name] = value
    return result


def deserialize_values(model, body, writable):
    """Convert a JSON body into ORM ``vals`` for ``model``.

    Relational fields accept ids: ``"project_id": 3`` or ``"user_ids": [2, 7]``
    (the list replaces the current value).
    """
    if not isinstance(body, dict) or not body:
        raise PayloadError("The request body must be a non-empty JSON object.")

    unknown = sorted(set(body) - set(writable))
    if unknown:
        raise PayloadError(
            "Some fields cannot be written.",
            {"invalid_fields": unknown, "writable_fields": sorted(writable)},
        )

    vals = {}
    for name, value in body.items():
        field = model._fields[name]
        if field.type == "many2one":
            if value is not None and not isinstance(value, int):
                raise PayloadError(f"'{name}' must be an integer id or null.")
            vals[name] = value or False
        elif field.type in ("one2many", "many2many"):
            if not isinstance(value, list) or not all(isinstance(v, int) for v in value):
                raise PayloadError(f"'{name}' must be a list of integer ids.")
            vals[name] = [Command.set(value)]
        elif field.type == "date":
            vals[name] = fields.Date.to_date(value) if value else False
        elif field.type == "datetime":
            vals[name] = fields.Datetime.to_datetime(value.rstrip("Z").replace("T", " ")) if value else False
        else:
            vals[name] = value if value is not None else False
    return vals
