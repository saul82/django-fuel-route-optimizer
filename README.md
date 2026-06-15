# Fuel Route Planner API

Django REST API for the backend assessment. It accepts a USA start and finish location, returns a route map, estimates total fuel cost at 10 MPG, and selects cost-effective fuel stops for a vehicle with a 500-mile range.

## Approach

- Django 6.0.6 with Django REST Framework.
- Nominatim geocodes the start and finish locations.
- OSRM returns the driving route as GeoJSON.
- Fuel stations are loaded from `fuel-prices-for-be-assessment.csv` into SQLite.
- Route requests do local station filtering and dynamic-programming fuel optimization, so station selection does not repeatedly call the route API.

The CSV does not include latitude/longitude. For a fast demo setup, populate station coordinates from local city centroid data:

```powershell
python manage.py geocode_fuel_prices
```

There is also a slower Nominatim fallback that geocodes city/state values one request at a time:

```powershell
python manage.py import_fuel_prices fuel-prices-for-be-assessment.csv --geocode
```

For a quicker local setup without external geocoding:

```powershell
python manage.py migrate
python manage.py import_fuel_prices fuel-prices-for-be-assessment.csv
python manage.py geocode_fuel_prices
python manage.py runserver
```

## Endpoint

`POST /api/routes/plan/`

```json
{
  "start": "Denver, CO",
  "finish": "Chicago, IL"
}
```

Response highlights:

- `route`: GeoJSON feature for map display.
- `distance_miles`: total route distance.
- `fuel.estimated_total_cost`: estimated dollars spent.
- `fuel_stops`: selected stations with mile marker, price, gallons to next stop, and cost to next stop.
- `station_search`: count of geocoded candidate stations considered near the route.

## Tests

```powershell
python manage.py test
```
