"""Fetch public list-price candidates; never assert an unverified price."""

from datetime import datetime, timezone
from decimal import Decimal
from itertools import islice

import httpx

from ..state import Component, PriceRequest, Provider


def candidates(provider: Provider, component: Component | PriceRequest) -> dict:
    result = {
        "service": component.service,
        "region": component.region,
        "quantity": component.quantity,
        "unit": component.unit,
        "method": component.pricing_explanation,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "candidates": [],
        "status": "No matching list prices found; estimate unavailable.",
    }
    try:
        if provider == "Azure":
            service = component.pricing_search.replace("'", "''")
            region = component.region.replace("'", "''")
            query = f"serviceName eq '{service}' and armRegionName eq '{region}' and priceType eq 'Consumption'"
            response = httpx.get("https://prices.azure.com/api/retail/prices", params={"$filter": query}, timeout=30)
            response.raise_for_status()
            for item in response.json().get("Items", [])[:5]:
                result["candidates"].append({"sku": item.get("skuName"), "meter": item.get("meterName"),
                                             "unit": item.get("unitOfMeasure"), "price": item.get("retailPrice"),
                                             "currency": item.get("currencyCode"), "tier_start": item.get("tierMinimumUnits"),
                                             "source": str(response.url)})
        elif provider == "AWS":
            import boto3
            import json

            client = boto3.client("pricing", region_name="us-east-1")
            response = client.get_products(
                ServiceCode=component.pricing_search,
                Filters=[{"Type": "TERM_MATCH", "Field": "regionCode", "Value": component.region}],
                MaxResults=10,
            )
            for raw in response["PriceList"]:
                product = json.loads(raw)
                for term in product.get("terms", {}).get("OnDemand", {}).values():
                    for dimension in term.get("priceDimensions", {}).values():
                        result["candidates"].append({"sku": product["product"]["sku"], "meter": dimension.get("description"),
                                                     "unit": dimension.get("unit"), "price": dimension.get("pricePerUnit", {}).get("USD"),
                                                     "tier_start": dimension.get("beginRange"), "tier_end": dimension.get("endRange"),
                                                     "currency": "USD", "source": "AWS Price List Query API"})
                if len(result["candidates"]) >= 5:
                    break
            result["candidates"] = result["candidates"][:5]
        else:
            from google.cloud import billing_v1

            client = billing_v1.CloudCatalogClient()
            service = next((s for s in client.list_services(timeout=30)
                            if s.display_name.casefold() == component.pricing_search.casefold()), None)
            if service:
                for sku in islice(client.list_skus(parent=service.name, timeout=30), 500):
                    if component.region not in sku.service_regions or not sku.pricing_info:
                        continue
                    expression = sku.pricing_info[-1].pricing_expression
                    if not expression.tiered_rates:
                        continue
                    money = expression.tiered_rates[0].unit_price
                    price = Decimal(money.units) + Decimal(money.nanos) / Decimal(1_000_000_000)
                    result["candidates"].append({"sku": sku.sku_id, "meter": sku.description,
                                                 "unit": expression.usage_unit, "price": str(price),
                                                 "tier_start": expression.tiered_rates[0].start_usage_amount,
                                                 "currency": money.currency_code, "source": "Google Cloud Billing Catalog API"})
                    if len(result["candidates"]) == 5:
                        break
        if result["candidates"]:
            result["status"] = "Candidate list prices only; select the correct SKU, tier, unit and usage before calculating a total."
            for candidate in result["candidates"]:
                if (candidate.get("price") is not None
                        and str(candidate.get("unit", "")).casefold() == component.unit.casefold()):
                    candidate["illustrative_monthly_cost"] = str(Decimal(str(candidate["price"])) * Decimal(str(component.quantity)))
                    candidate["estimate_note"] = "Assumes monthly quantity and a single linear rate; verify SKU, tiers, currency, taxes and discounts."
    except Exception as exc:
        result["status"] = f"Pricing lookup failed ({type(exc).__name__}): {exc}"
    return result
