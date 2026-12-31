"""Run configuration: JSON files, checked on load. Described in `docs/configuration.md`."""

import json
import re
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    ValidationError,
    model_validator,
)
from pydantic_core import ErrorDetails

from spc.engine import Limits
from spc.protein import MAX_INT, MIN_INT


class ConfigError(ValueError):
    """The configuration, or the enzyme file it names, is not usable."""


type Constant = Annotated[int, Field(ge=MIN_INT, le=MAX_INT)]


def _check_constant_name(name: object) -> object:
    if not (isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name)):
        raise ValueError("names use letters, digits and '_', and start with a letter")
    return name


def _check_amount(amount: object) -> object:
    is_constant = isinstance(amount, str) and re.fullmatch(r"\$[A-Za-z][A-Za-z0-9_]*", amount)
    if not is_constant and (type(amount) is not int or amount < 0):
        raise ValueError('should be a whole number, or a constant such as "$scale"')
    return amount


type ConstantName = Annotated[str, BeforeValidator(_check_constant_name)]
type Amount = Annotated[int | str, BeforeValidator(_check_amount)]


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Infusion(_Section):
    copies: Amount
    particles: Annotated[list[str], Field(min_length=1)]
    region: str | None = None


class Observation(_Section):
    name: Annotated[str, Field(min_length=1)]
    count: str | None = None
    minimum: str | None = None
    sum: str | None = None
    region: str | None = None

    @model_validator(mode="after")
    def _one_measurement(self) -> Self:
        if [self.count, self.minimum, self.sum].count(None) != 2:
            raise ValueError("needs one of 'count', 'minimum' or 'sum'")
        return self


type Range = Annotated[list[Annotated[int, Field(ge=0)]], Field(min_length=2, max_length=2)]


class Region(_Section):
    """A block of places, or those along the edge of another region.

    `x`, `y` and `z` are the first and last column, row and layer. Leave one out for all.
    """

    x: Range | None = None
    y: Range | None = None
    z: Range | None = None
    just_inside: str | None = None
    just_outside: str | None = None

    @model_validator(mode="after")
    def _one_kind(self) -> Self:
        is_block = any(span is not None for span in (self.x, self.y, self.z))
        if [is_block, self.just_inside is not None, self.just_outside is not None].count(True) > 1:
            raise ValueError("give 'just_inside' or 'just_outside' alone")
        return self


def _check_others(chances: dict[str, int | str]) -> dict[str, int | str]:
    if "others" not in chances:
        raise ValueError("needs a chance for 'others', the labels not listed")
    return chances


type Chances = Annotated[dict[ConstantName, Amount], AfterValidator(_check_others)]


class ChannelSettings(_Section):
    open: str  # a pattern for the particles that are open channels
    passes_per_1000: Chances


class MembraneSettings(_Section):
    around: str
    passes_per_1000: Chances
    channels: list[ChannelSettings] = []


class SpaceSettings(_Section):
    layout: Literal["line", "hexagons", "layers"]
    width: Annotated[int, Field(ge=1)] | None = None
    height: Annotated[int, Field(ge=1)] | None = None
    moves_per_1000: Chances
    regions: dict[ConstantName, Region] = {}
    membranes: list[MembraneSettings] = []

    @model_validator(mode="after")
    def _fits_the_layout(self) -> Self:
        needed = {"line": [], "hexagons": ["width"], "layers": ["width", "height"]}[self.layout]
        given = [name for name in ("width", "height") if getattr(self, name) is not None]
        if given != needed:
            sizes = " and ".join(needed) or "no sizes"
            raise ValueError(f"the layout {self.layout!r} needs {sizes}; 'places' gives the rest")
        earlier: set[str] = set()
        for name, region in self.regions.items():
            other = region.just_inside or region.just_outside
            if other is not None and other not in earlier:
                raise ValueError(f"regions.{name}: there is no region {other!r} listed before it")
            earlier.add(name)
        for i, membrane in enumerate(self.membranes):
            if membrane.around not in self.regions:
                raise ValueError(f"membranes[{i}].around: there is no region {membrane.around!r}")
        return self


class LimitSettings(_Section):
    particles: Annotated[int, Field(ge=1)] = Limits.particles
    size: Annotated[int, Field(ge=1)] = Limits.size
    tries: Annotated[int, Field(ge=1)] = Limits.tries


