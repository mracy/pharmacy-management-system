from drf_spectacular.generators import SchemaGenerator

from apps.common.openapi_examples import OPENAPI_EXAMPLES


def test_documented_operations_include_request_and_response_examples():
    schema = SchemaGenerator().get_schema(request=None, public=True)

    for path, methods in OPENAPI_EXAMPLES.items():
        for method, example in methods.items():
            operation = schema["paths"][path][method]

            if "request" in example:
                request_media = operation["requestBody"]["content"]["application/json"]
                assert request_media["examples"]["Example"]["value"] == example["request"]

            if "response" in example:
                response = operation["responses"][example["response_status"]]
                response_media = response["content"]["application/json"]
                assert response_media["examples"]["Example"]["value"] == example["response"]
                assert "success" in response_media["schema"]["properties"]

            if "parameters" in example:
                documented = {
                    (parameter["in"], parameter["name"]): parameter
                    for parameter in operation["parameters"]
                }
                for parameter in example["parameters"]:
                    actual = documented[(parameter["in"], parameter["name"])]
                    assert actual["example"] == parameter["example"]
