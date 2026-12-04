import unittest

from zion_core.scan_address import CENSUS, EPA, lookup_scan_address


def geocode(zip_code="32601"):
    return {"result": {"addressMatches": [{"addressComponents": {"state": "FL", "zip": zip_code},
                                          "coordinates": {"x": -82.323, "y": 29.652}}]}}


def boundary(pws="FL2010946", source="System Sourced", model=None):
    return {"attributes": {"PWSID": pws, "Symbology_Field": source, "Model_Method": model}}


class AddressLookupTests(unittest.TestCase):
    def lookup(self, api, expected_calls=(CENSUS, EPA), geo=None):
        calls = []
        def transport(url, params):
            calls.append(url)
            if url == CENSUS:
                return geocode() if geo is None else geo
            self.assertEqual(params["geometryType"], "esriGeometryPoint")
            self.assertNotIn("street", params)
            return api
        out = lookup_scan_address("200 E University Ave", "32601", ["FL2010946"], get_json=transport)
        self.assertEqual(tuple(calls), expected_calls)
        return out

    def test_system_sourced_matching_zip_suggests_provider_not_connection(self):
        result = self.lookup({"features": [boundary(), boundary()]})
        self.assertEqual((result.status, result.pwsid), ("map_match", "FL2010946"))
        self.assertIn("not confirmed", result.reason)

    def test_modeled_overlap_and_zip_mismatch_do_not_select(self):
        for rows in ([boundary(model="modeled")],
                     [boundary(), boundary("FL2010001")],
                     [boundary("FL2010001")],
                     [{"attributes": {"PWSID": "FL2010946", "Symbology_Field": "System Sourced"}}]):
            with self.subTest(rows=rows):
                out = self.lookup({"features": rows})
                self.assertEqual((out.status, out.pwsid), ("needs_confirmation", None))

    def test_empty_map_does_not_claim_well(self):
        result = self.lookup({"features": []})
        self.assertEqual((result.status, result.pwsid), ("no_mapped_system", None))

    def test_wrong_zip_and_ambiguous_geocode_do_not_call_epa(self):
        result = self.lookup({}, (CENSUS,), geocode("32608"))
        self.assertEqual(result.status, "needs_address")
        result = self.lookup({}, (CENSUS,), {"result": {"addressMatches": [{}, {}]}})
        self.assertEqual(result.status, "needs_address")

    def test_invalid_response_or_outage_never_selects(self):
        for api in ({}, {"error": {}}, {"features": [boundary()], "exceededTransferLimit": True}):
            self.assertEqual(self.lookup(api).status, "source_unavailable")
        def failed(*args):
            raise TimeoutError()
        self.assertEqual(lookup_scan_address("200 E University Ave", "32601", ["FL2010946"],
                                              get_json=failed).status, "source_unavailable")

    def test_no_address_or_candidates_performs_no_lookup(self):
        def unexpected(*args):
            self.fail("Network should not be called")
        self.assertEqual(lookup_scan_address("", "32601", ["FL2010946"],
                                              get_json=unexpected).status, "needs_address")
        self.assertEqual(lookup_scan_address("200 E University Ave", "32601", [],
                                              get_json=unexpected).status, "needs_confirmation")
