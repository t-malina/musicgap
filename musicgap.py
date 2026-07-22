#!/usr/bin/env python3
"""Check a local music library for missing releases using MusicBrainz data."""

from __future__ import annotations

import argparse
import json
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
        # TODO: Placeholder for future re-identification workflow.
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

def _normalize_album_name(album_name: str) -> str:
    """Normalize album names for matching comparisons."""
    return re.sub(r"\s+", " ", album_name.strip()).casefold()

def _artist_name_matches(candidate: dict[str, object], artist_name: str) -> bool:
    """Return True when the MusicBrainz candidate looks like the requested artist."""
    normalized_artist_name = _normalize_album_name(artist_name)
    candidate_names = [str(candidate.get("name", ""))]

    aliases = candidate.get("alias-list", [])
    if isinstance(aliases, list):
        candidate_names.extend(
            str(alias.get("alias", ""))
            for alias in aliases
            if isinstance(alias, dict) and alias.get("alias")
        )

    return any(
        normalized_artist_name in _normalize_album_name(name)
        or _normalize_album_name(name) in normalized_artist_name
        or _normalize_album_name(name) == normalized_artist_name
        for name in candidate_names
        if name
    )

def _should_ignore_album(album_name: str) -> bool:
    """Return True for album titles that should not be used for matching."""
    normalized_name = _normalize_album_name(album_name)
    ignored_terms = ("greatest hits", "live", "gold", "love songs")
    return any(term in normalized_name for term in ignored_terms)

def _artist_results_file(library_folder: Path) -> Path:
    """Return the path to the library's .musicgap.json file."""
    return library_folder / ".musicgap.json"

def _load_identified_artists(library_folder: Path) -> dict[str, object]:
    """Load existing identified artists data from the library's .musicgap.json file."""
    file_path = _artist_results_file(library_folder)
    if not file_path.exists():
        return {"version": "0.1", "identified_artists": {}}

    try:
        with file_path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, json.JSONDecodeError):
        # TODO: Consider logging the error for debugging purposes.
        return {"version": "0.1", "identified_artists": {}}

    if not isinstance(data, dict):
        # TODO: Consider logging the error for debugging purposes.
        return {"version": "0.1", "identified_artists": {}}

    version = data.get("version", "0.1")
    identified_artists = data.get("identified_artists", {})
    if not isinstance(identified_artists, dict):
        identified_artists = {}

    return {"version": version, "identified_artists": identified_artists}

def _save_identified_artists(library_folder: Path, identified_artists: dict[str, str]) -> None:
    """Save identified artists data to the library's .musicgap.json file."""
    file_path = _artist_results_file(library_folder)
    payload = {
        "version": "0.1",
        "identified_artists": identified_artists,
    }
    with file_path.open("w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2)

def identify_artists(
    artists_with_albums: dict[str, list[str]],
    library_folder: Path,
) -> dict[str, str]:
    """Identify matching MusicBrainz artists and return their MBIDs."""

    existing_data = _load_identified_artists(library_folder)
    existing_artists = {
        str(artist_name): str(artist_id)
        for artist_name, artist_id in existing_data.get("identified_artists", {}).items()
        if isinstance(artist_name, str) and isinstance(artist_id, str)
    }

    identified_artists: dict[str, str] = dict(existing_artists)

    for artist_name, local_albums in artists_with_albums.items():
        cleaned_artist_name = artist_name.strip()
        if not cleaned_artist_name:
            continue

        # If we already have this artist from the stored data, reuse it
        if artist_name in identified_artists:
            # keep existing mapping, skip API lookup and matching
            continue

        try:
            search_result = mb.search_artists(artist=cleaned_artist_name, limit=10)
        except (mb.NetworkError, mb.ResponseError, Exception):
            continue

        artist_candidates = search_result.get("artist-list", [])
        if not artist_candidates:
            print(f"No candidates found for artist: {cleaned_artist_name}")
            continue

        matchable_albums = [
            local_album for local_album in local_albums if local_album and not _should_ignore_album(local_album)
        ]
        if not matchable_albums:
            continue

        for candidate in artist_candidates:
            if not _artist_name_matches(candidate, cleaned_artist_name):
                continue

            artist_id = candidate.get("id")
            if not artist_id:
                continue

            try:
                artist_data = mb.get_artist_by_id(artist_id, includes=["release-groups"])
            except (mb.NetworkError, mb.ResponseError, Exception):
                continue

            release_groups = artist_data.get("artist", {}).get("release-group-list", [])
            if not release_groups:
                continue

            release_group_titles = [
                release_group.get("title", "")
                for release_group in release_groups
                if release_group.get("title")
            ]

            normalized_release_group_titles = {
                _normalize_album_name(title) for title in release_group_titles
            }

            matches = sum(
                1
                for local_album in matchable_albums
                if _normalize_album_name(local_album) in normalized_release_group_titles
            )

            if len(matchable_albums) < 3:
                is_match = matches == len(matchable_albums)
            else:
                is_match = matches >= 3

            if is_match:
                identified_artists[artist_name] = artist_id
                break

    _save_identified_artists(library_folder, identified_artists)
    return identified_artists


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
    
    args = parse_args(argv)

    try:
        artists_with_albums = collect_artists_with_albums(
            args.library_folder,
            reset=args.reset,
        )
    except (FileNotFoundError, NotADirectoryError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    identified_artists = identify_artists(artists_with_albums, args.library_folder)
    for artist_name, mbid in identified_artists.items():
        print(f"Identified artist: {artist_name} -> {mbid}")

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
