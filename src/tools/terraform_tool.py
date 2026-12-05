import shutil
import subprocess
import zipfile
from pathlib import Path

import hcl2
from lark.exceptions import LarkError

from ..state import TerraformFiles


def write_terraform(files: TerraformFiles, output_dir: Path) -> dict:
    folder = output_dir / "terraform"
    folder.mkdir(parents=True, exist_ok=True)
    contents = {
        "main.tf": files.main_tf,
        "variables.tf": files.variables_tf,
        "outputs.tf": files.outputs_tf,
        "versions.tf": files.versions_tf,
    }
    for name, content in contents.items():
        with (folder / name).open("w", encoding="utf-8", newline="\n") as f:
            f.write(content)
        try:
            with (folder / name).open(encoding="utf-8") as f:
                hcl2.load(f)
        except LarkError as exc:
            raise ValueError(f"Invalid HCL in {name}: {exc}") from exc
    terraform = shutil.which("terraform")
    status = "HCL syntax parsed; Terraform CLI not installed. Provider validation not performed."
    if terraform:
        formatted = subprocess.run([terraform, "fmt", str(folder)], capture_output=True, text=True, timeout=30)
        if formatted.returncode:
            raise RuntimeError(f"terraform fmt failed: {formatted.stderr}")
        checked = subprocess.run([terraform, "fmt", "-check", str(folder)], capture_output=True, text=True, timeout=30)
        if checked.returncode:
            raise RuntimeError(f"terraform fmt -check failed: {checked.stdout} {checked.stderr}")
        status = "HCL parsed and terraform fmt -check passed; terraform validate not run (provider initialization requires review)."
    archive = output_dir / "terraform.zip"
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name in contents:
            z.write(folder / name, name)
    return {"status": status, "files": {name: (folder / name).read_text(encoding="utf-8") for name in contents}}
