#!/usr/bin/env python3
"""Check a local music library for missing releases using MusicBrainz data."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Sequence

import musicbrainzngs as mb

def init_musicbrainz() -> None:
    """Initialize the musicbrainzngs library with required settings.
    
    Sets up the user agent and other configuration necessary for accessing
    the MusicBrainz API.
    """
    # Set user agent (required by MusicBrainz API)
    # Format: Application/Version (Contact email)
    mb.set_useragent("musicgap", "1.0", "https://github.com/t-malina/musicgap")
    
    # Optional: Set hostname for custom MusicBrainz server
    # mb.set_hostname("musicbrainz.org")
    
    print("✓ MusicBrainz API initialized successfully")

# TODO: Remove this
def test_musicbrainz_connection() -> None:
    """Test the MusicBrainz API connection with Iron Maiden data."""
    print("\n--- Testing MusicBrainz API Connection ---")
    
    try:
        # Search for Iron Maiden artist
        print("Searching for 'Iron Maiden' artist...")
        result = mb.search_artists(artist="Iron Maiden", limit=1)
        
        if result["artist-list"]:
            artist = result["artist-list"][0]
            artist_id = artist["id"]
            artist_name = artist["name"]
            print(f"✓ Found: {artist_name}")
            print(f"  Artist ID: {artist_id}")
            
            # Get detailed information about the artist
            print(f"\nFetching detailed information for '{artist_name}'...")
            artist_data = mb.get_artist_by_id(artist_id, includes=["release-groups"])

            for release_group in artist_data["artist"]["release-group-list"]:
                print("{title} ({type})".format(title=release_group["title"], type=release_group["type"]))

            print("\n✓ API connection test completed successfully!")
        else:
            print("✗ No artist found")
            
    except mb.NetworkError as e:
        print(f"✗ Network error: {e}")
    except mb.ResponseError as e:
        print(f"✗ Response error: {e}")
    except Exception as e:
        print(f"✗ Error: {e}")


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

def collect_artists_with_albums(
    library_folder: Path,
    reset: bool = False,
) -> dict[str, list[str]]:
    """Collect artists together with their cleaned album names from the library."""
    if not library_folder.exists():
        raise FileNotFoundError(f"Library folder does not exist: {library_folder}")
    if not library_folder.is_dir():
        raise NotADirectoryError(f"Library folder is not a directory: {library_folder}")

    if reset:
        # Placeholder for future re-identification workflow.
        pass

    artists: dict[str, list[str]] = {}
    for artist_name in sorted(
        child.name
        for child in library_folder.iterdir()
        if child.is_dir()
    ):
        cleaned_name = artist_name.strip()
        if not cleaned_name:
            continue

        artist_folder = library_folder / cleaned_name
        if not artist_folder.exists() or not artist_folder.is_dir():
            continue

        albums = sorted(
            _clean_album_name(cleaned_name, child.name)
            for child in artist_folder.iterdir()
            if child.is_dir()
        )
        albums = [album for album in albums if album]
        artists[cleaned_name] = albums

    return dict(sorted(artists.items()))


def _clean_album_name(artist_name: str, album_name: str) -> str:
    """Normalize album folder names by removing noise like years or artist prefixes."""
    cleaned_name = album_name.strip()
    if not cleaned_name:
        return ""

    cleaned_name = re.sub(r"\s*\([^)]*\)", "", cleaned_name).strip()
    cleaned_name = re.sub(r"\s*\[[^\]]*\]", "", cleaned_name).strip()
    cleaned_name = re.sub(
        r"^\s*(?:\((?:19|20)\d{2}\)|\[(?:19|20)\d{2}\]|(?:19|20)\d{2})\s*(?:[-–:]\s*)?",
        "",
        cleaned_name,
    ).strip()
    cleaned_name = re.sub(r"^(?:[-–:]\s*)+", "", cleaned_name).strip()

    artist_pattern = re.escape(artist_name.strip())
    cleaned_name = re.sub(
        rf"^{artist_pattern}\s*(?:-|–|:)?\s*",
        "",
        cleaned_name,
        flags=re.IGNORECASE,
    ).strip()

    return cleaned_name


def fetch_missing_releases(
    artists: Sequence[str],
    *,
    studio_only: bool = False,
    recent_only: bool = False,
) -> list[dict[str, object]]:
    """Fetch likely missing releases for the identified artists.

    This placeholder keeps the main flow clear while leaving the API and data
    access logic to be implemented later.
    """
    if not artists:
        return []

    # TODO: Implement actual MusicBrainz requests and artist matching.
    # This function should return a list of release dictionaries such as:
    # [{"artist": "Artist", "title": "Album", "date": "2024-01-01", "type": "Album"}]
    return []


def print_results(releases: Sequence[dict[str, object]]) -> None:
    """Print the release results in a readable way."""
    if not releases:
        print("No missing releases found.")
        return

    print(f"Found {len(releases)} potential missing release(s):")
    for release in releases:
        title = release.get("title", "Unknown title")
        artist = release.get("artist", "Unknown artist")
        release_date = release.get("date", "Unknown date")
        release_type = release.get("type", "Unknown type")
        print(f"- {artist}: {title} ({release_type}, {release_date})")


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI entry point."""
    # Initialize MusicBrainz API
    init_musicbrainz()
    
    # TODO: Remove this
    # Test API connection with Iron Maiden data
    test_musicbrainz_connection()
    
    args = parse_args(argv)

    try:
        artists_with_albums = collect_artists_with_albums(
            args.library_folder,
            reset=args.reset,
        )
    except (FileNotFoundError, NotADirectoryError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    # TODO: remove output code
    for artist_name, albums in artists_with_albums.items():
        if albums:
            print(f"Found artist: {artist_name} ({len(albums)} album(s))")
            for album in albums:
                print(f"  - {album}")
        else:
            print(f"Found artist: {artist_name} (no albums)")

    # TODO: These should be grouped by artist and sorted by release date
    releases = fetch_missing_releases(
        list(artists_with_albums),
        studio_only=args.studio_only,
        recent_only=args.recent_only,
    )
    print_results(releases)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
