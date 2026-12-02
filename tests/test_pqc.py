import json
import os
from pathlib import Path

import pytest

pytest.importorskip("cryptography.hazmat.primitives.asymmetric.mldsa")

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import mldsa
from encryption_helper.main import (
    establish_mlkem,
    generate_mldsa_key,
    generate_mlkem_key,
    receive_mlkem,
    sign_mldsa,
    verify_mldsa,
)

ACVP_KEYGEN_VECTORS = Path(__file__).parent / "vectors" / "ml_dsa_65_acvp_keygen.json"


def _generate_or_skip(generate):
    try:
        return generate()
    except RuntimeError:
        pytest.skip("post quantum algorithms are not available in this backend")


def test_mldsa_generates_pem_keypair(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    public_key, private_key = _generate_or_skip(generate_mldsa_key)
    assert b"BEGIN PUBLIC KEY" in public_key
    assert b"BEGIN PRIVATE KEY" in private_key
    assert (tmp_path / "keys" / "pem" / "mldsa-public-key.pem").exists()
    assert (tmp_path / "keys" / "pem" / "mldsa-private-key.pem").exists()


def test_mldsa_private_key_is_not_printed(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    _, private_key = _generate_or_skip(generate_mldsa_key)
    captured = capsys.readouterr()
    assert private_key.decode() not in captured.out


@pytest.mark.skipif(os.name != "posix", reason="file mode check is posix only")
def test_mldsa_private_key_is_owner_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mldsa_key)
    private_key_path = tmp_path / "keys" / "pem" / "mldsa-private-key.pem"
    mode = os.stat(private_key_path).st_mode & 0o777
    assert mode == 0o600


def test_mldsa_sign_and_verify_roundtrip(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mldsa_key)
    private_key_path = tmp_path / "keys" / "pem" / "mldsa-private-key.pem"
    private_key = serialization.load_pem_private_key(
        private_key_path.read_bytes(), password=None
    )
    message = b"settlement instruction"
    signature = private_key.sign(message)
    private_key.public_key().verify(signature, message)


def test_mlkem_generates_pem_keypair(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    public_key, private_key = _generate_or_skip(generate_mlkem_key)
    assert b"BEGIN PUBLIC KEY" in public_key
    assert b"BEGIN PRIVATE KEY" in private_key
    assert (tmp_path / "keys" / "pem" / "mlkem-public-key.pem").exists()
    assert (tmp_path / "keys" / "pem" / "mlkem-private-key.pem").exists()


@pytest.mark.skipif(os.name != "posix", reason="file mode check is posix only")
def test_mlkem_private_key_is_owner_only(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mlkem_key)
    private_key_path = tmp_path / "keys" / "pem" / "mlkem-private-key.pem"
    mode = os.stat(private_key_path).st_mode & 0o777
    assert mode == 0o600


def test_mldsa_sign_and_verify_functions_roundtrip(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mldsa_key)
    private_key_pem = (tmp_path / "keys" / "pem" / "mldsa-private-key.pem").read_bytes()
    public_key_pem = (tmp_path / "keys" / "pem" / "mldsa-public-key.pem").read_bytes()
    message = b"settlement instruction 2026-12-02"
    signature = sign_mldsa(private_key_pem, message)
    assert verify_mldsa(public_key_pem, message, signature) is True


def test_mldsa_verify_rejects_tampered_message(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mldsa_key)
    private_key_pem = (tmp_path / "keys" / "pem" / "mldsa-private-key.pem").read_bytes()
    public_key_pem = (tmp_path / "keys" / "pem" / "mldsa-public-key.pem").read_bytes()
    signature = sign_mldsa(private_key_pem, b"pay account A")
    assert verify_mldsa(public_key_pem, b"pay account B", signature) is False


def test_mldsa_verify_rejects_tampered_signature(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mldsa_key)
    private_key_pem = (tmp_path / "keys" / "pem" / "mldsa-private-key.pem").read_bytes()
    public_key_pem = (tmp_path / "keys" / "pem" / "mldsa-public-key.pem").read_bytes()
    message = b"settlement instruction"
    signature = bytearray(sign_mldsa(private_key_pem, message))
    signature[0] ^= 0x01
    assert verify_mldsa(public_key_pem, message, bytes(signature)) is False


def test_mldsa_verify_rejects_wrong_key(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mldsa_key)
    private_key_pem = (tmp_path / "keys" / "pem" / "mldsa-private-key.pem").read_bytes()
    message = b"settlement instruction"
    signature = sign_mldsa(private_key_pem, message)
    other = mldsa.MLDSA65PrivateKey.generate()
    other_public_pem = other.public_key().public_bytes(
        serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
    )
    assert verify_mldsa(other_public_pem, message, signature) is False


def test_mlkem_establish_and_receive_agree(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mlkem_key)
    private_key_pem = (tmp_path / "keys" / "pem" / "mlkem-private-key.pem").read_bytes()
    public_key_pem = (tmp_path / "keys" / "pem" / "mlkem-public-key.pem").read_bytes()
    ciphertext, sender_secret = establish_mlkem(public_key_pem)
    receiver_secret = receive_mlkem(private_key_pem, ciphertext)
    assert sender_secret == receiver_secret
    assert len(sender_secret) == 32


def test_mlkem_independent_runs_differ(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _generate_or_skip(generate_mlkem_key)
    public_key_pem = (tmp_path / "keys" / "pem" / "mlkem-public-key.pem").read_bytes()
    first_ciphertext, first_secret = establish_mlkem(public_key_pem)
    second_ciphertext, second_secret = establish_mlkem(public_key_pem)
    assert first_ciphertext != second_ciphertext
    assert first_secret != second_secret


def test_mldsa65_keygen_matches_nist_acvp_public_keys():
    if not hasattr(mldsa.MLDSA65PrivateKey, "from_seed_bytes"):
        pytest.skip("this cryptography build does not expose ML-DSA seed key derivation")
    vectors = json.loads(ACVP_KEYGEN_VECTORS.read_text())
    assert vectors["parameterSet"] == "ML-DSA-65"
    assert vectors["tests"]
    for case in vectors["tests"]:
        seed = bytes.fromhex(case["seed"])
        expected_public_key = bytes.fromhex(case["pk"])
        key = mldsa.MLDSA65PrivateKey.from_seed_bytes(seed)
        actual_public_key = key.public_key().public_bytes_raw()
        assert actual_public_key == expected_public_key, case["tcId"]
