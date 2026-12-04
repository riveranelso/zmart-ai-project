"""Unwired, read-only SCAN prototype: address -> probable public water system."""

from dataclasses import dataclass
import json
import math
import re
from urllib.parse import urlencode
from urllib.request import urlopen

from .scan_water import normalize_zip

CENSUS = "https://geocoding.geo.census.gov/geocoder/locations/address"
EPA = ("https://services.arcgis.com/cJ9YHowT8TU7DUyn/arcgis/rest/services/"
       "Water_System_Boundaries/FeatureServer/0/query")
EPA_SOURCE = "https://www.epa.gov/ground-water-and-drinking-water/public-water-system-service-areas"
PWS = re.compile(r"FL[0-9]{7}", re.ASCII)


@dataclass(frozen=True)
class AddressMatch:
    status: str
    pwsid: str | None = None
    candidates: tuple[str, ...] = ()
    source: str | None = None
    reason: str = ""


def _json_get(endpoint, params):
    with urlopen(endpoint + "?" + urlencode(params), timeout=5) as response:
        blob = response.read(262145)
        if len(blob) > 262144:
            raise ValueError("Unexpected response size")
        return json.loads(blob)


def lookup_scan_address(street, zip_code, zip_candidates, *, get_json=_json_get):
    """Return map evidence, never an independently verified property connection."""
    zip_code = normalize_zip(zip_code)
    if (not isinstance(street, str) or len(street) > 140 or
            not re.match(r"^[0-9]+[A-Za-z]?\s+\S", street.strip()) or
            not street.isprintable()):
        return AddressMatch("needs_address", reason="A Florida street address is required.")
    if not isinstance(zip_candidates, (list, tuple, set, frozenset)):
        raise ValueError("SCAN_ADDRESS_CANDIDATES_INVALID")
    if any(not isinstance(p, str) or not PWS.fullmatch(p) for p in zip_candidates):
        raise ValueError("SCAN_ADDRESS_CANDIDATES_INVALID")
    if not zip_candidates:
        return AddressMatch("needs_confirmation", reason="No independently sourced ZIP candidates.")
    try:
        geocode = get_json(CENSUS, dict(street=street.strip(), state="FL", zip=zip_code,
                                      benchmark="Public_AR_Current", format="json"))
        matches = geocode["result"]["addressMatches"]
        if not isinstance(matches, list) or len(matches) != 1:
            return AddressMatch("needs_address", reason="No unique Census match.")
        geo = matches[0]
        parts = geo["addressComponents"]
        if parts.get("state") != "FL" or parts.get("zip") != zip_code:
            return AddressMatch("needs_address", reason="Census returned a different state or ZIP.")
        lon, lat = geo["coordinates"]["x"], geo["coordinates"]["y"]
        if (type(lon) not in (int, float) or type(lat) not in (int, float) or
                not all(map(math.isfinite, (lon, lat))) or
                not (-88 <= lon <= -79 and 24 <= lat <= 32)):
            return AddressMatch("needs_address", reason="No usable Florida coordinate.")
        api = get_json(EPA, dict(geometry=f"{lon},{lat}", geometryType="esriGeometryPoint",
                                spatialRel="esriSpatialRelIntersects", inSR=4326,
                                outFields="PWSID,Symbology_Field,Model_Method",
                                returnGeometry="false", f="json"))
        if "error" in api or api.get("exceededTransferLimit"):
            return AddressMatch("source_unavailable", reason="Incomplete EPA response.")
        rows = api["features"]
        if not isinstance(rows, list):
            raise ValueError("Unexpected EPA response")
        evidence = {}
        for row in rows:
            a = row["attributes"]
            pws = a.get("PWSID")
            if not isinstance(pws, str) or not PWS.fullmatch(pws):
                return AddressMatch("needs_confirmation", source=EPA_SOURCE,
                                    reason="EPA returned a boundary with an unknown system ID.")
            sourced = (a.get("Symbology_Field") == "System Sourced" and
                       "Model_Method" in a and a["Model_Method"] in (None, ""))
            evidence[pws] = evidence.get(pws, True) and sourced
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return AddressMatch("source_unavailable", reason="Could not verify both public sources.")
    candidates = tuple(sorted(evidence))
    if not candidates:
        return AddressMatch("no_mapped_system", source=EPA_SOURCE,
                            reason="No map boundary; this does not establish a private well.")
    if len(candidates) == 1 and evidence[candidates[0]] and candidates[0] in zip_candidates:
        return AddressMatch("map_match", candidates[0], candidates, EPA_SOURCE,
                            "System-sourced coverage; property connection is not confirmed.")
    return AddressMatch("needs_confirmation", candidates=candidates, source=EPA_SOURCE,
                        reason="Map coverage is modeled, overlapping, or differs from ZIP evidence.")
