import pytest

from apps.core.hashing import (
    canonical_json,
    constant_time_equals,
    hmac_sha256_hex,
    normalize_text,
    sha256_hex,
)


@pytest.mark.tc("TC-VC-08")
def test_canonical_json_is_order_and_unicode_form_independent():
    nfc = "Chính sách"
    nfd = "Chính sách"
    assert nfc != nfd
    a = canonical_json({"b": 1, "a": nfc})
    b = canonical_json({"a": nfd, "b": 1})
    assert a == b == '{"a":"Chính sách","b":1}'.encode()


def test_canonical_json_changes_with_one_character():
    assert sha256_hex(canonical_json({"c": "abc"})) != sha256_hex(canonical_json({"c": "abd"}))


def test_canonical_json_rejects_floats_and_unknown_types():
    with pytest.raises(TypeError):
        canonical_json({"x": 1.5})
    with pytest.raises(TypeError):
        canonical_json({"x": object()})


def test_normalize_text_line_endings_and_trailing_space():
    assert normalize_text("a\r\nb\rc  \n\n") == "a\nb\nc"


def test_sha256_known_vector():
    assert sha256_hex(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"


def test_hmac_known_vector_and_compare():
    # RFC 4231 test case 2
    assert hmac_sha256_hex("Jefe", "what do ya want for nothing?") == (
        "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
    )
    assert constant_time_equals("abc", "abc") and not constant_time_equals("abc", "abd")
