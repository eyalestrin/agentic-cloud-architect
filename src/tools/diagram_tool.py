import importlib
from pathlib import Path

from diagrams import Diagram, Edge as DiagramEdge
from diagrams import Node

from ..state import Design, Provider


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
