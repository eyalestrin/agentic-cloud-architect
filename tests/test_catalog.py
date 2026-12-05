import json
import sys
from types import SimpleNamespace

import boto3
import httpx
import pytest
from google.cloud import billing_v1

from src.tools import catalog


def test_catalog_cli_still_exports_without_model_configuration(tmp_path, monkeypatch, capsys):
    from src import cli

    output = tmp_path / "services.jsonl"
    monkeypatch.setattr(sys, "argv", ["cloud-architect", "fetch-services", "--provider", "azure",
                                     "--output", str(output)])
    monkeypatch.setattr(cli.catalog, "export", lambda kind, provider, path, **kwargs: 3)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    cli.main()
    assert f"Saved 3 records to {output}" in capsys.readouterr().out


def test_azure_pagination_and_deduplication(monkeypatch):
    seen = []

    def handler(request):
        seen.append(str(request.url))
        if len(seen) == 1:
            return httpx.Response(200, json={
                "Items": [{"serviceId": "1", "serviceName": "Compute", "serviceFamily": "Compute"}],
                "NextPageLink": "https://prices.azure.com:443/api/retail/prices?$skip=1000",
            })
        return httpx.Response(200, json={
            "Items": [{"serviceId": "1", "serviceName": "Compute"},
                      {"serviceId": "2", "serviceName": "Storage"}],
            "NextPageLink": None,
        })

    real_client = httpx.Client
    monkeypatch.setattr(catalog.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handler)))
    assert [item["name"] for item in catalog.services("azure")] == ["Compute", "Storage"]
    assert len(seen) == 2
    assert "$skip=1000" in seen[1]


def test_azure_price_filter_and_unsafe_next_link(monkeypatch):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"Items": [], "NextPageLink": "https://evil.example/next"})

    real_client = httpx.Client
    monkeypatch.setattr(catalog.httpx, "Client", lambda **kwargs: real_client(transport=httpx.MockTransport(handler)))
    with pytest.raises(ValueError, match="unsafe pagination"):
        list(catalog.prices("azure", "O'Brien", "eastus"))
    assert requests[0].url.params["$filter"] == "serviceName eq 'O''Brien' and armRegionName eq 'eastus'"


def test_aws_paginators_preserve_price_records(monkeypatch):
    calls = []

    class Client:
        def get_paginator(self, operation):
            def paginate(**kwargs):
                calls.append((operation, kwargs))
                if operation == "describe_services":
                    return iter([{"Services": [{"ServiceCode": "One"}]},
                                 {"Services": [{"ServiceCode": "Two", "AttributeNames": ["regionCode"]}]}])
                return iter([{"PriceList": [json.dumps({"product": {"sku": "one"}, "terms": {"OnDemand": {}}})]},
                             {"PriceList": [json.dumps({"product": {"sku": "two"}})]}])
            return SimpleNamespace(paginate=paginate)

    monkeypatch.setattr(boto3, "client", lambda *args, **kwargs: Client())
    assert [item["id"] for item in catalog.services("aws")] == ["One", "Two"]
    assert [item["product"]["sku"] for item in catalog.prices("aws", "One", "us-east-1")] == ["one", "two"]
    assert calls[-1][1]["Filters"][0]["Value"] == "us-east-1"


def test_gcp_service_id_prices_preserve_tiers(monkeypatch):
    class Client:
        def list_services(self, **kwargs):
            return iter([SimpleNamespace(name="services/abc", display_name="Compute")])

        def list_skus(self, **kwargs):
            assert kwargs["parent"] == "services/abc"
            return iter([
                billing_v1.Sku(sku_id="regional", service_regions=["us-central1"],
                               pricing_info=[{"pricing_expression": {"usage_unit": "h",
                                              "tiered_rates": [{"unit_price": {"currency_code": "USD", "nanos": 500000000}}]}}]),
                billing_v1.Sku(sku_id="other", service_regions=["europe-west1"]),
            ])

    monkeypatch.setattr(billing_v1, "CloudCatalogClient", Client)
    assert list(catalog.services("gcp")) == [{"id": "services/abc", "name": "Compute"}]
    items = list(catalog.prices("gcp", "services/abc", "us-central1"))
    assert len(items) == 1
    assert items[0]["sku_id"] == "regional"
    assert items[0]["pricing_info"][0]["pricing_expression"]["tiered_rates"][0]["unit_price"]["nanos"] == 500000000


def test_export_replaces_only_after_complete_fetch(tmp_path, monkeypatch):
    destination = tmp_path / "prices.jsonl"
    destination.write_text("previous")

    def incomplete(*args):
        yield {"sku": "partial"}
        raise RuntimeError("API unavailable")

    monkeypatch.setattr(catalog, "prices", incomplete)
    with pytest.raises(RuntimeError, match="API unavailable"):
        catalog.export("prices", "aws", destination, service="AmazonEC2", region="us-east-1")
    assert destination.read_text() == "previous"
    assert list(tmp_path.iterdir()) == [destination]

    monkeypatch.setattr(catalog, "prices", lambda *args: iter([{"sku": "complete"}]))
    assert catalog.export("prices", "aws", destination, service="AmazonEC2", region="us-east-1") == 1
    metadata, record = map(json.loads, destination.read_text().splitlines())
    assert metadata["service"] == "AmazonEC2"
    assert metadata["region"] == "us-east-1"
    assert metadata["retrieved_at"]
    assert record["data"] == {"sku": "complete"}


def test_empty_prices_are_not_saved(tmp_path, monkeypatch):
    monkeypatch.setattr(catalog, "prices", lambda *args: iter([]))
    with pytest.raises(ValueError, match="no matching records"):
        catalog.export("prices", "gcp", tmp_path / "empty.jsonl", service="s", region="r")
    assert not list(tmp_path.iterdir())
