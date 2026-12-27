"""Smart estimated delivery time calculations."""

import math

AVERAGE_SPEED_KMH = 20
ROAD_DISTANCE_FACTOR = 1.3
EARTH_RADIUS_KM = 6371.0


def estimate_travel_minutes(
    rider_lat: float | None,
    rider_lng: float | None,
    delivery_lat: float,
    delivery_lng: float,
) -> int | None:

    if rider_lat is None or rider_lng is None:
        return None

    lat1 = math.radians(rider_lat)
    lat2 = math.radians(delivery_lat)
    delta_lat = math.radians(delivery_lat - rider_lat)
    delta_lng = math.radians(delivery_lng - rider_lng)

    a = (
        math.sin(delta_lat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(delta_lng / 2) ** 2
    )

    a = min(1.0, max(0.0, a))

    distance = 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))

    if distance == 0:
        return 0

    road_distance = distance * ROAD_DISTANCE_FACTOR
    minutes = (road_distance / AVERAGE_SPEED_KMH) * 60

    return max(1, math.ceil(minutes))


def estimate_eta_minutes(
    rider_lat: float | None,
    rider_lng: float | None,
    delivery_lat: float,
    delivery_lng: float,
    prep_minutes: int = 0,
) -> int | None:

    if prep_minutes < 0:
        raise ValueError("Preparation time cannot be negative")

    travel_minutes = estimate_travel_minutes(
        rider_lat,
        rider_lng,
        delivery_lat,
        delivery_lng,
    )

    if travel_minutes is None:
        return None

    return prep_minutes + travel_minutes