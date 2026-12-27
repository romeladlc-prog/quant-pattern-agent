"""Corporate actions, symbol identity and explicit universes (issue #12).

Three series are kept apart:
* tradable price: RAW bars, never rewritten;
* adjusted price: ``adjust_as_of`` rescales history with the actions effective at a
  decision date, so a later split never changes an earlier snapshot;
* total return: ``total_return_index`` chains forward and needs no rescaling.

Alpaca gives no announcement time and no guarantee on when an action is created
(https://docs.alpaca.markets/us/reference/corporateactions-1). ``known_at`` is
therefore reconstructed as the start of the ex-date in New York, or our ingestion
time when we recorded the action before that.

Portions adapted from TalyxTerminal (Apache-2.0), commit
d24906dfe47a4798a931ce7824e06b8b2844c7d5; see third_party/TalyxTerminal/README.md.
"""
from __future__ import annotations

import warnings
from dataclasses import dataclass, replace
from datetime import date, timedelta

import pandas as pd

from src.data import market_calendar as mc
from src.data.bar_contract import OHLCV, BarDataset, seal, utc

ACTION_COLUMNS = ["type", "symbol", "new_symbol", "ex_date", "process_date", "split_ratio",
                  "cash", "known_at", "known_basis", "ingested_at"]
SPLITS = {"forward_split", "reverse_split"}
ADJUSTABLE = SPLITS | {"cash_dividend"}
IDENTITY = {"name_change"}
CASH_UNSUPPORTED = {"capital_gains_distribution"}  # does not change price units
PROCESS_LAG = timedelta(days=120)


def normalize_actions(payload: dict, ingested_at) -> pd.DataFrame:
    """Table from Alpaca's ``{type_plural: [items]}``; accepts dicts or SDK models.

    Types that are neither splits, cash dividends nor name changes are kept with null
    economics so ``adjust_as_of`` can refuse them instead of ignoring them.
    """
    ingested = utc(ingested_at, "ingested_at")
    rows = []
    for group, items in payload.items():
        kind = group.removesuffix("s")
        for item in items:
            item = item if isinstance(item, dict) else item.model_dump()
            effective = item.get("ex_date") or item.get("effective_date") or item.get("process_date")
            if effective is None:
                raise ValueError(f"Acción {kind} sin fecha efectiva.")
            symbol = (item.get("symbol") or item.get("old_symbol") or item.get("source_symbol") or
                      item.get("acquiree_symbol"))
            if symbol is None:
                raise ValueError(f"Acción {kind} sin símbolo reconocible: no se puede asignar a un activo.")
            day = pd.Timestamp(effective).date()
            start_of_day = pd.Timestamp(day, tz=mc.NY).tz_convert("UTC")
            observed = ingested < start_of_day
            rows.append({
                "type": kind,
                "symbol": symbol,
                "new_symbol": item.get("new_symbol"), "ex_date": day,
                "process_date": pd.Timestamp(item["process_date"]).date() if item.get("process_date") else None,
                "split_ratio": float(item["new_rate"]) / float(item["old_rate"]) if kind in SPLITS else None,
                "cash": float(item["rate"]) if kind == "cash_dividend" else None,
                "known_at": ingested if observed else start_of_day,
                "known_basis": "observed" if observed else "reconstructed", "ingested_at": ingested})
    frame = pd.DataFrame(rows, columns=ACTION_COLUMNS)
    # Same types whatever the answer holds: numbers absent as NaN, symbols absent as None.
    frame = frame.astype({"split_ratio": "float64", "cash": "float64", "new_symbol": object})
    frame["new_symbol"] = frame.new_symbol.where(frame.new_symbol.notna(), None)
    if (frame.loc[frame.type.isin(SPLITS), "split_ratio"] <= 0).any():
        raise ValueError("Ratio de split no positivo.")
    return frame.sort_values(["ex_date", "type", "symbol"], ignore_index=True)


