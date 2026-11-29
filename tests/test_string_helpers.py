import pytest
from backend.utils.string_helpers import reverse_text, is_palindrome

def test_reverse_text_normal_cases():
    assert reverse_text('hello') == 'olleh'
    assert reverse_text('world') == 'dlrow'
    assert reverse_text('') == ''


def test_reverse_text_edge_cases():
    assert reverse_text('a') == 'a'
    assert reverse_text('ab') == 'ba'


def test_is_palindrome_normal_cases():
    assert is_palindrome('racecar') == True
    assert is_palindrome('level') == True
    assert is_palindrome('') == True


def test_is_palindrome_edge_cases():
    assert is_palindrome('hello') == False
    assert is_palindrome('world') == False
    assert is_palindrome('a') == True
    assert is_palindrome('ab') == False