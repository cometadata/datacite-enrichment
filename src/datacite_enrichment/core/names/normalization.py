"""Name normalization utilities for comparison.

Provides functions to normalize names for matching, including:
- Cyrillic transliteration
- Title/suffix stripping
- Unicode normalization
- Token extraction
"""

import re
import unicodedata
from typing import List


# Common suffixes to strip from names
# Note: Requires whitespace or comma before suffix to avoid stripping
# terminal 'i' from names like Leoni, Marchi, Antonioni
SUFFIXES_PATTERN = re.compile(
    r'[,\s]+(Ph\.?D\.?|Jr\.?|Sr\.?|III?|IV|M\.?D\.?|D\.?D\.?S\.?|Esq\.?)\s*$',
    re.IGNORECASE
)

# Title prefixes to strip from names
TITLE_PREFIXES_PATTERN = re.compile(
    r'^(Dr\.?|Prof\.?|Eng\.?|Ing\.?|Mr\.?|Mrs\.?|Ms\.?|Sir|Dame)\s+',
    re.IGNORECASE
)

# Cyrillic to Latin transliteration mapping
CYRILLIC_TO_LATIN = {
    'А': 'A', 'а': 'a', 'Б': 'B', 'б': 'b', 'В': 'V', 'в': 'v',
    'Г': 'G', 'г': 'g', 'Ґ': 'G', 'ґ': 'g', 'Д': 'D', 'д': 'd',
    'Е': 'E', 'е': 'e', 'Ё': 'E', 'ё': 'e', 'Є': 'Ye', 'є': 'ye',
    'Ж': 'Zh', 'ж': 'zh', 'З': 'Z', 'з': 'z', 'И': 'I', 'и': 'i',
    'І': 'I', 'і': 'i', 'Ї': 'Yi', 'ї': 'yi', 'Й': 'Y', 'й': 'y',
    'К': 'K', 'к': 'k', 'Л': 'L', 'л': 'l', 'М': 'M', 'м': 'm',
    'Н': 'N', 'н': 'n', 'О': 'O', 'о': 'o', 'П': 'P', 'п': 'p',
    'Р': 'R', 'р': 'r', 'С': 'S', 'с': 's', 'Т': 'T', 'т': 't',
    'У': 'U', 'у': 'u', 'Ф': 'F', 'ф': 'f', 'Х': 'Kh', 'х': 'kh',
    'Ц': 'Ts', 'ц': 'ts', 'Ч': 'Ch', 'ч': 'ch', 'Ш': 'Sh', 'ш': 'sh',
    'Щ': 'Shch', 'щ': 'shch', 'Ъ': '', 'ъ': '', 'Ы': 'Y', 'ы': 'y',
    'Ь': '', 'ь': '', 'Э': 'E', 'э': 'e', 'Ю': 'Yu', 'ю': 'yu',
    'Я': 'Ya', 'я': 'ya',
}

# Common nickname mappings (both directions)
NICKNAME_MAP = {
    'bill': 'william', 'will': 'william', 'billy': 'william', 'willy': 'william',
    'bob': 'robert', 'rob': 'robert', 'bobby': 'robert', 'robby': 'robert',
    'jack': 'john', 'johnny': 'john', 'jon': 'john',
    'jim': 'james', 'jimmy': 'james', 'jamie': 'james',
    'mike': 'michael', 'mick': 'michael', 'mickey': 'michael',
    'dick': 'richard', 'rick': 'richard', 'ricky': 'richard', 'rich': 'richard',
    'tom': 'thomas', 'tommy': 'thomas',
    'tony': 'anthony', 'ant': 'anthony',
    'steve': 'stephen', 'stevie': 'stephen',
    'dan': 'daniel', 'danny': 'daniel',
    'dave': 'david', 'davy': 'david',
    'ted': 'theodore', 'teddy': 'theodore',
    'ed': 'edward', 'eddie': 'edward', 'ned': 'edward',
    'alex': 'alexander', 'al': 'albert',
    'joe': 'joseph', 'joey': 'joseph',
    'chris': 'christopher', 'kit': 'christopher',
    'nick': 'nicholas', 'nicky': 'nicholas',
    'matt': 'matthew', 'matty': 'matthew',
    'pat': 'patrick', 'paddy': 'patrick',
    'sam': 'samuel', 'sammy': 'samuel',
    'ben': 'benjamin', 'benny': 'benjamin',
    'charlie': 'charles', 'chuck': 'charles',
    'harry': 'henry', 'hank': 'henry',
    'larry': 'lawrence',
    'jerry': 'gerald', 'gerry': 'gerald',
    'pete': 'peter',
    'andy': 'andrew', 'drew': 'andrew',
    'phil': 'philip',
    'greg': 'gregory',
    'jeff': 'jeffrey',
    'tim': 'timothy', 'timmy': 'timothy',
    'kate': 'katherine', 'kathy': 'katherine', 'katie': 'katherine',
    'liz': 'elizabeth', 'beth': 'elizabeth', 'betty': 'elizabeth', 'lizzy': 'elizabeth',
    'sue': 'susan', 'susie': 'susan',
    'meg': 'margaret', 'maggie': 'margaret', 'peggy': 'margaret',
    'jenny': 'jennifer', 'jen': 'jennifer',
    'becky': 'rebecca', 'becca': 'rebecca',
    'debbie': 'deborah', 'deb': 'deborah',
    'cindy': 'cynthia',
    'mandy': 'amanda',
    'sandy': 'sandra',
    'vicky': 'victoria', 'vic': 'victoria',
    'abby': 'abigail',
    'alex': 'alexandra',
}


