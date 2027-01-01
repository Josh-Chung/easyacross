"""English catalog lines that use a term of wording/terms.toml in another meaning, so its listed words do not apply."""

# A word that is a key term in one meaning only, used here in another; each with what it means instead.
OTHER_MEANINGS = {
    ("Click a field and press the keys: Ctrl, Alt or Win with a letter, a digit or F1 to F24.", "key"):
        "the keyboard's keys (按键), not a provider's key",
    ("Each provider's preset", "preset"): "the model a provider comes with, not the user's own preset",
    ("the {provider} preset is unverified, so it is disabled", "preset"): "the same",
}
