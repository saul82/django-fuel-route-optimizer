from dataclasses import dataclass

from django.conf import settings
from django.db.models import Avg

from fuelroutes.models import FuelStation

from .clients import ExternalServiceError, NominatimClient, OsrmClient
from .geo import bounding_box, cumulative_miles, nearest_route_position
from .optimizer import FuelNode, cheapest_fuel_plan


class RoutePlanningError(Exception):
    pass


@dataclass(frozen=True)
class CandidateStation:
    id: int
    mile_marker: float
    price: float
    distance_from_route_miles: float
    station: FuelStation


def plan_route(start_query, finish_query):
    geocoder = NominatimClient()
    router = OsrmClient()

    try:
        start = geocoder.geocode(start_query)
        finish = geocoder.geocode(finish_query)
        route = router.route(start, finish)
    except ExternalServiceError as exc:
        raise RoutePlanningError(str(exc)) from exc

    coordinates = route['geometry']['coordinates']
    if len(coordinates) < 2:
        raise RoutePlanningError('Routing service returned an empty route geometry.')

    route_miles = cumulative_miles(coordinates)
    distance_miles = route['distance_meters'] / 1609.344
    candidates = _stations_near_route(coordinates, route_miles)
    if distance_miles > settings.FUEL_ROUTE_MAX_RANGE_MILES and not candidates:
        raise RoutePlanningError(
            'No geocoded fuel stations were found near this route. Run '
            '`python manage.py import_fuel_prices fuel-prices-for-be-assessment.csv --geocode` '
            'before planning long routes.'
        )

    fuel_plan = cheapest_fuel_plan(
        [
            FuelNode(
                id=candidate.id,
                mile_marker=candidate.mile_marker,
                price=candidate.price,
                payload=candidate,
            )
            for candidate in candidates
        ],
        route_distance_miles=distance_miles,
        max_range_miles=settings.FUEL_ROUTE_MAX_RANGE_MILES,
        mpg=settings.FUEL_ROUTE_MILES_PER_GALLON,
        fallback_origin_price=_average_station_price(),
    )
    if fuel_plan is None:
        raise RoutePlanningError(
            'The route has a gap longer than the vehicle range without a known fuel station.'
        )

    return _serialize_result(
        start=start,
        finish=finish,
        route=route,
        distance_miles=distance_miles,
        fuel_plan=fuel_plan,
        candidate_count=len(candidates),
    )


def _stations_near_route(coordinates, route_miles):
    bbox = bounding_box(coordinates)
    stations = FuelStation.objects.filter(
        latitude__isnull=False,
        longitude__isnull=False,
        latitude__gte=bbox['min_lat'],
        latitude__lte=bbox['max_lat'],
        longitude__gte=bbox['min_lon'],
        longitude__lte=bbox['max_lon'],
    ).only(
        'id',
        'name',
        'address',
        'city',
        'state',
        'retail_price',
        'latitude',
        'longitude',
    )

    candidates = []
    for station in stations.iterator(chunk_size=1000):
        position = nearest_route_position(
            station.latitude,
            station.longitude,
            coordinates,
            route_miles,
        )
        if position['distance_from_route_miles'] <= settings.FUEL_ROUTE_CORRIDOR_MILES:
            candidates.append(
                CandidateStation(
                    id=station.id,
                    mile_marker=position['mile_marker'],
                    price=float(station.retail_price),
                    distance_from_route_miles=position['distance_from_route_miles'],
                    station=station,
                )
            )

    return _dedupe_by_progress(candidates)


def _dedupe_by_progress(candidates):
    best_by_station = {}
    for candidate in candidates:
        existing = best_by_station.get(candidate.id)
        if existing is None or candidate.distance_from_route_miles < existing.distance_from_route_miles:
            best_by_station[candidate.id] = candidate
    return sorted(best_by_station.values(), key=lambda item: (item.mile_marker, item.price))


def _average_station_price():
    average = FuelStation.objects.aggregate(price=Avg('retail_price'))['price']
    return float(average or 0)


def _serialize_result(start, finish, route, distance_miles, fuel_plan, candidate_count):
    stops = []
    for stop in fuel_plan['stops']:
        candidate = stop['node'].payload
        station = candidate.station
        stops.append({
            'station_id': station.id,
            'name': station.name,
            'address': station.address,
            'city': station.city,
            'state': station.state,
            'retail_price': round(candidate.price, 4),
            'latitude': station.latitude,
            'longitude': station.longitude,
            'mile_marker': round(candidate.mile_marker, 2),
            'distance_from_route_miles': round(candidate.distance_from_route_miles, 2),
            'gallons_to_next_stop': round(stop['gallons_to_next_stop'], 2),
            'cost_to_next_stop': round(stop['cost_to_next_stop'], 2),
        })

    return {
        'start': start,
        'finish': finish,
        'route': {
            'type': 'Feature',
            'geometry': route['geometry'],
            'properties': {
                'distance_miles': round(distance_miles, 2),
                'duration_minutes': round(route['duration_seconds'] / 60, 1),
            },
        },
        'distance_miles': round(distance_miles, 2),
        'fuel': {
            'max_range_miles': settings.FUEL_ROUTE_MAX_RANGE_MILES,
            'miles_per_gallon': settings.FUEL_ROUTE_MILES_PER_GALLON,
            'estimated_gallons': round(fuel_plan['total_gallons'], 2),
            'estimated_total_cost': round(fuel_plan['total_cost'], 2),
            'origin_price_assumption': round(fuel_plan['origin_price'], 4),
        },
        'fuel_stops': stops,
        'station_search': {
            'candidate_station_count': candidate_count,
            'corridor_miles': settings.FUEL_ROUTE_CORRIDOR_MILES,
        },
    }
