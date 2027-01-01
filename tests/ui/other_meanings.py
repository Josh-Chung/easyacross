"""English catalog lines that use a term of wording/terms.toml in another meaning, so its listed words do not apply."""

# A word that is a key term in one meaning only, used here in another; each with what it means instead.
OTHER_MEANINGS = {
    ("Click a field and press the keys: Ctrl, Alt or Win with a letter, a digit or F1 to F24.", "key"):
        "the keyboard's keys (按键), not a provider's key",
    # hold to talk: a key of the keyboard (键), not a provider's key
    ("Key to hold", "key"): "the keyboard's",
    ("The key to hold while you talk", "key"): "the same",
    ("While the microphone is off, it hears you as long as you hold a key", "key"): "the same",
    ("While the microphone is off, hold the key to be heard. While it is on, the key does nothing. To catc"
     "h your first word, the microphone stays open during a session, so Windows shows it as in use; what i"
     "t hears while the key is up is dropped at once. In a program run as administrator, such as Task Manager, "
     "Windows hides the key: turn the microphone on with its hotkey there.", "key"):
        "the same",
    ("Each provider's preset", "preset"): "the model a provider comes with, not the user's own preset",
    ("the {provider} preset is unverified, so it is disabled", "preset"): "the same",
}
