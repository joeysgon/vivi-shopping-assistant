"""All messages shown to the user, in one place, in two languages.

How it works (for beginners):
- `EN` and `NO` are two dictionaries with the same keys. `EN` is English,
  `NO` is Norwegian (bokmål).
- `set_language("no")` chooses the current language. `get_language()` tells
  you which one is active. The default is English.
- Other code keeps writing `texts.WELCOME`. A module-level `__getattr__`
  (see the bottom of this file) looks the name up in the current language's
  dictionary, so the answer changes when the language changes.
- Command words (add, list, research, ...) stay English in both languages.
- Placeholders like {path} are filled in with `.format(...)`. Both languages
  use the same placeholders.
"""

# --- Language selection ---

LANGUAGES = ("en", "no")
_current = "en"  # the active language code


def set_language(code: str) -> None:
    """Choose the language. Only the codes in LANGUAGES are allowed."""
    global _current
    if code not in LANGUAGES:
        raise ValueError(f"Unsupported language: {code!r}")
    _current = code


def get_language() -> str:
    """Return the active language code ("en" or "no")."""
    return _current


# --- Stored (English) values. These are what the wishlist file contains. ---
PRIORITIES = ("Low", "Medium", "High")
TIMELINES = ("ASAP", "within 3 months", "within 6 months", "no rush")

# How each stored value is shown to the user, per language.
PRIORITY_WORDS = {
    "en": {"Low": "Low", "Medium": "Medium", "High": "High"},
    "no": {"Low": "Lav", "Medium": "Middels", "High": "Høy"},
}
TIMELINE_WORDS = {
    "en": {
        "ASAP": "ASAP",
        "within 3 months": "within 3 months",
        "within 6 months": "within 6 months",
        "no rush": "no rush",
    },
    "no": {
        "ASAP": "Snarest",
        "within 3 months": "innen 3 måneder",
        "within 6 months": "innen 6 måneder",
        "no rush": "ingen hast",
    },
}


def priority_word(value: str) -> str:
    """Show a stored priority in the current language (unknown values unchanged)."""
    return PRIORITY_WORDS[_current].get(value, value)


def timeline_word(value: str) -> str:
    """Show a stored timeline in the current language (unknown values unchanged)."""
    return TIMELINE_WORDS[_current].get(value, value)


# --- English texts ---

_EN_HELP = (
    "Available commands:\n"
    "  add               add a product to your wishlist\n"
    "  list              show your wishlist\n"
    "  research <number> research the item with that number from 'list'\n"
    "  language en|no    change the language (English or Norwegian)\n"
    "  help              show this help\n"
    "  quit              leave the assistant"
)

