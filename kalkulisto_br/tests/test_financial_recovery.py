import json
from pathlib import Path
from unittest import TestCase

from kalkulisto_br.pilot import Practice
from kalkulisto_br.tests.test_pilot import command,full


def reverse(milestone, **kw):
    return command("reverse_delivery",milestone=milestone,original="fixture",approved=True,**kw)


class TestRecovery(TestCase):
    def prepared(self, n=8):
        p=Practice("office")
        for c in full()[:n]:
            p.apply(c)
        return p

    def test_progress_cancel(self):
        p=self.prepared(6)
        p.apply(command("progress",gross=2000,policy="approved"))
        p.apply(command("cancel"))
        self.assertEqual(p.free("payer"),4990)
        self.assertTrue(p.orders["A"].get("review"))
        with self.assertRaises(ValueError):
            p.reconcile("payer",{"free":4990,"A":0},True)
        adjust=command("adjust_progress",amount=2000,approved=True,posting="JE1")
        self.assertEqual(p.apply(adjust),2000)
        self.assertEqual(p.apply(adjust),2000)
        self.assertEqual(p.reconcile("payer",{"free":4990,"A":0},True),4990)

    def test_reversal(self):
        p=self.prepared()
        for m in ("first","last"):
            p.apply(reverse(m))
        self.assertEqual(p.transfers["pix"]["return_due"],4990)
        self.assertEqual(p.free("payer"),0)
        self.assertEqual(p.lots["A"]["consumed"],4990)

    def test_dispute_bound(self):
        p=self.prepared()
        p.apply(reverse("first"))
        with self.assertRaises(ValueError):
            p.apply(command("dispute",case="MED",amount=4990,assessment="performed"))

    def test_capture(self):
        for rows in json.loads(Path(__file__).with_name("g1_journals.json").read_text()).values():
            p=Practice("office")
            for c,result in rows:
                self.assertEqual(p.apply(c),result)
