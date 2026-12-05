"""Central fail-closed update safety policy."""

from dataclasses import dataclass

from .update_preflight import PreflightError, validate_identity


@dataclass(frozen=True, slots=True)
class PolicyDecision:
    allowed: bool
    manual_review_required: bool
    reason: str


PROTECTED_PREFIXES = (
    "microsoft.windows",
    "microsoft.vcredist",
    "microsoft.dotnet",
    "microsoft.visualstudio",
    "microsoft.wsl",
    "python.python",
    "python.launcher",
    "nvidia.",
    "amd.",
    "intel.",
)


def evaluate_package(package_id, source, target_version):
    try:
        validate_identity(package_id, source, target_version)
    except PreflightError:
        return PolicyDecision(False, True, "Invalid package metadata.")

    if source != "winget":
        return PolicyDecision(False, True, "Unsupported execution source.")

    normalized = package_id.casefold()

    if normalized.startswith(PROTECTED_PREFIXES):
        return PolicyDecision(
            False,
            True,
            "Protected software requires external manual review.",
        )

    return PolicyDecision(
        True,
        True,
        "Explicit approval and live preflight required.",
    )


def enforce_policy(plan):
    decision = evaluate_package(
        plan["package_id"],
        plan["source"],
        plan["target_version"],
    )

    if not decision.allowed:
        raise PreflightError(decision.reason)

    return decision
