import unittest
from experimentation import binary_stats,wilson

class BinaryStatsTest(unittest.TestCase):
    def test_known_example_and_symmetry(self):
        a=binary_stats(300,1000,350,1000,0.05)
        b=binary_stats(350,1000,300,1000,0.05)
        self.assertAlmostEqual(a["p_value"],0.017,delta=0.002)
        self.assertAlmostEqual(a["p_value"],b["p_value"])
        lo,hi=a["difference_interval"]
        self.assertAlmostEqual(lo,0.0089,delta=0.002)
        self.assertAlmostEqual(hi,0.0909,delta=0.002)
        self.assertAlmostEqual(lo,-b["difference_interval"][1])
        self.assertAlmostEqual(hi,-b["difference_interval"][0])
    def test_equal_rates(self):
        a=binary_stats(100,200,100,200,0.05)
        self.assertEqual(a["p_value"],1)
        self.assertEqual(a["absolute_difference"],0)
        self.assertLess(a["difference_interval"][0],0)
        self.assertGreater(a["difference_interval"][1],0)
    def test_sparse_and_zero_baseline(self):
        a=binary_stats(0,10,1,10,0.05)
        self.assertIsNone(a["p_value"])
        self.assertIsNone(a["relative_change"])
        self.assertIsNotNone(a["difference_interval"])
        self.assertIsNone(binary_stats(0,1,0,1,0.05)["p_value"])
    def test_wilson_boundary(self):
        lo,hi=wilson(0,10,1.959963984540054)
        self.assertAlmostEqual(lo,0)
        self.assertAlmostEqual(hi,0.2775328,places=6)
        lo,hi=wilson(10,10,1.959963984540054)
        self.assertAlmostEqual(hi,1)
        self.assertAlmostEqual(lo,0.7224672,places=6)
