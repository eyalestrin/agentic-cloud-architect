import zipfile
import shutil

import pytest
from fastapi.testclient import TestClient

from src.state import Component, Design, TerraformFiles
from src.tools.diagram_tool import available_icons, render_diagram
from src.tools.pricing import candidates
from src.tools.terraform_tool import write_terraform
from src.web.server import app


def test_terraform_writes_only_expected_files(tmp_path, monkeypatch):
    monkeypatch.setattr("src.tools.terraform_tool.shutil.which", lambda _: None)
    files = TerraformFiles(main_tf='resource "example" "x" {}\n', variables_tf='variable "x" {}\n',
                           outputs_tf='output "x" { value = "x" }\n', versions_tf="terraform {}\n")
    result = write_terraform(files, tmp_path)
    assert "not installed" in result["status"]
    with zipfile.ZipFile(tmp_path / "terraform.zip") as archive:
        assert set(archive.namelist()) == {"main.tf", "variables.tf", "outputs.tf", "versions.tf"}


def test_diagram_rejects_non_provider_import(tmp_path):
    design = Design.model_validate({
        "summary": "", "framework_assessment": "", "sources": [], "edges": [],
        "components": [{"id": "x", "label": "x", "icon_module": "os.path", "icon_class": "join",
                        "service": "x", "region": "x", "quantity": 1, "unit": "x",
                        "pricing_search": "x", "pricing_explanation": "x"}],
    })
    with pytest.raises(ValueError, match="Invalid provider icon"):
        render_diagram("AWS", design, tmp_path)


def test_design_gets_real_provider_icons_for_identity_platform(tmp_path, monkeypatch):
    from src import agent

    icons = available_icons("GCP")
    assert "IdentityPlatform" not in icons["diagrams.gcp.security"]
    assert "Iam" in icons["diagrams.gcp.security"]
    state = {
        "request": {}, "evaluation": {}, "provider": "GCP", "official_sources": {}, "reference_status": "",
        "comparison_review": {},
        **{f"{p}_{key}": {} for p in ("aws", "azure", "gcp") for key in ("services", "regions", "opinion", "prices")},
    }
    component = {"id": "identity", "label": "Identity Platform", "icon_module": "diagrams.gcp.security",
                 "icon_class": "IdentityPlatform", "service": "Identity Platform", "region": "global",
                 "quantity": 1, "unit": "users", "pricing_search": "Identity Platform", "pricing_explanation": "users"}
    design = Design.model_validate({"summary": "", "framework_assessment": "", "sources": [], "edges": [],
                                    "components": [component]})
    with pytest.raises(ValueError, match="Invalid provider icon: diagrams.gcp.security.IdentityPlatform"):
        render_diagram("GCP", design, tmp_path)

    def generate(skill, payload, schema):
        assert payload["available_diagram_icons"] == icons
        assert "IdentityPlatform" in payload["previous_diagram_error"]
        return Design.model_validate({"summary": "", "framework_assessment": "", "sources": [], "edges": [],
                                      "components": [component]})

    monkeypatch.setattr(agent.llm, "ask", generate)
    state["diagram_error"] = "Invalid provider icon: diagrams.gcp.security.IdentityPlatform"
    result = agent.design(state)
    corrected = Design.model_validate(result["design"])
    assert corrected.components[0].icon_class == "Iam"
    assert corrected.components[0].service == "Identity Platform"
    assert "IAM icon" in result["diagram_warnings"][0]
    if shutil.which("dot") is not None:
        assert render_diagram("GCP", corrected, tmp_path).read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.skipif(shutil.which("dot") is None, reason="Graphviz not installed")
def test_renders_real_png(tmp_path):
    design = Design.model_validate({
        "summary": "Example", "framework_assessment": "Example", "sources": [], "edges": [],
        "components": [{"id": "app", "label": "Application", "icon_module": "diagrams.aws.compute",
                        "icon_class": "EC2", "service": "EC2", "region": "us-east-1",
                        "quantity": 730, "unit": "Hrs", "pricing_search": "AmazonEC2",
                        "pricing_explanation": "instance-hours"}],
    })
    output = render_diagram("AWS", design, tmp_path / "output folder")
    assert output.read_bytes().startswith(b"\x89PNG\r\n\x1a\n")


def test_api_rejects_path_traversal_and_cross_origin(monkeypatch):
    monkeypatch.setattr("src.web.server.bridge_config", lambda: ("bridge", "token"))
    client = TestClient(app, headers={"Authorization": "Bearer token"})
    assert client.get("/api/artifacts/not-a-uuid/architecture.png").status_code == 400
    assert client.post("/api/sessions", json={}, headers={"Origin": "https://evil.example"}).status_code == 403


def test_price_estimate_requires_matching_units(monkeypatch):
    class Response:
        url = "https://prices.azure.com/api/retail/prices"

        def raise_for_status(self):
            pass

        def json(self):
            return {"Items": [
                {"skuName": "A", "meterName": "Compute", "unitOfMeasure": "1 Hour",
                 "retailPrice": 0.1, "currencyCode": "USD", "tierMinimumUnits": 0},
                {"skuName": "B", "meterName": "Other", "unitOfMeasure": "1 GB",
                 "retailPrice": 0.2, "currencyCode": "USD", "tierMinimumUnits": 0},
            ]}

    monkeypatch.setattr("src.tools.pricing.httpx.get", lambda *args, **kwargs: Response())
    component = Component(id="vm", label="VM", icon_module="diagrams.azure.compute",
                          icon_class="VM", service="Virtual Machines", region="eastus",
                          quantity=100, unit="1 Hour", pricing_search="Virtual Machines",
                          pricing_explanation="100 instance-hours")
    prices = candidates("Azure", component)["candidates"]
    assert float(prices[0]["illustrative_monthly_cost"]) == 10
    assert "illustrative_monthly_cost" not in prices[1]
