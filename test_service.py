import unittest
from service import invoice_ready

class HandoverTests(unittest.TestCase):
    def test_empty_contract_waits(self):
        self.assertFalse(invoice_ready([]))

    def test_unsigned_site_blocks_invoice(self):
        self.assertFalse(invoice_ready(["signed", "pending", "signed"]))

    def test_three_signatures_unlock_invoice(self):
        self.assertTrue(invoice_ready(["signed"] * 3))
