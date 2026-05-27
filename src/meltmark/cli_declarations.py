"""Material declaration commands: draft, substances, submit, decide."""

from meltmark import declarations, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Group

group = Group("declarations", "material declarations")
group.calling(
    "create",
    "draft a material declaration",
    declarations.create_declaration,
    ("--code", _REQ),
    ("--part", _REQ),
    ("--part-weight-g", {"type": int, "required": True}),
    ("--customer", _EMPTY),
    ("--notes", _EMPTY),
    fields=("code", "part", "part_weight_g"),
    renames={"customer": "customer_code"},
    kwargs=("notes",),
)
group.listing(
    "list",
    "list material declarations",
    "declarations",
    declarations.list_declarations,
    ("--part", _EMPTY),
    ("--status", {"choices": specs.DECLARATION_STATUSES}),
    filters=("part", "status"),
)
group.showing("show", "show a declaration with substances", declarations.get_declaration)
group.calling(
    "substance",
    "declare one substance",
    declarations.add_substance,
    ("--code", _REQ),
    ("--declaration", _REQ),
    ("--name", _REQ),
    ("--category", {"required": True, "choices": specs.SUBSTANCE_CATEGORIES}),
    ("--mass-g", {"type": int, "required": True}),
    ("--cas", _EMPTY),
    fields=("code", "declaration", "name", "category", "mass_g", "cas"),
)
group.calling(
    "submit",
    "submit a declaration",
    declarations.submit_declaration,
    "code",
    "--submitted-on",
    fields=("code", "submitted_on"),
)
group.calling(
    "decide",
    "record the customer decision",
    declarations.decide_declaration,
    "code",
    ("decision", {"choices": ("accepted", "rejected")}),
    ("--reason", _EMPTY),
    "--decided-on",
    fields=("code", "decision", "reason", "decided_on"),
    bad_field="decision",
    bad_values=("rejected",),
)
group.reporting("report", "material declaration report", declarations.declarations_report)

register = group.register
