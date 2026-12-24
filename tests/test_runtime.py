import sys

from moteinspelaren import instance, runtime


def test_the_installed_app_puts_the_visual_c_files_beside_the_program(tmp_path, monkeypatch):
    bundled = tmp_path / "app" / "vcruntime"
    bundled.mkdir(parents=True)
    (bundled / "msvcp140.dll").write_bytes(b"new")
    exe = tmp_path / "bin" / "llama-server.exe"
    exe.parent.mkdir()
    runtime.place_beside(exe)
    assert not exe.with_name("msvcp140.dll").exists()  # run from source: nothing to copy
    monkeypatch.setattr(sys, "_MEIPASS", str(tmp_path / "app"), raising=False)
    runtime.place_beside(exe)
    assert exe.with_name("msvcp140.dll").read_bytes() == b"new"


def test_only_the_first_start_opens_a_window():
    assert instance.is_first("Moteinspelaren-test")
    assert not instance.is_first("Moteinspelaren-test")
