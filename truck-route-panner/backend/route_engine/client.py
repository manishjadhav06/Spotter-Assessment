import json
import math
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urljoin
from urllib.request import Request, urlopen

from django.conf import settings


class RouteProviderConfigurationError(RuntimeError):
    pass


class RouteProviderError(RuntimeError):
    pass


class RoutePlanningError(ValueError):
    pass


class RouteProviderClient:
    def __init__(
        self,
        api_key=None,
        geocoding_base_url=None,
        routing_provider=None,
        osrm_base_url=None,
        timeout=None,
    ):
        self.api_key = (
            api_key.strip()
            if api_key is not None
            else (settings.OPENROUTESERVICE_API_KEY or "").strip()
        )
        self.geocoding_base_url = (
            geocoding_base_url
            if geocoding_base_url is not None
            else settings.OPENROUTESERVICE_GEOCODING_BASE_URL
        ).rstrip("/")
        self.routing_provider = (
            routing_provider
            if routing_provider is not None
            else settings.ROUTING_PROVIDER
        ).strip().lower()
        self.osrm_base_url = (
            osrm_base_url
            if osrm_base_url is not None
            else settings.OSRM_BASE_URL
        ).rstrip("/")
        self.timeout = (
            timeout
            if timeout is not None
            else settings.OPENROUTESERVICE_TIMEOUT
        )
        if not self.api_key:
            raise RouteProviderConfigurationError(
                "OpenRouteService API credentials are not configured."
            )
        if self.routing_provider not in ("openrouteservice", "osrm"):
            raise RouteProviderConfigurationError(
                "ROUTING_PROVIDER must be 'openrouteservice' or 'osrm'."
            )
        if self.timeout <= 0:
            raise RouteProviderConfigurationError(
                "OpenRouteService timeout must be greater than zero."
            )

    def _request(
        self,
        method,
        path,
        *,
        params=None,
        payload=None,
        base_url=None,
        accept="application/json",
        operation="routing",
        provider_name="OpenRouteService",
        include_api_key=True,
        error_path=None,
    ):
        api_base_url = base_url or settings.OPENROUTESERVICE_BASE_URL
        url = urljoin(f"{api_base_url}/", path.lstrip("/"))
        if params:
            url = f"{url}?{urlencode(params)}"
        body = None
        headers = {"Accept": accept}
        if include_api_key:
            headers["Authorization"] = self.api_key
        if payload is not None:
            body = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = Request(url, data=body, headers=headers, method=method)

        try:
            with urlopen(request, timeout=self.timeout) as response:
                response_body = response.read()
        except HTTPError as error:
            raise RouteProviderError(
                f"{provider_name} {operation} endpoint "
                f"{error_path or path} rejected the request "
                f"(HTTP {error.code})."
            ) from error
        except (URLError, TimeoutError, OSError) as error:
            raise RouteProviderError(
                f"{provider_name} {operation} service could not be reached."
            ) from error

        try:
            response_data = json.loads(response_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as error:
            raise RouteProviderError(
                "OpenRouteService returned an invalid response."
            ) from error
        if not isinstance(response_data, dict):
            raise RouteProviderError(
                "OpenRouteService returned an invalid response."
            )
        return response_data

    def geocode(self, location):
        response = self._request(
            "GET",
            "/search",
            params={"text": location, "size": 1},
            base_url=self.geocoding_base_url,
            operation="geocoding",
        )
        features = response.get("features")
        if not features:
            raise RoutePlanningError(
                f"Could not find a map location for {location!r}."
            )
        if not isinstance(features, list) or not isinstance(features[0], dict):
            raise RouteProviderError(
                "OpenRouteService returned invalid geocoding results."
            )
        geometry = features[0].get("geometry", {})
        coordinates = geometry.get("coordinates")
        if not isinstance(coordinates, list) or len(coordinates) < 2:
            raise RouteProviderError(
                "OpenRouteService returned invalid geocoding coordinates."
            )
        try:
            longitude = float(coordinates[0])
            latitude = float(coordinates[1])
        except (TypeError, ValueError) as error:
            raise RouteProviderError(
                "OpenRouteService returned invalid geocoding coordinates."
            ) from error
        if not (-180 <= longitude <= 180 and -90 <= latitude <= 90):
            raise RouteProviderError(
                "OpenRouteService returned out-of-range coordinates."
            )
        return {
            "longitude": longitude,
            "latitude": latitude,
            "coordinates": [longitude, latitude],
        }

    def reverse_geocode(self, longitude, latitude):
        response = self._request(
            "GET",
            "/reverse",
            params={
                "point.lat": latitude,
                "point.lon": longitude,
                "size": 1,
            },
            base_url=self.geocoding_base_url,
            operation="geocoding",
        )
        features = response.get("features")
        if not isinstance(features, list):
            raise RouteProviderError(
                "OpenRouteService returned invalid reverse-geocoding results."
            )
        if not features:
            return ""
        feature = features[0]
        if not isinstance(feature, dict):
            raise RouteProviderError(
                "OpenRouteService returned invalid reverse-geocoding results."
            )
        properties = feature.get("properties")
        if not isinstance(properties, dict):
            raise RouteProviderError(
                "OpenRouteService returned invalid reverse-geocoding results."
            )
        label = properties.get("label")
        if isinstance(label, str) and label.strip():
            return label.strip()[:255]

        address_parts = []
        for field in ("street", "locality", "county", "region", "country"):
            part = properties.get(field)
            if isinstance(part, str) and part.strip() and part not in address_parts:
                address_parts.append(part.strip())
        return ", ".join(address_parts)[:255]

    def search_locations(self, query, *, limit=5):
        response = self._request(
            "GET",
            "/search",
            params={"text": query, "size": limit},
            base_url=self.geocoding_base_url,
            operation="geocoding",
        )
        features = response.get("features")
        if not isinstance(features, list):
            raise RouteProviderError(
                "OpenRouteService returned invalid geocoding results."
            )

        suggestions = []
        for feature in features:
            if not isinstance(feature, dict):
                raise RouteProviderError(
                    "OpenRouteService returned invalid geocoding results."
                )
            properties = feature.get("properties")
            label = properties.get("label") if isinstance(properties, dict) else None
            if not isinstance(label, str) or not label.strip():
                raise RouteProviderError(
                    "OpenRouteService returned invalid geocoding results."
                )
            normalized_label = label.strip()
            if normalized_label not in suggestions:
                suggestions.append(normalized_label)
        return suggestions[:limit]

    def directions(self, coordinates):
        if self.routing_provider == "osrm":
            if not settings.DEBUG:
                raise RouteProviderConfigurationError(
                    "The public OSRM router is available only in development."
                )
            return self._osrm_directions(coordinates)

        return self._request(
            "POST",
            "/v2/directions/driving-hgv/geojson",
            payload={
                "coordinates": coordinates,
                "instructions": False,
                "units": "m",
            },
            base_url=settings.OPENROUTESERVICE_BASE_URL,
            accept="application/geo+json",
            operation="routing",
        )

    def _osrm_directions(self, coordinates):
        if not isinstance(coordinates, (list, tuple)) or len(coordinates) < 2:
            raise RoutePlanningError(
                "At least two locations are required to calculate a route."
            )

        route_coordinates = []
        segments = []
        total_distance = 0.0
        total_duration = 0.0
        for leg_index, (start, end) in enumerate(
            zip(coordinates, coordinates[1:]),
            start=1,
        ):
            try:
                start_longitude, start_latitude = start
                end_longitude, end_latitude = end
                leg_coordinates = (
                    float(start_longitude),
                    float(start_latitude),
                    float(end_longitude),
                    float(end_latitude),
                )
            except (TypeError, ValueError) as error:
                raise RoutePlanningError(
                    "OSRM route coordinates are invalid."
                ) from error
            if any(not math.isfinite(value) for value in leg_coordinates):
                raise RoutePlanningError("OSRM route coordinates are invalid.")

            start_longitude, start_latitude, end_longitude, end_latitude = (
                leg_coordinates
            )
            path = (
                "/route/v1/driving/"
                f"{start_longitude},{start_latitude};"
                f"{end_longitude},{end_latitude}"
            )
            response = self._request(
                "GET",
                path,
                params={
                    "overview": "full",
                    "geometries": "geojson",
                },
                base_url=self.osrm_base_url,
                operation="routing",
                provider_name="OSRM",
                include_api_key=False,
                error_path="/route/v1/driving",
            )
            if response.get("code") != "Ok":
                code = response.get("code")
                if code == "NoRoute":
                    raise RoutePlanningError(
                        f"OSRM could not find a drivable route for leg "
                        f"{leg_index}."
                    )
                raise RouteProviderError(
                    f"OSRM could not calculate leg {leg_index} "
                    f"(provider code: {code or 'unknown'})."
                )

            routes = response.get("routes")
            route = routes[0] if isinstance(routes, list) and routes else None
            geometry = route.get("geometry") if isinstance(route, dict) else None
            leg_geometry = (
                geometry.get("coordinates")
                if isinstance(geometry, dict)
                else None
            )
            if not isinstance(leg_geometry, list) or len(leg_geometry) < 2:
                raise RouteProviderError(
                    f"OSRM returned invalid geometry for leg {leg_index}."
                )

            try:
                distance = float(route["distance"])
                duration = float(route["duration"])
            except (KeyError, TypeError, ValueError) as error:
                raise RouteProviderError(
                    f"OSRM returned invalid totals for leg {leg_index}."
                ) from error
            if (
                not math.isfinite(distance)
                or not math.isfinite(duration)
                or distance < 0
                or duration < 0
            ):
                raise RouteProviderError(
                    f"OSRM returned invalid totals for leg {leg_index}."
                )

            if route_coordinates and route_coordinates[-1] == leg_geometry[0]:
                route_coordinates.extend(leg_geometry[1:])
            else:
                route_coordinates.extend(leg_geometry)
            total_distance += distance
            total_duration += duration
            segments.append(
                {
                    "distance": distance,
                    "duration": duration,
                }
            )

        return {
            "features": [
                {
                    "type": "Feature",
                    "geometry": {
                        "type": "LineString",
                        "coordinates": route_coordinates,
                    },
                    "properties": {
                        "summary": {
                            "distance": total_distance,
                            "duration": total_duration,
                        },
                        "segments": segments,
                    },
                }
            ]
        }
