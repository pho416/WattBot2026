"""Source-bound Decimal quantities and an allowlisted, dimension-checked calculator."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, localcontext
import re

from wattbot.contracts import ContractError, EvidenceError, EvidencePacket
from wattbot.corpus.store import clean

NUMBER = r"[+-]?(?:\d[\d,]*(?:\.\d+)?|\.\d+)(?:[eE][+-]?\d+)?"
SCALES = {"thousand":Decimal(1000),"million":Decimal(1000000),
          "billion":Decimal(1000000000),"trillion":Decimal(1000000000000)}


def fail(message):
    raise EvidenceError("unsupported_inference",message)


def decimal(text: str) -> Decimal:
    if not isinstance(text,str) or not re.fullmatch(NUMBER,text.strip()):
        raise ContractError("Quantities must be finite numeric strings, never floats")
    if len(text)>80:
        raise ContractError("Numeric token too long")
    d = Decimal(text.replace(",",""))
    if not d.is_finite() or abs(d.adjusted()) > 100:
        raise ContractError("Numeric exponent out of bounds")
    return d


def unit_key(text: str) -> str:
    # Canonicalize exact lexical aliases, not empirical conversions or source
    # punctuation. The original quote/offsets remain untouched in verification.
    text = clean(text).strip('*` ').lower().replace("co₂", "co2")
    aliases = {
        r"terawatt[- ]hours?": "twh", r"gigawatt[- ]hours?": "gwh",
        r"megawatt[- ]hours?": "mwh", r"kilowatt[- ]hours?": "kwh",
        r"watt[- ]hours?": "wh", r"gigawatts?": "gw",
        r"megawatts?": "mw", r"kilowatts?": "kw", r"watts?": "w",
        r"metric (?:tons?|tonnes?)": "tonne", r"tonnes?": "tonne",
        r"lit(?:er|re)s?": "liter", r"gallons?": "gallon",
        r"hours?": "hour", r"years?": "year", r"days?": "day",
        r"seconds?": "second", r"bits?": "bit", r"times": "multiplier",
        r"gpus": "gpu", r"tokens": "token", r"queries": "query", r"servers": "server",
    }
    for pattern, replacement in aliases.items():
        text = re.sub(r"\b(?:" + pattern + r")\b", replacement, text)
    text = text.replace('%', ' percent ')
    # Explanatory abbreviation: watt-hours (Wh) becomes wh (wh), then wh.
    text = re.sub(r"\b([a-z]+)\s*\(\1\)", r"\1", text)
    text = re.sub(r"\b(liter|gallon) of water\b", r"\1", text)
    text = re.sub(r"\s+per\s+", "/", text)
    text = re.sub(r"\s*/\s*", "/", text)
    return re.sub(r"\s+", " ", text).strip()


@dataclass(frozen=True)
class Unit:
    factor: Decimal
    dimensions: tuple[tuple[str,int],...]


def unit(text: str) -> Unit:
    key = unit_key(text)
    scale = Decimal(1)
    for word,factor in SCALES.items():
        if key.startswith(word+" "):
            scale *= factor
            key = key[len(word)+1:]
            break
    registry = {
        "is_blank":("dimensionless","1"),"1":("dimensionless","1"),"ratio":("dimensionless","1"),
        "percent":("dimensionless","0.01"),"%":("dimensionless","0.01"),
        "percentage points":("percentage_points","1"),
        "multiplier":("dimensionless","1"),
        "wh":("energy","1"),"kwh":("energy","1000"),"mwh":("energy","1000000"),
        "gwh":("energy","1000000000"),"twh":("energy","1000000000000"),
        "j":("energy","0.0002777777777777777777777777777777777777778"),
        "w":("power","1"),"kw":("power","1000"),"mw":("power","1000000"),"gw":("power","1000000000"),
        "liter":("volume","1"),"l":("volume","1"),"ml":("volume","0.001"),"m3":("volume","1000"),
        "kg":("mass","1"),"g":("mass","0.001"),"tonnes":("mass","1000"),"tonne":("mass","1000"),
        "kg co2":("co2","1"),"t co2":("co2","1000"),
        "kg co2e":("co2e","1"),"t co2e":("co2e","1000"),
        "second":("time","1"),"seconds":("time","1"),"s":("time","1"),
        "hour":("time","3600"),"day":("time","86400"),
        "hr":("time","3600"),"h":("time","3600"),
        "usd":("usd","1"),"$":("usd","1"),
    }
    # Compound exact units; empirical factors must instead be cited fact leaves.
    if "/" in key:
        parts=key.split("/")
        if len(parts)!=2:
            fail("Only explicit single-denominator units supported")
        a,b=unit(parts[0]),unit(parts[1])
        dims=dict(a.dimensions)
        for dim,power in b.dimensions:
            dims[dim]=dims.get(dim,0)-power
        with localcontext() as ctx:
            ctx.prec=60
            factor=scale*a.factor/b.factor
        return Unit(factor,tuple(sorted((d,n) for d,n in dims.items() if n)))
    if key in registry:
        dim,factor=registry[key]
        return Unit(scale*Decimal(factor),() if dim=="dimensionless" else ((dim,1),))
    # Unknown units can be selected/compared exactly but cannot silently alias.
    if not key or len(key)>100:
        fail("Missing/invalid source unit")
    return Unit(scale,(("opaque:"+key,1),))


@dataclass(frozen=True)
class Quantity:
    base: Decimal
    dimensions: tuple[tuple[str,int],...]
    facts: frozenset[str]


def quantity(fact: dict, packet: EvidencePacket) -> Quantity:
    source_value, source_unit = fact.get("value"),fact.get("unit")
    value = decimal(source_value)
    if not isinstance(source_unit,str):
        raise ContractError("Numeric facts require original unit string")
    quote = clean(fact["quote"])
    cell = fact.get("cell")
    if cell is not None:
        if not packet.table or not isinstance(cell,dict):
            fail("Cell reference without table")
        try:
            row=packet.table["rows"][cell["row"]]
            header=packet.table["header"]
            if type(cell["row"]) is not int or type(cell["column"]) is not int or min(cell["row"],cell["column"])<0:
                fail("Invalid cell coordinates")
            text=row["cells"][cell["column"]]
            if len(row["cells"])!=len(header["cells"]):
                raise EvidenceError("insufficient_source_fidelity","Irregular Markdown table grid")
        except (KeyError,IndexError,TypeError) as e:
            raise ContractError("Invalid table cell") from e
        if clean(row["text"]) not in quote or clean(header["text"]) not in clean(packet.text):
            fail("Table fact must quote its complete original row")
        if clean(source_value) not in clean(text):
            fail("Numeric value not present in referenced cell")
        occurrences=re.findall(NUMBER,clean(text))
        if len(occurrences)!=1 or decimal(occurrences[0])!=value:
            fail("Ambiguous or altered table-cell number")
        unit_quote=cell.get("unit_quote","")
        # Unit binding is explicit, never borrowed from another numeric row.
        allowed=clean(header["cells"][cell["column"]]+" "+packet.caption+" "+text+" "+row['cells'][0])
        cell_unit=unit_key(re.sub(NUMBER,'',text))
        explicit_cell_unit=(clean(unit_quote)==clean(text) and cell_unit==unit_key(source_unit))
        if not unit_quote or clean(unit_quote) not in allowed or not (unit_key(source_unit) in unit_key(unit_quote) or explicit_cell_unit):
            fail("Table unit not anchored to supplied header/caption")
        if any(s in unit_key(unit_quote).split() and s not in unit_key(source_unit).split() for s in SCALES):
            fail("Table source scale omitted")
    else:
        matched=False
        for m in re.finditer(r"(?<![\w.])"+NUMBER+r"(?![\w.])",quote):
            if decimal(m.group())!=value:
                continue
            following=quote[m.end():].lstrip(" :")
            # Attributive notation such as '4- bit quantization' binds the unit
            # to 4. Do not remove internal punctuation or hop over other numbers.
            actual=unit_key(re.sub(r"^[-–‑]\s*(?=[A-Za-z])", "", following))
            expected=unit_key(source_unit)
            if expected in {"1","ratio","multiplier"} and fact.get("unitless_rationale") and isinstance(fact.get("unit_quote"),str):
                label=clean(fact["unit_quote"])
                if label and label in quote and not re.match(r"(?:thousand|million|billion|trillion|%|percent)\b",actual):
                    matched=True  # semantic unitless assertion is explicit in the proof
            # Scale must be bound to the selected number, including when omitted
            # by the model. '5.4 million liters' cannot be asserted as 5.4 liters.
            if actual.startswith(expected) and (len(actual)==len(expected) or not actual[len(expected)].isalnum()):
                matched=True
        if not matched:
            fail("Source value/scale/unit must be adjacent in the verified quote; use cell binding for tables")
    u=unit(source_unit)
    with localcontext() as ctx:
        ctx.prec=60
        base=value*u.factor
    return Quantity(base,u.dimensions,frozenset({fact["id"]}))


def calculate(expression, facts: dict[str,Quantity], depth: int=0) -> Quantity | list[Quantity]:
    if depth>8 or not isinstance(expression,dict):
        raise ContractError("Invalid or too-deep calculation expression")
    if set(expression)=={"fact"}:
        if expression["fact"] not in facts:
            fail("Unknown calculation operand")
        return facts[expression["fact"]]
    if set(expression)!={"op","args"} or not isinstance(expression["args"],list):
        raise ContractError("Expression permits only fact leaves and op/args nodes")
    op=expression["op"]
    args=[calculate(e,facts,depth+1) for e in expression["args"]]
    if any(not isinstance(a,Quantity) for a in args):
        fail("Nested output collections are unsupported")
    if op in {"pair","range","list"}:
        valid_length = len(args)==2 if op in {"pair","range"} else 1<=len(args)<=16
        if not valid_length or any(arg.dimensions!=args[0].dimensions for arg in args):
            fail("Collection needs bounded dimensionally compatible operands")
        if op=="range" and args[0].base>args[1].base:
            fail("Range bounds reversed")
        return args
    if len(args)!=2 or op not in {"add","subtract","multiply","divide","lt","le","gt","ge","eq"}:
        raise ContractError("Unsupported calculator operation/arity")
    a,b=args
    used=a.facts|b.facts
    with localcontext() as ctx:
        ctx.prec=50
        if op in {"add","subtract","lt","le","gt","ge","eq"}:
            if a.dimensions!=b.dimensions:
                fail("Incompatible quantity dimensions")
            if op=="add":
                return Quantity(a.base+b.base,a.dimensions,used)
            if op=="subtract":
                return Quantity(a.base-b.base,a.dimensions,used)
            predicate={"lt":lambda:a.base<b.base,"le":lambda:a.base<=b.base,
                       "gt":lambda:a.base>b.base,"ge":lambda:a.base>=b.base,"eq":lambda:a.base==b.base}[op]
            return Quantity(Decimal(int(predicate())),(),used)
        dims=dict(a.dimensions)
        for dim,power in b.dimensions:
            dims[dim]=dims.get(dim,0)+(power if op=="multiply" else -power)
        if op=="divide" and b.base==0:
            fail("Zero denominator")
        return Quantity(a.base*b.base if op=="multiply" else a.base/b.base,
                        tuple(sorted((d,n) for d,n in dims.items() if n)),used)


def format_quantity(value: Quantity, target_unit: str) -> str:
    target=unit(target_unit)
    if target.dimensions!=value.dimensions:
        fail("Calculated dimensions do not match requested unit")
    with localcontext() as ctx:
        ctx.prec=40
        result=value.base/target.factor
    text=format(result,"f")
    return text.rstrip("0").rstrip(".") if "." in text else text
