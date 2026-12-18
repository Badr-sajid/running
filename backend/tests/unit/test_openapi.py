from running.api.main import app


def test_operation_id_is_the_function_name() -> None:
    operation = app.openapi()["paths"]["/health"]["get"]

    assert operation["operationId"] == "get_health"