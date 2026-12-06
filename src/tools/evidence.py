"""Bounded provider catalog and region evidence for an assessment."""

from contextlib import closing
from datetime import datetime, timezone
from itertools import islice

import boto3
import httpx
from botocore.exceptions import BotoCoreError, ClientError
from google.api_core.exceptions import GoogleAPIError
from google.auth.exceptions import GoogleAuthError
from google.cloud import billing_v1

from ..state import PriceRequest, Provider
from . import catalog

LIMIT = 100


def _result(source: str, items: list, *, partial: bool, note: str) -> dict:
    return {
        "source": source, "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "items": items, "partial": partial, "note": note, "error": None,
    }


def _failure(source: str, error: Exception) -> dict:
    return {
        "source": source, "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "items": [], "partial": True, "note": "Evidence unavailable; do not infer availability.",
        "error": f"{type(error).__name__}: {error}",
    }


def services(provider: Provider, queries: list[PriceRequest]) -> dict:
    source = {"AWS": "AWS Price List DescribeServices", "Azure": "Azure Retail Prices",
              "GCP": "Google Cloud Billing Catalog list services"}[provider]
    try:
        if not queries:
            return _result(source, [], partial=True, note="No preliminary services were proposed; nothing was checked.")
        if provider == "Azure":
            records = []
            for name in dict.fromkeys(query.pricing_search for query in queries):
                with closing(catalog.azure_items(service=name)) as pages:
                    item = next(pages, None)
                if item:
                    records.append({"id": item.get("serviceId"), "name": item.get("serviceName")})
        else:
            cloud: catalog.Cloud = "aws" if provider == "AWS" else "gcp"
            wanted = {query.pricing_search.casefold() for query in queries}
            with closing(catalog.services(cloud)) as pages:
                records = [item for item in islice(pages, 1000)
                           if str(item.get("id" if provider == "AWS" else "name", "")).casefold() in wanted]
        result = _result(source, records, partial=True,
                         note="Targeted, bounded billing-catalog lookup; missing entries are not proof of unavailability.")
        observed = {str(item.get("id" if provider == "AWS" else "name", "")).casefold() for item in records}
        result["not_observed"] = [query.pricing_search for query in queries if query.pricing_search.casefold() not in observed]
        return result
    except (httpx.HTTPError, BotoCoreError, ClientError, GoogleAPIError, GoogleAuthError, OSError, ValueError) as exc:
        return _failure(source, exc)


def regions(provider: Provider, queries: list[PriceRequest]) -> dict:
    source = {"AWS": "AWS EC2 DescribeRegions", "Azure": "Azure Retail Prices",
              "GCP": "Google Cloud Billing Catalog service SKUs"}[provider]
    try:
        if not queries:
            return _result(source, [], partial=True, note="No preliminary regions were proposed; nothing was checked.")
        wanted = {query.region for query in queries}
        if provider == "AWS":
            response = boto3.client("ec2", region_name="us-east-1").describe_regions(AllRegions=True)
            items = [{"id": item["RegionName"], "opt_in_status": item.get("OptInStatus")}
                     for item in response["Regions"] if item["RegionName"] in wanted]
            result = _result(source, items, partial=True,
                             note="Targeted EC2 regions, not proof that any particular service is available.")
            result["not_observed"] = sorted(wanted - {item["id"] for item in items})
            return result
        if provider == "Azure":
            observed = set()
            for query in queries:
                with closing(catalog.azure_items(service=query.pricing_search, region=query.region)) as pages:
                    observed.update(item["armRegionName"] for item in islice(pages, LIMIT) if item.get("armRegionName"))
            items = sorted(observed)
        else:
            client = billing_v1.CloudCatalogClient()
            names = {query.pricing_search.casefold() for query in queries}
            services = [item for item in islice(client.list_services(timeout=30, retry=None), 1000)
                        if item.display_name.casefold() in names]
            items = sorted({region for service in services
                            for sku in islice(client.list_skus(parent=service.name, timeout=30, retry=None), LIMIT)
                            for region in sku.service_regions if region in wanted})
        result = _result(source, items, partial=True,
                         note="Targeted regions observed in a bounded billing sample; missing entries do not prove unavailability.")
        result["not_observed"] = sorted(wanted - set(items))
        return result
    except (httpx.HTTPError, BotoCoreError, ClientError, GoogleAPIError, GoogleAuthError, OSError, ValueError) as exc:
        return _failure(source, exc)
