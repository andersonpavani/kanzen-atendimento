"""Normalização e validação de CNPJ (dígitos verificadores)."""

import re

_NON_DIGIT = re.compile(r"\D")


def normalize_cnpj(value: str) -> str:
    """Remove tudo que não for dígitos."""
    return _NON_DIGIT.sub("", value)


def validate_cnpj(cnpj: str) -> bool:
    """Valida os dígitos verificadores de um CNPJ já normalizado (somente dígitos).

    Regras aplicadas:
    - exatamente 14 dígitos;
    - não pode ser uma sequência de dígitos repetidos (ex.: 11.111.111/1111-11);
    - dígitos verificadores calculados conforme a Receita Federal.
    """
    digits = normalize_cnpj(cnpj)
    if len(digits) != 14:
        return False
    if len(set(digits)) == 1:
        return False

    def check_digit(base: str, weights: list[int]) -> int:
        total = sum(int(d) * w for d, w in zip(base, weights, strict=True))
        remainder = total % 11
        return 0 if remainder < 2 else 11 - remainder

    first_weights = [5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]
    second_weights = [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]

    first = check_digit(digits[:12], first_weights)
    second = check_digit(digits[:12] + str(first), second_weights)
    return digits[-2:] == f"{first}{second}"


def format_cnpj(cnpj: str) -> str:
    """Formata o CNPJ para exibição (XX.XXX.XXX/XXXX-XX)."""
    digits = normalize_cnpj(cnpj)
    if len(digits) != 14:
        return cnpj
    return f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:]}"
