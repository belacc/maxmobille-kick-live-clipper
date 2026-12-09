from pathlib import Path

from maxmobille.db import Database, normalize_username
from maxmobille.updater import Release, update_available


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
    assert not update_available(Release("0.2.0", "", None))