EN = {
    "INVALID_REQUEST": "Some values in the request are not valid.",
    "ERR_PURCHASE_STORE": "Please enter the store name.",
    "ERR_PURCHASE_PRICE": "Price must be a number greater than 0.",
    "ERR_PURCHASE_DATE": "Enter a real date like 2025-01-31 that is not in the future.",
    "PURCHASE_ITEM_NOT_FOUND": "That wishlist item was not found.",
    "PURCHASE_RECORD_NOT_FOUND": "That purchase was not found.",
    "PURCHASE_ALREADY_DONE": "This item is already marked as purchased.",
    "ERR_OPTION_NOT_FOUND": "That product option was not found in the saved research. Reload the page and try again.",
    "ERR_OPTION_CANNOT_HIDE": "The product you are tracking cannot be hidden. Only alternatives can be hidden.",
    "DATA_FILE_ERROR": "A data file is damaged and could not be read. The file was left untouched: {detail}",
    "FORBIDDEN": "This request was refused. The dashboard only accepts requests from this computer.",
    # --- receipts ---
    "RECEIPT_TOO_LARGE": "The file is larger than {mb} MB.",
    "RECEIPT_EMPTY": "The file is empty.",
    "RECEIPT_BAD_TYPE": "Only PDF, JPG, PNG or WebP files can be added.",
    "RECEIPT_NOT_FOUND": "This purchase has no receipt.",
    "RECEIPT_MISSING": "The receipt file is missing. You can add it again.",
    # --- end receipts ---
    # Welcome and help
    "WELCOME": (
        "Welcome to Vivi, your shopping assistant!\n"
        "Commands:\n"
        "  add               add a product to your wishlist\n"
        "  list              show your wishlist\n"
        "  research <number> research a wishlist item (example: research 1)\n"
        "  language en|no    change the language (English or Norwegian)\n"
        "  help              show this list of commands\n"
        "  quit              leave the assistant"
    ),
    "HELP": _EN_HELP,
    "UNKNOWN_COMMAND": "Sorry, I don't know that command.\n" + _EN_HELP,
    "RESEARCH_USAGE": "Please give the item number, for example: research 1",
    "RESEARCH_BAD_NUMBER": "There is no item with that number. Type 'list' to see your wishlist.",
    "GOODBYE": "Goodbye!",
    # Add flow
    "PROMPT_NAME": "Product name: ",
    "PROMPT_LINK": "Product link (http or https): ",
    "PROMPT_BUDGET": "Budget in NOK: ",
    "PROMPT_REQUIREMENTS": "Requirements (press Enter to skip): ",
    "PROMPT_PRIORITY": "Priority - Low, Medium or High (press Enter for Medium): ",
    "PROMPT_TIMELINE": (
        "Timeline - ASAP, within 3 months, within 6 months or no rush "
        "(press Enter for no rush): "
    ),
    "ADD_CANCELLED": "Cancelled. Nothing was saved.",
    "ITEM_ADDED": "Added '{name}' to your wishlist as number {number}.",
    # Validation errors
    "ERR_NAME": "A name is required. Please type a name.",
    "ERR_LINK": "That link is not valid. It must start with http:// or https:// and have a web address.",
    "ERR_BUDGET": "That budget is not valid. Please type a number greater than 0, for example 8000.",
    "ERR_PRIORITY": "That priority is not valid. Allowed values: " + ", ".join(PRIORITIES) + ".",
    "ERR_TIMELINE": "That timeline is not valid. Allowed values: " + ", ".join(TIMELINES) + ".",
    # Wishlist display
    "EMPTY_WISHLIST": "Your wishlist is empty. Type 'add' to add your first product.",
    "LIST_LINE": ("{number}. {name} | budget: {budget} {currency} | "
                  "priority: {priority} | timeline: {timeline}"),
    # Research
    "RESEARCHING": "Researching... this can take a minute.",
    "PROGRESS_SEARCH": "Searching: {query}",
    "PROGRESS_READ": "Reading: {host}",
    "RESEARCH_DONE_IN": "Done in {seconds} seconds.",
    "CUT_SHORT_NOTE": (
        "Research was cut short because a limit was reached. "
        "Results may be incomplete."
    ),
    "RESEARCH_TIMEOUT": (
        "Research took too long and was stopped. "
        "Try again, or raise RESEARCH_TIME_LIMIT_SECONDS in .env."
    ),
    "RESEARCH_BUSY": "Research for {name} is already running. Please wait until it is done.",
    "PRICE_NOTE": (
        "Note: prices were read from the store page at the check time shown "
        "and may have changed since."
    ),
    "RESEARCH_ERROR": "Sorry, the research failed: {reason}\nYou are back in the chat. You can try again.",
    "VALIDATION_WARNING": "Warning: the report may have problems:",
    # Errors
    "CORRUPT_WISHLIST": (
        "The wishlist file could not be read because it is not valid JSON: {path}\n"
        "The file was not changed. Fix or move it, then start the assistant again."
    ),
    "BEDROCK_ACCESS_ERROR": (
        "Could not call Amazon Bedrock. Please check:\n"
        "  1. AWS credentials: AWS_PROFILE or the standard AWS variables are set "
        "(for example in .env) and still valid.\n"
        "  2. Region: Bedrock must be used in eu-central-1.\n"
        "  3. Model access: the Claude model is enabled for your account in the "
        "Bedrock console (Model access)."
    ),
    "MISSING_SETTING": "Missing setting: {name}. Add it to your .env file (see .env.example).",
    # Report layout
    "REPORT_RECOMMENDATION_TITLE": "Recommendation",
    "REPORT_NO_RECOMMENDATION": "(no valid recommended option)",
    "REPORT_TITLE": "Vivi research report",
    "REPORT_BUDGET": "Budget",
    "REPORT_PRICE": "Price",
    "REPORT_STORE": "Store",
    "REPORT_LINK": "Link",
    "REPORT_PRICE_CHECKED": "Price checked",
    "REPORT_STOCK": "Stock",
    "REPORT_DELIVERY": "Delivery",
    "REPORT_PROS": "Pros",
    "REPORT_CONS": "Cons",
    "REPORT_FITS_BUDGET": "Fits budget",
    "REPORT_WHY_CONSIDER": "Why consider",
    "REPORT_BETTER_VALUE": "Better value than your product",
    "REPORT_YOUR_PRODUCT": "Your product",
    "REPORT_RECOMMENDED": "Recommended",
    # Words (not called YES/NO, because NO is the Norwegian dictionary's name)
    "WORD_YES": "yes",
    "WORD_NO": "no",
    "WORD_UNKNOWN": "unknown",
    "PRICE_NOT_CONFIRMED": "unknown (could not be confirmed on the store page)",
    # Language command
    "LANGUAGE_CHANGED": "Language changed to English.",
    "LANGUAGE_UNSUPPORTED": "That language is not supported. Choose one of: {languages}",
    "LANGUAGE_USAGE": "Please give a language, for example: language en  or  language no",
    # Instruction added to the AI prompt
    "LANGUAGE_INSTRUCTION": "Write all text in English. Keep product and store names as they are.",
}

