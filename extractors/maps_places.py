"""Maps & Local Places extractor: OpenStreetMap (100% free) + optional BYOK Google Places / Geoapify."""

from __future__ import annotations

import time
from typing import Any, Dict, List, Tuple

import httpx

from core.base import BaseExtractor, ProgressCallback
from core.config import Config
from core.models import ExtractionBundle, ExtractorCategory, ExtractorMeta, FieldSpec

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
GEOAPIFY_URL = "https://api.geoapify.com/v2/places"
GOOGLE_PLACES_TEXT_URL = "https://places.googleapis.com/v1/places:searchText"

# Friendly preset -> OSM tag filter(s)
CATEGORY_TAG_MAP: Dict[str, List[Tuple[str, str]]] = {
    "restaurant": [("amenity", "restaurant")],
    "cafe": [("amenity", "cafe")],
    "hospital": [("amenity", "hospital")],
    "clinic": [("amenity", "clinic"), ("amenity", "doctors")],
    "pharmacy": [("amenity", "pharmacy")],
    "dentist": [("amenity", "dentist")],
    "hotel": [("tourism", "hotel")],
    "school": [("amenity", "school")],
    "university": [("amenity", "university")],
    "gym": [("leisure", "fitness_centre")],
    "bank": [("amenity", "bank")],
    "supermarket": [("shop", "supermarket")],
    "fuel": [("amenity", "fuel")],
    "parking": [("amenity", "parking")],
    "coworking": [("amenity", "coworking_space")],
    "bakery": [("shop", "bakery")],
}


def build_overpass_query(
    bbox: Tuple[float, float, float, float],
    osm_tags: List[Tuple[str, str]],
    limit: int = 100,
) -> str:
    """Builds an Overpass QL query for ``(south, west, north, east)`` bounding box."""
    south, west, north, east = bbox
    clauses = []
    for k, v in osm_tags:
        clauses.append(f'  node["{k}"="{v}"]({south},{west},{north},{east});')
        clauses.append(f'  way["{k}"="{v}"]({south},{west},{north},{east});')
    body = "\n".join(clauses)
    return f"[out:json][timeout:25];\n(\n{body}\n);\nout center tags {max(1, int(limit))};"


def parse_overpass_elements(elements: List[Dict[str, Any]], category_label: str) -> List[Dict[str, Any]]:
    """Normalizes Overpass JSON elements into flat tabular place records."""
    rows: List[Dict[str, Any]] = []
    for el in elements:
        tags = el.get("tags") or {}
        lat = el.get("lat")
        lon = el.get("lon")
        if lat is None and isinstance(el.get("center"), dict):
            lat = el["center"].get("lat")
            lon = el["center"].get("lon")

        addr_parts = [
            tags.get("addr:housenumber", ""),
            tags.get("addr:street", ""),
            tags.get("addr:city", ""),
            tags.get("addr:state", ""),
            tags.get("addr:postcode", ""),
        ]
        address = ", ".join(p for p in addr_parts if p).strip() or tags.get("addr:full", "")
        osm_type = el.get("type", "node")
        osm_id = el.get("id", "")
        rows.append(
            {
                "name": tags.get("name", "(Unnamed)"),
                "category": category_label,
                "address": address,
                "phone": tags.get("phone") or tags.get("contact:phone") or "",
                "email": tags.get("email") or tags.get("contact:email") or "",
                "website": tags.get("website") or tags.get("contact:website") or "",
                "opening_hours": tags.get("opening_hours", ""),
                "cuisine": tags.get("cuisine", ""),
                "latitude": lat,
                "longitude": lon,
                "osm_url": f"https://www.openstreetmap.org/{osm_type}/{osm_id}" if osm_id else "",
                "provider": "openstreetmap",
            }
        )
    return rows


def _parse_category_tags(category: str) -> List[Tuple[str, str]]:
    cat = category.strip().lower()
    if "=" in cat:
        k, v = cat.split("=", 1)
        return [(k.strip(), v.strip())]
    return CATEGORY_TAG_MAP.get(cat, [("amenity", cat)])


