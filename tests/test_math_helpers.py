import pytest
from backend.utils.math_helpers import safe_divide, is_prime

def test_safe_divide_normal_cases():
    assert safe_divide(10, 2) == 5.0
    assert safe_divide(0, 5) == 0.0
    assert safe_divide(5, 1) == 5.0

def test_safe_divide_edge_cases():
    with pytest.raises(ValueError):
        safe_divide(10, 0)

def test_is_prime_normal_cases():
    assert is_prime(2) == True
    assert is_prime(3) == True
    assert is_prime(5) == True
    assert is_prime(7) == True

def test_is_prime_edge_cases():
    assert is_prime(0) == False
    assert is_prime(1) == False
    assert is_prime(4) == False
    assert is_prime(9) == False
