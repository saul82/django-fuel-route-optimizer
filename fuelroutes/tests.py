from django.test import SimpleTestCase

from fuelroutes.services.optimizer import FuelNode, cheapest_fuel_plan


class CheapestFuelPlanTests(SimpleTestCase):
    def test_chooses_cheaper_reachable_stop(self):
        stations = [
            FuelNode(id=1, mile_marker=200, price=4.50),
            FuelNode(id=2, mile_marker=450, price=2.50),
            FuelNode(id=3, mile_marker=700, price=4.00),
        ]

        plan = cheapest_fuel_plan(
            stations,
            route_distance_miles=900,
            max_range_miles=500,
            mpg=10,
            fallback_origin_price=3.00,
        )

        self.assertIsNotNone(plan)
        self.assertEqual([stop['node'].id for stop in plan['stops']], [2])
        self.assertEqual(round(plan['total_cost'], 2), 270.00)
        self.assertEqual(round(plan['total_gallons'], 2), 90.00)

    def test_returns_none_when_route_has_unreachable_gap(self):
        plan = cheapest_fuel_plan(
            [FuelNode(id=1, mile_marker=250, price=3.25)],
            route_distance_miles=900,
            max_range_miles=500,
            mpg=10,
            fallback_origin_price=3.00,
        )

        self.assertIsNone(plan)