class Config(_Section):
    enzymes: str
    ticks: Annotated[int, Field(ge=0)]
    places: Annotated[int, Field(ge=1)]
    space: SpaceSettings | None = None
    seed: Annotated[int, Field(ge=0)] | None = None
    engine: Literal["fast", "reference"] = "fast"
    sample: Annotated[int, Field(ge=1)] | None = None
    constants: dict[ConstantName, Constant] = {}
    infuse: Annotated[list[Infusion], Field(min_length=1)]
    conserve_mass: bool = False
    masses: dict[ConstantName, Annotated[int, Field(ge=1)]] = {}
    conserve_energy: bool = False
    light: Amount = 0
    observe: list[Observation] = []
    observe_every: Annotated[int, Field(ge=1)] = 1
    limits: LimitSettings = LimitSettings()

    @model_validator(mode="after")
    def _masses_are_used(self) -> Self:
        if self.masses and not self.conserve_mass:
            raise ValueError("'masses' has no effect unless 'conserve_mass' is true")
        return self

    @model_validator(mode="after")
    def _regions_exist(self) -> Self:
        known = self.space.regions if self.space else {}
        named = [(f"infuse[{i}]", item.region) for i, item in enumerate(self.infuse)]
        named += [(f"observe[{i}]", item.region) for i, item in enumerate(self.observe)]
        for where, region in named:
            if region is not None and region not in known:
                raise ValueError(f"{where}.region: there is no region {region!r}")
        return self

    @model_validator(mode="after")
    def _light_is_used(self) -> Self:
        if self.light and not self.conserve_energy:
            raise ValueError("'light' has no effect unless 'conserve_energy' is true")
        return self

    @model_validator(mode="after")
    def _can_be_sampled(self) -> Self:
        if self.sample is not None:
            if self.space is not None:
                raise ValueError("'sample' needs a well-mixed volume, so it can't be with 'space'")
            if self.engine != "fast":
                raise ValueError("'sample' needs the fast engine")
            if self.sample > self.limits.particles:
                raise ValueError("'sample' cannot be more than 'limits.particles'")
        return self

    @model_validator(mode="after")
    def _names_differ(self) -> Self:
        names = [o.name for o in self.observe]
        for name in names:
            if names.count(name) > 1:
                raise ValueError(f"two 'observe' entries are named {name!r}")
        return self


def _no_duplicates(pairs: list[tuple[str, object]]) -> dict[str, object]:
    found: dict[str, object] = {}
    for key, value in pairs:
        if key in found:
            raise ConfigError(f"{key!r} appears twice in the same object")
        found[key] = value
    return found


def parse_config(text: str) -> Config:
    try:
        data = json.loads(text, object_pairs_hook=_no_duplicates)
    except json.JSONDecodeError as problem:
        where = f"line {problem.lineno}, column {problem.colno}"
        raise ConfigError(f"not valid JSON: {where}: {problem.msg}") from None
    if not isinstance(data, dict):
        raise ConfigError("the file should hold one JSON object: { ... }")
    try:
        return Config.model_validate(data)
    except ValidationError as problems:
        raise ConfigError("\n".join(map(_describe, problems.errors()))) from None


def with_setting(config: Config, name: str, value: int) -> Config:
    """A copy with one constant, or `places` or `sample`, changed."""
    data = config.model_dump()
    settings = ("places", "sample")
    if name in settings and name in config.constants:
        raise ConfigError(f"{name} is both a setting and a constant here; rename the constant")
    if name in settings:
        data[name] = value
    elif name in config.constants:
        data["constants"] = config.constants | {name: value}
    else:
        known = ", ".join([*settings, *config.constants])
        raise ConfigError(f"{name} is not something that can be changed here; choose from {known}")
    try:
        return Config.model_validate(data)
    except ValidationError as problems:
        raise ConfigError("\n".join(map(_describe, problems.errors()))) from None


def _describe(problem: ErrorDetails) -> str:
    where = ""
    for part in problem["loc"]:
        if part == "[key]":
            continue
        where += f"[{part}]" if isinstance(part, int) else f".{part}" if where else str(part)
    message = problem["msg"].removeprefix("Value error, ")
    message = {"missing": "is required", "extra_forbidden": "is not a known setting"}.get(
        problem["type"], message[:1].lower() + message[1:]
    )
    return f"{where}: {message}" if where else message


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as problem:
        reason = getattr(problem, "strerror", None) or "it is not UTF-8 text"
        raise ConfigError(f"cannot read {path}: {reason}") from None
