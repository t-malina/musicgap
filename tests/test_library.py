import tempfile
import unittest
from pathlib import Path

from library import _clean_album_name, load_local_library, normalize_album_name

class TestLibraryFunctions(unittest.TestCase):
    def test_clean_album_name_removes_parenthetical_noise(self):
        album_name = "The Dark Side of the Moon (Special Edition)"
        cleaned = _clean_album_name("Pink Floyd", album_name)
        self.assertEqual(cleaned, "The Dark Side of the Moon")

    def test_clean_album_name_removes_edition_suffix(self):
        album_name = "The Dark Side of the Moon Special Edition"
        cleaned = _clean_album_name("Pink Floyd", album_name)
        self.assertEqual(cleaned, "The Dark Side of the Moon")

    def test_clean_album_name_removes_artist_prefix(self):
        album_name = "Pink Floyd - Wish You Were Here"
        cleaned = _clean_album_name("Pink Floyd", album_name)
        self.assertEqual(cleaned, "Wish You Were Here")

    def test_clean_album_name_removes_year_prefix(self):
        album_name = "1980 - Back in Black"
        cleaned = _clean_album_name("AC/DC", album_name)
        self.assertEqual(cleaned, "Back in Black")

    def test_clean_album_name_removes_bracketed_year_prefixes(self):
        cases = [
            ("Blackbraid", "[2022] - Blackbraid I", "Blackbraid I"),
            ("Blackbraid", "[2023] - Blackbraid II", "Blackbraid II"),
            ("Blackbraid", "[2025] - Blackbraid III", "Blackbraid III"),
            ("Helloween", "[2025] - Giants & Monsters", "Giants & Monsters"),
            ("Perchta", "[2020] Ufång", "Ufång"),
            ("Perchta", "[2024] D’Muata", "D’Muata"),
        ]

        for artist_name, album_name, expected in cases:
            with self.subTest(album_name=album_name):
                self.assertEqual(_clean_album_name(artist_name, album_name), expected)

    def test_normalize_album_name(self):
        result = normalize_album_name("  The   Wall  ")
        self.assertEqual(result, "the wall")

    def test_load_local_library_reads_artist_album_structure(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            library_path = Path(tmpdir)
            artist_dir = library_path / "Queen"
            artist_dir.mkdir()
            (artist_dir / "Queen - A Night at the Opera").mkdir()
            (artist_dir / "A Day at the Races").mkdir()

            artists = load_local_library(library_path)

        self.assertEqual(list(artists), ["Queen"])
        self.assertEqual(artists["Queen"], ["A Day at the Races", "A Night at the Opera"])


if __name__ == "__main__":
    unittest.main()
