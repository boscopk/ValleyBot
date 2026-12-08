"""Calculadora de lucro de plantações (jogo base).

Porte para Python das contas do Stardew Profits (github.com/Thorinair/Stardew-Profits,
licença MIT — ver LICENSE-stardew-profits.txt): colheitas por período
(`harvests`), chance de qualidade (`Probability`/`Predict`), venda crua por
qualidade (`rawNetIncome`), barril (`getKegBasePrice`), jarra de conserva e
custo de semente/fertilizante (`seedLoss`/`fertLoss`). Versão simplificada do
modo padrão do site: sem modelo de previsão, sem replantio com as próprias
sementes, sem limite de máquinas e sem envelhecer em casco.

A conta é exata e determinística — o chat mostra a tabela daqui como está e a
IA só comenta em volta (assim o número nunca é "palpite" do modelo).
"""
from __future__ import annotations

import json
import math
import unicodedata
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

_DATA = Path(__file__).with_name("crops.json")

SEASON_LABELS = {
    "primavera": "Primavera",
    "verao": "Verão",
    "outono": "Outono",
    "inverno": "Inverno",
    "estufa": "Estufa",
}

# Fertilizantes (nomes da wiki PT). ratio = nível de qualidade; growth = fator de
# tempo de crescimento; cost = preço no Armazém do Pierre (0 = só por artesanato).
@dataclass(frozen=True)
class Fertilizer:
    key: str
    label: str
    ratio: int
    growth: float
    cost: int


FERTILIZERS: dict[str, Fertilizer] = {
    f.key: f
    for f in (
        Fertilizer("nenhum", "sem fertilizante", 0, 1.0, 0),
        Fertilizer("basico", "Fertilizante Básico", 1, 1.0, 100),
        Fertilizer("qualidade", "Fertilizante de Qualidade", 2, 1.0, 150),
        Fertilizer("premium", "Fertilizante Premium", 3, 1.0, 0),
        Fertilizer("solo_foliar", "Solo Foliar", 0, 0.9, 100),
        Fertilizer("solo_foliar_premium", "Solo Foliar Premium", 0, 0.75, 150),
        Fertilizer("hiper_solo_foliar", "Hiper Solo Foliar", 0, 0.67, 0),
    )
}

SORT_KEYS = ("cru", "barril", "conserva")


@dataclass
class CalcParams:
    season: str  # chave de SEASON_LABELS
    days: int | None = None  # dias que faltam (None = estação inteira)
    fertilizer: str = "nenhum"
    level: int = 0  # nível de cultivo (0–10; comida pode subir até 14)
    tiller: bool = False  # Cultivador: +10% na venda crua
    artisan: bool = False  # Artesão: +40% em barril/conserva
    agriculturist: bool = False  # Agricultor: crescem 10% mais rápido
    plants: int | None = None  # quantas plantas (None = conta por 1 planta)
    budget: int | None = None  # ouro pra sementes+fertilizante na 1ª plantação
    sort: str = "cru"  # cru / barril / conserva
    crops: list[str] = field(default_factory=list)  # chaves pedidas pelo usuário
    # Pediu inverno sem citar plantação: nada da loja cresce fora da Estufa,
    # então a conta vira a da Estufa (e o bloco avisa).
    from_winter: bool = False


@dataclass
class CropResult:
    key: str
    name: str
    harvests: int
    planted: int
    seed_cost: int  # por semente
    seed_source: str
    raw: float | None  # lucro total no período (já com semente/fertilizante)
    keg: float | None
    jar: float | None
    keg_label: str | None
    jar_label: str | None
    buyable: bool


@lru_cache
def _data() -> dict:
    return json.loads(_DATA.read_text(encoding="utf-8"))


def crops() -> dict[str, dict]:
    return _data()["crops"]


def season_days(season: str) -> int:
    return _data()["seasons"][season]["days"]


def season_crops(season: str) -> list[str]:
    return list(_data()["seasons"][season]["crops"])


def seasons_of(key: str) -> list[str]:
    return [s for s, v in _data()["seasons"].items() if key in v["crops"]]


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c)).replace("-", " ").strip()


def find_crop(name: str) -> str | None:
    """Nome em PT ou EN (sem acento/caixa) → chave. Aceita plural simples."""
    n = _norm(name)
    if not n:
        return None
    for key, c in crops().items():
        for cand in (c["pt"], c["en"], key):
            cn = _norm(cand)
            if n == cn or n.rstrip("s") == cn.rstrip("s"):
                return key
    return None


