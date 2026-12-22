import unittest

from insight_generator import generate_deterministic_ranking_insight


class TestPhysicalStoreRankingInsight(unittest.TestCase):
    def test_physical_store_name_and_location_are_displayed(self):
        rows = [
            {
                "StoreKey": 55,
                "Store Country": "United States",
                "Store State": "Nevada",
                "Revenue": 1417885.41,
            }
        ]

        insight = generate_deterministic_ranking_insight(
            "Which store generated the highest revenue?",
            rows,
        )

        self.assertIn("top 1 physical store by revenue", insight.lower())
        self.assertIn("Store #55 (Nevada, United States)", insight)
        self.assertIn("$1,417,885.41", insight)
        self.assertNotIn("storekey", insight.lower())

    def test_online_aggregate_is_not_reported_as_a_physical_store(self):
        rows = [
            {
                "StoreKey": 0,
                "Store Country": "Online",
                "Store State": "Online",
                "Revenue": 11404324.63,
            }
        ]

        insight = generate_deterministic_ranking_insight(
            "Which store generated the highest revenue?",
            rows,
        )

        self.assertIn("Online aggregate", insight)
        self.assertIn("StoreKey = 0", insight)
        self.assertNotIn("Store #0", insight)

    def test_tied_physical_stores_use_correct_plural_label_and_locations(self):
        rows = [
            {
                "StoreKey": 55,
                "Store Country": "United States",
                "Store State": "Nevada",
                "Revenue": 1417885.41,
            },
            {
                "StoreKey": 56,
                "Store Country": "United States",
                "Store State": "Oregon",
                "Revenue": 1417885.41,
            },
        ]

        insight = generate_deterministic_ranking_insight(
            "Show the top 2 stores by revenue.",
            rows,
        )

        self.assertIn("top 2 physical stores by revenue", insight.lower())
        self.assertIn("Store #55 (Nevada, United States)", insight)
        self.assertIn("Store #56 (Oregon, United States)", insight)
        self.assertIn("All 2 returned physical stores", insight)

    def test_country_ranking_format_remains_unchanged(self):
        rows = [
            {
                "Country": "United States",
                "Revenue": 5268961.03,
            }
        ]

        insight = generate_deterministic_ranking_insight(
            "Which country has the highest revenue?",
            rows,
        )

        self.assertIn("top 1 country by revenue", insight.lower())
        self.assertIn("United States", insight)
        self.assertIn("$5,268,961.03", insight)
        self.assertNotIn("physical store", insight.lower())


class TestPhysicalStoreRankingSQL(unittest.TestCase):
    def test_revenue_per_order_store_query_excludes_online_aggregate(self):
        from sql_generator import build_revenue_per_order_ranking_query
        sql = build_revenue_per_order_ranking_query(
            "Which store generated the highest revenue per order?"
        )
        self.assertIsNotNone(sql)
        self.assertIn("FROM vw_store_performance", sql)
        self.assertRegex(sql, r"(?i)WHERE\s+StoreKey\s*<>\s*0")
        self.assertIn("`Store Country`", sql)
        self.assertIn("`Store State`", sql)
        self.assertIn("Revenue / NULLIF(Orders, 0)", sql)
        self.assertIn("ORDER BY Revenue_Per_Order DESC", sql)

    def test_lowest_revenue_per_order_store_query_keeps_ascending_order(self):
        from sql_generator import build_revenue_per_order_ranking_query
        sql = build_revenue_per_order_ranking_query(
            "Which store generated the lowest revenue per order?"
        )
        self.assertIsNotNone(sql)
        self.assertRegex(sql, r"(?i)WHERE\s+StoreKey\s*<>\s*0")
        self.assertIn("ORDER BY Revenue_Per_Order ASC", sql)

    def test_units_per_order_store_query_excludes_online_aggregate(self):
        from sql_generator import build_units_per_order_ranking_query
        sql = build_units_per_order_ranking_query(
            "Which store generated the highest units per order?"
        )
        self.assertIsNotNone(sql)
        self.assertIn("FROM vw_store_performance", sql)
        self.assertRegex(sql, r"(?i)WHERE\s+StoreKey\s*<>\s*0")
        self.assertIn("`Store Country`", sql)
        self.assertIn("`Store State`", sql)
        self.assertIn("Quantity_Sold / NULLIF(Orders, 0)", sql)
        self.assertIn("ORDER BY Units_Per_Order DESC", sql)

    def test_lowest_units_per_order_store_query_keeps_ascending_order(self):
        from sql_generator import build_units_per_order_ranking_query
        sql = build_units_per_order_ranking_query(
            "Which store generated the lowest units per order?"
        )
        self.assertIsNotNone(sql)
        self.assertRegex(sql, r"(?i)WHERE\s+StoreKey\s*<>\s*0")
        self.assertIn("ORDER BY Units_Per_Order ASC", sql)


if __name__ == "__main__":
    unittest.main(verbosity=2)
