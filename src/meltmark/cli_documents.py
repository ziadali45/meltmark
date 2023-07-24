"""Document control commands: controlled documents, approvals,
links to steps and parts, usage audit and the review report."""

from __future__ import annotations

import argparse
from typing import Any

from meltmark import documents, specs
from meltmark.cli_common import EMPTY_DEFAULT as _EMPTY
from meltmark.cli_common import REQUIRED as _REQ
from meltmark.cli_common import Action, Handler, add_command, group_subparsers, ok
from meltmark.config import Config
from meltmark.store import Store

_GROUP = "document"


def register(sub: argparse._SubParsersAction[argparse.ArgumentParser]) -> dict[str, Handler]:
    doc = group_subparsers(sub, _GROUP, "document control", "document_command")
    add_command(doc, "add", "draft a controlled document revision", ("--code", _REQ),
                ("--number", _REQ), ("--revision", _REQ), ("--title", _REQ),
                ("--kind", {"required": True, "choices": specs.DOCUMENT_KINDS}),
                ("--owner", _EMPTY), "--review-due-on")  # fmt: skip
    add_command(doc, "list", "list controlled documents",
                ("--kind", {"choices": specs.DOCUMENT_KINDS}),
                ("--status", {"choices": specs.DOCUMENT_STATUSES}))  # fmt: skip
    add_command(doc, "show", "show a document with approvals and links", "code")
    add_command(doc, "current", "current approved revision of a number", "number")
    add_command(doc, "approve", "approve or reject a draft revision", "code",
                ("--approver", _REQ), ("--approval-code", _REQ),
                ("--decision", {"default": "approved", "choices": specs.APPROVAL_DECISIONS}),
                "--decided-on", ("--notes", _EMPTY), "--review-due-on")  # fmt: skip
    add_command(doc, "withdraw", "withdraw a document revision", "code")
    add_command(doc, "link", "link a document to a step, part or operation",
                ("--code", _REQ), ("--document", _REQ),
                ("--link-kind", {"required": True, "choices": specs.DOCUMENT_LINK_KINDS}),
                ("--link-ref", _REQ))  # fmt: skip
    add_command(doc, "for", "documents linked to a step, part or operation",
                ("link_kind", {"choices": specs.DOCUMENT_LINK_KINDS}), "link_ref",
                ("--all", {"action": "store_true"}))  # fmt: skip
    add_command(doc, "use", "record usage of the current revision", ("--code", _REQ),
                ("--document", _REQ), ("--used-by", _REQ),
                ("--context", _EMPTY), "--used-on")  # fmt: skip
    add_command(doc, "report", "document review and usage report", "--as-of")
    return {_GROUP: _dispatch}


def _dispatch(store: Store, config: Config, args: argparse.Namespace) -> tuple[Any, int]:
    return _ACTIONS[args.document_command](store, config, args)


_ACTIONS: dict[str, Action] = {
    "add": lambda s, c, a: ok(
        documents.create_document(
            s,
            c.actor,
            a.code,
            a.number,
            a.revision,
            a.title,
            a.kind,
            owner=a.owner,
            review_due_on=a.review_due_on,
        )
    ),
    "list": lambda s, c, a: ok({"documents": documents.list_documents(s, a.kind, a.status)}),
    "show": lambda s, c, a: ok(documents.get_document(s, a.code)),
    "current": lambda s, c, a: ok(
        {"document_number": a.number, "current": documents.current_document(s, a.number)}
    ),
    "approve": lambda s, c, a: ok(
        documents.approve_document(
            s,
            c.actor,
            a.code,
            a.approver,
            a.approval_code,
            decision=a.decision,
            decided_on=a.decided_on,
            notes=a.notes,
            review_due_on=a.review_due_on,
        )
    ),
    "withdraw": lambda s, c, a: ok(documents.withdraw_document(s, c.actor, a.code)),
    "link": lambda s, c, a: ok(
        documents.link_document(s, c.actor, a.code, a.document, a.link_kind, a.link_ref)
    ),
    "for": lambda s, c, a: ok(
        {"documents": documents.documents_for(s, a.link_kind, a.link_ref, not a.all)}
    ),
    "use": lambda s, c, a: ok(
        documents.record_usage(
            s, c.actor, a.code, a.document, a.used_by, context=a.context, used_on=a.used_on
        )
    ),
    "report": lambda s, c, a: ok(documents.document_report(s, a.as_of)),
}
