"""BUG-062 : un ValueError levé par un service ou une route de pack doit remonter en 400,
pas en 500 (`main.py::handle_value_error`, exception_handler global)."""

import json

from main import handle_value_error


def test_a_bare_value_error_becomes_a_400_with_its_message() -> None:
    response = handle_value_error(None, ValueError("Portée « widget » : aucun widget courant"))

    assert response.status_code == 400
    assert json.loads(response.body) == {"detail": "Portée « widget » : aucun widget courant"}