# --------------------------------------------------------------------------- #
# Contas (espelham as funções do Stardew Profits)
# --------------------------------------------------------------------------- #
def _growth_days(crop: dict, fert: Fertilizer, agriculturist: bool) -> int:
    factor = fert.growth - 0.1 if agriculturist else fert.growth
    return math.ceil(crop["initial"] * factor)


def harvests(crop: dict, days: int, fert: Fertilizer, agriculturist: bool = False) -> int:
    """Colheitas num período de `days` dias plantando no dia 1 (`harvests()`)."""
    is_tea = crop["en"] == "Tea Leaves"

    def counts(day: int) -> bool:
        # Chá só dá folha nos últimos 7 dias de cada estação.
        return day <= days and (not is_tea or ((day - 1) % 28 + 1) > 21)

    n = 0
    day = 1 + _growth_days(crop, fert, agriculturist)
    if counts(day):
        n += 1
    while day <= days:
        day += crop["regrow"] if crop["regrow"] > 0 else _growth_days(crop, fert, agriculturist)
        if counts(day):
            n += 1
    return n


def quality_probability(level: int, fert_ratio: int, is_tea: bool = False) -> dict[str, float]:
    """Chance de cada qualidade (`Probability()`/`Predict()`)."""
    if is_tea:
        return {"regular": 1.0, "silver": 0.0, "gold": 0.0, "iridium": 0.0}
    gold = 0.2 * (level / 10.0) + 0.2 * fert_ratio * ((level + 2.0) / 12.0) + 0.01
    silver = min(0.75, gold * 2.0)
    iridium = gold / 2.0 if fert_ratio >= 3 else 0.0
    p_gold = gold * (1 - iridium) if fert_ratio >= 3 else gold
    p_silver = (1 - gold) * silver
    if fert_ratio >= 3:
        p_silver = max(0.0, (1 - gold) * (1 - iridium))
    p_regular = (1 - gold) * (1 - silver) if fert_ratio < 3 else 0.0
    return {"regular": p_regular, "silver": p_silver, "gold": p_gold, "iridium": iridium}


def raw_value(price: float, count: float, prob: dict[str, float], tiller: bool) -> float:
    """Venda crua por qualidade (`rawNetIncome()`): prata ×1,25, ouro ×1,5 e
    irídio ×2, truncados como no jogo; Cultivador +10%."""
    total = (
        price * count * prob["regular"]
        + math.trunc(price * 1.25) * count * prob["silver"]
        + math.trunc(price * 1.5) * count * prob["gold"]
        + price * 2 * count * prob["iridium"]
    )
    return total * 1.1 if tiller else total


def keg_price(crop: dict) -> float | None:
    """`getKegBasePrice()`: valor fixo (cerveja, café...) ou vinho ×3 / suco ×2,25."""
    if not crop.get("keg_type"):
        return None
    if crop.get("keg") is not None:
        return crop["keg"]
    return crop["price"] * (3 if crop["keg_type"] == "Wine" else 2.25)


def jar_price(crop: dict) -> float | None:
    """Geleia/picles: 2 × preço + 50."""
    if not crop.get("jar_type"):
        return None
    return crop["price"] * 2 + 50


def seed_cost(crop: dict) -> tuple[int, str]:
    """Semente mais barata à venda (`minSeedCost()`) e onde comprar."""
    s = crop["seeds"]
    options = [
        (s["pierre"], "Armazém do Pierre"),
        (s["joja"], "Mercado Joja"),
        (s["special"], s.get("special_loc") or "loja especial"),
    ]
    options = [o for o in options if o[0]]
    if not options:
        return 0, "não é vendida"
    return min(options, key=lambda o: o[0])


_KEG_LABELS = {"Wine": "vinho", "Juice": "suco", "Beer": "cerveja", "Pale Ale": "cerveja clara",
               "Coffee": "café", "Tea": "chá verde"}
_JAR_LABELS = {"Jelly": "geleia", "Pickles": "picles"}


