"""The two launchers' code-library names, title boundaries and optional build inputs."""
from __future__ import annotations

PROFILES = {
    "mh4u": {"titles": (0x00126300, 0x00126100), "id_files": ()},
    "mh4g": {"titles": (0x0011D700,), "id_files": (
        "config/profiles/mh4g.json", "config/shifts/jpn_mh4g_v120_cn.txt")},
}


def profile_for_program(program_id: int) -> str:
    if program_id >> 32 in (0x00040000, 0x0004000E):
        for profile, values in PROFILES.items():
            if program_id & 0xFFFFFFFF in values["titles"]:
                return profile
    raise ValueError(f"unsupported game title {program_id:016X}")


def require_program(profile: str | None, program_id: int) -> str:
    actual = profile_for_program(program_id)
    if profile is not None and profile != actual:
        raise ValueError(f"{profile.upper()} cannot use title {program_id:016X} ({actual.upper()})")
    return actual


def library_name(profile: str, *, android: bool, deterministic: bool = False) -> str:
    if profile not in PROFILES:
        raise ValueError(f"unknown game profile {profile!r}")
    return ("lib" if android else "") + profile + "_code_native" + ("_det" if deterministic else "") + (".so" if android else ".dll")
