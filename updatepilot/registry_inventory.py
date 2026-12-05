"""Read-only Windows software inventory."""

import winreg
from dataclasses import dataclass

UNINSTALL_PATH = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"


@dataclass(frozen=True, slots=True)
class InstalledApplication:
    name: str
    version: str
    publisher: str
    scope: str
    architecture_view: str
    registry_id: str


def read_value(key, name: str) -> str:
    try:
        value, _ = winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return ""

    return value.strip() if isinstance(value, str) else ""


def scan_registry() -> list[InstalledApplication]:
    applications: dict[tuple[str, ...], InstalledApplication] = {}
    scopes = (
        (winreg.HKEY_LOCAL_MACHINE, "machine"),
        (winreg.HKEY_CURRENT_USER, "user"),
    )

    views = (
        (winreg.KEY_WOW64_64KEY, "64-bit"),
        (winreg.KEY_WOW64_32KEY, "32-bit"),
    )

    for hive, scope in scopes:
        for view_flag, view_name in views:
            try:
                root = winreg.OpenKey(
                    hive,
                    UNINSTALL_PATH,
                    0,
                    winreg.KEY_READ | view_flag,
                )
            except FileNotFoundError:
                continue

            with root:
                count = winreg.QueryInfoKey(root)[0]

                for index in range(count):
                    try:
                        identifier = winreg.EnumKey(root, index)

                        with winreg.OpenKey(
                            root,
                            identifier,
                            0,
                            winreg.KEY_READ,
                        ) as key:
                            name = read_value(key, "DisplayName")

                            if not name:
                                continue

                            try:
                                component, _ = winreg.QueryValueEx(
                                    key, "SystemComponent"
                                )
                            except FileNotFoundError:
                                component = 0

                            if component == 1:
                                continue

                            app = InstalledApplication(
                                name=name,
                                version=read_value(key, "DisplayVersion"),
                                publisher=read_value(key, "Publisher"),
                                scope=scope,
                                architecture_view=view_name,
                                registry_id=identifier,
                            )

                            identity = (
                                scope,
                                identifier.casefold(),
                                name.casefold(),
                                app.version,
                                app.publisher.casefold(),
                            )

                            applications.setdefault(identity, app)

                    except FileNotFoundError:
                        continue

    return sorted(
        applications.values(),
        key=lambda app: (
            app.name.casefold(),
            app.version,
        ),
    )