def download_actions(symbols: list[str], start: date, end: date) -> pd.DataFrame:
    """Actions with ex-date in ``[start, end]``.

    Alpaca filters by ``process_date``, which for a dividend can fall weeks after the
    ex-date, so the query window is wider than the request. ``limit=None`` follows every
    page: the SDK's default stops at 1000 actions without saying so. Raw answers are used
    because the SDK also drops, silently, the action types it does not model.
    """
    from alpaca.data.historical.corporate_actions import CorporateActionsClient
    from alpaca.data.requests import CorporateActionsRequest

    from src.data.alpaca_client import _settings, access_error, throttled
    key, secret = _settings()
    request = CorporateActionsRequest(symbols=symbols, start=start - PROCESS_LAG,
                                      end=end + PROCESS_LAG, limit=None)
    try:
        payload = throttled(CorporateActionsClient(key, secret, raw_data=True)).get_corporate_actions(request)
    except Exception as error:
        raise access_error(error, "No se pudieron descargar acciones corporativas") from None
    actions = normalize_actions(payload, pd.Timestamp.now(tz="UTC"))
    return actions.loc[actions.ex_date.map(lambda d: start <= d <= end).astype(bool)].reset_index(drop=True)


def _effective(actions: pd.DataFrame, dataset: BarDataset, decision: pd.Timestamp,
               dividends: bool) -> pd.DataFrame:
    """Splits, and dividends if requested, in effect at ``decision`` inside the dataset.

    Alpaca can list one cash dividend twice with different process dates (QQQ, ex-date
    2022-09-19). Equal amounts on one ex-date count once, with a warning; different
    amounts (regular plus special) are added. A repeated split is refused.
    """
    if dataset.meta.adjustment != "raw":
        raise ValueError("Se parte siempre de precios RAW.")
    if dataset.bars.empty:
        return actions.iloc[:0]
    first = dataset.bars.open_time.iloc[0].tz_convert(mc.NY).date()
    today = decision.tz_convert(mc.NY).date()
    inside = actions.loc[actions.symbol.eq(dataset.meta.symbol) & actions.known_at.le(decision) &
                         actions.ex_date.map(lambda d: first < d <= today).astype(bool)]
    known = ADJUSTABLE | IDENTITY | (set() if dividends else CASH_UNSUPPORTED)
    refused = inside.loc[~inside.type.isin(known)]
    if not refused.empty:
        listed = ", ".join(f"{r.type} {r.ex_date}" for r in refused.itertuples())
        raise ValueError(f"Acciones sin ajuste soportado para {dataset.meta.symbol}: {listed}.")
    splits = inside.loc[inside.type.isin(SPLITS)]
    if splits.duplicated("ex_date").any():
        raise ValueError("Más de un split con la misma ex_date.")
    if not dividends:
        return splits
    cash = inside.loc[inside.type.eq("cash_dividend")]
    repeated = cash.duplicated(["ex_date", "cash"])
    if repeated.any():
        days = ", ".join(map(str, cash.ex_date[repeated]))
        warnings.warn(f"Dividendo repetido de {dataset.meta.symbol} contado una vez: {days}.", stacklevel=3)
        cash = cash.loc[~repeated]
    if cash.ex_date.isin(splits.ex_date).any():
        raise ValueError("Split y dividendo con la misma ex_date: las unidades del dividendo son ambiguas.")
    total = cash.groupby("ex_date").cash.transform("sum")
    cash = cash.assign(cash=total).drop_duplicates("ex_date")
    return pd.concat([splits, cash]).sort_values("ex_date", ignore_index=True)


def adjust_as_of(dataset: BarDataset, actions: pd.DataFrame, decision_at, *,
                 dividends: bool = False) -> BarDataset:
    """Back-adjusted copy using only actions in effect at ``decision_at``.

    Bars not yet available at the decision are dropped. Dividends use the proportional
    factor ``1 - cash / previous RAW close`` and need daily bars.
    """
    if dataset.meta.timeframe == "1Week":
        raise ValueError("Ajustar 1Day y agregar después: una semana puede mezclar unidades.")
    if dividends and dataset.meta.timeframe != "1Day":
        raise ValueError("El ajuste por dividendos necesita barras 1Day.")
    decision = utc(decision_at, "decision_at")
    bars = dataset.bars.loc[dataset.bars.available_at.le(decision)].reset_index(drop=True)
    scoped = replace(dataset, bars=bars)
    days = bars.open_time.dt.tz_convert(mc.NY).dt.date
    price = pd.Series(1.0, index=bars.index)
    volume = pd.Series(1.0, index=bars.index)
    for action in _effective(actions, scoped, decision, dividends).itertuples():
        before = days < action.ex_date
        if action.type in SPLITS:
            price.loc[before] /= action.split_ratio
            volume.loc[before] *= action.split_ratio
        else:
            previous = mc.sessions(days.iloc[0], action.ex_date - timedelta(days=1))[-1]
            if days.loc[before].iloc[-1] != previous:
                raise ValueError(f"Falta el cierre RAW de {previous}, previo al dividendo {action.ex_date}.")
            factor = 1 - action.cash / bars.close.loc[before].iloc[-1]
            if not 0 < factor <= 1:
                raise ValueError(f"Dividendo {action.ex_date} incompatible con el cierre previo.")
            price.loc[before] *= factor
    for column in OHLCV[:4]:
        bars[column] = bars[column] * price
    bars["volume"] = bars["volume"] * volume
    name = "split_dividend_asof" if dividends else "split_asof"
    return seal(bars, replace(dataset.meta, adjustment=name, adjustment_asof=decision))


