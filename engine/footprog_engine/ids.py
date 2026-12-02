"""Identifiant déterministe d'une suggestion à partir de sa clé — même algorithme que idFromKey (suggestions.ts),
pour que le téléphone et le moteur produisent le même id et qu'il n'y ait jamais de doublon à la synchro."""

M32 = 0xFFFFFFFF


def _imul(a: int, b: int) -> int:
    return (a * b) & M32


def id_from_key(key: str) -> int:
    h1, h2 = 0x811C9DC5, 0x9E3779B9
    b = key.encode("utf-16-le")  # unités UTF-16, comme charCodeAt
    for i in range(0, len(b), 2):
        c = b[i] | (b[i + 1] << 8)
        h1 = _imul(h1 ^ c, 16777619)
        h2 = _imul(h2 ^ c, 2246822519)
    return h1 * 2 ** 21 + (h2 & 0x1FFFFF)
