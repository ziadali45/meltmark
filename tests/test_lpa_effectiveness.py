"""LPA effectiveness: corrections that stick vs repeat failures,
layer detection rates and silent layers."""

from meltmark import lpa, lpa_effectiveness
from meltmark.store import Store
from seed import ACTOR


def _check(store: Store, code: str, layer: str, on: str, items: list[tuple[str, str]]) -> None:
    lpa.record_check(store, ACTOR, code, layer, "melting", "sam", checked_on=on)
    for index, (question, result) in enumerate(items, start=1):
        lpa.record_item(
            store,
            ACTOR,
            f"{code}-I{index}",
            code,
            question,
            result,
            correction="fixed on floor" if result == "nonconforming" else "",
        )


def test_correction_effectiveness(store: Store) -> None:
    _check(
        store,
        "LPA-1",
        "operator",
        "2027-01-05",
        [("PPE worn?", "nonconforming"), ("Charge weighed?", "nonconforming")],
    )
    _check(
        store,
        "LPA-2",
        "supervisor",
        "2027-01-12",
        [("PPE worn?", "conforming"), ("Charge weighed?", "nonconforming")],
    )
    _check(
        store,
        "LPA-3",
        "manager",
        "2027-01-19",
        [("Charge weighed?", "conforming"), ("PPE worn?", "conforming")],
    )
    report = lpa_effectiveness.correction_effectiveness(store)
    assert report["questions_with_failures"] == 2
    assert report["effective_corrections"] == 2
    assert report["repeat_failures"] == 1
    assert report["currently_failing"] == 0
    assert report["effectiveness_bp"] == 2 * 10_000 // 3
    charge = next(q for q in report["questions"] if q["question"] == "Charge weighed?")
    assert charge["failures"] == 2
    assert charge["repeat_failures"] == 1


def test_currently_failing(store: Store) -> None:
    _check(store, "LPA-1", "operator", "2027-01-05", [("PPE worn?", "nonconforming")])
    report = lpa_effectiveness.correction_effectiveness(store)
    assert report["currently_failing"] == 1
    assert report["effectiveness_bp"] is None


def test_layer_detection(store: Store) -> None:
    _check(
        store,
        "LPA-1",
        "operator",
        "2027-01-05",
        [("PPE worn?", "nonconforming"), ("Charge weighed?", "conforming")],
    )
    _check(store, "LPA-2", "executive", "2027-01-12", [("PPE worn?", "conforming")])
    report = lpa_effectiveness.layer_detection(store, as_of="2027-01-31")
    layers = {row["layer"]: row for row in report["layers"]}
    assert layers["operator"]["finding_rate_bp"] == 5000
    assert layers["executive"]["findings"] == 0
    assert report["silent_layers"] == ["executive"]
    assert report["areas"][0]["area"] == "melting"
    assert report["areas"][0]["findings"] == 1
