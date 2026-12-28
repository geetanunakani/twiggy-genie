"""Request and response schemas for users."""
import unicodedata
from datetime import datetime
from typing import Annotated, Literal

from pydantic import (BaseModel, BeforeValidator, ConfigDict, Field,
                      StringConstraints, field_validator, model_validator)

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
Allergen = Literal["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]

# Spellings stored as the dataset writes them. Other cities are kept as sent.
KNOWN_CITIES = {c.lower(): c for c in
                ("Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune")}
KNOWN_CITIES["bangalore"] = "Bengaluru"
ALLERGEN_ALIASES = {
    "peanuts": ["peanut"],
    "tree nut": ["tree_nut"],
    "tree nuts": ["tree_nut"],
    "tree_nuts": ["tree_nut"],
    "eggs": ["egg"],
    "milk": ["dairy"],
    "soya": ["soy"],
    "wheat": ["gluten"],

    # Shellfish aliases
    "prawn": ["shellfish"],
    "prawns": ["shellfish"],
    "shrimp": ["shellfish"],
    "crab": ["shellfish"],
    "lobster": ["shellfish"],

    # Ambiguous, so exclude both.
    "nuts": ["peanut", "tree_nut"],
}


def _city(value):
    if not isinstance(value, str):
        return value
    name = " ".join(value.split())
    if not 2 <= len(name) <= 60 or not all(c.isalpha() or c in " .'-()" or
                                           unicodedata.category(c).startswith("M") for c in name):
        raise ValueError("city must be a name of 2 to 60 characters")
    return KNOWN_CITIES.get(name.lower(), name)


def _allergens(value):
    """Map common spellings to dataset tags. Unknown values fail validation."""
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        return value
    found = set()
    for item in value:
        key = " ".join(item.lower().split())
        found.update(ALLERGEN_ALIASES.get(key, [key]))
    unsupported = sorted(found - set(Allergen.__args__))
    if unsupported:
        raise ValueError(f"unsupported allergen(s): {', '.join(map(repr, unsupported))}. "
                         f"Supported: {', '.join(Allergen.__args__)}")
    return sorted(found)


CityField = Annotated[str, BeforeValidator(_city)]
Allergens = Annotated[list[Allergen], BeforeValidator(_allergens), Field(max_length=20)]
Budget = Annotated[float, Field(gt=0, le=1_000_000, strict=True, allow_inf_nan=False)]
Address = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)]


class TokenRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    diet: Diet
    allergens: Allergens  # required: send [] for none
    city: CityField
    budget: Budget
    address: Address | None = None


class ProfileUpdate(BaseModel):
    """Only these fields can be changed. Anything else is rejected."""
    model_config = ConfigDict(extra="forbid")

    diet: Diet | None = None
    allergens: Allergens | None = None
    city: CityField | None = None
    budget: Budget | None = None
    address: Address | None = None

    @field_validator("diet", "allergens", "city", "budget", mode="before")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("cannot be null")
        return value

    @model_validator(mode="after")
    def not_empty(self):
        if not self.model_fields_set:
            raise ValueError("send at least one field")
        return self


class UserProfile(BaseModel):
    user_id: str
    diet: Diet
    allergens: list[Allergen]
    city: str
    budget: float
    address: str | None
    created_at: datetime
    updated_at: datetime


class TokenResponse(BaseModel):
    token: str
    token_type: Literal["bearer"] = "bearer"
    user_id: str
    user: UserProfile
