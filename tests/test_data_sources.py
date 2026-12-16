import unittest

from app.data_sources import get_data_sources


class FreeDataSourceRegistryTests(unittest.TestCase):
    def test_only_free_or_public_sources_are_registered(self):
        registry = get_data_sources()
        self.assertFalse(registry["policy"]["paid_sources_allowed"])
        ids = {source["id"] for source in registry["sources"]}
        self.assertEqual(ids, {"pitchapi", "openfootball", "statsbomb_open_data"})

    def test_open_datasets_are_not_misrepresented_as_live_prediction_feeds(self):
        registry = get_data_sources()
        sources = {source["id"]: source for source in registry["sources"]}
        for source_id in ("openfootball", "statsbomb_open_data"):
            self.assertFalse(sources[source_id]["contributes_to_predictions"])
            self.assertEqual(sources[source_id]["pipeline_status"], "catalogued_not_connected")


if __name__ == "__main__":
    unittest.main()
