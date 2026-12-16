from django.test import TestCase
from django.urls import reverse


class HealthCheckTests(TestCase):
    def test_health_endpoint_returns_service_status(self):
        response = self.client.get(reverse("health"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"status": "ok", "service": "routewise-api"},
        )

    def test_api_health_endpoint_is_available(self):
        response = self.client.get(reverse("api-health"))

        self.assertEqual(response.status_code, 200)
