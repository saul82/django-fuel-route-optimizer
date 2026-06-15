from math import atan2, cos, radians, sin, sqrt

EARTH_RADIUS_MILES = 3958.7613


def haversine_miles(a_lat, a_lon, b_lat, b_lon):
    lat1 = radians(a_lat)
    lat2 = radians(b_lat)
    d_lat = radians(b_lat - a_lat)
    d_lon = radians(b_lon - a_lon)
    h = sin(d_lat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(d_lon / 2) ** 2
    return 2 * EARTH_RADIUS_MILES * atan2(sqrt(h), sqrt(1 - h))


def cumulative_miles(coordinates):
    miles = [0.0]
    for previous, current in zip(coordinates, coordinates[1:]):
        lon1, lat1 = previous
        lon2, lat2 = current
        miles.append(miles[-1] + haversine_miles(lat1, lon1, lat2, lon2))
    return miles


def bounding_box(coordinates, padding_degrees=0.25):
    lons = [point[0] for point in coordinates]
    lats = [point[1] for point in coordinates]
    return {
        'min_lat': min(lats) - padding_degrees,
        'max_lat': max(lats) + padding_degrees,
        'min_lon': min(lons) - padding_degrees,
        'max_lon': max(lons) + padding_degrees,
    }


def nearest_route_position(lat, lon, coordinates, route_miles):
    best = None
    for index, (route_lon, route_lat) in enumerate(coordinates):
        distance = haversine_miles(lat, lon, route_lat, route_lon)
        if best is None or distance < best['distance_from_route_miles']:
            best = {
                'distance_from_route_miles': distance,
                'mile_marker': route_miles[index],
            }
    return best
