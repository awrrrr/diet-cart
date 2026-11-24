"""Charts for the Progress page (Altair, so the weight axis can fit the data instead of starting at 0)."""
import altair as alt
import pandas as pd

from core.models import WeightEntry


def weight_chart(weights: list[WeightEntry], target_kg: float | None) -> alt.LayerChart:
    df = pd.DataFrame([{"day": pd.Timestamp(w.day), "weight_kg": w.weight_kg} for w in weights])
    values = list(df["weight_kg"]) + ([target_kg] if target_kg else [])
    pad = max(0.5, (max(values) - min(values)) * 0.15)
    domain = [round(min(values) - pad, 1), round(max(values) + pad, 1)]
    y = alt.Y("weight_kg:Q", title="Weight (kg)", scale=alt.Scale(domain=domain, zero=False))
    line = alt.Chart(df).mark_line(point=True).encode(
        x=alt.X("day:T", title=None), y=y,
        tooltip=[alt.Tooltip("day:T", title="Date"), alt.Tooltip("weight_kg:Q", title="kg")])
    layers = [line]
    if target_kg:
        rule = alt.Chart(pd.DataFrame({"target": [target_kg]})).mark_rule(strokeDash=[6, 4], color="#2e9e5b").encode(
            y=alt.Y("target:Q", scale=alt.Scale(domain=domain, zero=False)),
            tooltip=[alt.Tooltip("target:Q", title="Goal (kg)")])
        layers.append(rule)
    return alt.layer(*layers).properties(height=280)
