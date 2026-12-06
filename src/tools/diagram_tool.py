import importlib
import inspect
import pkgutil
from functools import lru_cache
from pathlib import Path

from diagrams import Diagram, Edge as DiagramEdge
from diagrams import Node

from ..state import Design, Provider


@lru_cache(maxsize=3)
def available_icons(provider: Provider) -> dict[str, list[str]]:
    package_name = {"AWS": "diagrams.aws", "Azure": "diagrams.azure", "GCP": "diagrams.gcp"}[provider]
    package = importlib.import_module(package_name)
    result = {}
    for info in pkgutil.iter_modules(package.__path__):
        module_name = f"{package_name}.{info.name}"
        module = importlib.import_module(module_name)
        names = [
            name for name, icon in inspect.getmembers(module, inspect.isclass)
            if not name.startswith("_") and issubclass(icon, Node)
            and icon.__module__.startswith(f"{package_name}.")
        ]
        if names:
            result[module_name] = names
    return result


def resolve_icon_fallbacks(provider: Provider, design: Design) -> tuple[Design, list[str]]:
    icons = available_icons(provider)
    warnings = []
    components = []
    for component in design.components:
        if (provider == "GCP" and component.icon_module == "diagrams.gcp.security"
                and component.icon_class == "IdentityPlatform"
                and "IdentityPlatform" not in icons.get(component.icon_module, [])
                and "Iam" in icons.get(component.icon_module, [])):
            warnings.append(
                f"{component.label}: Google Cloud Identity Platform has no installed diagram icon; "
                "the IAM icon is used as a generic identity symbol."
            )
            component = component.model_copy(update={"icon_class": "Iam"})
        components.append(component)
    return design.model_copy(update={"components": components}), warnings


def render_diagram(provider: Provider, design: Design, output_dir: Path) -> Path:
    prefix = {"AWS": "diagrams.aws.", "Azure": "diagrams.azure.", "GCP": "diagrams.gcp."}[provider]
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "architecture.png"
    icons: dict[str, type[Node]] = {}
    for component in design.components:
        if not component.icon_module.startswith(prefix) or not component.icon_module.replace(".", "").replace("_", "").isalnum():
            raise ValueError(f"Invalid provider icon module: {component.icon_module}")
        module = importlib.import_module(component.icon_module)
        icon = getattr(module, component.icon_class, None)
        if not isinstance(icon, type) or not issubclass(icon, Node) or not icon.__module__.startswith(prefix):
            raise ValueError(f"Invalid provider icon: {component.icon_module}.{component.icon_class}")
        icons[component.id] = icon
    with Diagram("Proposed architecture", filename=str(target.with_suffix("")), outformat="png", show=False):
        nodes: dict[str, Node] = {}
        for component in design.components:
            nodes[component.id] = icons[component.id](component.label)
        for edge in design.edges:
            nodes[edge.source] >> DiagramEdge(label=edge.label) >> nodes[edge.target]
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError("Graphviz did not produce a nonempty PNG")
    return target
