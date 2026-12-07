from .comparisons import generate_cases
from .contracts import generate_contracts
from .expenses import generate_expenses
from .manifest import document
from .master import generate_master
from .procurement import generate_procurement
from .promotions import generate_promotions
from .records import Records, fingerprint
from .returns import generate_returns_and_fulfillment
from .sales import generate_sales


def generate(config):
    records = Records(config.seed)
    generate_master(records, config)
    terms = generate_contracts(records, config)
    promotions = generate_promotions(records, config)
    sales, seen = generate_sales(records, config, terms, promotions)
    generate_returns_and_fulfillment(records, config, sales)
    del sales
    generate_expenses(records, config)
    cases = generate_cases(records, config, terms, seen)
    generate_procurement(records, config, terms)
    return records, document(config, fingerprint(records.sorted_rows), cases)
