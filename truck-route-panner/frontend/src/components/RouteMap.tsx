import { useEffect, useMemo } from "react";
import { CircleMarker, MapContainer, Polyline, Popup, TileLayer, useMap } from "react-leaflet";
import type { LatLngBounds, LatLngExpression } from "leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";

import { formatDateTime, stopLabel } from "../lib/format";
import type { Stop, Trip } from "../types/api";

function readCoordinates(geometry: string): [number, number][] | null {
  try {
    const parsed: unknown = JSON.parse(geometry);
    if (
      typeof parsed !== "object" ||
      parsed === null ||
      !("coordinates" in parsed) ||
      !Array.isArray(parsed.coordinates)
    ) {
      return null;
    }

    const coordinates = parsed.coordinates;
    if (
      coordinates.length < 2 ||
      !coordinates.every(
        (point) =>
          Array.isArray(point) &&
          point.length >= 2 &&
          typeof point[0] === "number" &&
          typeof point[1] === "number" &&
          Number.isFinite(point[0]) &&
          Number.isFinite(point[1]) &&
          Math.abs(point[0]) <= 180 &&
          Math.abs(point[1]) <= 90,
      )
    ) {
      return null;
    }

    return coordinates.map((point) => [point[0] as number, point[1] as number]);
  } catch (error) {
    if (error instanceof SyntaxError) return null;
    throw error;
  }
}

function validStopCoordinates(stop: Stop): [number, number] | null {
  if (stop.latitude === null || stop.longitude === null) return null;
  const latitude = Number(stop.latitude);
  const longitude = Number(stop.longitude);
  if (
    !Number.isFinite(latitude) ||
    !Number.isFinite(longitude) ||
    Math.abs(latitude) > 90 ||
    Math.abs(longitude) > 180
  ) {
    return null;
  }
  return [latitude, longitude];
}

function segmentLengthMeters(
  first: [number, number],
  second: [number, number],
): number {
  const radians = Math.PI / 180;
  const latitude1 = first[1] * radians;
  const latitude2 = second[1] * radians;
  const latitudeDelta = (second[1] - first[1]) * radians;
  const longitudeDelta = (second[0] - first[0]) * radians;
  const haversine =
    Math.sin(latitudeDelta / 2) ** 2 +
    Math.cos(latitude1) *
      Math.cos(latitude2) *
      Math.sin(longitudeDelta / 2) ** 2;
  return 6_371_008.8 * 2 * Math.atan2(Math.sqrt(haversine), Math.sqrt(1 - haversine));
}

function interpolateRoute(
  coordinates: [number, number][],
  progress: number,
): [number, number] {
  const lengths = coordinates.slice(1).map((point, index) =>
    segmentLengthMeters(coordinates[index], point),
  );
  const totalLength = lengths.reduce((sum, length) => sum + length, 0);
  if (!totalLength) return coordinates[0];

  const target = Math.max(0, Math.min(1, progress)) * totalLength;
  let distance = 0;
  for (let index = 0; index < lengths.length; index += 1) {
    const length = lengths[index];
    if (distance + length >= target) {
      const fraction = length ? (target - distance) / length : 0;
      const first = coordinates[index];
      const second = coordinates[index + 1];
      return [
        first[0] + (second[0] - first[0]) * fraction,
        first[1] + (second[1] - first[1]) * fraction,
      ];
    }
    distance += length;
  }
  return coordinates[coordinates.length - 1];
}

function closestRoutePoint(
  coordinates: [number, number][],
  target: [number, number],
): [number, number] {
  const latitudeScale = Math.max(
    Math.cos((target[1] * Math.PI) / 180),
    0.01,
  );
  let closestPoint = coordinates[0];
  let closestDistance = Number.POSITIVE_INFINITY;
  for (let index = 0; index < coordinates.length - 1; index += 1) {
    const first = coordinates[index];
    const second = coordinates[index + 1];
    const firstX = (first[0] - target[0]) * latitudeScale;
    const firstY = first[1] - target[1];
    const deltaX = (second[0] - first[0]) * latitudeScale;
    const deltaY = second[1] - first[1];
    const lengthSquared = deltaX * deltaX + deltaY * deltaY;
    const progress = lengthSquared
      ? Math.max(
          0,
          Math.min(1, -(firstX * deltaX + firstY * deltaY) / lengthSquared),
        )
      : 0;
    const point: [number, number] = [
      first[0] + (second[0] - first[0]) * progress,
      first[1] + (second[1] - first[1]) * progress,
    ];
    const distance = segmentLengthMeters(target, point);
    if (distance < closestDistance) {
      closestPoint = point;
      closestDistance = distance;
    }
  }
  return closestPoint;
}

