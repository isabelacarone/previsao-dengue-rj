"""LightGBM quantílico, um modelo para o estado todo: treino e os 9 quantis de protocolo.NIVEIS.

O alvo é relativo ao nível recente, z = log1p(y) - b (ver atributos). As regras são as de modelos.toml,
[lightgbm]. O modelo é treinado na hora e não é salvo nem carregado de arquivo: um arquivo de modelo
malicioso corrompe memória no LightGBM 4.7.0 (CVE-2026-92786). Por isso também não se calcula SHAP
(pred_contrib).
"""
import lightgbm as lgb
import numpy as np

from previsao import protocolo


def treinar(x: list, z: list, regras: dict, tamanho: str) -> list:
    """Um Booster por nível de protocolo.NIVEIS, do tamanho pedido."""
    g = regras["lightgbm"]
    parametros = {c: g[c] for c in ("learning_rate", "max_bin", "seed", "num_threads")} | g["tamanhos"][tamanho]
    parametros |= {"objective": "quantile", "deterministic": True, "force_col_wise": True, "verbosity": -1}
    dados = lgb.Dataset(np.asarray(x, dtype=float), label=np.asarray(z, dtype=float), params=parametros)
    return [lgb.train(parametros | {"alpha": nivel}, dados, num_boost_round=g["arvores"])
            for nivel in protocolo.NIVEIS]


def prever(boosters: list, x: list, b: list) -> list[list[float]]:
    """Quantis em casos, uma lista por linha de x: sem negativo, com 6 casas e em ordem."""
    x = np.asarray(x, dtype=float)
    q = np.column_stack([booster.predict(x) for booster in boosters])
    casos = np.maximum(np.expm1(np.asarray(b, dtype=float)[:, None] + q), 0).round(6)
    casos.sort(axis=1)
    return casos.tolist()
