"""Validation rules for dataset records. Strict: no type coercion, no defaults."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

City = Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]
VegType = Literal["veg", "egg", "nonveg"]
Allergen = Literal["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]
CLOCK = r"([01]\d|2[0-3]):[0-5]\d"


class Record(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")


class RestaurantRecord(Record):
    id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    city: City
    cuisine: str = Field(min_length=1)
    description: str
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    rating: float = Field(ge=0, le=5)
    open_hours: str = Field(pattern=rf"^{CLOCK}-{CLOCK}$")
    is_open: bool
    price_band: int = Field(ge=1, le=4)


class DishRecord(Record):
    id: str = Field(pattern=r"^D\d{4}$")
    restaurant_id: str = Field(pattern=r"^R\d{3}$")
    name: str = Field(min_length=1)
    veg_type: VegType
    jain_friendly: bool
    spice_level: int = Field(ge=0, le=5)  # README says 1-5, the data also uses 0
    allergens: list[Allergen]  # required: missing must never mean "no allergens"
    price: int = Field(gt=0)
    prep_minutes: int = Field(gt=0)
    rating: float = Field(ge=0, le=5)

    @model_validator(mode="after")
    def diet_is_consistent(self):
        if self.jain_friendly and self.veg_type != "veg":
            raise ValueError("jain_friendly dish must be veg")
        if self.veg_type == "egg" and "egg" not in self.allergens:
            raise ValueError("egg dish must list the egg allergen")
        return self
