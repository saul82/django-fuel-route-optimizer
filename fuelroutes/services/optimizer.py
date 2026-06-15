from dataclasses import dataclass


@dataclass(frozen=True)
class FuelNode:
    id: int | str
    mile_marker: float
    price: float
    payload: object = None


def cheapest_fuel_plan(stations, route_distance_miles, max_range_miles, mpg, fallback_origin_price=0.0):
    if route_distance_miles <= 0:
        return {'stops': [], 'total_cost': 0.0, 'total_gallons': 0.0}

    usable_stations = sorted(
        [station for station in stations if 0 < station.mile_marker < route_distance_miles],
        key=lambda station: station.mile_marker,
    )
    origin_price = _origin_price(usable_stations, fallback_origin_price)
    nodes = [
        FuelNode('origin', 0.0, origin_price),
        *usable_stations,
        FuelNode('destination', route_distance_miles, 0.0),
    ]

    best_cost = [float('inf')] * len(nodes)
    previous = [None] * len(nodes)
    best_cost[0] = 0.0

    for target_index in range(1, len(nodes)):
        target = nodes[target_index]
        for source_index in range(target_index - 1, -1, -1):
            source = nodes[source_index]
            distance = target.mile_marker - source.mile_marker
            if distance > max_range_miles:
                break
            if distance <= 0:
                continue
            cost = best_cost[source_index] + (distance / mpg) * source.price
            if cost < best_cost[target_index]:
                best_cost[target_index] = cost
                previous[target_index] = source_index

    if best_cost[-1] == float('inf'):
        return None

    path_indexes = []
    index = len(nodes) - 1
    while index is not None:
        path_indexes.append(index)
        index = previous[index]
    path_indexes.reverse()

    stops = []
    for source_index, target_index in zip(path_indexes, path_indexes[1:]):
        source = nodes[source_index]
        target = nodes[target_index]
        gallons = (target.mile_marker - source.mile_marker) / mpg
        cost = gallons * source.price
        if source.id != 'origin':
            stops.append({
                'node': source,
                'gallons_to_next_stop': gallons,
                'cost_to_next_stop': cost,
            })

    return {
        'stops': stops,
        'total_cost': best_cost[-1],
        'total_gallons': route_distance_miles / mpg,
        'origin_price': origin_price,
    }


def _origin_price(stations, fallback_origin_price):
    nearby = [station.price for station in stations if station.mile_marker <= 25]
    if nearby:
        return min(nearby)
    reachable = [station.price for station in stations if station.mile_marker <= 500]
    if reachable:
        return sum(reachable) / len(reachable)
    return fallback_origin_price
