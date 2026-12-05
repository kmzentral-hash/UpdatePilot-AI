"""Read-only Windows Package Manager adapter."""

import json
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory


class WingetError(RuntimeError):
    """Windows Package Manager operation failed."""


@dataclass(frozen=True, slots=True)
class InstalledPackage:
    package_id: str
    version: str | None
    source: str


def parse_inventory(data: dict) -> list[InstalledPackage]:
    if not isinstance(data, dict):
        raise WingetError("Invalid inventory format.")

    sources = data.get("Sources")

    if not isinstance(sources, list):
        raise WingetError("Missing package sources.")

    packages = {}

    for source in sources:
        name = source["SourceDetails"]["Name"]

        for item in source.get("Packages", []):
            package_id = item["PackageIdentifier"]

            if not isinstance(package_id, str):
                raise WingetError("Invalid package identifier.")

            package = InstalledPackage(
                package_id=package_id,
                version=item.get("Version"),
                source=name,
            )

            packages[(name, package_id)] = package

    return sorted(
        packages.values(),
        key=lambda item: (
            item.package_id.casefold(),
            item.source.casefold(),
        ),
    )


class WingetAdapter:
    def __init__(self):
        executable = shutil.which("winget")

        if not executable:
            raise WingetError("WinGet is unavailable.")

        self.executable = executable

    def _run(self, arguments: list[str], timeout: int = 180):
        try:
            result = subprocess.run(
                [self.executable, *arguments],
                capture_output=True,
                timeout=timeout,
                check=False,
                shell=False,
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise WingetError("WinGet execution failed.") from error

        if result.returncode != 0:
            raise WingetError(f"WinGet exit code: {result.returncode}")

        return result.stdout.decode(
            "utf-8-sig",
            errors="replace",
        )

    def version(self) -> str:
        return self._run(["--version"], timeout=15).strip()

    def inventory(self) -> list[InstalledPackage]:
        with TemporaryDirectory() as directory:
            output = Path(directory) / "inventory.json"

            self._run(
                [
                    "export",
                    "--output",
                    str(output),
                    "--include-versions",
                    "--disable-interactivity",
                ]
            )

            if not output.is_file():
                raise WingetError("Inventory export missing.")

            if output.stat().st_size > 20_000_000:
                raise WingetError("Inventory size limit exceeded.")

            data = json.loads(output.read_text(encoding="utf-8-sig"))

            return parse_inventory(data)
