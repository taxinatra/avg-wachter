import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins", "avg-wachter", "scripts"))

from avg_wachter.detectors import elfproef_bsn, mod97  # noqa: E402
from avg_wachter.engine import anonimiseer, maskeer, scan, waarde_hash  # noqa: E402

DREMPEL = 0.6


def geldig_bsn(rng):
    while True:
        n = "%09d" % rng.randint(100000000, 999999999)
        if elfproef_bsn(n):
            return n


def types(tekst, drempel=DREMPEL):
    return [(v.type, v.waarde) for v in scan(tekst) if v.score >= drempel]


class TestElfproef(unittest.TestCase):
    def test_geldige_nummers(self):
        for n in ("123456782", "111222333", "725763863", "162275869"):
            self.assertTrue(elfproef_bsn(n), n)

    def test_ongeldige_nummers(self):
        for n in ("123456789", "000000000", "12345678a", "1234567890", "278307402"):
            self.assertFalse(elfproef_bsn(n), n)

    def test_acht_cijfers_krijgt_voorloopnul(self):
        self.assertTrue(elfproef_bsn("12345674") == elfproef_bsn("012345674"))


class TestMod97(unittest.TestCase):
    def test_geldige_ibans(self):
        for iban in ("NL91ABNA0417164300", "DE89370400440532013000", "BE68539007547034"):
            self.assertTrue(mod97(iban), iban)

    def test_een_cijfer_anders_faalt(self):
        self.assertFalse(mod97("NL91ABNA0417164301"))


class TestBSN(unittest.TestCase):
    def test_met_context(self):
        self.assertEqual(types("BSN van de klant: 725763863"), [("bsn", "725763863")])

    def test_notaties(self):
        self.assertEqual(types("bsn 7257.63.863")[0][1], "725763863")
        self.assertEqual(types("bsn 725 763 863")[0][1], "725763863")

    def test_ongeldig_nummer_niet_gemeld(self):
        self.assertEqual(types("BSN 123456789"), [])

    def test_ordernummer_niet_gemeld(self):
        self.assertEqual(types("Ordernummer 725763863 is verzonden"), [])

    def test_in_langer_getal_niet_gemeld(self):
        self.assertEqual(types("trace 17257638631 en hash ab725763863cd"), [])

    def test_testnummer_wordt_gemarkeerd(self):
        v = [v for v in scan("BSN 111222333") if v.type == "bsn"][0]
        self.assertTrue(v.testgegeven)

    def test_willekeurige_getallen_zonder_context(self):
        """Losse getallen die de elfproef halen (ongeveer 9%) mogen waarschuwen, nooit blokkeren."""
        rng = random.Random(1)
        acties = 0
        for _ in range(5000):
            vondsten = scan("Waarde: %09d" % rng.randint(100000000, 999999999))
            acties += any(v.score >= DREMPEL for v in vondsten)
            self.assertFalse(any(v.score >= 0.8 for v in vondsten))
        self.assertLess(acties / 5000, 0.10)

    def test_gegenereerde_bsns_met_context_gevonden(self):
        rng = random.Random(2)
        gevonden = 0
        for _ in range(2000):
            n = geldig_bsn(rng)
            gevonden += types("Het burgerservicenummer is %s." % n) == [("bsn", n)]
        self.assertGreaterEqual(gevonden / 2000, 0.99)


class TestIBAN(unittest.TestCase):
    def test_compact_en_met_spaties(self):
        self.assertEqual(types("IBAN NL44RABO0123456789")[0], ("iban", "NL44RABO0123456789"))
        self.assertEqual(types("rekening NL44 RABO 0123 4567 89 graag")[0], ("iban", "NL44RABO0123456789"))

    def test_kleine_letters(self):
        self.assertEqual(types("iban nl44rabo0123456789")[0][1], "NL44RABO0123456789")

    def test_buitenlands(self):
        self.assertEqual(types("DE89 3704 0044 0532 0130 00")[0][1], "DE89370400440532013000")

    def test_fout_controlegetal(self):
        self.assertEqual(types("IBAN NL45RABO0123456789"), [])

    def test_woord_erachter_hoort_er_niet_bij(self):
        v = [v for v in scan("NL44 RABO 0123 4567 89 en dan") if v.type == "iban"][0]
        self.assertEqual(v.waarde, "NL44RABO0123456789")


