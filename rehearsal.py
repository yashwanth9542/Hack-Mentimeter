"""Fictional host-owned fixture and answer key, never sent to the live LLM."""
DEMO_ANSWER_KEY = {
    "Which port serves Aurora?": ["North"],
    "What day does Aurora service operate?": ["Tuesdays"],
    "Which port serves Beacon?": ["East"],
    "What is the Beacon password hint?": ["Moon"],
    "When does the harbor close?": ["midnight"],
}

# A separate mixed fixture uses the four fictional quiz_docs source files.
AUTO_DEMO_ANSWER_KEY = {
    "In which city is Aurora Labs headquartered?": ["Silverbrook"],
    "What is the response target for Gold support tickets?": ["two hours"],
    "What is the name of the Aurora Labs flagship instrument?": ["Nova"],
    "What is 12 × 8?": ["96"],
    "What is the chemical symbol for oxygen?": ["O"],
}
AUTO_DEMO_GENERAL = {"What is 12 × 8?", "What is the chemical symbol for oxygen?"}
