from rest_framework.renderers import JSONRenderer


class EnvelopeJSONRenderer(JSONRenderer):
    def render(self, data, accepted_media_type=None, renderer_context=None):
        response = (renderer_context or {}).get("response")
        if response is not None and response.status_code == 204:
            return super().render(data, accepted_media_type, renderer_context)
        if not isinstance(data, dict) or "success" not in data:
            data = {"success": True, "message": "Request successful.", "data": data}
        return super().render(data, accepted_media_type, renderer_context)
