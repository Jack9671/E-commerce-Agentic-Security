"""Explicitly smoke-test Geoapify once with a public landmark, never device data."""  # Keep live quota use outside pytest.

import argparse  # Require an explicit private environment profile.
import asyncio  # Run the actual asynchronous provider client.
import os  # Supply only the selected provider credential.
from pathlib import Path  # Validate the selected environment file.
from dotenv import dotenv_values  # Read without printing or loading database credentials.
from agent_services.geocoding import ReverseLocationRequest, reverse_location  # Exercise production normalization.
from agent_services.errors import ServiceError  # Report safe provider failures only.


def main() -> int:  # Keep one live lookup deliberate and bounded.
    parser = argparse.ArgumentParser(description=__doc__)  # Explain that this consumes one provider lookup.
    parser.add_argument("--env-file", type=Path, required=True)  # Never silently select a production profile.
    args = parser.parse_args()  # Parse the caller's explicit selection.
    if not args.env_file.is_file():  # Avoid accidental implicit dotenv fallback.
        parser.error("The selected environment file does not exist.")  # Do not print its contents.
    key: str = dotenv_values(args.env_file, interpolate=False).get("GEOAPIFY_API_KEY") or ""  # Read only the configured key.
    if not key:  # Stop before any provider call.
        parser.error("GEOAPIFY_API_KEY is missing from the selected profile.")  # Keep values private.
    os.environ["GEOAPIFY_API_KEY"] = key  # Bind the selected key only in this short-lived process.
    try:  # Make exactly one request for the public Hoan Kiem Lake area in Hanoi.
        result = asyncio.run(reverse_location(ReverseLocationRequest(latitude=21.0285, longitude=105.8542)))  # Do not access browser or account locations.
    except ServiceError as failure:  # Preserve the production client's sanitized error contract.
        print(f"Geoapify live smoke failed: {failure.code}: {failure}")  # Never print an exception URL or raw response.
        return 1  # Distinguish provider failure from mocked test success.
    print(f"Geoapify live smoke passed: {result.address} (mapped result: {result.result_type or 'unspecified'}).")  # Print public landmark data only.
    return 0  # Confirm one successful live normalization.


if __name__ == "__main__":  # Keep imports side-effect free.
    raise SystemExit(main())  # Return the explicit smoke result.
