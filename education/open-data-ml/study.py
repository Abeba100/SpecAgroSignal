"""Reproduce the SpecAgroSignal open-data frost classification study."""

import argparse
import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parent
FIELDS = ("temperature_2m_min", "temperature_2m_max")
QUERY = {
    "latitude": 55.467,
    "longitude": 37.376,
    "start_date": "2012-01-01",
    "end_date": "2024-12-31",
    "timezone": "Europe/Moscow",
    "models": "era5_land",
    "daily": ",".join(FIELDS),
}
SOURCE = "https://archive-api.open-meteo.com/v1/archive?" + urlencode(QUERY)


def fetch(path):
    with urlopen(SOURCE, timeout=45) as response:
        payload = json.load(response)
    frame = pd.DataFrame(payload["daily"]).rename(columns={"time": "date"})
    validated(frame)
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)
    print(f"{len(frame)} daily observations written to {path}")


def validated(frame):
    frame = frame.loc[:, ["date", *FIELDS]].copy()
    frame["date"] = pd.to_datetime(frame["date"], format="%Y-%m-%d")
    frame = frame.sort_values("date").set_index("date")
    if len(frame) < 10 or frame.index.hasnans or frame.index.has_duplicates:
        raise ValueError("Expected at least 10 unique dates")
    if not frame.index.equals(pd.date_range(frame.index[0], frame.index[-1], freq="D")):
        raise ValueError("Dates must be consecutive")
    frame = frame.apply(pd.to_numeric)
    if not np.isfinite(frame.to_numpy()).all():
        raise ValueError("Weather observations must be finite")
    if (frame[FIELDS[0]] > frame[FIELDS[1]]).any():
        raise ValueError("Weather observations contain inconsistent values")
    return frame


def make_dataset(frame):
    frame = validated(frame)
    forecast_date = frame.index + pd.Timedelta(days=1)
    angle = 2 * np.pi * (forecast_date.dayofyear - 1) / 365.25
    features = frame.copy()
    tmin = frame[FIELDS[0]]
    features["today_range"] = frame[FIELDS[1]] - tmin
    features["previous_min"] = tmin.shift(1)
    features["mean_min_3d"] = tmin.rolling(3).mean()
    features["mean_min_7d"] = tmin.rolling(7).mean()
    features["std_min_7d"] = tmin.rolling(7).std()
    features["season_sin"], features["season_cos"] = np.sin(angle), np.cos(angle)
    features["next_min"] = tmin.shift(-1)
    features["forecast_date"] = forecast_date
    features = features.dropna().set_index("forecast_date")
    target = (features.pop("next_min") <= 0).astype(int)
    return features, target


def probabilities(matrix, weights):
    return 1 / (1 + np.exp(-np.clip(matrix @ weights, -40, 40)))


def fit(features, target):
    mean, scale = features.mean(axis=0), features.std(axis=0).replace(0, 1)
    matrix = design(features, mean, scale)
    labels = target.to_numpy()
    weights = np.zeros(matrix.shape[1])
    for _ in range(1500):
        error = probabilities(matrix, weights) - labels
        penalty = 0.01 * weights
        penalty[0] = 0
        weights -= 0.15 * (matrix.T @ error / len(matrix) + penalty)
    return mean, scale, weights


def design(features, mean, scale):
    return np.column_stack((np.ones(len(features)), (features - mean) / scale))


def scores(target, predicted):
    true = np.asarray(target, dtype=bool)
    pred = np.asarray(predicted, dtype=bool)
    tp, fp, fn, tn = map(int, [(true & pred).sum(), (~true & pred).sum(),
                               (true & ~pred).sum(), (~true & ~pred).sum()])
    return {"days": len(true), "frost_days": tp + fn, "tp": tp, "fp": fp,
            "fn": fn, "tn": tn, "precision": tp / max(tp + fp, 1),
            "recall": tp / max(tp + fn, 1), "f1": 2 * tp / max(2 * tp + fp + fn, 1)}


def evaluate(path, output):
    features, target = make_dataset(pd.read_csv(path))
    dates = features.index
    train = dates.year <= 2019
    validation = (dates.year >= 2020) & (dates.year <= 2021)
    test = dates.year >= 2022
    for mask in (train, validation, test):
        if target[mask].nunique() != 2:
            raise ValueError("Each time split must include frost and non-frost days")
    mean, scale, weights = fit(features[train], target[train])
    probability = probabilities(design(features, mean, scale), weights)
    transition = dates.month.isin([3, 4, 5, 9, 10, 11])
    validation_season = validation & transition
    if target[validation_season].nunique() != 2:
        raise ValueError("Validation in the transition season requires both classes")
    threshold = max((i / 100 for i in range(20, 81, 5)),
                    key=lambda t: scores(target[validation_season],
                                         probability[validation_season] >= t)["f1"])
    ml = probability >= threshold
    baseline = features[FIELDS[0]].to_numpy() <= 0
    results = {"threshold": threshold, "train_days": int(train.sum()),
               "validation_days": int(validation.sum())}
    for name, mask in (("test_all", test), ("test_transition", test & transition)):
        if not mask.any():
            raise ValueError(f"No observations for {name}")
        results[name] = {"logistic_regression": scores(target[mask], ml[mask]),
                         "persistence": scores(target[mask], baseline[mask])}
    output.mkdir(parents=True, exist_ok=True)
    (output / "metrics.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    pd.DataFrame({"forecast_date": dates[test].date, "frost_observed": target[test].to_numpy(),
                  "probability": probability[test], "ml_frost": ml[test].astype(int),
                  "baseline_frost": baseline[test].astype(int)}).to_csv(
                      output / "predictions.csv", index=False, float_format="%.6f")
    print(json.dumps(results, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["fetch", "evaluate"])
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "weather.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "runs")
    args = parser.parse_args()
    if args.command == "fetch":
        fetch(args.data)
    else:
        evaluate(args.data, args.output)


if __name__ == "__main__":
    main()