class TestTelefoon(unittest.TestCase):
    def test_mobiel_notaties(self):
        for tekst in ("bel 0612345678", "tel: 06-12345678", "+31 6 12345678", "0031612345678", "+31 (0)6 1234 5678"):
            gevonden = types(tekst)
            self.assertEqual(gevonden, [("telefoon", "0612345678")], tekst)

    def test_vast_nummer(self):
        self.assertEqual(types("telefoon 020-1234567"), [("telefoon", "0201234567")])

    def test_servicenummers_genegeerd(self):
        self.assertEqual(types("bel 0800-1234567 of 0900 1234567"), [])

    def test_te_kort_of_te_lang(self):
        self.assertEqual(types("06-1234567"), [])
        self.assertEqual(types("061234567890"), [])


class TestAdres(unittest.TestCase):
    def test_straat_huisnummer_postcode(self):
        gevonden = types("Hij woont op Kerkstraat 12, 1234 AB Amsterdam")
        self.assertEqual(gevonden, [("adres", "1234 AB 12")])

    def test_postcode_dan_huisnummer(self):
        self.assertEqual(types("adres: 1234AB 12a"), [("adres", "1234 AB 12a")])

    def test_losse_postcode_niet_gemeld(self):
        self.assertEqual(types("Ons kantoor zit in 3511 AB"), [])

    def test_ongeldige_letters(self):
        self.assertEqual(types("Dorpsstraat 1, 1234 SS"), [])


class TestEmailEnKvK(unittest.TestCase):
    def test_persoonlijk_adres(self):
        self.assertEqual(types("mail jan.jansen@gmail.com"), [("email", "jan.jansen@gmail.com")])

    def test_algemeen_adres_niet_en_testdomein_als_testgegeven(self):
        self.assertEqual(types("info@bedrijf.nl of logo@2x.png"), [])
        self.assertTrue(scan("mail piet@example.com")[0].testgegeven)

    def test_kvk_alleen_met_context(self):
        self.assertEqual(types("KvK 12345678"), [("kvk", "12345678")])
        self.assertEqual(types("Getal 12345678"), [])


class TestCSV(unittest.TestCase):
    def test_bsn_in_csv_kolom(self):
        self.assertEqual(types("naam,bsn,plaats\nJan,725763863,Utrecht\n"), [("bsn", "725763863")])

    def test_order_kolom_niet(self):
        self.assertEqual(types("order_id;bedrag\n725763863;12\n"), [])

    def test_getal_met_komma_ervoor_niet(self):
        self.assertEqual(types("bedrag 1,725763863"), [])


class TestEngine(unittest.TestCase):
    def test_anonimiseer_zelfde_waarde_zelfde_label(self):
        tekst = "BSN 725763863 en nogmaals bsn 725763863, ander bsn 162275869"
        vondsten = [v for v in scan(tekst) if v.score >= DREMPEL]
        self.assertEqual(anonimiseer(tekst, vondsten), "BSN [BSN-1] en nogmaals bsn [BSN-1], ander bsn [BSN-2]")

    def test_maskeer_lekt_waarde_niet(self):
        for tekst in ("bsn 725763863", "IBAN NL44RABO0123456789", "tel 0612345678"):
            v = scan(tekst)[0]
            self.assertNotIn(v.waarde, maskeer(v))
            self.assertNotIn(v.waarde[-7:-3], maskeer(v).replace(" ", ""))

    def test_toegestaan_via_hash(self):
        self.assertEqual(scan("bsn 725763863", toegestaan=[waarde_hash("725763863")]), [])

    def test_lege_tekst(self):
        self.assertEqual(scan(""), [])

    def test_snelheid(self):
        import time
        tekst = ("Klant met bsn 725763863 woont op Kerkstraat 12, 1234 AB. Order 123456789. " * 14000)[:1000000]
        begin = time.perf_counter()
        scan(tekst)
        self.assertLess(time.perf_counter() - begin, 3.0)


if __name__ == "__main__":
    unittest.main()
