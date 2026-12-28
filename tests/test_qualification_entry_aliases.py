import unittest
from pathlib import Path
from experiments.academy import qualification_coverage as q

ROOT = Path(__file__).resolve().parents[1]

class QualificationAliasTests(unittest.TestCase):
    def test_exact_country_aliases_do_not_hide_qualifications(self):
        archive = q.load(ROOT)
        for country, provider, listed, expected in [["PT","Santa Clara","CD Santa Clara",[2021,2025]],["IT","Inter","Inter Milan",[2021,2022,2023,2024,2025]],["IT","Milan","AC Milan",[2021,2022,2023,2024]],["IT","Atalanta","Atalanta BC",[2021,2023,2024,2025]],["NL","FC Twente","FC Twente Enschede",[2022,2023,2024]],["TR","Beşiktaş","Besiktas",[2021,2023,2024,2025]],["TR","Başakşehir","Istanbul Basaksehir",[2022,2024,2025]],["DK","FC København","F.C. København",[2021,2022,2023,2024,2025]],["DK","AGF","AGF Aarhus",[2021,2023]],["DK","Silkeborg","Silkeborg IF",[2022,2024,2025]],["DK","Nordsjælland","FC Nordsjælland",[2023]],["DK","Viborg","Viborg FF",[2022]],["GR","Olympiacos","Olympiakos Piraeus",[2021,2022,2023,2024,2025]],["IL","Maccabi Tel Aviv","Maccabi Tel-Aviv",[2021,2022,2023,2024,2025]],["IL","Hapoel Beer Sheva","Hapoel Beer-Sheva",[2021,2022,2023,2024,2025]],["IL","Maccabi Petah Tikva","Maccabi Petah-Tikva",[2024]],["RO","Farul Constanţa","Farul Constanta",[2023]],["RO","Sepsi","Sepsi OSK",[2021,2022,2023]]]:
            with self.subTest(country=country, club=provider):
                self.assertIn(listed, q.entry_names(country, {provider}))
                coverage = q.for_club(archive, country, 1, {provider}, range(2021, 2026), "2026-12-28")
                self.assertEqual(len(coverage), 5)
                self.assertEqual([r["season_start"] for r in coverage if r["listed_qualified"]], expected)

    def test_aliases_do_not_cross_associations_or_match_substrings(self):
        self.assertEqual(q.entry_names("FR", {"Inter"}), {"Inter"})
        self.assertEqual(q.entry_names("NL", {"Twente"}), {"Twente"})
        self.assertEqual(q.entry_names("TR", {"Beşiktaş B"}), {"Beşiktaş B"})
