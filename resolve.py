#!/usr/bin/env python3
"""Turn a build target (production, preview, firebase-preview, ...) into what to build and where it goes.

Reads the app's eas.json and prints GitHub step outputs:
  profile         EAS build profile to build
  submit          true when the binary goes to the store with eas submit
  submit-profile  eas.json submit profile to use
  firebase        true when the binary goes to Firebase App Distribution
  architectures   Android ABIs to compile
  summary         one line describing the plan

Rules
  The target names a build profile. A target submits to the store only when eas.json has a
  submit profile of the same name that covers the platform (iOS falls back to a "testflight"
  submit profile). Everything else is kept as a workflow artifact, or goes to Firebase for the
  firebase-* targets.

Usage: resolve.py <android|ios> <target> [eas.json] [submit: auto|false]
"""
import json
import os
import sys

# target -> (build profile, delivery). delivery: auto = store when eas.json allows it, else artifact.
TARGETS = {
    "android": {
        "production": ("production", "auto"),
        "production-apk": ("production-apk", "artifact"),
        "preview": ("preview", "artifact"),
        "development": ("development", "artifact"),
        "firebase-production": ("production-apk", "firebase"),
        "firebase-preview": ("preview", "firebase"),
        "emulator": ("development", "artifact"),
    },
    "ios": {
        "production": ("production", "auto"),
        "preview": ("preview", "artifact"),
        "development": ("development", "artifact"),
        "firebase-preview": ("preview", "firebase"),
        "emulator": ("development-simulator", "artifact"),
    },
}

HINTS = {
    ("ios", "firebase-production"): "An iOS production build is signed for the App Store and can't be installed from Firebase. Use firebase-preview.",
    ("ios", "production-apk"): "production-apk is Android only.",
}


def fail(msg: str) -> None:
    print(f"::error title=Can't plan this build::{msg}")
    sys.exit(1)


def covers(profile: dict, platform: str) -> bool:
    """A submit profile covers a platform when it has a key for it, or names no platform at all."""
    if not isinstance(profile, dict):
        return False
    named = [p for p in ("android", "ios") if p in profile]
    return platform in profile or not named


def resolve(platform: str, target: str, eas: dict, submit_mode: str = "auto") -> dict:
    if platform not in TARGETS:
        fail(f"platform must be android or ios (got '{platform}').")
    if target not in TARGETS[platform]:
        hint = HINTS.get((platform, target), f"Targets for {platform}: {', '.join(TARGETS[platform])}.")
        fail(f"'{target}' isn't a {platform} target. {hint}")

    profile, delivery = TARGETS[platform][target]
    builds = eas.get("build", {})
    if profile not in builds:
        fail(f"Target '{target}' builds the '{profile}' profile, which eas.json doesn't have. Profiles: {', '.join(builds) or 'none'}.")

    submits = eas.get("submit", {})
    submit, submit_profile = False, ""
    if delivery == "auto":
        if submit_mode != "false":
            candidates = [profile] + (["testflight"] if platform == "ios" else [])
            for name in candidates:
                if name in submits and covers(submits[name], platform):
                    submit, submit_profile = True, name
                    break
        delivery = "store" if submit else "artifact"

    if platform == "android":
        if target == "emulator":
            arch = "x86_64,arm64-v8a"
        elif profile.startswith("production"):
            arch = "arm64-v8a,armeabi-v7a"
        else:
            arch = "arm64-v8a"
    else:
        arch = ""

    where = {"store": f"submit with the '{submit_profile}' submit profile", "firebase": "Firebase App Distribution", "artifact": "workflow artifact"}[delivery]
    return {
        "profile": profile,
        "submit": str(submit).lower(),
        "submit-profile": submit_profile,
        "firebase": str(delivery == "firebase").lower(),
        "architectures": arch,
        "summary": f"{platform} {target}: build '{profile}', then {where}",
    }


def main() -> None:
    if len(sys.argv) < 3:
        fail("usage: resolve.py <android|ios> <target> [eas.json] [auto|false]")
    platform, target = sys.argv[1].strip().lower(), sys.argv[2].strip().lower()
    path = sys.argv[3] if len(sys.argv) > 3 else "eas.json"
    submit_mode = (sys.argv[4] if len(sys.argv) > 4 else "auto").strip().lower() or "auto"
    try:
        with open(path) as f:
            eas = json.load(f)
    except FileNotFoundError:
        fail(f"No eas.json at {path}.")
    except json.JSONDecodeError as e:
        fail(f"{path} isn't valid JSON: {e}")

    out = resolve(platform, target, eas, submit_mode)
    print(out["summary"])
    gh = os.environ.get("GITHUB_OUTPUT")
    if gh:
        with open(gh, "a") as f:
            for k, v in out.items():
                f.write(f"{k}={v}\n")
    else:
        print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
