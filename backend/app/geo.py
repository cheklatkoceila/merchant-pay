"""Coordonnées approximatives des chefs-lieux des 58 wilayas, pour la carte du réseau (espace administrateur)."""
import re
import unicodedata

WILAYAS = {
    "Adrar": (27.874, -0.294), "Chlef": (36.165, 1.335), "Laghouat": (33.800, 2.865), "Oum El Bouaghi": (35.877, 7.113),
    "Batna": (35.556, 6.174), "Béjaïa": (36.751, 5.056), "Biskra": (34.851, 5.728), "Béchar": (31.617, -2.217),
    "Blida": (36.470, 2.828), "Bouira": (36.375, 3.902), "Tamanrasset": (22.785, 5.523), "Tébessa": (35.404, 8.124),
    "Tlemcen": (34.878, -1.315), "Tiaret": (35.371, 1.317), "Tizi Ouzou": (36.712, 4.046), "Alger": (36.754, 3.059),
    "Djelfa": (34.673, 3.263), "Jijel": (36.821, 5.766), "Sétif": (36.190, 5.410), "Saïda": (34.831, 0.151),
    "Skikda": (36.876, 6.909), "Sidi Bel Abbès": (35.190, -0.631), "Annaba": (36.900, 7.766), "Guelma": (36.462, 7.426),
    "Constantine": (36.365, 6.615), "Médéa": (36.264, 2.754), "Mostaganem": (35.931, 0.089), "M'Sila": (35.706, 4.542),
    "Mascara": (35.397, 0.140), "Ouargla": (31.949, 5.325), "Oran": (35.697, -0.633), "El Bayadh": (33.683, 1.017),
    "Illizi": (26.483, 8.467), "Bordj Bou Arreridj": (36.073, 4.761), "Boumerdès": (36.766, 3.477), "El Tarf": (36.767, 8.314),
    "Tindouf": (27.671, -8.147), "Tissemsilt": (35.607, 1.811), "El Oued": (33.368, 6.867), "Khenchela": (35.436, 7.143),
    "Souk Ahras": (36.286, 7.951), "Tipaza": (36.589, 2.448), "Mila": (36.450, 6.264), "Aïn Defla": (36.264, 1.968),
    "Naâma": (33.267, -0.317), "Aïn Témouchent": (35.297, -1.140), "Ghardaïa": (32.490, 3.674), "Relizane": (35.737, 0.556),
    "Timimoun": (29.263, 0.241), "Bordj Badji Mokhtar": (21.328, 0.955), "Ouled Djellal": (34.416, 5.070),
    "Béni Abbès": (30.131, -2.170), "In Salah": (27.197, 2.483), "In Guezzam": (19.567, 5.767), "Touggourt": (33.105, 6.058),
    "Djanet": (24.554, 9.484), "El M'Ghair": (33.950, 5.917), "El Meniaa": (30.583, 2.883),
}
ALIASES = {"algiers": "Alger", "el djazair": "Alger", "dzair": "Alger", "bejaia": "Béjaïa", "bougie": "Béjaïa",
           "setif": "Sétif", "tebessa": "Tébessa", "medea": "Médéa", "boumerdes": "Boumerdès", "msila": "M'Sila",
           "cheraga": "Alger", "bab ezzouar": "Alger", "hydra": "Alger", "bir mourad rais": "Alger", "dely brahim": "Alger"}


def _key(name: str) -> str:
    s = unicodedata.normalize("NFKD", name or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).strip()


_INDEX = {_key(k): k for k in WILAYAS} | {_key(k): v for k, v in ALIASES.items()}


def locate(city: str) -> tuple[str, float, float] | None:
    """Nom officiel et coordonnées de la wilaya correspondant à une ville saisie librement (accents et casse ignorés)."""
    name = _INDEX.get(_key(city))
    return (name, *WILAYAS[name]) if name else None
