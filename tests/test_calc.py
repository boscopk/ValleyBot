"""Calculadora de lucro (backend/calc): contas do Stardew Profits e pedido do chat."""
from __future__ import annotations

import pytest

from backend.calc import profits as P


# Colheitas por estação conferidas com a tabela da página "Verão" da wiki PT.
@pytest.mark.parametrize(
    "key,expected",
    [("blueberry", 4), ("melon", 2), ("redcabbage", 3), ("radish", 4), ("poppy", 3), ("corn", 4)],
)
def test_summer_harvests_match_wiki(key, expected):
    assert P.crop_profit(key, P.CalcParams(season="verao")).harvests == expected


def test_strawberry_raw_profit_by_hand():
    # 5 colheitas × 1,02 morango; qualidade no nível 0: 97,02% normal, 1,98% prata,
    # 1% ouro → 121,194 por morango; menos 100 da semente (Festival do Ovo).
    r = P.crop_profit("strawberry", P.CalcParams(season="primavera"))
    assert r.harvests == 5
    assert r.raw == pytest.approx(518.0894, abs=0.01)


def test_quality_probabilities_sum_to_one():
    for level in (0, 5, 10):
        for ratio in (0, 1, 2, 3):
            assert sum(P.quality_probability(level, ratio).values()) == pytest.approx(1)


def test_speed_gro_and_agriculturist_cut_growth():
    crop = P.crops()["cauliflower"]  # 12 dias
    assert P.harvests(crop, 28, P.FERTILIZERS["nenhum"]) == 2
    assert P.harvests(crop, 28, P.FERTILIZERS["solo_foliar_premium"], agriculturist=True) == 3


def test_tea_only_in_last_week():
    crop = P.crops()["tealeaves"]
    assert P.harvests(crop, 28, P.FERTILIZERS["nenhum"]) == 7  # dias 22–28


def test_keg_and_jar_prices():
    assert P.keg_price(P.crops()["starfruit"]) == 750 * 3  # vinho
    assert P.keg_price(P.crops()["hops"]) == 300  # cerveja clara: valor fixo
    assert P.jar_price(P.crops()["blueberry"]) == 50 * 2 + 50


def test_rank_excludes_unbuyable_and_sorts():
    ranked, _ = P.rank(P.CalcParams(season="verao"))
    keys = [r.key for r in ranked]
    assert "summersquash" not in keys  # semente não é vendida
    assert keys[0] == "starfruit"
    assert [r.raw for r in ranked] == sorted((r.raw for r in ranked), reverse=True)
    by_keg, _ = P.rank(P.CalcParams(season="verao", sort="barril"))
    assert by_keg[0].key == "hops"


def test_budget_sets_plant_count():
    r = P.crop_profit("parsnip", P.CalcParams(season="primavera", budget=100))
    assert r.planted == 5  # 20 ouros a semente


def test_find_crop_pt_en_and_plural():
    assert P.find_crop("morangos") == "strawberry"
    assert P.find_crop("Rosa de fada") == "fairyrose"
    assert P.find_crop("Starfruit") == "starfruit"
    assert P.find_crop("pizza") is None


def test_block_has_badge_assumptions_and_credit():
    block = P.format_block(P.CalcParams(season="verao"))
    assert block.startswith("### 🧮 Calculadora de lucro")
    assert "(padrão)" in block and "Carambola" in block
    assert "quantos dias faltam" in block
    assert "Stardew Profits (MIT)" in block


def test_block_stops_asking_what_was_given():
    req = P.parse_request({"estacao": "verao", "dias": 10, "nivel": 6, "processar": "barril"})
    block = P.format_block(req.params, req.given)
    assert "quantos dias faltam" not in block and "nível de cultivo" not in block
    assert "nível 6 de cultivo," in block  # sem "(padrão)"


def test_winter_suggests_greenhouse():
    assert "Estufa" in P.format_block(P.CalcParams(season="inverno"))


def test_winter_request_becomes_greenhouse_table():
    req = P.parse_request({"estacao": "inverno", "dias": 10, "nivel": 4})
    assert req.params.season == "estufa" and req.params.from_winter
    assert req.params.days is None and "dias" not in req.given
    block = P.format_block(req.params, req.given)
    assert "esta é a conta pra **Estufa**" in block
    assert "| Plantação |" in block and "Considerei: Estufa" in block


def test_winter_with_named_crop_stays_winter():
    req = P.parse_request({"estacao": "inverno", "plantas": ["melão-poeiro"]})
    assert req.params.season == "inverno" and not req.params.from_winter


def test_empty_result_only_asks_what_changes_the_count():
    req = P.parse_request({"estacao": "verao", "dias": 2})
    assert not P.has_results(req.params)
    block = P.format_block(req.params, req.given)
    assert "Nenhuma plantação" in block
    assert "me diz se quer a conta pra **Estufa**." in block
    assert "nível de cultivo**" not in block and "barris ou jarras" not in block


# --------------------------------------------------------------------------- #
# Pedido do chat (campo "lucro" do entendimento)
# --------------------------------------------------------------------------- #
def test_parse_request_season_from_crop():
    req = P.parse_request({"plantas": ["morango"]})
    assert req.params.season == "primavera"
    assert req.params.crops == ["strawberry"]


def test_parse_request_without_season_asks():
    req = P.parse_request({})
    assert req is not None and req.params is None


def test_parse_request_ignores_bad_values():
    req = P.parse_request({"estacao": "verao", "dias": "muitos", "nivel": 99,
                           "fertilizante": "magia", "profissoes": ["artesao", "mago"]})
    p = req.params
    assert p.days is None and p.level == 0 and p.fertilizer == "nenhum"
    assert p.artisan and not p.tiller
    assert req.given == {"profissoes"}


def test_parse_request_not_a_dict():
    assert P.parse_request(None) is None
    assert P.parse_request("verao") is None


def test_parse_request_rejects_absurd_budget_and_plants():
    req = P.parse_request({"estacao": "outono", "orcamento": 1_000_000, "quantidade": 50_000})
    assert req.params.budget is None and req.params.plants is None
    assert "quantidade" not in req.given
