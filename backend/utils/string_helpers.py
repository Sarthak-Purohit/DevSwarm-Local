from typing import * from collections import *

def reverse_text(text: str) -> str:
    return text[::-1]

def is_palindrome(text: str) -> bool:
    return text == reverse_text(text)