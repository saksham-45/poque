import unittest
from decimal import Decimal
from test import config
from test.config import BaseExtensionTest, BaseCTypesTest

class BugTests():
    @classmethod
    def setUpClass(cls):
        cls.cn = cls.poque.Conn(config.conninfo())

    @classmethod
    def tearDownClass(cls):
        cls.cn.finish()

    def test_text_array_null_prefix(self):
        # Test if "NULLIFY" is incorrectly treated as NULL in text format
        if self.poque is config.poque.ctypes:
            raise unittest.SkipTest("Ctypes doesn't support text array parsing")
        res = self.cn.execute("SELECT '{NULL,NULLIFY,NULL}'::text[]", result_format=0)
        val = res.getvalue(0, 0)
        self.assertEqual(val, [None, 'NULLIFY', None])

    def test_numeric_large_precision(self):
        # Test very large numeric
        large_num = Decimal('1' * 1000 + '.' + '1' * 1000)
        try:
            res = self.cn.execute("SELECT $1::numeric", (large_num,))
            val = res.getvalue(0, 0)
            self.assertEqual(val, large_num)
        except self.poque.Error as e:
            # It's okay if Postgres rejects it, but it shouldn't crash
            print(f"Postgres rejected large numeric: {e}")

    def test_numeric_negative_exponent(self):
        # Test numeric with large negative exponent
        num = Decimal('1e-1000')
        res = self.cn.execute("SELECT $1::numeric", (num,))
        val = res.getvalue(0, 0)
        self.assertEqual(val.normalize(), num.normalize())

    def test_deeply_nested_list_error(self):
        # Test that 7-dimensional list raises ValueError, not crash
        deep_list = [[[[[[[1]]]]]]]
        with self.assertRaises(ValueError):
            self.cn.execute("SELECT $1::int4[]", (deep_list,))

    def test_parameter_error_leak(self):
        # Trigger an error during parameter processing (e.g. invalid type)
        # We can't easily detect the leak here but we can at least exercise the path
        class Uncooperative:
            def __str__(self):
                raise ValueError("No")
        
        for _ in range(100):
            try:
                self.cn.execute("SELECT $1", (Uncooperative(),))
            except ValueError:
                pass

    def test_notice_warning(self):
        # Trigger a notice and check for warning
        self.cn.execute("SET client_min_messages TO notice")
        res = self.cn.execute("DO $$ BEGIN RAISE NOTICE 'test warning'; END $$;")
        with self.assertWarns(self.poque.Warning):
            res.fname(0)

class BugTestsExtension(BaseExtensionTest, BugTests, unittest.TestCase):
    pass

class BugTestsCtypes(BaseCTypesTest, BugTests, unittest.TestCase):
    pass

if __name__ == '__main__':
    unittest.main()
