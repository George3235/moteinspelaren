from moteinspelaren import hardware


def test_registry_int_handles_bytes_and_ints():
    assert hardware.registry_int((12 * 1024**3).to_bytes(8, "little")) == 12 * 1024**3
    assert hardware.registry_int(4096) == 4096


def test_detect_reads_this_computer():
    info = hardware.detect()
    assert info.ram_bytes > 1024**3
    assert info.max_vram_bytes >= 0


def test_max_vram_without_gpus_is_zero():
    assert hardware.Hardware(ram_bytes=1, gpus=[]).max_vram_bytes == 0
