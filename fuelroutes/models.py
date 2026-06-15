from django.db import models


class FuelStation(models.Model):
    opis_id = models.PositiveIntegerField(db_index=True)
    name = models.CharField(max_length=255)
    address = models.CharField(max_length=255)
    city = models.CharField(max_length=120, db_index=True)
    state = models.CharField(max_length=2, db_index=True)
    rack_id = models.PositiveIntegerField(db_index=True)
    retail_price = models.DecimalField(max_digits=7, decimal_places=4, db_index=True)
    latitude = models.FloatField(null=True, blank=True, db_index=True)
    longitude = models.FloatField(null=True, blank=True, db_index=True)
    geocoded_at = models.DateTimeField(null=True, blank=True)
    geocode_source = models.CharField(max_length=80, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=['state', 'retail_price']),
            models.Index(fields=['latitude', 'longitude']),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=['opis_id', 'name', 'address', 'city', 'state', 'rack_id'],
                name='unique_fuel_station_source_row',
            ),
        ]
        ordering = ['retail_price', 'state', 'city', 'name']

    def __str__(self):
        return f'{self.name} ({self.city}, {self.state})'
