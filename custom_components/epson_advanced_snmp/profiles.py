"""Model overlays; unknown models get only standard MIB telemetry."""
from dataclasses import dataclass
import re

EPSON = '1.3.6.1.4.1.1248.1.2.2.'


@dataclass(frozen=True)
class Profile:
    st2_oid: str | None = None
    supplies: tuple[tuple[str, str], ...] = ()


GENERIC = Profile()
INK = ('photo_black', 'black', 'cyan', 'magenta', 'yellow', 'gray')
ET8500 = Profile(
    st2_oid=EPSON + '1.1.1.4.1',
    supplies=tuple((name, EPSON + f'28.1.1.2.1.{i}') for i, name in enumerate(INK, 1))
    + (('maintenance', EPSON + '28.1.1.2.1.7'),),
)


def select_profile(model: str) -> Profile:
    return ET8500 if re.search(r'\bET-8500\b', model, re.I) else GENERIC
