from .config import Config, PROFILES
from .records import Records, money

CATEGORIES = ("Pantry", "Home", "Apparel", "Electronics", "Beauty", "Outdoor", "Pet", "Office")
REGIONS = ("Northeast", "Southeast", "Central", "Mountain", "Pacific")
VENDOR_PARTS = ("Juniper", "Silver", "Harbor", "Aster", "Orchard", "Fieldstone", "Cedar", "Alder")


def generate_master(records: Records, config: Config) -> None:
    store_count, vendor_count, product_count, *_ = PROFILES[config.profile]
    enterprise = records.add("enterprise", name="Meridian Retail Group", currency="USD")
    rng = records.rng
    for index in range(store_count):
        region = REGIONS[index % len(REGIONS)]
        records.add("store", enterprise_id=enterprise["id"],
                    name=f"{region} Market {index + 1:04}", region=region)
    for index in range(vendor_count):
        records.add("vendor", enterprise_id=enterprise["id"],
                    name=f"{rng.choice(VENDOR_PARTS)} Supply Cooperative {index + 1:04}")
    for name in CATEGORIES:
        records.add("category", name=name)
    categories = records.rows["category"]
    vendors = records.rows["vendor"]
    distribution = (23, 17, 16, 10, 13, 7, 9, 5)
    for index in range(product_count):
        category = rng.choices(categories, distribution)[0]
        band = 16000 if category["name"] == "Electronics" else 9500
        price = money(rng.randint(450, band)) / 100
        cost = money(price * rng.randint(45, 72) / 100)
        records.add("product", category_id=category["id"], vendor_id=vendors[index % vendor_count]["id"],
                    name=f"{category['name']} Assortment {index + 1:05}", list_price=money(price),
                    unit_cost=cost)
