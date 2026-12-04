import unittest
import test_app

class IndexAPITest(unittest.TestCase):
    def test_admin_rebuild(self):
        case=test_app.HTTPTest(methodName="test_end_to_end")
        case.setUp()
        try:
            case.call("/api/demo",{})
            self.assertEqual(case.call("/api/search-index",token=case.viewer)[0],403)
            self.assertEqual(case.call("/api/search-index",{"confirm_rebuild":True},token=case.researcher)[0],403)
            self.assertEqual(case.call("/api/search-index",{"confirm_rebuild":False})[0],400)
            status,report=case.call("/api/search-index",{"confirm_rebuild":True})
            self.assertEqual(status,200)
            self.assertEqual(report["indexed_count"],3)
            self.assertTrue(report["coverage_matches"])
            self.assertEqual(case.call("/api/search-index")[1],report)
        finally:
            case.tearDown()