def crop_profit(key: str, p: CalcParams) -> CropResult:
    crop = crops()[key]
    fert = FERTILIZERS[p.fertilizer]
    days = p.days or season_days(p.season)
    is_tea = crop["en"] == "Tea Leaves"
    n_harv = harvests(crop, days, fert, p.agriculturist)
    cost, source = seed_cost(crop)

    planted = p.plants or 1
    if p.budget and not p.plants:
        per_plant = cost + fert.cost
        planted = p.budget // per_plant if per_plant else 0

    # Produção extra (ex.: batata às vezes dá 2) entra como média.
    per_harvest = 1.0 + crop["extra_perc"] * crop["extra"]
    total_crops = planted * per_harvest * n_harv

    # Custos: semente (replanta a cada colheita se não rebrota) e fertilizante.
    seeds_bought = planted * (n_harv if crop["regrow"] == 0 and n_harv > 0 else 1)
    expenses = cost * seeds_bought + fert.cost * planted

    prob = quality_probability(min(p.level, 14), fert.ratio, is_tea)
    raw = raw_value(crop["price"], total_crops, prob, p.tiller) - expenses

    # Barril/conserva: uma máquina por fruto, sem limite (`itemsMade`).
    items = math.floor(planted * per_harvest) * n_harv
    kp, jp = keg_price(crop), jar_price(crop)
    keg = jar = None
    if kp is not None:
        mult = 1.4 if p.artisan and crop["keg_type"] != "Coffee" else 1.0
        keg = items * kp * mult - expenses
    if jp is not None:
        jar = items * jp * (1.4 if p.artisan else 1.0) - expenses

    return CropResult(
        key=key, name=crop["pt"], harvests=n_harv, planted=planted, seed_cost=cost,
        seed_source=source, raw=raw, keg=keg, jar=jar,
        keg_label=_KEG_LABELS.get(crop.get("keg_type") or ""),
        jar_label=_JAR_LABELS.get(crop.get("jar_type") or ""),
        buyable=cost > 0,
    )


def _sort_value(r: CropResult, sort: str) -> float:
    v = {"cru": r.raw, "barril": r.keg, "conserva": r.jar}.get(sort)
    return v if v is not None else (r.raw if r.raw is not None else float("-inf"))


def rank(p: CalcParams, top: int = 8) -> tuple[list[CropResult], list[CropResult]]:
    """(ranking, pedidas). Ranking: plantações da estação com semente à venda e
    pelo menos 1 colheita no período, do maior pro menor lucro. Pedidas: as que
    o usuário citou (mesmo fora do ranking ou sem semente à venda)."""
    keys = season_crops(p.season)
    results = [crop_profit(k, p) for k in keys]
    sort = p.sort if p.sort in SORT_KEYS else "cru"
    ranked = sorted(
        (r for r in results if r.buyable and r.harvests > 0 and r.planted > 0),
        key=lambda r: _sort_value(r, sort), reverse=True,
    )[:top]
    asked = [crop_profit(k, p) for k in p.crops if k in crops()]
    return ranked, asked


# --------------------------------------------------------------------------- #
# Texto pro chat
# --------------------------------------------------------------------------- #
def _gold(v: float | None) -> str:
    if v is None:
        return "—"
    n = round(v)
    s = f"{abs(n):,}".replace(",", ".")
    return f"-{s}" if n < 0 else s


def assumptions(p: CalcParams, given: set[str] | None = None) -> str:
    """Premissas da conta. O que o usuário não disse sai com "(padrão)": numa
    continuação a IA lê essa linha no histórico e só repete o que ele informou."""
    given = given or set()

    def dflt(field_: str, text: str) -> str:
        return text if field_ in given else f"{text} (padrão)"

    if p.days:
        days_txt = f"{p.days} dias"
    elif p.season == "estufa":
        days_txt = f"{season_days(p.season)} dias"  # estufa: 4 estações, sem "faltam"
    else:
        days_txt = f"{season_days(p.season)} dias (estação inteira, padrão)"
    parts = [
        SEASON_LABELS[p.season],
        days_txt,
        dflt("fertilizante", FERTILIZERS[p.fertilizer].label),
        dflt("nivel", f"nível {p.level} de cultivo"),
    ]
    prof = [n for n, on in (("Cultivador", p.tiller), ("Agricultor", p.agriculturist),
                            ("Artesão", p.artisan)) if on]
    parts.append("profissões: " + ", ".join(prof) if prof else dflt("profissoes", "sem profissões"))
    if p.plants:
        parts.append(f"{p.plants} plantas")
    elif p.budget:
        parts.append(f"orçamento de {_gold(p.budget)} ouros")
    else:
        parts.append("por planta")
    return ", ".join(parts)


def missing_inputs(p: CalcParams, given: set[str]) -> list[str]:
    """O que ficou no padrão e vale perguntar (pra refazer a conta)."""
    out = []
    if "dias" not in given and p.season != "estufa":
        out.append("**quantos dias faltam** na estação")
    if "nivel" not in given:
        out.append("seu **nível de cultivo**")
    if "fertilizante" not in given:
        out.append("se vai usar **fertilizante** (e qual)")
    if "processar" not in given:
        out.append("se tem **barris ou jarras de conserva**")
    if "quantidade" not in given:
        out.append("**quantas plantas** (ou quanto ouro quer gastar)")
    return out


