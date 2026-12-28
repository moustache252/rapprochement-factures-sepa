"""Contrôles de forme : IBAN, référence structurée RF, numéros de facture dans un libellé."""
import re


def _en_nombre(texte):
    """Remplace chaque lettre par un nombre (A=10 ... Z=35), comme le prévoient l'IBAN et la référence RF."""
    return int(''.join(str(int(c, 36)) for c in texte))


def iban_valide(iban):
    """Vrai si la clé de contrôle de l'IBAN est juste (ISO 13616, modulo 97)."""
    iban = (iban or '').replace(' ', '').upper()
    if not re.fullmatch(r'[A-Z]{2}\d{2}[A-Z0-9]{10,30}', iban):
        return False
    return _en_nombre(iban[4:] + iban[:4]) % 97 == 1


def reference_rf_valide(reference):
    """Vrai si la clé de la référence structurée du créancier est juste (ISO 11649, modulo 97)."""
    reference = (reference or '').replace(' ', '').upper()
    if not re.fullmatch(r'RF\d{2}[A-Z0-9]{1,21}', reference):
        return False
    return _en_nombre(reference[4:] + reference[:4]) % 97 == 1


# FAC-2026-00123, fac 2026 00123, FAC202600123, FAC/2026/00123...
_NUMERO = re.compile(r'FAC[\s\-_/.]*(20\d{2})[\s\-_/.]*(\d{5})(?!\d)', re.IGNORECASE)


def numeros_de_facture(libelle):
    """Les numéros de facture cités dans un libellé libre, sous leur forme normalisée FAC-AAAA-NNNNN."""
    return sorted({f'FAC-{annee}-{numero}' for annee, numero in _NUMERO.findall(libelle or '')})
