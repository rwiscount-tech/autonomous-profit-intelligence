from .inefficiencies import expense_case, margin_case, procurement_case


def generate_cases(records, config, terms, seen):
    cases = []
    # Shuffle labels before drawing evidence so UUIDs and RNG order carry no case class.
    entries = [(category, index, genuine) for category, count in config.case_counts.items()
               for index in range(count) for genuine in (True, False)]
    records.rng.shuffle(entries)
    for category, index, genuine in entries:
        if category == "expense":
            case = expense_case(records, config, index, genuine)
        elif category == "procurement":
            case = procurement_case(records, config, terms, index, genuine)
        else:
            case = margin_case(records, config, terms, seen, index, genuine)
        cases.append(case)
    return cases
