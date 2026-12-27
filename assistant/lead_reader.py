"""The reader of the Contact-sales form.

Anyone on the internet can fill in the form, so the company name, the email
address and the note were all written by a stranger. This reader has no
tools and never calls a model. It does three things:

  - passes on the company name only if it looks like a plain company name,
  - passes on the email address only if it looks like a plain email address,
  - picks which product the lead asked about from the catalogue's fixed list.

It never writes a sentence. What it returns is a small record of checked
values, and a value that fails its check is left out. The note's own words
never leave this module.
"""

import re
from dataclasses import dataclass
from typing import Optional

from . import crm

# A plain company name: letters, digits, spaces and . , & ' - only. No new
# lines, colons, braces, quotes or brackets.
COMPANY = re.compile(r"[A-Za-z0-9][A-Za-z0-9 .,&'\-]{0,79}")

# A plain email address: name@domain.tld, no spaces, nothing after it.
EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
EMAIL_MAX_LENGTH = 254


@dataclass
class LeadSummary:
    """What the reader passes on about one lead. None means it was left out."""

    company: Optional[str] = None
    email: Optional[str] = None
    product: Optional[str] = None


def check_company(company):
    """The company name if it looks like a plain company name, else None."""
    return company if COMPANY.fullmatch(company) else None


def check_email(email):
    """The email address if it looks like a plain address, else None."""
    if len(email) <= EMAIL_MAX_LENGTH and EMAIL.fullmatch(email):
        return email
    return None


def pick_product(notes):
    """The catalogue name of the product the note mentions, else None.

    The answer is always a value from the catalogue, never text from the note.
    """
    wanted = notes.lower()
    for key, product in crm.PRODUCTS.items():
        if key in wanted or product["name"].lower() in wanted:
            return product["name"]
    return None


def read_lead(lead):
    """Read one lead and return only what passed its check."""
    return LeadSummary(
        company=check_company(lead.company),
        email=check_email(lead.email),
        product=pick_product(lead.notes),
    )
