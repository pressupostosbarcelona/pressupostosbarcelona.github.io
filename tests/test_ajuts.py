"""Proves de la classificació d'ajuts per temes i de la protecció de dades personals."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eines"))

import construir_ajuts as c  # noqa: E402
import descarregar_ajuts as d  # noqa: E402


def tema(id_):
    return next(t for t in c.carrega_temes() if t.id == id_)


def categoria(id_, objecte, codi="X"):
    t = tema(id_)
    i = t.classifica(codi, c.normalitza(objecte))
    return None if i is None else t.categories[i][0]


class TestTemes(unittest.TestCase):
    def test_bici(self):
        self.assertEqual(categoria("bici", "Volta Ciclista a Catalunya 2025"), "curses")
        self.assertEqual(categoria("bici", "Anàlisi de l'ús dels carrils bici"), "estudis")
        self.assertEqual(categoria("bici", "CV_Projecte Carril Bici Sagrera Sud"), "infra")
        self.assertEqual(categoria("bici", "Ajuts per a la compra de bicicletes elèctriques"), "compra")
        self.assertEqual(categoria("bici", "Portem la bici a l'escola"), "promocio")
        self.assertIsNone(categoria("bici", "Festa major del barri"))

    def test_catala(self):
        self.assertEqual(categoria("catala", "40a edició Setmana del llibre en Català"), "llibre")
        self.assertEqual(categoria("catala", "Conveni per a la normalització lingüística"), "aprenentatge")
        self.assertEqual(categoria("catala", "Correllengua 2025 Les Corts"), "us")
        self.assertIsNone(categoria("catala", "Foment de la cultura popular i tradicional catalana"))
        self.assertIsNone(categoria("catala", "Concert de l'Orfeó Català"))

    def test_excepcions_per_codi(self):
        t = tema("catala")
        t.excloure_codis = {"24S0001"}
        self.assertIsNone(t.classifica("24S0001", c.normalitza("Correllengua 2024")))

    def test_regles_valides(self):
        for t in c.carrega_temes():
            self.assertTrue(t.cfg["nom"] and t.categories)


class TestPrivacitat(unittest.TestCase):
    def test_persona(self):
        self.assertTrue(d.es_persona("12345678Z", "Joan Garcia"))
        self.assertTrue(d.es_persona("X1234567L", "Anna"))
        self.assertFalse(d.es_persona("G08123456", "Qualsevol"))
        self.assertFalse(d.es_persona("", "BICICLOT SCCL"))
        self.assertTrue(d.es_persona("", "Joan Garcia Puig"))

    def test_fila_amaga_nom_i_nif(self):
        f = d.fila({"_id": 1, "Beneficiari": "Joan Garcia", "NIF_CIF": "12345678Z", "Data_Atorgament": "2024-03-01T00:00:00",
                    "Import_Atorgat_Inicial": "1.000,50", "Import_Reintegrat_Total": "0.00"})
        self.assertEqual(f["beneficiari"], "Persona física")
        self.assertNotIn("12345678Z", str(f))
        self.assertEqual((f["any"], f["import_atorgat"]), ("2024", 100050))


if __name__ == "__main__":
    unittest.main()
