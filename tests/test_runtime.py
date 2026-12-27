from moteinspelaren import instance


def test_only_the_first_start_opens_a_window():
    assert instance.is_first("Moteinspelaren-test")
    assert not instance.is_first("Moteinspelaren-test")