# --- Norwegian texts (bokmål). Same keys and placeholders as EN. ---

_NO_HELP = (
    "Tilgjengelige kommandoer:\n"
    "  add               legg til et produkt i ønskelisten\n"
    "  list              vis ønskelisten\n"
    "  research <nummer> undersøk produktet med det nummeret fra 'list'\n"
    "  language en|no    bytt språk (engelsk eller norsk)\n"
    "  help              vis denne hjelpen\n"
    "  quit              avslutt assistenten"
)

NO = {
    "INVALID_REQUEST": "Noen verdier i forespørselen er ikke gyldige.",
    "ERR_PURCHASE_STORE": "Skriv inn butikknavnet.",
    "ERR_PURCHASE_PRICE": "Prisen må være et tall større enn 0.",
    "ERR_PURCHASE_DATE": "Skriv inn en ekte dato som 2025-01-31 som ikke er i fremtiden.",
    "PURCHASE_ITEM_NOT_FOUND": "Fant ikke det produktet på ønskelisten.",
    "PURCHASE_RECORD_NOT_FOUND": "Fant ikke det kjøpet.",
    "PURCHASE_ALREADY_DONE": "Dette produktet er allerede markert som kjøpt.",
    "ERR_OPTION_NOT_FOUND": "Fant ikke det produktalternativet i den lagrede undersøkelsen. Last siden på nytt og prøv igjen.",
    "ERR_OPTION_CANNOT_HIDE": "Produktet du følger kan ikke skjules. Bare alternativer kan skjules.",
    "DATA_FILE_ERROR": "En datafil er skadet og kunne ikke leses. Filen er latt være urørt: {detail}",
    "FORBIDDEN": "Forespørselen ble avvist. Dashbordet godtar bare forespørsler fra denne datamaskinen.",
    # --- receipts ---
    "RECEIPT_TOO_LARGE": "Filen er større enn {mb} MB.",
    "RECEIPT_EMPTY": "Filen er tom.",
    "RECEIPT_BAD_TYPE": "Bare PDF-, JPG-, PNG- eller WebP-filer kan legges til.",
    "RECEIPT_NOT_FOUND": "Dette kjøpet har ingen kvittering.",
    "RECEIPT_MISSING": "Kvitteringsfilen mangler. Du kan legge den til igjen.",
    # --- end receipts ---
    "WELCOME": (
        "Velkommen til Vivi, din shoppingassistent!\n"
        "Kommandoer:\n"
        "  add               legg til et produkt i ønskelisten\n"
        "  list              vis ønskelisten\n"
        "  research <nummer> undersøk et produkt på ønskelisten (eksempel: research 1)\n"
        "  language en|no    bytt språk (engelsk eller norsk)\n"
        "  help              vis denne listen over kommandoer\n"
        "  quit              avslutt assistenten"
    ),
    "HELP": _NO_HELP,
    "UNKNOWN_COMMAND": "Beklager, jeg kjenner ikke den kommandoen.\n" + _NO_HELP,
    "RESEARCH_USAGE": "Oppgi produktnummeret, for eksempel: research 1",
    "RESEARCH_BAD_NUMBER": "Det finnes ikke noe produkt med det nummeret. Skriv 'list' for å se ønskelisten.",
    "GOODBYE": "Ha det bra!",
    "PROMPT_NAME": "Produktnavn: ",
    "PROMPT_LINK": "Produktlenke (http eller https): ",
    "PROMPT_BUDGET": "Budsjett i NOK: ",
    "PROMPT_REQUIREMENTS": "Krav (trykk Enter for å hoppe over): ",
    "PROMPT_PRIORITY": "Prioritet - Lav, Middels eller Høy (trykk Enter for Middels): ",
    "PROMPT_TIMELINE": (
        "Tidsramme - Snarest, innen 3 måneder, innen 6 måneder eller ingen hast "
        "(trykk Enter for ingen hast): "
    ),
    "ADD_CANCELLED": "Avbrutt. Ingenting ble lagret.",
    "ITEM_ADDED": "La til '{name}' på ønskelisten som nummer {number}.",
    "ERR_NAME": "Et navn er påkrevd. Skriv et navn.",
    "ERR_LINK": "Den lenken er ikke gyldig. Den må starte med http:// eller https:// og ha en nettadresse.",
    "ERR_BUDGET": "Det budsjettet er ikke gyldig. Skriv et tall større enn 0, for eksempel 8000.",
    "ERR_PRIORITY": ("Den prioriteten er ikke gyldig. Tillatte verdier: "
                     + ", ".join(PRIORITY_WORDS["no"][p] for p in PRIORITIES) + "."),
    "ERR_TIMELINE": ("Den tidsrammen er ikke gyldig. Tillatte verdier: "
                     + ", ".join(TIMELINE_WORDS["no"][t] for t in TIMELINES) + "."),
    "EMPTY_WISHLIST": "Ønskelisten din er tom. Skriv 'add' for å legge til ditt første produkt.",
    "LIST_LINE": ("{number}. {name} | budsjett: {budget} {currency} | "
                  "prioritet: {priority} | tidsramme: {timeline}"),
    "RESEARCHING": "Undersøker... dette kan ta et minutt.",
    "PROGRESS_SEARCH": "Søker: {query}",
    "PROGRESS_READ": "Leser: {host}",
    "RESEARCH_DONE_IN": "Ferdig på {seconds} sekunder.",
    "CUT_SHORT_NOTE": (
        "Undersøkelsen ble avbrutt fordi en grense ble nådd. "
        "Resultatene kan være ufullstendige."
    ),
    "RESEARCH_TIMEOUT": (
        "Undersøkelsen tok for lang tid og ble stoppet. "
        "Prøv igjen, eller øk RESEARCH_TIME_LIMIT_SECONDS i .env."
    ),
    "RESEARCH_BUSY": "Undersøkelsen av {name} pågår allerede. Vent til den er ferdig.",
    "PRICE_NOTE": (
        "Merk: prisene er lest fra butikksiden på tidspunktet som er vist, "
        "og kan ha endret seg siden."
    ),
    "RESEARCH_ERROR": "Beklager, undersøkelsen mislyktes: {reason}\nDu er tilbake i chatten. Du kan prøve igjen.",
    "VALIDATION_WARNING": "Advarsel: rapporten kan ha problemer:",
    "CORRUPT_WISHLIST": (
        "Ønskelistefilen kunne ikke leses fordi den ikke er gyldig JSON: {path}\n"
        "Filen ble ikke endret. Rett den eller flytt den, og start assistenten på nytt."
    ),
    "BEDROCK_ACCESS_ERROR": (
        "Kunne ikke kalle Amazon Bedrock. Sjekk følgende:\n"
        "  1. AWS-legitimasjon: AWS_PROFILE eller de vanlige AWS-variablene er satt "
        "(for eksempel i .env) og er fortsatt gyldige.\n"
        "  2. Region: Bedrock må brukes i eu-central-1.\n"
        "  3. Modelltilgang: Claude-modellen er aktivert for kontoen din i "
        "Bedrock-konsollen (Model access)."
    ),
    "MISSING_SETTING": "Mangler innstilling: {name}. Legg den til i .env-filen din (se .env.example).",
    "REPORT_RECOMMENDATION_TITLE": "Anbefaling",
    "REPORT_NO_RECOMMENDATION": "(ingen gyldig anbefalt løsning)",
    "REPORT_TITLE": "Vivi undersøkelsesrapport",
    "REPORT_BUDGET": "Budsjett",
    "REPORT_PRICE": "Pris",
    "REPORT_STORE": "Butikk",
    "REPORT_LINK": "Lenke",
    "REPORT_PRICE_CHECKED": "Pris sjekket",
    "REPORT_STOCK": "Lagerstatus",
    "REPORT_DELIVERY": "Levering",
    "REPORT_PROS": "Fordeler",
    "REPORT_CONS": "Ulemper",
    "REPORT_FITS_BUDGET": "Passer budsjettet",
    "REPORT_WHY_CONSIDER": "Hvorfor vurdere",
    "REPORT_BETTER_VALUE": "Bedre verdi enn produktet ditt",
    "REPORT_YOUR_PRODUCT": "Ditt produkt",
    "REPORT_RECOMMENDED": "Anbefalt",
    "WORD_YES": "ja",
    "WORD_NO": "nei",
    "WORD_UNKNOWN": "ukjent",
    "PRICE_NOT_CONFIRMED": "ukjent (kunne ikke bekreftes på butikksiden)",
    "LANGUAGE_CHANGED": "Språket er endret til norsk.",
    "LANGUAGE_UNSUPPORTED": "Det språket støttes ikke. Velg ett av: {languages}",
    "LANGUAGE_USAGE": "Oppgi et språk, for eksempel: language en  eller  language no",
    "LANGUAGE_INSTRUCTION": (
        "Skriv all tekst på norsk (bokmål). Behold produkt- og butikknavn som de er."
    ),
}

