import csv
import time
from decimal import Decimal, InvalidOperation
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from fuelroutes.models import FuelStation
from fuelroutes.services.clients import ExternalServiceError, NominatimClient


class Command(BaseCommand):
    help = 'Import the assessment fuel-price CSV into the local station table.'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', type=Path)
        parser.add_argument(
            '--geocode',
            action='store_true',
            help='Slow fallback: geocode station city/state coordinates with Nominatim during import.',
        )
        parser.add_argument(
            '--limit',
            type=int,
            default=None,
            help='Stop after importing this many CSV rows.',
        )
        parser.add_argument(
            '--delay',
            type=float,
            default=1.1,
            help='Delay in seconds between geocoding requests.',
        )

    def handle(self, *args, **options):
        csv_path = options['csv_path']
        if not csv_path.exists():
            raise CommandError(f'CSV file does not exist: {csv_path}')

        geocoder = NominatimClient() if options['geocode'] else None
        coordinate_cache = self._existing_city_coordinates()
        upserted = 0
        skipped = 0
        batch = []

        with csv_path.open(newline='', encoding='utf-8-sig') as file:
            reader = csv.DictReader(file)
            for index, row in enumerate(reader, start=1):
                if options['limit'] is not None and index > options['limit']:
                    break
                try:
                    defaults = self._station_defaults(row)
                except (KeyError, ValueError, InvalidOperation) as exc:
                    skipped += 1
                    self.stderr.write(f'Skipping row {index}: {exc}')
                    continue

                if geocoder:
                    coordinates = self._coordinates_for_row(
                        row,
                        geocoder,
                        coordinate_cache,
                        delay=options['delay'],
                    )
                    if coordinates:
                        defaults.update(coordinates)

                batch.append(self._station_from_row(row, defaults))
                if len(batch) >= 500:
                    upserted += self._upsert_batch(batch, update_geocode=bool(geocoder))
                    batch.clear()

        if batch:
            upserted += self._upsert_batch(batch, update_geocode=bool(geocoder))

        self.stdout.write(
            self.style.SUCCESS(
                f'Imported fuel prices: {upserted} rows upserted, {skipped} skipped.'
            )
        )

    def _station_from_row(self, row, defaults):
        return FuelStation(
            opis_id=int(row['OPIS Truckstop ID']),
            name=row['Truckstop Name'].strip(),
            address=row['Address'].strip(),
            city=row['City'].strip(),
            state=row['State'].strip().upper(),
            rack_id=int(row['Rack ID']),
            **defaults,
        )

    def _upsert_batch(self, stations, update_geocode):
        update_fields = ['retail_price']
        if update_geocode:
            update_fields.extend(['latitude', 'longitude', 'geocoded_at', 'geocode_source'])

        FuelStation.objects.bulk_create(
            stations,
            batch_size=500,
            update_conflicts=True,
            update_fields=update_fields,
            unique_fields=['opis_id', 'name', 'address', 'city', 'state', 'rack_id'],
        )
        return len(stations)

    def _station_defaults(self, row):
        return {
            'retail_price': Decimal(row['Retail Price']),
        }

    def _existing_city_coordinates(self):
        cache = {}
        stations = FuelStation.objects.filter(
            latitude__isnull=False,
            longitude__isnull=False,
        ).values('city', 'state', 'latitude', 'longitude').distinct()
        for station in stations:
            cache[(station['city'].lower(), station['state'].upper())] = {
                'latitude': station['latitude'],
                'longitude': station['longitude'],
                'geocoded_at': timezone.now(),
                'geocode_source': 'nominatim-city',
            }
        return cache

    def _coordinates_for_row(self, row, geocoder, coordinate_cache, delay):
        city = row['City'].strip()
        state = row['State'].strip().upper()
        key = (city.lower(), state)
        if key in coordinate_cache:
            return coordinate_cache[key]

        try:
            result = geocoder.geocode(f'{city}, {state}, USA')
        except ExternalServiceError as exc:
            self.stderr.write(f'Could not geocode {city}, {state}: {exc}')
            coordinate_cache[key] = None
            return None

        coordinates = {
            'latitude': result['latitude'],
            'longitude': result['longitude'],
            'geocoded_at': timezone.now(),
            'geocode_source': 'nominatim-city',
        }
        coordinate_cache[key] = coordinates
        time.sleep(delay)
        return coordinates
