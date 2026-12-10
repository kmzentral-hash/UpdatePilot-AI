"""Conservative local model selection for the Windows one-click starter."""

import ctypes
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .ollama_client import OllamaError, request

GIB = 1024**3


@dataclass(frozen=True)
class Candidate:
    name: str
    expected_bytes: int
    ram_gib: int
    vram_gib: int


# Ordered by preference. Existing Gemma installations can be reused, but are
# not a download candidate for this bootstrap. No floating tag is auto-pulled.
CANDIDATES = (
    Candidate("gemma4:latest", 0, 24, 10),
    Candidate("qwen3.5:4b", 0, 12, 5),
    Candidate("qwen2.5:7b", 4_700_000_000, 16, 7),
    Candidate("qwen2.5:1.5b", 986_000_000, 8, 3),
)


class _Memory(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_uint32),
        ("load", ctypes.c_uint32),
        *[
            (name, ctypes.c_uint64)
            for name in (
                "total",
                "available",
                "page_total",
                "page_available",
                "virtual_total",
                "virtual_available",
                "extended_available",
            )
        ],
    ]


def windows_memory() -> tuple[int, int, int]:
    if os.name != "nt":
        return 0, 0, 0
    ram = _Memory()
    ram.length = ctypes.sizeof(ram)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(ram)):
        return 0, 0, 0
    free_vram = 0
    root = os.environ.get("SYSTEMROOT")
    if root:
        nvidia = Path(root) / "System32" / "nvidia-smi.exe"
        if nvidia.is_file():
            try:
                result = subprocess.run(
                    [
                        str(nvidia),
                        "--query-gpu=memory.free",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                    check=True,
                    timeout=2,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                free_vram = max(
                    (
                        int(line.strip()) * 1024**2
                        for line in result.stdout.splitlines()
                        if line.strip().isascii()
                        and line.strip().isdecimal()
                        and len(line.strip()) <= 8
                    ),
                    default=0,
                )
            except (OSError, subprocess.SubprocessError, UnicodeError):
                pass
    return ram.total, ram.available, free_vram


def choose_model(
    entries: list,
    total_ram: int,
    free_ram: int,
    free_vram: int,
) -> str | None:
    local = {}
    for entry in entries:
        if (
            not isinstance(entry, dict)
            or entry.get("remote_host")
            or entry.get("remote_model")
        ):
            continue
        name, size = entry.get("name"), entry.get("size")
        if isinstance(name, str) and type(size) is int and size > 0:
            local[name] = size

    for candidate in CANDIDATES:
        size = local.get(candidate.name)
        if size is None or total_ram < candidate.ram_gib * GIB:
            continue
        size = max(size, candidate.expected_bytes)
        # Keep room for context and runtime allocations; never sum GPU devices.
        gpu_fits = (
            free_vram >= max(candidate.vram_gib * GIB, size + 2 * GIB)
            and free_ram >= 4 * GIB
        )
        cpu_fits = free_ram >= size + max(3 * GIB, size // 2)
        if gpu_fits or cpu_fits:
            return candidate.name
    return None


def startup_model() -> tuple[str | None, str]:
    try:
        entries = request("/api/tags", timeout=2).get("models")
        if not isinstance(entries, list):
            return None, "invalid_inventory"
    except OllamaError:
        return None, "ollama_unavailable"
    if not entries:
        return None, "no_local_model"
    model = choose_model(entries, *windows_memory())
    return model, "local_model_reused" if model else "no_suitable_local_model"
