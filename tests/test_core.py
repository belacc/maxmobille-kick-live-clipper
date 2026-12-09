from pathlib import Path
import hashlib

from maxmobille.db import Database, normalize_username
from maxmobille.updater import Release, download_installer, update_available


def test_normalize_username():
    assert normalize_username("https://kick.com/Max-Mobille/") == "max-mobille"


def test_database_roundtrip(tmp_path: Path):
    db = Database(tmp_path / "test.db")
    db.add_streamer("TestUser")
    assert db.list_streamers()[0]["username"] == "testuser"
    db.set_setting("buffer_minutes", 12)
    assert db.setting("buffer_minutes") == "12"


def test_update_version():
    assert update_available(Release("0.3.0", "", None))
    assert not update_available(Release("0.2.1", "", None))


def test_verified_installer_download(tmp_path: Path):
    source = tmp_path / "source.exe"
    source.write_bytes(b"safe installer payload")
    digest = "sha256:" + hashlib.sha256(source.read_bytes()).hexdigest()
    release = Release("9.9.9", "", source.as_uri(), source.stat().st_size, digest)
    target = tmp_path / "downloaded.exe"
    assert download_installer(release, target) == target
    assert target.read_bytes() == source.read_bytes()

