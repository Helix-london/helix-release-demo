import unittest
from service import invoice_ready

class HandoverTests(unittest.TestCase):
    def test_empty_contract_waits(self):
        self.assertFalse(invoice_ready([]))

    def test_unsigned_site_blocks_invoice(self):
        self.assertFalse(invoice_ready(["signed", "pending", "signed"]))

    def test_three_signatures_unlock_invoice(self):
        self.assertTrue(invoice_ready(["signed"] * 3))


class ReleaseSignalTests(unittest.TestCase):
    def test_only_json_boolean_from_expected_release_is_accepted(self):
        from drill import read_signal

        for field in ("ready", "invoice_ready"):
            for value in (True, False):
                with self.subTest(field=field, value=value):
                    self.assertIs(read_signal({"release": "stable", field: value}, field, "stable"), value)
            for response in (
                {"release": "stable", field: 1}, {"release": "stable", field: 0},
                {"release": "stable", field: "false"}, {"release": "stable", field: None},
                {"release": "candidate", field: True}, {"release": "stable"},
                {"release": "stable", field: True, "unexpected": True}, [],
            ):
                with self.subTest(field=field, response=response), self.assertRaises(RuntimeError):
                    read_signal(response, field, "stable")
