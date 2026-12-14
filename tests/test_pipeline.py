import tempfile
import unittest
from pathlib import Path

from pipeline.comu import ErrorNumero, a_centims
from pipeline.normalitzar import llegeix_fitxer

CAP_2016 = '"Capítol","Text Capítol","Article","Text Article","Concepte","Text Concepte","Subconcepte","Text Subconcepte","Orgànic","Text Orgànic","Àrees","Text Àrees","Política","Text política","Grup de programes","Text Grup de programes","Programes","Text Programes","Subprogrames","Text Subprogrames","CRÉDIT INICIAL","MODIF. CRÈDIT","CRÈDIT DEFINITIU","AUTORITZAT","DISPOSAT","OBLIGAT","PAG. EFECTUAT","OBLIG. PENDENT PAG"'
FILA_2016 = '"1","DESPESES DE PERSONAL","10","ÒRGANS DE GOVERN I PERSONAL DIRECTIU","100","RET.BASIQUES I ALTRES ÒRGANS GOVERN","10000","Retribucions bàsiques òrgans govern","0101","GERÈNCIA DE RECURSOS","9","Actuacions de caràcter general","91","Òrgans de govern","912","Òrgans de govern","9121","Òrgans de govern","91211","Representacio política","3.190.432,34","-92.627,53","3.097.804,81","3.101.066,41","3.101.066,41","3.101.066,41","3.097.804,81","3.261,60"'
FILA_2018 = '1,"DESPESES DE PERSONAL",10,"ÒRGANS DE GOVERN I PERSONAL DIRECTIU",100,"RET.BASIQUES I ALTRES ÒRGANS GOVERN",10000,"Retribucions bàsiques òrgans govern",101,"GERÈNCIA DE RECURSOS",9,"Actuacions de caràcter general",91,"Òrgans de govern",912,"Òrgans de govern",9121,"Òrgans de govern",91211,"Representacio política","3064280,8","47826,17","3112106,97","3112106,97","3112106,97","3112106,97","3112106,97",0'
FILA_2021 = '"2","DESPESES EN BÉNS CORRENTS I SERVEIS","21","MANTENIMENT. REPARACIÓ I CONSERVACIÓ","214","MANTENIMENT MATERIAL DE TRANSPORT","21400","Manteniment material de transport","0705","GERÈNCIA DE RECURSOS","9","Actuacions de caràcter general","92","Serveis de caràcter general","920","Administració general","9201","Direcció i administració generals","92011","Administració general","35.000,00","-20374.66","14625.34","14625.34","10516.78","9397.52","8800.08","597.44"'
FILA_2019 = '1,DESPESES DE PERSONAL,10,ÒRGANS DE GOVERN I PERSONAL DIRECTIU,100,RET.BASIQUES I ALTRES ÒRGANS GOVERN,10001,Retribucions òrgans govern assimilats,601,CIUTAT VELLA,9,Actuacions de caràcter general,91,Òrgans de govern,912,Òrgans de govern,9121,Òrgans de govern,91211,Representacio política,370229.72,0.00,370229.72,26444.98,26444.98,26444.98,26444.98,0.00        '


class TestImports(unittest.TestCase):
    def test_formats(self):
        self.assertEqual(a_centims("3.190.432,34"), 319043234)
        self.assertEqual(a_centims("3064280,8"), 306428080)
        self.assertEqual(a_centims("3107585.26"), 310758526)
        self.assertEqual(a_centims("-20374.66"), -2037466)
        self.assertEqual(a_centims("35.000,00"), 3500000)
        self.assertEqual(a_centims("0"), 0)
        self.assertEqual(a_centims(""), 0)
        self.assertEqual(a_centims("0.00   "), 0)

    def test_ambigus(self):
        for v in ("35.000", "1.234.567", "12,345,67", "abc", "1.2345"):
            with self.assertRaises(ErrorNumero, msg=v):
                a_centims(v)


class TestNormalitzar(unittest.TestCase):
    def llegeix(self, linies, any_):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "f.csv"
            p.write_text("\n".join(linies) + "\n", encoding="utf-8")
            return list(llegeix_fitxer(p, any_, "f.csv"))

    def test_formats_barrejats(self):
        files = self.llegeix([CAP_2016, FILA_2016, FILA_2018, FILA_2021, FILA_2019], 2016)
        self.assertEqual([f["font_fila"] for f in files], [2, 3, 4, 5])
        self.assertEqual(files[0]["credit_inicial"], 319043234)
        self.assertEqual(files[0]["pendent_pagament"], 326160)
        self.assertEqual(files[1]["organic"], "0101")  # 101 -> 0101
        self.assertEqual(files[1]["credit_inicial"], 306428080)
        self.assertEqual(files[2]["credit_inicial"], 3500000)
        self.assertEqual(files[2]["modificacions"], -2037466)
        self.assertEqual(files[3]["pendent_pagament"], 0)
        self.assertEqual(files[3]["subprograma"], "91211")

    def test_columnes_incorrectes(self):
        with self.assertRaises(ValueError):
            self.llegeix([CAP_2016, "1,2,3"], 2016)


if __name__ == "__main__":
    unittest.main()


class TestRealinea(unittest.TestCase):
    def test_files_2016_desplacades(self):
        from pipeline.normalitzar import realinea
        f1 = ["2","DESPESES EN BENS CORRENTS I SERVEIS","22","MATERIAL, SUBMINISTRAMENTS I ALTRES","226","DESPESES NO INCLOSES A ALTRES APARTATS","22610","Despeses compra serveis","0608","NOU BARRIS","3","Producció de béns públics de caràcter preferent","31","Salut","313","3131","31311","Promoció de la salut","0,00","6.000,00","6.000,00","6.000,00","5.868,64","5.868,64","3.000,00","2.868,64","",""]
        r = realinea(f1)
        self.assertEqual(r[14:20], ["313", "", "3131", "", "31311", "Promoció de la salut"])
        self.assertEqual(r[25], "5.868,64")
        f2 = ["2","DESPESES EN BENS CORRENTS I SERVEIS","29","299","29999","Ajust pròrroga cap.2","0201","GERÈNCIA DE DRETS SOCIALS","2","Actuacions de protecció i promoció social","29","299","2999","29999","Ajust pròrroga AD2","0,00","4.555,33","4.555,33","0,00","0,00","0,00","0,00","0,00","","","","",""]
        r = realinea(f2)
        self.assertEqual(r[2:8], ["29", "", "299", "", "29999", "Ajust pròrroga cap.2"])
        self.assertEqual(r[18:20], ["29999", "Ajust pròrroga AD2"])
        self.assertEqual(r[21], "4.555,33")
        self.assertEqual(len(r), 28)
