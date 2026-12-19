from moteinspelaren.tiers import GIB, Tier, suggest_tier


def test_no_gpu_8gb_ram_is_latt():
    assert suggest_tier(8 * GIB, 0) == Tier.LATT


def test_16gb_ram_reported_as_15_9_is_mellan():
    assert suggest_tier(int(15.9 * GIB), 0) == Tier.MELLAN


def test_8gb_gpu_is_mellan():
    assert suggest_tier(8 * GIB, 8 * GIB) == Tier.MELLAN


def test_12gb_gpu_is_stark():
    assert suggest_tier(32 * GIB, 12 * GIB) == Tier.STARK


def test_labels_are_swedish():
    assert [t.label for t in Tier] == ["Lätt", "Mellan", "Stark"]
