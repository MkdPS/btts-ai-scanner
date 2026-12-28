import unittest
from experiments.academy.structural_dossiers_v3 import dossier, load, names

class StructuralProviderAliasesTests(unittest.TestCase):
    def test_exact_historical_aliases(self):
        for country, provider, aliases in [["IT","Inter",["Inter Milan"]],["IT","Milan",["AC Milan"]],["IT","Atalanta",["Atalanta BC"]],["DK","FC København",["F.C. København"]],["DK","Silkeborg",["Silkeborg IF"]],["DK","Nordsjælland",["FC Nordsjælland"]],["GR","Olympiacos",["Olympiakos Piraeus"]],["IL","Maccabi Tel Aviv",["Maccabi Tel-Aviv"]],["IL","Hapoel Beer Sheva",["Hapoel Be'er-Sheva","Hapoel Beer-Sheva"]],["IL","Maccabi Petah Tikva",["Maccabi Petah-Tikva"]],["RO","Farul Constanţa",["Farul Constanța","Farul Constanta"]],["RO","Sepsi",["Sepsi OSK Sfântu Gheorghe","Sepsi OSK"]]]:
            with self.subTest(country=country, club=provider):
                self.assertEqual(names(country, 1, provider), {provider, *aliases})
                self.assertEqual(names(country, 2, provider), {provider})
                for alias in aliases:
                    self.assertEqual(names(country, 1, alias), {provider, *aliases})

    def test_italian_clubs_get_comparative_records_without_automatic_top(self):
        data = load()
        for name, ranks, qualified in [("Inter", [2,3,1,2,1], [2021,2022,2023,2024,2025]), ("Milan", [1,4,2,8,5], [2021,2022,2023,2024]), ("Atalanta", [8,5,4,3,7], [2021,2023,2024,2025])]:
            with self.subTest(club=name):
                d = dossier("IT", 1, name, "2026/2027", "2026-12-28", data)
                self.assertTrue(d["final_rank_market_review_ready"])
                self.assertEqual([r["rank"] for r in d["secondary_final_observations"]], ranks)
                self.assertEqual([r["season_start"] for r in d["european_qualification_coverage"] if r["listed_qualified"]], qualified)
                self.assertTrue(d["certified"])
                self.assertFalse(dossier("IT", 1, name, "2026/2027", "2026-12-27", data)["certified"])
                self.assertIsNone(d["ordinary_opponent_profile"])
