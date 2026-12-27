from support.fake_athletes import fake_services

from running.api.app import create_app


def test_operation_id_is_the_function_name() -> None:
    operation = create_app(fake_services()).openapi()["paths"]["/health"]["get"]

    assert operation["operationId"] == "get_health"