def has_results(p: CalcParams) -> bool:
    """A conta tem alguma linha pra mostrar?"""
    ranked, asked = rank(p, 1)
    return bool(ranked or asked)


def _empty_inputs(p: CalcParams) -> list[str]:
    if p.season == "estufa":
        return []
    return ["se quer a conta pra **Estufa**"]


def format_block(p: CalcParams, given: set[str] | None = None, top: int = 8) -> str:
    """Bloco pronto pro chat: selo, premissas, tabela e o que perguntar."""
    given = given or set()
    ranked, asked = rank(p, top)
    lines = ["### 🧮 Calculadora de lucro"]
    if p.from_winter:
        lines.append("No inverno nada que se compra na loja cresce fora da Estufa — "
                     "esta é a conta pra **Estufa**.")
    lines += [f"*Considerei: {assumptions(p, given)}.*", ""]

    shown = list(ranked)
    for a in asked:
        if a.key not in {r.key for r in shown}:
            shown.append(a)
    if not shown:
        lines.append(
            f"Nenhuma plantação com semente à venda dá colheita em "
            f"{p.days or season_days(p.season)} dias nessa estação."
        )
        if p.season == "inverno":
            lines.append("No inverno, plantar pra vender só compensa na **Estufa**.")
    else:
        unit = "lucro total" if (p.plants or p.budget) else "lucro por planta"
        lines += [
            f"| Plantação | Colheitas | Cru | Barril | Conserva |",
            "|---|---|---|---|---|",
        ]
        for r in shown:
            keg = f"{_gold(r.keg)} ({r.keg_label})" if r.keg is not None else "—"
            jar = f"{_gold(r.jar)} ({r.jar_label})" if r.jar is not None else "—"
            name = r.name if not (p.plants or p.budget) else f"{r.name} ×{r.planted}"
            lines.append(f"| {name} | {r.harvests} | {_gold(r.raw)} | {keg} | {jar} |")
        lines.append("")
        order = {"cru": "venda crua", "barril": "barril", "conserva": "conserva"}[
            p.sort if p.sort in SORT_KEYS else "cru"]
        lines.append(
            f"*Valores em ouros: {unit} no período, já descontando semente e "
            f"fertilizante; ordenado pela coluna {order}. Barril/conserva supõe "
            "uma máquina por fruto.*"
        )
        notes = [_seed_note(r) for r in shown
                 if r.seed_source not in ("Armazém do Pierre", "Mercado Joja")]
        if notes:
            lines.append("*Sementes fora do Pierre — " + "; ".join(notes) + ".*")

    # Sem resultado, nível/fertilizante/barril não mudam nada: só vale
    # perguntar o que pode mudar a conta.
    ask = missing_inputs(p, given) if shown else _empty_inputs(p)
    if ask:
        lines += ["", "Pra deixar a conta do seu jeito, me diz " + _join(ask) + "."]
    lines += ["", "*Cálculo: Stardew Profits (MIT)*"]
    return "\n".join(lines)


def _seed_note(r: CropResult) -> str:
    if r.seed_source == "Comerciante da Ilha":
        # Lá é troca por itens, não ouro: o valor em ouro é uma estimativa.
        return f"{r.name}: semente no Comerciante da Ilha, por troca (≈{_gold(r.seed_cost)} ouros)"
    if r.seed_cost == 0:
        return f"{r.name}: semente não é vendida"
    return f"{r.name}: semente no {r.seed_source} ({_gold(r.seed_cost)} ouros)"


def scale_hint(p: CalcParams, sizes: tuple[int, ...] = (25, 50, 100, 200), top: int = 3) -> str:
    """Lucro das melhores plantações com N plantas — pra IA responder "quantas
    plantas preciso?" sem fazer conta (e sem repetir a tabela). Usa as mesmas
    premissas, trocando só a quantidade."""
    base = CalcParams(**{**p.__dict__, "plants": None, "budget": None})
    ranked, _ = rank(base, top)
    out = []
    for r in ranked:
        parts = []
        for n in sizes:
            v = crop_profit(r.key, CalcParams(**{**base.__dict__, "plants": n}))
            cols = [f"cru {_gold(v.raw)}"]
            if v.keg is not None:
                cols.append(f"barril ({v.keg_label}) {_gold(v.keg)}")
            if v.jar is not None:
                cols.append(f"conserva ({v.jar_label}) {_gold(v.jar)}")
            parts.append(f"{n} plantas → " + ", ".join(cols))
        out.append(f"{r.name}: " + "; ".join(parts))
    return "\n".join(out)


