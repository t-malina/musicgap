#!/usr/bin/env python3
"""Check a local music library for missing releases using MusicBrainz data."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Sequence

from library import load_local_library
from musicbrainz_client import (
    fetch_missing_releases,
    identify_artists,
    init_musicbrainz,
)


def parse_args(argv: Sequence[str] | None = None) -> argparse.Namespace:
    """Parse the command line arguments."""
    parser = argparse.ArgumentParser(
        description="Identify likely missing releases in a music library."
    )
    parser.add_argument("library_folder", type=Path, help="Path to the music library")
    parser.add_argument(
        "-s",
        "--studio-only",
        action="store_true",
        help="Only consider studio albums; exclude EPs, collections, and live albums.",
    )
    parser.add_argument(
        "-r",
        "--recent-only",
        action="store_true",
        help="Only show releases newer than the latest release already in the library.",
    )
    parser.add_argument(
        "-rst",
        "--reset",
        action="store_true",
        help="Re-identify artists in the library before checking for releases.",
    )
    return parser.parse_args(argv)


def print_results(releases: Sequence[dict[str, object]]) -> None:
    """Print the release results in a readable way."""
    if not releases:
        print("No missing releases found.")
        return

    print(f"Found {len(releases)} potential missing release(s):")
    releases_by_artist: dict[str, list[dict[str, object]]] = {}
    for release in releases:
        artist = release.get("artist", "Unknown artist")
        releases_by_artist.setdefault(artist, []).append(release)

    for artist, artist_releases in releases_by_artist.items():
        print(f"\n{artist}")
        for release in artist_releases:
            title = release.get("title", "Unknown title")
            primary_type = release.get("type", "Unknown type")
            secondary_type = release.get("secondary_type", "")
            date = release.get("date", "Unknown date")
            type_label = primary_type
            if secondary_type:
                type_label = f"{primary_type} / {secondary_type}"
            print(f"  - {title} - {type_label} ({date})")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI entry point."""
    init_musicbrainz()

    args = parse_args(argv)

    try:
        artists_with_albums = load_local_library(args.library_folder, reset=args.reset)
    except (FileNotFoundError, NotADirectoryError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    identified_artists = identify_artists(artists_with_albums, args.library_folder)
    for artist_name, mbid in identified_artists.items():
        print(f"Identified artist: {artist_name} -> {mbid}")

    releases = fetch_missing_releases(
        artists_with_albums,
        identified_artists,
        studio_only=args.studio_only,
        recent_only=args.recent_only,
    )
    print_results(releases)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())