class MapsPlacesExtractor(BaseExtractor):
    """Finds local businesses & places using free OpenStreetMap APIs (or optional BYOK providers)."""

    meta = ExtractorMeta(
        id="maps_places",
        name="Maps & Local Places Finder",
        category=ExtractorCategory.MAPS,
        description="Extracts local businesses, clinics, restaurants, shops, and POIs by city or area using 100% free OpenStreetMap (Nominatim + Overpass API), or optional BYOK Google Places / Geoapify.",
        icon="📍",
        requires_api_key=False,
        api_key_note="100% Free with OpenStreetMap (no API key needed)",
        tags=["maps", "openstreetmap", "overpass", "places", "local-leads", "free"],
        fields=[
            FieldSpec(
                name="location",
                label="City or Area",
                field_type="text",
                placeholder="e.g., Austin, TX or Bengaluru, India",
                required=True,
            ),
            FieldSpec(
                name="category",
                label="Place Category (or OSM tag like shop=bakery)",
                field_type="select",
                default="cafe",
                options=list(CATEGORY_TAG_MAP.keys()),
            ),
            FieldSpec(
                name="custom_osm_tag",
                label="Custom OSM Tag Override (Optional, e.g., amenity=library)",
                field_type="text",
                placeholder="key=value",
            ),
            FieldSpec(
                name="provider",
                label="Data Provider",
                field_type="select",
                default="openstreetmap",
                options=["openstreetmap", "geoapify", "google_places"],
                help_text="openstreetmap is free with no key. Others use optional keys from .env.",
            ),
            FieldSpec(
                name="limit",
                label="Max Results",
                field_type="number",
                default=50,
                min_value=1,
                max_value=500,
            ),
        ],
    )

    def run(
        self,
        params: Dict[str, Any],
        config: Config,
        progress_callback: ProgressCallback = None,
    ) -> ExtractionBundle:
        start = time.time()
        location = str(params.get("location", "")).strip()
        if not location:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source="",
                errors=["Please enter a city or area to search."],
            )

        category = str(params.get("custom_osm_tag") or params.get("category") or "cafe").strip()
        provider = str(params.get("provider") or "openstreetmap").strip().lower()
        limit = max(1, min(500, int(params.get("limit", 50))))

        try:
            if provider == "google_places":
                rows = self._run_google_places(location, category, limit, config, progress_callback)
            elif provider == "geoapify":
                rows = self._run_geoapify(location, category, limit, config, progress_callback)
            else:
                rows = self._run_osm(location, category, limit, config, progress_callback)
        except Exception as exc:
            return ExtractionBundle(
                extractor_id=self.meta.id,
                source=f"{category} in {location}",
                errors=[f"{provider} lookup failed: {exc}"],
                elapsed_seconds=time.time() - start,
            )

        if progress_callback:
            progress_callback("Done!", 1.0)

        return ExtractionBundle(
            extractor_id=self.meta.id,
            source=f"{category} in {location} ({provider})",
            datasets={"places": rows},
            metadata={"provider": provider, "location": location, "category": category},
            elapsed_seconds=time.time() - start,
        )

    def _geocode_nominatim(
        self, client: httpx.Client, location: str
    ) -> Tuple[float, float, float, float]:
        resp = client.get(
            NOMINATIM_URL,
            params={"q": location, "format": "json", "limit": 1},
        )
        resp.raise_for_status()
        hits = resp.json()
        if not hits:
            raise ValueError(f"Could not geocode location: '{location}'.")
        # Nominatim boundingbox is [south, north, west, east]
        bb = hits[0]["boundingbox"]
        return (float(bb[0]), float(bb[2]), float(bb[1]), float(bb[3]))

    def _run_osm(
        self,
        location: str,
        category: str,
        limit: int,
        config: Config,
        progress_callback: ProgressCallback,
    ) -> List[Dict[str, Any]]:
        headers = {"User-Agent": config.user_agent()}
        with httpx.Client(headers=headers, follow_redirects=True, timeout=30.0) as client:
            if progress_callback:
                progress_callback(f"Geocoding '{location}' via Nominatim...", 0.25)
            bbox = self._geocode_nominatim(client, location)
            osm_tags = _parse_category_tags(category)
            query = build_overpass_query(bbox, osm_tags, limit=limit)
            if progress_callback:
                progress_callback(f"Querying OpenStreetMap Overpass for '{category}'...", 0.6)
            resp = client.post(OVERPASS_URL, data={"data": query})
            resp.raise_for_status()
            data = resp.json()
        return parse_overpass_elements(data.get("elements", []), category)

    def _run_geoapify(
        self,
        location: str,
        category: str,
        limit: int,
        config: Config,
        progress_callback: ProgressCallback,
    ) -> List[Dict[str, Any]]:
        if not config.geoapify_api_key:
            raise ValueError(
                "GEOAPIFY_API_KEY is not set. Add it to .env or switch provider to 'openstreetmap' (free, no key)."
            )
        headers = {"User-Agent": config.user_agent()}
        with httpx.Client(headers=headers, follow_redirects=True, timeout=25.0) as client:
            if progress_callback:
                progress_callback(f"Geocoding '{location}'...", 0.3)
            south, west, north, east = self._geocode_nominatim(client, location)
            # Geoapify uses rect:lon1,lat1,lon2,lat2
            geo_cat = f"catering.{category}" if category in ("cafe", "restaurant", "bakery") else f"commercial.{category}"
            if progress_callback:
                progress_callback("Querying Geoapify Places API...", 0.65)
            resp = client.get(
                GEOAPIFY_URL,
                params={
                    "categories": geo_cat,
                    "filter": f"rect:{west},{south},{east},{north}",
                    "limit": min(limit, 100),
                    "apiKey": config.geoapify_api_key,
                },
            )
            resp.raise_for_status()
            features = resp.json().get("features", [])
        rows = []
        for f in features:
            props = f.get("properties", {})
            rows.append(
                {
                    "name": props.get("name", "(Unnamed)"),
                    "category": category,
                    "address": props.get("formatted", ""),
                    "phone": (props.get("contact") or {}).get("phone", ""),
                    "email": (props.get("contact") or {}).get("email", ""),
                    "website": props.get("website", ""),
                    "opening_hours": props.get("opening_hours", ""),
                    "cuisine": "",
                    "latitude": props.get("lat"),
                    "longitude": props.get("lon"),
                    "osm_url": "",
                    "provider": "geoapify",
                }
            )
        return rows

    def _run_google_places(
        self,
        location: str,
        category: str,
        limit: int,
        config: Config,
        progress_callback: ProgressCallback,
    ) -> List[Dict[str, Any]]:
        if not config.google_places_api_key:
            raise ValueError(
                "GOOGLE_PLACES_API_KEY is not set. Add it to .env or switch provider to 'openstreetmap' (free, no key)."
            )
        if progress_callback:
            progress_callback("Querying Google Places API (BYOK)...", 0.5)
        headers = {
            "X-Goog-Api-Key": config.google_places_api_key,
            "X-Goog-FieldMask": (
                "places.displayName,places.formattedAddress,places.nationalPhoneNumber,"
                "places.websiteUri,places.rating,places.userRatingCount,places.location,"
                "places.googleMapsUri"
            ),
            "Content-Type": "application/json",
        }
        body = {"textQuery": f"{category} in {location}", "maxResultCount": min(limit, 20)}
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(GOOGLE_PLACES_TEXT_URL, headers=headers, json=body)
            resp.raise_for_status()
            places = resp.json().get("places", [])
        rows = []
        for p in places:
            loc = p.get("location") or {}
            rows.append(
                {
                    "name": (p.get("displayName") or {}).get("text", ""),
                    "category": category,
                    "address": p.get("formattedAddress", ""),
                    "phone": p.get("nationalPhoneNumber", ""),
                    "website": p.get("websiteUri", ""),
                    "rating": p.get("rating", ""),
                    "rating_count": p.get("userRatingCount", ""),
                    "latitude": loc.get("latitude"),
                    "longitude": loc.get("longitude"),
                    "maps_url": p.get("googleMapsUri", ""),
                    "provider": "google_places",
                }
            )
        return rows