def leaders(p: CalcParams) -> str:
    """Quem lidera cada coluna — vai pronto pra IA, que lendo a tabela sozinha
    trocava as colunas ("o Lúpulo lidera na venda crua")."""
    results = [crop_profit(k, p) for k in season_crops(p.season)]
    results = [r for r in results if r.buyable and r.harvests > 0 and r.planted > 0]
    out = []
    for col, attr, label in (("venda crua", "raw", None), ("barril", "keg", "keg_label"),
                             ("conserva", "jar", "jar_label")):
        cands = [r for r in results if getattr(r, attr) is not None]
        if not cands:
            continue
        best = max(cands, key=lambda r: getattr(r, attr))
        extra = f" como {getattr(best, label)}" if label and getattr(best, label) else ""
        out.append(f"{col}: {best.name}{extra} ({_gold(getattr(best, attr))} ouros)")
    return "; ".join(out)


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " e " + items[-1]


# --------------------------------------------------------------------------- #
# Pedido vindo do chat (campo "lucro" do entendimento da mensagem)
# --------------------------------------------------------------------------- #
_SEASON_ALIASES = {"verão": "verao", "primavera": "primavera", "outono": "outono",
                   "inverno": "inverno", "estufa": "estufa", "verao": "verao"}
_PROF_KEYS = {"cultivador": "tiller", "agricultor": "agriculturist", "artesao": "artisan",
              "artesão": "artisan"}


@dataclass
class CalcRequest:
    params: CalcParams | None  # None = falta a estação (perguntar)
    given: set[str]


def _int(v, lo: int, hi: int) -> int | None:
    try:
        n = int(float(v))
    except (TypeError, ValueError):
        return None
    return n if lo <= n <= hi else None


def parse_request(data: object) -> CalcRequest | None:
    """Objeto "lucro" do entendimento → parâmetros. Campo inválido é ignorado
    (fica no padrão). Sem estação e sem plantação que diga a estação → pede."""
    if not isinstance(data, dict):
        return None
    given: set[str] = set()
    season = _SEASON_ALIASES.get(str(data.get("estacao") or "").strip().lower())

    crop_keys: list[str] = []
    for name in data.get("plantas") or []:
        k = find_crop(str(name))
        if k and k not in crop_keys:
            crop_keys.append(k)
    if not season and crop_keys:
        seasons = seasons_of(crop_keys[0])
        season = next((x for x in seasons if x != "estufa"), seasons[0] if seasons else None)

    days = _int(data.get("dias"), 1, 112)
    if days:
        given.add("dias")
    level = _int(data.get("nivel"), 0, 14)
    if level is not None:
        given.add("nivel")
    fert = str(data.get("fertilizante") or "").strip().lower()
    if fert in FERTILIZERS:
        given.add("fertilizante")
    else:
        fert = "nenhum"
    profs = {_PROF_KEYS[x] for x in (str(v).strip().lower() for v in data.get("profissoes") or [])
             if x in _PROF_KEYS}
    if "profissoes" in data:
        given.add("profissoes")
    # Limites de fazenda real: fora disso é engano de leitura ("meu primeiro
    # milhão" lido como orçamento) e a conta viraria 50 mil beterrabas.
    plants = _int(data.get("quantidade"), 1, 5_000)
    budget = _int(data.get("orcamento"), 1, 200_000)
    if plants or budget:
        given.add("quantidade")
    sort = str(data.get("processar") or "").strip().lower()
    if sort in SORT_KEYS:
        given.add("processar")
    else:
        sort = "cru"

    if not season:
        return CalcRequest(params=None, given=given)
    from_winter = season == "inverno" and not crop_keys
    if from_winter:
        season, days = "estufa", None
        given.discard("dias")
    if days and season != "estufa":
        days = min(days, season_days(season))
    return CalcRequest(
        params=CalcParams(
            season=season, days=days, fertilizer=fert,
            level=level if level is not None else 0,
            tiller="tiller" in profs, artisan="artisan" in profs,
            agriculturist="agriculturist" in profs,
            plants=plants, budget=budget, sort=sort, crops=crop_keys,
            from_winter=from_winter,
        ),
        given=given,
    )