def transliterate_cyrillic(name: str) -> str:
    """Transliterate Cyrillic characters to Latin equivalents.

    Args:
        name: Name string potentially containing Cyrillic characters.

    Returns:
        Name with Cyrillic characters transliterated to Latin.
    """
    result = []
    for char in name:
        if char in CYRILLIC_TO_LATIN:
            result.append(CYRILLIC_TO_LATIN[char])
        else:
            result.append(char)
    return ''.join(result)


def strip_title_prefix(name: str) -> str:
    """Remove common title prefixes like Dr., Prof., Eng.

    Args:
        name: Name string potentially containing title prefixes.

    Returns:
        Name with title prefixes removed.
    """
    return TITLE_PREFIXES_PATTERN.sub('', name).strip()


def strip_suffix(name: str) -> str:
    """Remove common name suffixes like Ph.D., Jr., III.

    Args:
        name: Name string potentially containing suffixes.

    Returns:
        Name with suffixes removed.
    """
    return SUFFIXES_PATTERN.sub('', name).strip()


def get_canonical_name(name: str) -> str:
    """Get canonical form of a given name for nickname matching.

    Maps common nicknames to their full form (e.g., Bill -> William).

    Args:
        name: Given name to canonicalize.

    Returns:
        Canonical form if a mapping exists, otherwise the original name.
    """
    name_lower = name.lower()
    return NICKNAME_MAP.get(name_lower, name_lower)


def split_camel_case(name: str) -> str:
    """Split CamelCase into separate words.

    Example: "HengShuai" -> "Heng Shuai"

    Args:
        name: Name string potentially containing CamelCase.

    Returns:
        Name with CamelCase split into words.
    """
    return re.sub(r'([a-z])([A-Z])', r'\1 \2', name)


def normalize_name(name: str) -> str:
    """Normalize a name for comparison.

    Transformations applied:
    0. Transliterate Cyrillic to Latin
    1. Strip title prefixes (Dr., Prof., etc.)
    2. Strip common suffixes (Ph.D., Jr., III)
    3. Unicode NFKD decomposition to separate accents
    4. Remove combining characters (accents/diacritics)
    5. Convert to lowercase
    6. Remove punctuation
    7. Normalize whitespace
    8. Sort tokens for order-independent matching


    Args:
        name: Name string to normalize.

    Returns:
        Normalized name suitable for comparison.
    """
    if not name:
        return ""

    name = transliterate_cyrillic(name)
    name = strip_title_prefix(name)
    name = strip_suffix(name)
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.lower()
    name = re.sub(r"[^\w\s]", " ", name)
    name = " ".join(name.split())
    tokens = sorted(name.split())

    return " ".join(tokens)


def normalize_name_simple(name: str) -> str:
    """Normalize without token sorting.

    Use this when name order matters.

    Args:
        name: Name string to normalize.

    Returns:
        Normalized name preserving word order.
    """
    if not name:
        return ""

    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.lower()
    name = re.sub(r"[^\w\s]", " ", name)
    name = " ".join(name.split())

    return name


def extract_tokens(name: str) -> List[str]:
    """Extract normalized tokens from a name.

    Handles:
    - Cyrillic transliteration
    - Title prefix stripping (Dr., Prof., etc.)
    - Suffix stripping (Ph.D., Jr., III)
    - CamelCase splitting
    - Hyphen/comma removal
    - Accent normalization
    - Lowercase conversion

    Args:
        name: Name string to tokenize.

    Returns:
        List of normalized tokens.
    """
    if not name:
        return []

    name = transliterate_cyrillic(name)
    name = strip_title_prefix(name)
    name = strip_suffix(name)
    name = split_camel_case(name)
    name = unicodedata.normalize("NFKD", name)
    name = "".join(c for c in name if not unicodedata.combining(c))
    name = name.lower()
    name = re.sub(r"[-,.]", " ", name)
    name = re.sub(r"[^\w\s]", "", name)

    return [t for t in name.split() if t]
