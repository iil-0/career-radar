import unittest
from career_radar.ats import estimate

class ATS(unittest.TestCase):
    def test_s1_s4_s5_and_gates(self):
        C=[('must',True),('must',False),('must',False),('nice',False),('nice',False)]
        D=[('must',True),('must',True),('gate',True),('nice',True),('nice',False),('implicit',False)]
        for case, rows, expected in [('S1',C,27),('S4',C,27),('S5',D,88)]:
            with self.subTest(case=case): self.assertEqual(estimate('eligible',rows),expected)
        self.assertIsNone(estimate('unverified',C))
        self.assertIsNone(estimate('eligible',[('gate',True)]))
        with self.assertRaises(ValueError): estimate('eligible',[('must','yes')])