def total_return_index(dataset: BarDataset, actions: pd.DataFrame, decision_at) -> pd.Series:
    """Growth of 1 with dividends reinvested at the ex-date close, from RAW daily bars."""
    if dataset.meta.timeframe != "1Day":
        raise ValueError("El retorno total se calcula con barras 1Day.")
    decision = utc(decision_at, "decision_at")
    bars = dataset.bars.loc[dataset.bars.available_at.le(decision)].reset_index(drop=True)
    scoped = _effective(actions, replace(dataset, bars=bars), decision, True)
    days = bars.open_time.dt.tz_convert(mc.NY).dt.date
    if (dataset.meta.missing_sessions and
            scoped.ex_date.map(str).isin(dataset.meta.missing_sessions).any()):
        raise ValueError("Falta la barra de una ex_date: el retorno total no es calculable.")
    ratio = pd.Series(1.0, index=bars.index)
    cash = pd.Series(0.0, index=bars.index)
    for action in scoped.itertuples():
        after = days.index[days >= action.ex_date]
        if after.empty:
            continue
        if action.type in SPLITS:
            ratio.loc[after[0]] *= action.split_ratio
        else:
            cash.loc[after[0]] += action.cash
    growth = (bars.close * ratio + cash) / bars.close.shift(1)
    return growth.fillna(1.0).cumprod().rename("total_return_index")


def symbol_on(actions: pd.DataFrame, current_symbol: str, day: date, as_of: date | None = None) -> str:
    """Ticker used on ``day`` by the company that trades as ``current_symbol`` now.

    ``as_of`` names the company by its ticker on that date instead, which is needed for
    delisted companies: PARA was Paramount (before, VIAC) until August 2025 and has been
    another company since August 2026. Pass the same date as ``asof`` when downloading bars.

    Tickers are reused. If on ``day`` the result belonged to a company that later
    renamed itself, this raises instead of mixing two companies.
    """
    changes = actions.loc[actions.type.eq("name_change") & actions.symbol.ne(actions.new_symbol)]
    if as_of is not None:
        if as_of < day:
            raise ValueError("as_of no puede ser anterior a day.")
        changes = changes.loc[changes.ex_date.map(lambda d: d <= as_of).astype(bool)]
    later = changes.loc[changes.ex_date.map(lambda d: d > day).astype(bool)]
    symbol, chain = current_symbol, set()
    for change in later.sort_values("ex_date", ascending=False).itertuples():
        if change.new_symbol == symbol:
            symbol = change.symbol
            chain.add(change.Index)
    others = later.loc[later.symbol.eq(symbol) & ~later.index.isin(chain)]
    if not others.empty:
        raise ValueError(f"{symbol} pertenecía el {day} a la empresa que hoy es {others.new_symbol.iloc[0]}.")
    return symbol


@dataclass(frozen=True)
class Member:
    symbol: str
    valid_from: date
    valid_to: date | None = None
    sector: str | None = None


@dataclass(frozen=True)
class Universe:
    """A named cohort with dated membership and a mandatory statement of its bias.

    ``point_in_time`` is True only if membership was recorded at the time, delisted
    companies included. A list picked today is a cohort: results do not generalize.
    """
    name: str
    members: tuple[Member, ...]
    point_in_time: bool
    bias_statement: str

    def __post_init__(self):
        if not self.bias_statement.strip():
            raise ValueError("Todo universo debe declarar su sesgo de selección o supervivencia.")
        if any(m.valid_to is not None and m.valid_to <= m.valid_from for m in self.members):
            raise ValueError("valid_to debe ser posterior a valid_from.")

    def members_on(self, day: date) -> tuple[str, ...]:
        """Symbols in the cohort on ``day``; ``valid_to`` is exclusive."""
        return tuple(sorted({m.symbol for m in self.members if m.valid_from <= day and
                             (m.valid_to is None or day < m.valid_to)}))