function stopRoutePosition(
  stop: Stop,
  coordinates: [number, number][],
  routeDistanceMiles: number,
): [number, number] | null {
  const milesFromStart = Number(stop.miles_from_start);
  if (
    stop.miles_from_start !== null &&
    Number.isFinite(milesFromStart) &&
    routeDistanceMiles > 0
  ) {
    const point = interpolateRoute(
      coordinates,
      milesFromStart / routeDistanceMiles,
    );
    return [point[1], point[0]];
  }

  const storedPosition = validStopCoordinates(stop);
  if (!storedPosition) return null;
  const point = closestRoutePoint(coordinates, [
    storedPosition[1],
    storedPosition[0],
  ]);
  return [point[1], point[0]];
}

function FitRoute({ bounds }: { bounds: LatLngBounds }) {
  const map = useMap();
  useEffect(() => {
    map.fitBounds(bounds, { padding: [36, 36], maxZoom: 9 });
  }, [bounds, map]);
  return null;
}

const stopColors: Record<Stop["stop_type"], string> = {
  fuel: "#e5a536",
  break: "#4b8bef",
  overnight: "#8d74df",
  pickup: "#37a87c",
  dropoff: "#e56b6f",
};

export function RouteMap({
  trip,
  height = 360,
}: {
  trip: Trip;
  height?: number;
}) {
  const coordinates = useMemo(
    () => (trip.route?.geometry ? readCoordinates(trip.route.geometry) : null),
    [trip.route?.geometry],
  );
  const points = useMemo<LatLngExpression[]>(
    () => (coordinates ?? []).map(([longitude, latitude]) => [latitude, longitude]),
    [coordinates],
  );
  const bounds = useMemo(
    () => (points.length > 1 ? L.latLngBounds(points) : null),
    [points],
  );

  if (!coordinates || !bounds) {
    return (
      <div className="map-empty" style={{ height }} role="status">
        <div className="map-empty-pattern" aria-hidden="true" />
        <span className="map-empty-pin">↗</span>
        <strong>Route map appears after calculation</strong>
        <span>Calculate this trip to view its route and planned stops.</span>
      </div>
    );
  }

  return (
    <div className="route-map" style={{ height }}>
      <MapContainer
        bounds={bounds}
        boundsOptions={{ padding: [36, 36] }}
        scrollWheelZoom={false}
        className="leaflet-map"
      >
        <FitRoute bounds={bounds} />
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Polyline
          positions={points}
          pathOptions={{ color: "#2563eb", weight: 5, opacity: 0.88 }}
        />
        {trip.stops.map((stop) => {
          const position = stopRoutePosition(
            stop,
            coordinates,
            Number(trip.route?.distance_miles),
          );
          if (!position) return null;
          return (
            <CircleMarker
              key={stop.id}
              center={position}
              radius={stop.stop_type === "pickup" || stop.stop_type === "dropoff" ? 8 : 6}
              pathOptions={{
                color: "#ffffff",
                weight: 2,
                fillColor: stopColors[stop.stop_type],
                fillOpacity: 1,
              }}
            >
              <Popup className="route-stop-popup">
                <div className="route-stop-popup-content">
                  <strong>{stop.name || stopLabel(stop.stop_type)}</strong>
                  <p>
                    {stop.address ||
                      "No address saved. Recalculate the route to retry lookup."}
                  </p>
                  <div className="route-stop-popup-meta">
                    <span>
                      {formatDateTime(
                        stop.arrival_at,
                        trip.route?.schedule_timezone,
                      )}
                    </span>
                    {stop.duration_minutes > 0 && (
                      <span>{stop.duration_minutes} min</span>
                    )}
                  </div>
                  <small>
                    Stop {stop.sequence} of {trip.stops.length}
                  </small>
                </div>
              </Popup>
            </CircleMarker>
          );
        })}
      </MapContainer>
      <div className="map-legend" aria-label="Route stop legend">
        <span><i className="legend-dot legend-pickup" />Pickup</span>
        <span><i className="legend-dot legend-fuel" />Fuel</span>
        <span><i className="legend-dot legend-rest" />Rest</span>
        <span><i className="legend-dot legend-dropoff" />Delivery</span>
      </div>
    </div>
  );
}
