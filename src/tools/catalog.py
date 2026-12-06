"""Export current provider billing catalogs without truncating pagination."""

import json
import os
import tempfile
from collections.abc import Generator, Iterator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal
from urllib.parse import urlparse

import httpx

Cloud = Literal["aws", "azure", "gcp"]
AZURE_URL = "https://prices.azure.com/api/retail/prices"


def azure_items(service: str = "", region: str = "") -> Generator[dict[str, Any], None, None]:
    filters = []
    if service:
        filters.append("serviceName eq '" + service.replace("'", "''") + "'")
    if region:
        filters.append("armRegionName eq '" + region.replace("'", "''") + "'")
    params = {"$filter": " and ".join(filters)} if filters else None
    url: str | None = AZURE_URL
    seen = set()
    with httpx.Client(timeout=60) as client:
        while url:
            parsed = urlparse(url)
            if parsed.scheme != "https" or parsed.hostname != "prices.azure.com" or parsed.port not in (None, 443) or parsed.username or parsed.password:
                raise ValueError("Azure returned an unsafe pagination URL")
            if url in seen:
                raise ValueError("Azure returned a repeated pagination URL")
            seen.add(url)
            response = client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            yield from data["Items"]
            url = data.get("NextPageLink")
            params = None


def services(provider: Cloud) -> Generator[dict[str, Any], None, None]:
    if provider == "aws":
        import boto3

        client = boto3.client("pricing", region_name="us-east-1")
        for page in client.get_paginator("describe_services").paginate():
            for service in page["Services"]:
                yield {"id": service["ServiceCode"], "attributes": service.get("AttributeNames", [])}
    elif provider == "azure":
        seen: set[tuple[str, str]] = set()
        for item in azure_items():
            key = (item["serviceId"], item["serviceName"])
            if key not in seen:
                seen.add(key)
                yield {"id": key[0], "name": key[1], "family": item.get("serviceFamily")}
    elif provider == "gcp":
        from google.cloud import billing_v1

        for service in billing_v1.CloudCatalogClient().list_services(timeout=60):
            yield {"id": service.name, "name": service.display_name}
    else:
        raise ValueError(f"Unknown provider: {provider}")


def prices(provider: Cloud, service: str, region: str) -> Iterator[dict[str, Any]]:
    if provider == "aws":
        import boto3

        client = boto3.client("pricing", region_name="us-east-1")
        for page in client.get_paginator("get_products").paginate(
            ServiceCode=service,
            Filters=[{"Type": "TERM_MATCH", "Field": "regionCode", "Value": region}],
        ):
            for product in page["PriceList"]:
                yield json.loads(product)
    elif provider == "azure":
        yield from azure_items(service, region)
    elif provider == "gcp":
        from google.cloud import billing_v1
        from google.protobuf.json_format import MessageToDict

        client = billing_v1.CloudCatalogClient()
        matches = [item for item in client.list_services(timeout=60)
                   if item.name == service or item.display_name.casefold() == service.casefold()]
        if len(matches) != 1:
            raise ValueError(f"Expected one GCP service matching {service!r}; found {len(matches)}. Use a service ID.")
        for sku in client.list_skus(parent=matches[0].name, timeout=60):
            if region in sku.service_regions:
                yield MessageToDict(billing_v1.Sku.pb(sku), preserving_proto_field_name=True)
    else:
        raise ValueError(f"Unknown provider: {provider}")


def export(kind: Literal["services", "prices"], provider: Cloud, output: Path, *,
           service: str = "", region: str = "") -> int:
    if kind == "prices" and (not service.strip() or not region.strip()):
        raise ValueError("Both service and region are required for pricing.")
    if kind not in {"services", "prices"}:
        raise ValueError(f"Unknown export kind: {kind}")
    output = output.expanduser()
    output.parent.mkdir(parents=True, exist_ok=True)
    metadata = {
        "type": "metadata", "kind": kind, "provider": provider,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "service": service or None, "region": region or None,
    }
    count = 0
    temporary: str | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent,
                                         prefix=".catalog-", suffix=".tmp", delete=False) as handle:
            temporary = handle.name
            handle.write(json.dumps(metadata, ensure_ascii=False) + "\n")
            records = services(provider) if kind == "services" else prices(provider, service, region)
            for record in records:
                handle.write(json.dumps({"type": "record", "data": record}, ensure_ascii=False) + "\n")
                count += 1
            if not count:
                raise ValueError("The API returned no matching records; check the service and region.")
        os.replace(temporary, output)
        temporary = None
    finally:
        if temporary is not None:
            Path(temporary).unlink(missing_ok=True)
    return count