_TABLES = {"en": EN, "no": NO}


def __getattr__(name: str):
    """Called by Python when `texts.<name>` is not a normal module variable.

    This is how `texts.WELCOME` returns the text in the current language.
    """
    try:
        return _TABLES[_current][name]
    except KeyError:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}") from None


# --- Helpers that fill in templates (they use the current language) ---


def item_added(name: str, number: int) -> str:
    """Confirmation after saving an item."""
    return _TABLES[_current]["ITEM_ADDED"].format(name=name, number=number)


def list_line(number: int, name: str, budget: float, currency: str,
              priority: str, timeline: str) -> str:
    """One line of the wishlist listing."""
    return _TABLES[_current]["LIST_LINE"].format(
        number=number, name=name, budget=f"{budget:g}", currency=currency,
        priority=priority_word(priority), timeline=timeline_word(timeline),
    )


def missing_setting(name: str) -> str:
    """Message for a missing .env setting."""
    return _TABLES[_current]["MISSING_SETTING"].format(name=name)


def research_error(reason: str) -> str:
    """Generic research error message."""
    return _TABLES[_current]["RESEARCH_ERROR"].format(reason=reason)


def progress_line(kind: str, detail: str) -> str:
    """Translated progress line. kind is "search" (detail = query) or "read" (detail = host)."""
    if kind == "search":
        return _TABLES[_current]["PROGRESS_SEARCH"].format(query=detail)
    if kind == "read":
        return _TABLES[_current]["PROGRESS_READ"].format(host=detail)
    return detail
