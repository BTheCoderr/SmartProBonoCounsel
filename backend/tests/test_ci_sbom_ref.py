"""The SBOM job must hand Syft a lowercase image reference.

Run 45891405570 pushed ghcr.io/bthecoderr/casecite:<sha>, then Syft failed
because the workflow passed ghcr.io/BTheCoderr/casecite:<sha>. OCI repository
names are lowercase, so Syft cannot parse the mixed-case form.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parents[2] / ".github" / "workflows" / "ci.yml"
FAILED_SHA = "31e3f0d9abfac10cb8a19ff2ee90eb96b5972242"
FAILED_REF = f"ghcr.io/BTheCoderr/casecite:{FAILED_SHA}"
PUSHED_REF = f"ghcr.io/bthecoderr/casecite:{FAILED_SHA}"


def _lowercase_ref(reference: str) -> str:
    completed = subprocess.run(
        ["tr", "[:upper:]", "[:lower:]"],
        input=reference,
        text=True,
        check=True,
        capture_output=True,
    )
    return completed.stdout


def test_workflow_lowercases_the_repository_case_syft_rejected():
    workflow = WORKFLOW.read_text()
    assert "image: ${{ env.REGISTRY }}/${{ env.IMAGE_NAME }}:${{ github.sha }}" not in workflow
    assert "image: ${{ steps.sbom-image.outputs.ref }}" in workflow
    assert "tr '[:upper:]' '[:lower:]'" in workflow
    assert _lowercase_ref(FAILED_REF) == PUSHED_REF


def _path_components(reference: str) -> list[str]:
    path = reference.split("/", 1)[1].rsplit(":", 1)[0]
    return path.split("/")


def test_mixed_case_repository_is_not_an_oci_name():
    oci_name = re.compile(r"[a-z0-9]+(?:(?:[._]|__|[-]*)[a-z0-9]+)*")
    mixed = _path_components(FAILED_REF)
    lowered = _path_components(_lowercase_ref(FAILED_REF))
    assert mixed[0] == "BTheCoderr"
    assert any(oci_name.fullmatch(part) is None for part in mixed)
    assert [oci_name.fullmatch(part).group(0) for part in lowered] == ["bthecoderr", "casecite"]
