# Output format
Return only a JSON object of this shape, with no other text:
{"hard": [{"kind": "exclude", "items": ["..."], "source_quote": "..."},
          {"kind": "nutrient_limit", "nutrient": "kcal|protein_g|carbs_g|fat_g|fibre_g|sugar_g|sodium_mg", "op": "<=|>=", "value": 0, "scope": "meal|day", "source_quote": "..."}],
 "soft": [{"text": "...", "source_quote": "..."}],
 "notes": ["..."],
 "kcal_target_from_report": null}
